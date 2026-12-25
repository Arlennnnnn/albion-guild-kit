"""截图奖励审核、公会币入账及装备清账。审核与流水在同一事务内。"""
import brand
from brand import T as _T
import asyncio
import hashlib
import unicodedata
import json
import re
import time
import uuid
from urllib.parse import urlsplit
from pathlib import Path
from khl import api
from admin_store import money, parse_m

def clean_name(text):
    """整理成员输入的游戏角色名：去掉前面的 @（直接打字的 @名字）、引号/括号、不可见字符，全角转半角，用于和名册比对。"""
    text = unicodedata.normalize('NFKC', str(text or ''))
    text = re.sub(r'[\u200b-\u200f\u202a-\u202e\u2060\ufeff]', '', text)
    text = text.strip().lstrip('@').strip()
    text = re.sub(r'^[\[\(\{<"\'“‘「『【《]+|[\]\)\}>"\'”’」』】》]+$', '', text)
    return text.strip().lstrip('@').strip()


KINDS = ('蓝球', '绿球', '紫球', '金球', '蓝风', '绿风', '紫风', '金风')      # 后台“奖励价格”里能设价的全部类别
RATES = {'紫球': 2000000, '金球': 10000000, '紫风': 4000000, '金风': 20000000}      # 默认价格；新增的蓝/绿球、蓝/绿风默认 0(关闭)，后台设了价才开放
HELP = (_T('⟦coin⟧奖励\n先发截图，再回复自己的截图：\n'
        '/奖励提交 紫球 | 1 | @队友, 游戏角色名\n'
        '队友可以省略；提交人自动参与均分。队友可以 @ 选择，也可以直接写完整的游戏角色名（不分大小写，多个用逗号分隔，可和 @ 混用）：对方只要是公会名册里的在会成员就行：绑定了 KOOK/Discord 的按他的账号算，没绑定的直接按游戏角色名入账，不用和你在同一个平台；多个名字用逗号或空格分隔。\n'
        '紫球2m / 金球10m / 紫风4m / 金风20m，每个计价。\n'
        '/奖励查询 编号\n管理员：/奖励审核 编号 通过（或 驳回 原因）\n'
        '/⟦coin⟧：仅自己可见\n管理员：/装备清账 @成员 | 金额m | 装备说明\n'
        '提交人需要先发 /绑定 游戏角色名，管理员点击申请卡片通过；队友不用绑定也能入账。'))


def image_url(url):
    p=urlsplit(str(url))
    return p.scheme=='https' and p.hostname in ('img.kookapp.cn','img.kaiheila.cn','cdn.discordapp.com','media.discordapp.net') and not p.username


def evidence_images(evidence, channel, author):
    if str(evidence.get('channel_id'))!=str(channel):
        raise ValueError('未能确认截图来自当前频道，请在本频道发送截图后，直接回复这张截图。')
    if str((evidence.get('author') or {}).get('id'))!=str(author):
        raise ValueError('这张截图的发送人不是你，请先自己发送截图，再回复自己的截图提交。')
    kind=str(evidence.get('type',''))
    images=[]
    if kind=='2':
        images=[evidence.get('content'),(evidence.get('attachments') or {}).get('url')]
    elif kind=='10':
        try:
            content=evidence.get('content')
            cards=json.loads(content) if isinstance(content,str) else content
        except (ValueError,TypeError):
            raise ValueError('图片卡片读取失败，请重新发送截图后回复提交。') from None
        def walk(value):
            if isinstance(value,dict):
                if value.get('type')=='image':images.append(value.get('src'))
                for child in value.values():
                    if isinstance(child,(dict,list)):walk(child)
            elif isinstance(value,list):
                for child in value:walk(child)
        walk(cards)
    else:
        raise ValueError(_T('你回复的不是图片，请直接回复自己发送的截图，不要回复命令或⟦bot⟧的提示。'))
    images=list(dict.fromkeys(url for url in images if isinstance(url,str) and image_url(url)))
    if not images:raise ValueError('这条消息中没有可读取的截图，请重新发送图片后回复提交。')
    if len(images)>9:raise ValueError('一次申请最多9张截图，请拆分提交。')
    return images


WITHDRAWN='本人撤回'      # 成员网站提交人自己撤回

class Rewards:
    def __init__(self, accounts):
        self.accounts=accounts
        self.db=accounts.db
        self.db.execute('CREATE TABLE IF NOT EXISTS reward_claims (id TEXT PRIMARY KEY,guild TEXT,channel TEXT,message TEXT UNIQUE,evidence TEXT,author TEXT,data TEXT,status TEXT,operator TEXT,note TEXT,created REAL,reviewed REAL,UNIQUE(guild,evidence))')
        self.db.execute('CREATE TABLE IF NOT EXISTS reward_rates (kind TEXT PRIMARY KEY,price INTEGER NOT NULL)')
        self.db.executemany('INSERT OR IGNORE INTO reward_rates VALUES(?,?)',list(RATES.items()))      # 原来的四个按原价写进去，之后后台可改
        self.db.execute('CREATE TABLE IF NOT EXISTS reward_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS mass_attendance_pays (activity TEXT NOT NULL,member TEXT NOT NULL,day TEXT NOT NULL,label TEXT,name TEXT NOT NULL,amount INTEGER NOT NULL,operator TEXT,created REAL NOT NULL,PRIMARY KEY(activity,member))')
        cols={r[1] for r in self.db.execute('PRAGMA table_info(mass_attendance_pays)')}
        for col,ddl in (('rule',"ALTER TABLE mass_attendance_pays ADD COLUMN rule TEXT"),('rev',"ALTER TABLE mass_attendance_pays ADD COLUMN rev INTEGER NOT NULL DEFAULT 0"),('role',"ALTER TABLE mass_attendance_pays ADD COLUMN role TEXT"),('weapon',"ALTER TABLE mass_attendance_pays ADD COLUMN weapon TEXT")):
            if col not in cols:self.db.execute(ddl)      # 旧库（按报名每场 100k 的旧规则）补列；旧行 rule 为空，当作“旧规则已结算”不再动
        self.db.execute('CREATE TABLE IF NOT EXISTS reward_web_uploads (url TEXT PRIMARY KEY,member TEXT NOT NULL,sha TEXT NOT NULL,created REAL NOT NULL,claim TEXT NOT NULL DEFAULT "")')
        self.db.execute('CREATE INDEX IF NOT EXISTS reward_web_uploads_sha ON reward_web_uploads(sha)')
        self.db.execute('CREATE TABLE IF NOT EXISTS reward_web_shots (url TEXT PRIMARY KEY,mime TEXT NOT NULL,data BLOB NOT NULL)')      # 网页上传的截图自己留一份：KOOK 素材链接打不开(返回 404)，后台从这里看图
        self.db.execute('CREATE TABLE IF NOT EXISTS reward_images (claim TEXT NOT NULL,idx INTEGER NOT NULL,mime TEXT NOT NULL,data BLOB NOT NULL,PRIMARY KEY(claim,idx))')
        self.db.execute('CREATE TABLE IF NOT EXISTS coin_credits (id TEXT PRIMARY KEY,user TEXT,amount INTEGER,reason TEXT,member TEXT,created REAL)')
        self.db.commit()

    def rates(self):
        """{类别: 单价(coin 最小单位)}，没设过的类别是 0。价格 0 = 这个类别关闭：成员在频道里提交，机器人不回应。"""
        stored=dict(self.db.execute('SELECT kind,price FROM reward_rates').fetchall())
        return {k:int(stored.get(k,0)) for k in KINDS}

    def set_rates(self, prices, operator):
        if not str(operator or '').strip() or len(str(operator))>60:raise ValueError('请填写经办人。')
        clean={}
        for kind,price in (prices or {}).items():
            if kind not in KINDS:raise ValueError('不认识的奖励类别：'+str(kind))
            if type(price) is not int or not 0<=price<=10**15:raise ValueError(kind+' 的价格不正确（0 表示关闭）。')
            clean[kind]=price
        with self.db:self.db.executemany('INSERT OR REPLACE INTO reward_rates VALUES(?,?)',list(clean.items()))
        return self.rates()

    # ---- MASS 出勤奖励（按填表）：封存某一天时，这一天填了表的人每人发一次，标了“填表未来”“不填表自己来了”的不发；不看战报 ----
    DEFAULT_MASS_ATTENDANCE=100000

    raffle=None      # 抽奖模块(albion.py 创建后挂上来)；出勤奖励选“抽奖券”时用它发券

    def mass_attendance(self):
        stored=dict(self.db.execute('SELECT key,value FROM reward_settings').fetchall())
        mode='ticket' if stored.get('mass_attendance_mode')=='ticket' else 'coin'
        return dict(enabled=stored.get('mass_attendance_on')=='1',amount=int(stored.get('mass_attendance_amount',self.DEFAULT_MASS_ATTENDANCE)),mode=mode,table=self.mass_reward_table())

    def set_attendance_mode(self, mode, operator):
        """出勤奖励发什么：'coin' = 每场每人发 coin(原来的做法)，'ticket' = 每场每人发 1 张免费抽奖券，不再发 coin。"""
        if mode not in ('coin','ticket'):raise ValueError(_T('出勤奖励只能选“⟦coin⟧”或“抽奖券”。'))
        if not str(operator or '').strip() or len(str(operator))>60:raise ValueError('请填写经办人。')
        if mode=='ticket' and not self.raffle:raise ValueError('抽奖功能未启用。')
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO reward_settings VALUES('mass_attendance_mode',?)",(mode,))
            if mode=='ticket':      # 和按报名发 coin 一样，不能再按战报逐场发
                self.db.execute('UPDATE attendance_auto_config SET enabled=0 WHERE id=1') if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='attendance_auto_config'").fetchone() else None
        return self.mass_attendance()

    def set_mass_attendance(self, enabled, amount, operator):
        if not str(operator or '').strip() or len(str(operator))>60:raise ValueError('请填写经办人。')
        if type(amount) is not int or not 0<=amount<=10**12:raise ValueError('金额不正确（单位 m，0 表示不发）。')
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO reward_settings VALUES('mass_attendance_on',?)",('1' if enabled else '0',))
            self.db.execute("INSERT OR REPLACE INTO reward_settings VALUES('mass_attendance_amount',?)",(str(amount),))
            if enabled:      # 改成按填表发，就不能再按战报逐场发(一晚上七八场会重复发)：关掉旧的按战报自动发放
                self.db.execute('UPDATE attendance_auto_config SET enabled=0 WHERE id=1') if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='attendance_auto_config'").fetchone() else None
        return self.mass_attendance()

    def pay_mass_attendance(self, day, payers, operator):
        """按报名场次发出勤奖励：payers = [{name, activities:[{id,name}]}]，每人每填一场发一次(同一晚两场都填就是两次)。
        每场每人只发一次(重新封存只补发新增的场次/人)；名册里对不上或已退会的人记在 skipped 里不发。"""
        cfg=self.mass_attendance()
        ticket=cfg['mode']=='ticket' and self.raffle is not None      # 发免费抽奖券，不发 coin
        if not ticket and (not cfg['enabled'] or cfg['amount']<=0):return dict(enabled=False,paid=0,sessions=0,amount=0,skipped=[],already=0)
        roster={}
        for rid,name,active in self.db.execute('SELECT id,name,active FROM roster'):
            if active:roster.setdefault(clean_name(name).casefold(),(rid,name))
        people,sessions,already,skipped=set(),0,0,[]
        with self.db:
            for payer in payers:
                who=str(payer.get('name') or '')
                hit=roster.get(clean_name(who).casefold())
                if not hit:skipped.append(who);continue
                member,real=hit
                for act in payer.get('activities') or []:
                    aid=str(act.get('id') or '')
                    if not aid:continue
                    if self.db.execute('SELECT 1 FROM mass_attendance_pays WHERE activity=? AND member=?',(aid,member)).fetchone():already+=1;continue
                    label=str(act.get('name') or 'MASS')
                    if ticket:
                        self.raffle.grant(member,1,'MASS 出勤 · %s %s'%(day,label),str(operator or '管理员'),'mass-att-%s-%s'%(aid,member),commit=False)
                        self.db.execute('INSERT INTO mass_attendance_pays(activity,member,day,label,name,amount,operator,created) VALUES(?,?,?,?,?,?,?,?)',(aid,member,day,label,real,0,str(operator or ''),time.time()))      # 金额 0 = 发的是券
                    else:
                        self._post(member,cfg['amount'],'MASS 出勤奖励 · %s %s（按报名场次）'%(day,label),str(operator or '管理员'),'mass-att-%s-%s'%(aid,member))
                        self.db.execute('INSERT INTO mass_attendance_pays(activity,member,day,label,name,amount,operator,created) VALUES(?,?,?,?,?,?,?,?)',(aid,member,day,label,real,cfg['amount'],str(operator or ''),time.time()))
                    people.add(member);sessions+=1
        if ticket:return dict(enabled=True,mode='ticket',paid=len(people),sessions=sessions,amount=0,tickets=sessions,skipped=skipped,already=already)
        return dict(enabled=True,paid=len(people),sessions=sessions,amount=sessions*cfg['amount'],skipped=skipped,already=already)

    # ---- 新规则（组队完成时按组队名单结算）：按岗位分档发，报名了没来的扣款；同一场同一个人只结算一次，重新点“组队完成”只补差额 ----
    MASS_RULE='role-v2'
    # 默认档位(后台“MASS 出勤奖励”里可以改，存在 reward_settings 的 mass_reward_table)：输出不发；坦克/奶妈/辅助 100k；战坐 500k；
    # 单独点名的装备(奶锤=守誓双锤 等)不论放在哪个岗位都按它自己的金额；报名了没来扣 500k。
    # support_mace = 辅助位置上的锤杖系武器(基石锤杖、梦魇锤杖、重型锤杖等)，也就是“授予恶魔甲”的位置
    MASS_ROLE_REWARD={'dps':0,'tank':100000,'healer':100000,'support':100000,'support_mace':500000,'battle_mount':500000,'looter':0}
    MASS_WEAPON_REWARD={'T8_2H_DUALMACE_AVALON':500000,'T8_2H_ENIGMATICORB_MORGANA':500000}      # 奶锤(守誓双锤)、虚无轨迹
    MASS_NO_SHOW_PENALTY=500000
    MASS_TABLE_ROLES=('tank','healer','support','support_mace','battle_mount','dps')
    MASS_ROLE_NAMES={'dps':'输出','tank':'坦克','healer':'奶妈','support':'辅助','battle_mount':'战坐','looter':'Looter'}

    def mass_reward_table(self):
        """当前的出勤奖励档位：{roles:{岗位:金额}, weapons:{装备ID:金额}, penalty:报名未到扣款}。没设置过就用默认。"""
        row=self.db.execute("SELECT value FROM reward_settings WHERE key='mass_reward_table'").fetchone()
        table=dict(roles=dict(self.MASS_ROLE_REWARD),weapons=dict(self.MASS_WEAPON_REWARD),penalty=self.MASS_NO_SHOW_PENALTY)
        if row:
            try:
                saved=json.loads(row[0])
                table['roles'].update({k:int(v) for k,v in (saved.get('roles') or {}).items() if k in self.MASS_TABLE_ROLES})
                table['weapons']={str(k):int(v) for k,v in (saved.get('weapons') or {}).items()}
                table['penalty']=int(saved.get('penalty',self.MASS_NO_SHOW_PENALTY))
            except (ValueError,TypeError,AttributeError):pass
        table['roles']['looter']=0
        return table

    def set_mass_reward_table(self, roles, weapons, penalty, operator):
        """保存档位。roles/weapons 的金额是整数(最小单位)；weapons 里写了的装备不论放在哪个岗位都按它自己的金额。只影响之后的结算。"""
        if not str(operator or '').strip() or len(str(operator))>60:raise ValueError('请填写经办人。')
        ok=lambda v:type(v) is int and 0<=v<=10**10
        clean_roles={}
        for k in self.MASS_TABLE_ROLES:
            v=(roles or {}).get(k,self.MASS_ROLE_REWARD[k])
            if not ok(v):raise ValueError('岗位金额不正确（单位 m，0 表示不发）。')
            clean_roles[k]=v
        if not isinstance(weapons,dict) or len(weapons)>60:raise ValueError('单独设置的装备太多了。')
        clean_weapons={}
        for k,v in weapons.items():
            if not re.fullmatch(r'[A-Z0-9_@]{3,60}',str(k)) or not ok(v):raise ValueError('装备金额不正确。')
            clean_weapons[str(k)]=v
        if not ok(penalty):raise ValueError('报名未到扣款金额不正确。')
        with self.db:self.db.execute("INSERT OR REPLACE INTO reward_settings VALUES('mass_reward_table',?)",(json.dumps(dict(roles=clean_roles,weapons=clean_weapons,penalty=penalty)),))
        return self.mass_reward_table()

    def mass_reward_for(self, role, weapon, table=None):
        """这个人这场该拿多少：单独设置过金额的装备(奶锤等)按装备；其余按岗位类型；不认识的岗位不发。"""
        table=table or self.mass_reward_table()
        if weapon in table['weapons']:return table['weapons'][weapon]
        if role=='support' and self._weapon_family(weapon)=='mace':return table['roles'].get('support_mace',0)      # 辅助位锤杖系 = 授予恶魔甲
        return table['roles'].get(role,0)

    _families=None
    @classmethod
    def _weapon_family(cls, weapon):
        if cls._families is None:
            from mass_assets import EQUIPMENT
            cls._families={e['id']:e.get('family','') for e in EQUIPMENT}
        return cls._families.get(str(weapon or ''),'')

    def grant_card_tickets(self, activity, operator):
        """这场名单里算出勤(kind=pay：没迟到、没标未到/自来)、并且是自己报的名(self，管理员代填的不送；指挥和炸弹队队长算)的人每人送 1 张拆卡券；
        同一场同一人只送一次，被移出名单也不收回。返回新送的张数。"""
        import card_packs
        roster={}
        for rid,name,active in self.db.execute('SELECT id,name,active FROM roster'):
            if active:roster.setdefault(clean_name(name).casefold(),rid)
        aid,day,label=str(activity['id']),str(activity['day']),str(activity.get('name') or 'MASS')
        given=0
        with self.db:
            for row in activity.get('rows') or []:
                member=roster.get(clean_name(row.get('name','')).casefold())
                if row.get('kind')=='pay' and row.get('self',True) and member and card_packs.grant_mass_ticket(self.db,member,aid,day,label,operator,role=row.get('role',''),weapon=row.get('weapon','')):given+=1
        return given

    def settle_mass_activity(self, activity, operator, dry=False):
        """activity = mass_admin.settlement_plan() 的结果。返回 {enabled, paid, penalized, ...}。
        幂等：每个(场次,成员)在 mass_attendance_pays 里记一行(净额)，再点“组队完成”只补差额；流水编号 mass-att-<场次>-<成员>[-r<第几次调整>]。
        dry=True 只试算(返回会发生什么，不写账)，“组队完成”确认框用它预告。
        这场如果已经被旧规则(按报名每场 100k)结算过，整场跳过，不重复发也不倒扣。"""
        cfg=self.mass_attendance()
        aid,day,label=str(activity['id']),str(activity['day']),str(activity.get('name') or 'MASS')
        empty=dict(enabled=cfg['enabled'],paid=0,penalized=0,pay_total=0,penalty_total=0,adjusted=0,already=0,skipped=[],legacy=False,details=[])
        if not dry:empty['card_tickets']=self.grant_card_tickets(activity,operator)      # 拆卡券：出勤就送，和发不发 coin 无关
        if cfg['mode']=='ticket' and self.raffle is not None:      # 抽奖券模式：沿用旧做法，名单里该发的人每人 1 张，不扣款
            payers=[dict(name=r['name'],activities=[dict(id=aid,name=label)]) for r in activity['rows'] if r['kind']=='pay']
            return dict(empty,enabled=True,mode='ticket',**{k:v for k,v in self.pay_mass_attendance(day,payers,operator).items() if k in ('skipped','already')})
        if not cfg['enabled']:return empty
        if self.db.execute('SELECT 1 FROM mass_attendance_pays WHERE activity=? AND COALESCE(rule,?)!=?',(aid,'',self.MASS_RULE)).fetchone():
            return dict(empty,legacy=True)
        table=self.mass_reward_table()
        roster={};left={}
        for rid,name,active in self.db.execute('SELECT id,name,active FROM roster'):
            (roster if active else left).setdefault(clean_name(name).casefold(),(rid,name))

        who=str(operator or '管理员')
        out=dict(empty)
        targets={}      # 成员 -> (真实名字, 岗位, 武器, 应得净额, 类型)
        for row in activity['rows']:
            hit=roster.get(clean_name(row['name']).casefold())
            if not hit:out['skipped'].append(row['name']);continue
            reward=self.mass_reward_for(row.get('role',''),row.get('weapon',''),table) if row['kind']=='pay' else 0
            targets[hit[0]]=(hit[1],row.get('role',''),row.get('weapon',''),-table['penalty'] if row['kind']=='no_show' else reward,row['kind'])
        with self.db:
            left_ids={v[0] for v in left.values()}-{v[0] for v in roster.values()}
            for member,name,role,amount in self.db.execute('SELECT member,name,COALESCE(role,?),amount FROM mass_attendance_pays WHERE activity=?',('',aid)).fetchall():
                if member in left_ids:targets[member]=(name,role,'',amount,'left');continue      # 已退会：维持原结算
                if member not in targets:targets[member]=(name,role,'',0,'removed')      # 之前结算过、这次名单里已经没有（被移出/改成自来/迟到）：把差额冲回去
            for member,(real,role,weapon,target,kind) in targets.items():
                old=self.db.execute('SELECT amount,rev FROM mass_attendance_pays WHERE activity=? AND member=?',(aid,member)).fetchone()
                before=old[0] if old else 0
                if target==before:
                    if old and target:out['already']+=1
                    continue
                rev=(old[1]+1) if old else 0
                role_name=self.MASS_ROLE_NAMES.get(role,role or '岗位')
                if rev==0:
                    reason=('MASS 出勤奖励 · %s %s（%s）'%(day,label,role_name) if target>0 else 'MASS 报名未到扣除 · %s %s（填表未来）'%(day,label))
                else:
                    reason='MASS 出勤调整 · %s %s（名单/标记变更，原%+d改为%+d）'%(day,label,before,target)
                if not dry:
                  self._post(member,target-before,reason,who,'mass-att-%s-%s'%(aid,member)+('' if rev==0 else '-r%d'%rev))
                  self.db.execute('INSERT OR REPLACE INTO mass_attendance_pays(activity,member,day,label,name,amount,operator,created,rule,rev,role,weapon) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                                  (aid,member,day,label,real,target,who,time.time(),self.MASS_RULE,rev,role,weapon))
                if rev:out['adjusted']+=1
                elif target>0:out['paid']+=1;out['pay_total']+=target
                else:out['penalized']+=1;out['penalty_total']+=-target
                out['details'].append(dict(name=real,amount=target-before,role=role,weapon=weapon,kind=kind,adjust=bool(rev)))
        return out

    def mass_attendance_history(self, limit=14):
        days={}
        for day,name,amount,activity in self.db.execute('SELECT day,name,amount,activity FROM mass_attendance_pays ORDER BY day DESC,name COLLATE NOCASE'):
            row=days.setdefault(day,dict(day=day,count=0,total=0,names=[],sessions=set(),penalty_total=0,penalty_names=[]))
            if amount==0:continue
            if amount<0:row['penalty_total']+=-amount;row['penalty_names'].append(name);row['sessions'].add(activity);continue      # 报名未到被扣的人单独列
            row['count']+=1;row['total']+=amount;row['names'].append(name);row['sessions'].add(activity)
        out=sorted(days.values(),key=lambda r:r['day'],reverse=True)[:limit]
        for row in out:
            row['sessions']=len(row['sessions'])
            counts={}
            for n in row['names']:counts[n]=counts.get(n,0)+1
            row['names']=[n+('×%d'%c if c>1 else '') for n,c in counts.items()]      # 同一个人拿了几场显示“名字×2”
            row['people']=len(counts)
            row['penalty_people']=len(row['penalty_names'])
        return out

    # ---- 成员网站提交奖励：截图传到 KOOK 图床(审批卡片、后台都能直接用)，队友从名单里点选；之后和频道提交走同一套审核 ----
    WEB_MAX_SHOT=900*1024
    WEB_UPLOADS_PER_HOUR=40

    def web_options(self, member):
        rates=self.rates()
        return dict(kinds=[dict(kind=k,price=rates[k]) for k in KINDS if rates[k]>0],
                    members=[dict(id=r[0],name=r[1]) for r in self.db.execute('SELECT id,name FROM roster WHERE active=1 ORDER BY name COLLATE NOCASE')],
                    me=member,max_images=9,max_quantity=100)

    async def web_upload(self, member, image, send):
        import base64,io
        text=str(image or '')
        if ',' in text[:80]:text=text.split(',',1)[1]
        try:raw=base64.b64decode(text,validate=True)
        except Exception:raise ValueError('截图格式不正确。')
        if not raw or len(raw)>self.WEB_MAX_SHOT:raise ValueError('截图太大，请换一张更小的。')
        if raw[:3]==b'\xff\xd8\xff':name,mime='reward.jpg','image/jpeg'
        elif raw[:8]==b'\x89PNG\r\n\x1a\n':name,mime='reward.png','image/png'
        elif raw[:4]==b'RIFF' and raw[8:12]==b'WEBP':name,mime='reward.webp','image/webp'
        else:raise ValueError('只支持 JPG、PNG、WebP 截图。')
        if not self.db.execute('SELECT 1 FROM roster WHERE id=? AND active=1',(member,)).fetchone():raise ValueError('这个角色不在公会名册里。')
        sha=hashlib.sha256(raw).hexdigest()
        if self.db.execute("SELECT 1 FROM reward_web_uploads u JOIN reward_claims c ON c.id=u.claim WHERE u.sha=? AND c.status!='rejected'",(sha,)).fetchone():
            raise ValueError('这张截图已经提交过奖励申请了。')
        if self.db.execute('SELECT COUNT(*) FROM reward_web_uploads WHERE member=? AND created>?',(member,time.time()-3600)).fetchone()[0]>=self.WEB_UPLOADS_PER_HOUR:
            raise ValueError('一小时内上传太多了，请稍后再试。')
        old=self.db.execute("SELECT url FROM reward_web_uploads WHERE sha=? AND member=? AND claim=''",(sha,member)).fetchone()
        if old:
            with self.db:self.db.execute('INSERT OR IGNORE INTO reward_web_shots VALUES(?,?,?)',(old[0],mime,raw))      # 修复前传的没留底，补一份
            return old[0]      # 同一张刚传过还没提交：直接复用
        upload=io.BytesIO(raw);upload.name=name
        try:reply=await asyncio.wait_for(send(api.Asset.create(file=upload)),timeout=30)
        except Exception:raise ValueError('截图上传暂时失败，请稍后重试。') from None
        url=str((reply or {}).get('url') or '')
        if not image_url(url):raise ValueError('截图上传暂时失败，请稍后重试。')
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO reward_web_uploads VALUES(?,?,?,?,?)',(url,member,sha,time.time(),''))
            self.db.execute('INSERT OR REPLACE INTO reward_web_shots VALUES(?,?,?)',(url,mime,raw))
        return url

    def web_submit(self, member, guild, kind, quantity, teammates, urls):
        if not guild:raise ValueError('奖励提交尚未配置公会。')
        if not isinstance(urls,list) or not 1<=len(urls)<=9 or len(set(map(str,urls)))!=len(urls):raise ValueError('请上传 1~9 张截图。')
        if not isinstance(teammates,list) or len(teammates)>199:raise ValueError('队友名单不正确。')
        shas=[]
        for url in urls:
            row=self.db.execute('SELECT sha,claim FROM reward_web_uploads WHERE url=? AND member=?',(str(url),member)).fetchone()
            if not row:raise ValueError('截图已失效，请重新上传。')
            if row[1] and self.db.execute("SELECT 1 FROM reward_claims WHERE id=? AND status!='rejected'",(row[1],)).fetchone():raise ValueError('这张截图已经提交过奖励申请了。')
            if self.db.execute("SELECT 1 FROM reward_web_uploads u JOIN reward_claims c ON c.id=u.claim WHERE u.sha=? AND c.status!='rejected'",(row[0],)).fetchone():raise ValueError('这张截图已经提交过奖励申请了。')
            shas.append(row[0])
        for t in teammates:
            if not self.db.execute('SELECT 1 FROM roster WHERE id=? AND active=1',(str(t),)).fetchone():raise ValueError('选中的队友里有人不在公会名册里，请刷新后重选。')
        if type(quantity) is not int:raise ValueError('数量请填 1~100 的整数。')
        if self.db.execute('SELECT COUNT(*) FROM reward_claims WHERE author=? AND created>?',('m:'+member,time.time()-86400)).fetchone()[0]>=40:raise ValueError('今天提交太多了，请明天再来。')
        configured=self.db.execute('SELECT channel FROM approval_channels WHERE guild=?',(guild,)).fetchone() if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='approval_channels'").fetchone() else None
        token=uuid.uuid4().hex
        # evidence 在同一公会里唯一：被拒绝后可以重新提交同一批截图，所以带上本次编号
        evidence='web-'+hashlib.sha256('|'.join(sorted(shas)).encode()).hexdigest()[:24]+'-'+token[:6]
        urls=[str(u) for u in urls]
        identifier=self.submit(guild,configured[0] if configured else '','web-'+token,evidence,'m:'+member,kind,quantity,['m:'+str(t) for t in teammates],urls[0],urls)
        with self.db:
            cached=[]
            for i,url in enumerate(urls):
                self.db.execute('UPDATE reward_web_uploads SET claim=? WHERE url=?',(identifier,url))
                shot=self.db.execute('SELECT mime,data FROM reward_web_shots WHERE url=?',(url,)).fetchone()
                if shot:      # 后台审核从自己库里看图(/api/reward-image)，不依赖 KOOK 链接
                    self.db.execute('INSERT OR REPLACE INTO reward_images VALUES(?,?,?,?)',(identifier,i,shot[0],shot[1]))
                    cached.append(i)
            if cached:
                payload=json.loads(self.db.execute('SELECT data FROM reward_claims WHERE id=?',(identifier,)).fetchone()[0])
                payload['cached']=cached;payload['id']=identifier
                self.db.execute('UPDATE reward_claims SET data=? WHERE id=?',(json.dumps(payload,ensure_ascii=False),identifier))
        return dict(id=identifier,status='pending')

    def web_history(self, member, limit=30):
        out=[]
        for claim in self.claims():
            mine=[p for p in claim['data'].get('people',[]) if p.get('member')==member]
            if not mine:continue
            d=claim['data']
            out.append(dict(id=claim['id'],kind=d['kind'],quantity=d['quantity'],total=d['total'],share=mine[0]['amount'],status=claim['status'],note=claim.get('note') or '',created=claim['created'],withdrawn=claim.get('operator')==WITHDRAWN,
                            people=[p['name'] for p in d['people']],mine_submitted=claim['author']=='m:'+member))
            if len(out)>=limit:break
        return out

    def web_withdraw(self, member, identifier):
        """提交人撤回自己还没审核的奖励申请：记成 rejected（截图可重新提交，后台不再审核），经办人写“本人撤回”。"""
        with self.db:
            row=self.db.execute('SELECT author,status FROM reward_claims WHERE id=?',(str(identifier),)).fetchone()
            if not row or row[0]!='m:'+str(member):raise ValueError('找不到这条你提交的奖励申请（只有提交人能撤回）。')
            if row[1]!='pending':raise ValueError('管理员已经审核过这条申请，不能撤回了；有问题请联系管理员。')
            self.db.execute('UPDATE reward_claims SET status=?,operator=?,note=?,reviewed=? WHERE id=?',('rejected',WITHDRAWN,WITHDRAWN,time.time(),str(identifier)))
            self.db.execute('DELETE FROM reward_images WHERE claim=?',(str(identifier),))      # 撤回的不再留图，反复提交撤回不会撑大数据库
        return dict(id=str(identifier),status='rejected',withdrawn=True)

    def web_stats(self, member, now=None):
        """本人参与过、已审核入账的奖励：按类别累计个数和分到的公会币，分“累计”和“本月(北京时间)”；待审核的只报个数。"""
        beijing=lambda t:time.strftime('%Y-%m',time.gmtime(t+8*3600))
        month=beijing(time.time() if now is None else now)
        blank=lambda:dict(balls=0,vortex=0,share=0,claims=0,kinds={})
        out=dict(total=blank(),month=blank(),pending=0)
        for claim in self.claims():
            mine=[p for p in claim['data'].get('people',[]) if p.get('member')==member]
            if not mine:continue
            kind,quantity=claim['data']['kind'],claim['data']['quantity']
            if claim['status']=='pending':out['pending']+=quantity
            if claim['status']!='approved':continue
            for box in [out['total']]+([out['month']] if beijing(claim['created'])==month else []):
                box['balls' if kind.endswith('球') else 'vortex']+=quantity
                box['share']+=sum(p['amount'] for p in mine);box['claims']+=1
                box['kinds'][kind]=box['kinds'].get(kind,0)+quantity
        for box in (out['total'],out['month']):box['kinds']=[dict(kind=k,quantity=box['kinds'][k]) for k in KINDS if k in box['kinds']]
        return out

    def admin_summary(self, week=0, month=None, now=None):
        """后台：每人在某一周 / 某个月 / 累计 拿到的风球奖励（要）。
        只算实际发到这人、且流水没被撤销的公会币；时间按入账(北京时间)算，周一 00:00 起算一周。"""
        now=time.time() if now is None else now
        bj=lambda t:time.gmtime(t+8*3600)
        day0=lambda t:t-((t+8*3600)%86400)
        week=max(0,min(52,int(week or 0)))
        week_start=day0(now)-bj(now).tm_wday*86400-week*7*86400;week_end=week_start+7*86400
        month=month if isinstance(month,str) and len(month)==7 and month[4]=='-' and month.replace('-','').isdigit() else time.strftime('%Y-%m',bj(now))
        paid={}
        for key,member,amount,created,undone in self.db.execute("SELECT j.request_id,j.member,j.amount,j.created,EXISTS(SELECT 1 FROM journal r WHERE r.reversal=j.id) FROM journal j WHERE j.request_id LIKE 'claim-%' AND j.reversal IS NULL"):
            if not undone:paid[key]=(member,amount,created)
        names={rid:name for rid,name in self.db.execute('SELECT id,name FROM roster')}
        blank=lambda:dict(balls=0,vortex=0,coin=0,claims=0)
        people={}
        def person(member):
            return people.setdefault(member,dict(member=member,name=names.get(member,member),week=blank(),month=blank(),total=blank(),pending=0,last=0))
        for claim in self.claims():
            data=claim['data'];kind=data.get('kind','');quantity=int(data.get('quantity') or 0)
            for i,p in enumerate(data.get('people',[])):
                if not p.get('member'):continue
                if claim['status']=='pending':person(p['member'])['pending']+=quantity;continue
                got=paid.get('claim-%s-%d'%(claim['id'],i))      # 按实际入账算：申请事后被驳回但这人那份没扣回的，钱确实拿了，照算
                if not got:continue
                member,amount,at=got;row=person(member)
                boxes=[row['total']]
                if week_start<=at<week_end:boxes.append(row['week'])
                if time.strftime('%Y-%m',bj(at))==month:boxes.append(row['month'])
                for box in boxes:
                    box['balls' if kind.endswith('球') else 'vortex']+=quantity;box['coin']+=amount;box['claims']+=1
                row['last']=max(row['last'],at)
        rows=sorted(people.values(),key=lambda r:(-r['total']['coin'],r['name'].casefold()))
        sums={k:blank() for k in ('week','month','total')}
        for r in rows:
            for k in sums:
                for f in sums[k]:sums[k][f]+=r[k][f]
        return dict(week=dict(offset=week,start=week_start,end=week_end),month=month,rows=rows,sums=sums,pending=sum(r['pending'] for r in rows))

    def help_text(self):
        rates=self.rates();on=[k for k in KINDS if rates[k]>0]
        prices=' / '.join(k+money(rates[k]) for k in on) or '目前没有开放的奖励类别'
        return HELP.replace('紫球2m / 金球10m / 紫风4m / 金风20m',prices)

    def bound(self, user):
        if str(user).startswith('m:'):      # 按游戏角色名认出来的在会成员，本人还没在 KOOK/Discord 绑定：直接按名册成员入账
            row=self.db.execute('SELECT id,name FROM roster WHERE id=? AND active=1',(str(user)[2:],)).fetchone()
            if not row:raise ValueError('这个游戏角色已经不在公会名册里，不能入账。')
            return row
        owner=self.accounts.member_for_user(user)
        row=self.db.execute('SELECT id,name FROM roster WHERE id=?',(owner,)).fetchone() if owner else None
        if not row:raise ValueError('参与人 '+str(user)+' 尚未绑定游戏角色，请本人先发送 /绑定 游戏角色名，等待管理员审批。')
        return row

    def link_mentions(self, users, names_by_user):
        """@ 到的 Discord 成员自己没在 Discord 绑定游戏角色时：用他的 Discord 昵称/用户名去对名册里的游戏角色名，对上并且那个角色已经绑定了 KOOK 或 Discord，就按那个账号算。
        对不上就保持原样，后面会提示“尚未绑定”。"""
        out=[]
        for user in users:
            user=str(user)
            try:self.bound(user);out.append(user);continue
            except ValueError:pass
            linked=None
            for nick in (names_by_user.get(user) or []):
                try:found=self.resolve_members([nick])
                except ValueError:continue
                if found:linked=found[0];break
            out.append(linked or user)
        return out

    def similar_names(self, name, limit=3):
        """名册里和输入最像的几个在会角色名，提示成员“是不是想写”。"""
        import difflib
        key=clean_name(name).casefold()
        if not key:return []
        scored=[]
        for rid,real,active in self.db.execute('SELECT id,name,active FROM roster WHERE active=1'):
            other=clean_name(real).casefold()
            ratio=1.0 if key==other else difflib.SequenceMatcher(None,key,other).ratio()
            if key in other or other in key:ratio=max(ratio,0.8)
            if ratio>=0.6:scored.append((-ratio,real))
        return [real for _,real in sorted(scored)[:limit]]

    def resolve_members(self, names):
        """按游戏角色名找到队友当前绑定的平台账号（KOOK 用户 ID，或 Discord 的 dc:<id>），这样两个平台的人可以互相带上。
        规则：完整角色名、不分大小写；在名册里必须能唯一确定；必须是在会成员；本人绑定了 KOOK/Discord 就用那个账号，没绑定也行（直接按名册成员入账）。"""
        users=[]
        for raw in names:
            name=clean_name(raw)
            if not name:continue
            everyone=self.db.execute('SELECT id,name,active,kook,COALESCE(discord,"") FROM roster').fetchall()
            def match(text):
                found=[r for r in everyone if clean_name(r[1]).casefold()==text.casefold()]
                return [r for r in found if r[2]] or found      # 同名时优先在会的
            rows=match(name)
            if not rows:

                # 把里面的英文数字片段拿去对名册，恰好只有一个片段是名册里的在会成员时就用它；对不上或不止一个就还是报错，不乱猜。
                hits={}
                for token in re.findall(r'[A-Za-z0-9_-]{3,}',name):
                    found=[r for r in match(token) if r[2]]
                    if len(found)==1:hits[found[0][0]]=found[0]
                if len(hits)==1:rows=list(hits.values())
            if not rows:
                near=self.similar_names(name)
                print('奖励提交找不到游戏角色：'+name[:40],flush=True)      # 记下来，方便后台排查是拼错、还是新成员名册还没同步
                raise ValueError('名册里没有游戏角色“'+re.sub(r'[()\[\]]','',name)[:40]+'”。'+('你是不是想写：'+'、'.join(near)+'？' if near else '')+'请核对拼写（需要完整角色名，注意大写 I 和小写 l、数字 0 和字母 O 容易看错），或直接 @ 对方；刚入会的新成员要等名册同步(约每小时一次)。')
            if len(rows)>1:raise ValueError('名册里有多个叫“'+name+'”的角色，请 @ 对方，或联系管理员核对。')
            member,real,active,kook,discord=rows[0]
            if not active:raise ValueError('游戏角色“'+real+'”已经不在公会名册里，不能入账。')
            user=('dc:'+discord) if discord else (kook or 'm:'+member)      # 没在 KOOK/Discord 绑定的在会成员也行：直接按名册成员入账
            users.append(user)
        return users

    def submit(self, guild, channel, message, evidence, author, kind, quantity, users, url, images=None):
        existing=self.db.execute('SELECT id FROM reward_claims WHERE message=?',(message,)).fetchone()
        if existing:return existing[0]
        rates=self.rates()
        if kind not in KINDS or rates.get(kind,0)<=0 or type(quantity) is not int or not 1<=quantity<=100:
            raise ValueError('类别为'+('、'.join(k for k in KINDS if rates[k]>0) or '（目前没有开放的类别）')+'；数量为1～100个。')
        if not image_url(url) or not evidence:raise ValueError('请回复自己的截图提交奖励。')
        images=images or [url]
        if not isinstance(images,list) or not 1<=len(images)<=9 or any(not isinstance(u,str) or not image_url(u) for u in images):
            raise ValueError('截图列表无效，请重新发送图片后回复提交。')
        users=list(dict.fromkeys([str(author)]+list(map(str,users))))
        if len(users)>200:raise ValueError('单次最多200名队员。')
        people=[self.bound(u) for u in users]
        seen,keep=set(),[]
        for i,p in enumerate(people):      # 同一个人被 @ 一次又被打字写一次(或两个平台各写一次)只算一份
            if p[0] not in seen:seen.add(p[0]);keep.append(i)
        users,people=[users[i] for i in keep],[people[i] for i in keep]
        if self.db.execute('SELECT 1 FROM reward_claims WHERE guild=? AND evidence=?',(guild,evidence)).fetchone():
            raise ValueError('这条截图已有申请，请查询原申请，勿重复提交。')
        total=rates[kind]*quantity
        share,remainder=divmod(total,len(users))
        payload={'kind':kind,'quantity':quantity,'total':total,'image':url,'images':images,
                 'people':[dict(user=u,member=p[0],name=p[1],amount=share+(1 if i<remainder else 0)) for i,(u,p) in enumerate(zip(users,people))]}
        identifier=uuid.uuid4().hex[:12]
        with self.db:self.db.execute('INSERT INTO reward_claims VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
            (identifier,guild,channel,message,evidence,str(author),json.dumps(payload,ensure_ascii=False),'pending','','',time.time(),None))
        return identifier

    @staticmethod
    def _fetch_image(url):
        import os,urllib.request
        request=urllib.request.Request(url,headers={'User-Agent':'guildkit-guild-bot'})
        proxy=os.environ.get('GUILDKIT_OUTBOUND_PROXY') or None
        open_url=urllib.request.build_opener(urllib.request.ProxyHandler({'https':proxy})).open if proxy else urllib.request.urlopen
        with open_url(request,timeout=15) as response:
            raw=response.read(8*1024*1024+1)
            mime=(response.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        if not raw or len(raw)>8*1024*1024 or not mime.startswith('image/'):return None
        return mime,raw

    async def cache_images(self, identifier, images):
        """把截图下载保存到库里（每张 ≤8MB）。只对 Discord 的临时链接保存；KOOK 的链接本来就长期有效。"""
        saved=[]
        for i,url in enumerate(images):
            if urlsplit(str(url)).hostname not in ('cdn.discordapp.com','media.discordapp.net'):continue
            got=await asyncio.wait_for(asyncio.to_thread(self._fetch_image,url),timeout=25)
            if not got:continue
            with self.db:self.db.execute('INSERT OR REPLACE INTO reward_images VALUES(?,?,?,?)',(identifier,i,got[0],got[1]))
            saved.append(i)
        try:self.purge_images()
        except Exception:pass
        if saved:
            with self.db:
                row=self.db.execute('SELECT data FROM reward_claims WHERE id=?',(identifier,)).fetchone()
                payload=json.loads(row[0]);payload['cached']=saved;payload['id']=identifier
                self.db.execute('UPDATE reward_claims SET data=? WHERE id=?',(json.dumps(payload,ensure_ascii=False),identifier))
        return saved

    IMAGE_DAYS=35      # Discord 截图在库里保存约一个月，方便复核；过期后自动清掉，数据库不会一直变大

    def purge_images(self, days=None):
        cutoff=time.time()-86400*(days or self.IMAGE_DAYS)
        with self.db:
            cur=self.db.execute('DELETE FROM reward_images WHERE claim IN (SELECT id FROM reward_claims WHERE created<?)',(cutoff,))
            self.db.execute('DELETE FROM reward_web_shots WHERE url IN (SELECT url FROM reward_web_uploads WHERE created<?)',(cutoff,))
        return cur.rowcount

    def image(self, identifier, idx):
        row=self.db.execute('SELECT mime,data FROM reward_images WHERE claim=? AND idx=?',(str(identifier),int(idx))).fetchone()
        return (row[0],bytes(row[1])) if row else None

    def claims(self, guild=None):
        sql='SELECT id,guild,channel,evidence,author,data,status,operator,note,created,reviewed FROM reward_claims'
        rows=self.db.execute(sql+(' WHERE guild=?' if guild else '')+' ORDER BY created DESC', (guild,) if guild else ()).fetchall()
        keys=('id','guild','channel','evidence','author','data','status','operator','note','created','reviewed')
        result=[dict(zip(keys,r)) for r in rows]
        for r in result:r['data']=json.loads(r['data'])
        return result

    def review(self, identifier, approve, operator, note='', guild=None):
        if type(approve) is not bool or not operator.strip() or len(operator)>60 or len(note)>300:
            raise ValueError('请填写有效审核决定、经办人和说明。')
        with self.db:
            row=self.db.execute('SELECT guild,data,status FROM reward_claims WHERE id=?',(identifier,)).fetchone()
            if not row or (guild and row[0]!=guild):raise ValueError('未找到本服务器的申请。')
            target='approved' if approve else 'rejected'
            if row[2]==target:return target
            if row[2]!='pending':raise ValueError('此申请已审核，不能重复变更。错账请冲正流水。')
            payload=json.loads(row[1])
            if approve:
                for p in payload['people']:
                    if self.bound(p['user'])[0]!=p['member']:raise ValueError('参与人绑定发生变化，请驳回后重新提交。')
                for i,p in enumerate(payload['people']):
                    self._post(p['member'],p['amount'],f"{payload['kind']}×{payload['quantity']} · 奖励 {identifier}",operator,'claim-'+identifier+'-'+str(i))
            self.db.execute('UPDATE reward_claims SET status=?,operator=?,note=?,reviewed=? WHERE id=?',(target,operator,note,time.time(),identifier))
        return target

    def _post(self, member, amount, reason, operator, key):
        self.db.execute('INSERT OR IGNORE INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,'coin',amount,reason,operator,time.time(),None,key))

    def clear(self, member, amount, reason, operator, key):
        if type(amount) is not int or not 0<amount<=10**12 or not reason.strip() or len(reason)>250 or not operator.strip() or len(operator)>60 or not key or len(key)>70:
            raise ValueError('请填写领装备金额、装备说明和经办人。')
        if not self.db.in_transaction:self.db.execute('BEGIN IMMEDIATE')      # 先拿写锁再查余额，两个进程同时清账时后到的会等到前一个提交，不会重复通过余额检查
        with self.db:
            old=self.db.execute('SELECT member,amount,reason,operator FROM journal WHERE request_id=?',('gear-'+key,)).fetchone()
            if old:
                if old!=(member,-amount,'领装备 · '+reason,operator):raise ValueError('同一清账编号内容不一致。')
                return
            if not self.db.execute('SELECT 1 FROM roster WHERE id=?',(member,)).fetchone():raise ValueError('成员不存在。')
            balance=self.db.execute('SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind="coin"',(member,)).fetchone()[0]
            from auction import held_coin
            held=held_coin(self.db,member)
            if amount>balance-held:raise ValueError(_T('⟦coin⟧余额不足，未扣账。')+('（其中 %s 冻结在进行中的拍卖出价里）'%f'{held:,}' if held else ''))
            self._post(member,-amount,'领装备 · '+reason,operator,'gear-'+key)

    def credit(self, key, user, amount, reason):
        if type(amount) is not int or not 0<amount<=10**12:raise ValueError('抽奖金额无效。')
        with self.db:
            old=self.db.execute('SELECT user,amount,reason FROM coin_credits WHERE id=?',(key,)).fetchone()
            if old and old!=(str(user),amount,reason):raise ValueError('奖励编号冲突。')
            self.db.execute('INSERT OR IGNORE INTO coin_credits VALUES(?,?,?,?,NULL,?)',(key,str(user),amount,reason,time.time()))
            self._reconcile()

    def _reconcile(self):
        for key,user,amount,reason in self.db.execute('SELECT id,user,amount,reason FROM coin_credits WHERE member IS NULL').fetchall():
            owner=self.accounts.member_for_user(user)
            row=(owner,) if owner else None
            if row:
                self._post(row[0],amount,reason,_T('⟦bot⟧自动入账'),'credit-'+hashlib.sha256(key.encode()).hexdigest()[:55])
                self.db.execute('UPDATE coin_credits SET member=? WHERE id=?',(row[0],key))

    def reconcile(self):
        with self.db:self._reconcile()

    async def read_evidence(self,msg,quote_id,call):
        try:
            evidence=await asyncio.wait_for(call(api.Message.view(msg_id=quote_id)),timeout=20)
            return str(quote_id),evidence
        except Exception as error:
            if getattr(error,'err_code',None)!=40012:raise
            # WebSocket/旧SDK携带的引用编号可能不是HTTP接口使用的消息编号。
            # 从当前提交消息的官方详情取回引用；不猜编号，也不放宽频道/发送人校验。
            command=await asyncio.wait_for(call(api.Message.view(msg_id=str(msg.id))),timeout=20)
            if str(command.get('channel_id'))!=str(msg.target_id) or str((command.get('author') or {}).get('id'))!=str(msg.author_id):
                raise ValueError('未能核实这条提交消息，请直接回复自己的原图重新发送命令。') from None
            reference=command.get('quote') or {}
            resolved=reference.get('id')
            if not resolved:raise ValueError('这条提交没有引用截图，请使用“回复”原图发送奖励命令。') from None
            if str(resolved)==str(quote_id):raise error
            evidence=await asyncio.wait_for(call(api.Message.view(msg_id=str(resolved))),timeout=20)
            return str(resolved),evidence

    async def handle(self, msg, admin, call):
        raw=(msg.content or '').strip()
        # KOOK回复图片时可在命令前自动附上被回复人的@。
        # 仅移除命令前的提及，保留参数中的@队友用于均分。
        raw=re.sub(r'^(?:\(met\)[\w:]+\(met\)[\s\u200b]*)+(?=/)', '', raw)
        parts=raw.split(maxsplit=1)
        command=parts[0] if parts else ''
        arg=parts[1] if len(parts)>1 else ''
        if command not in ('/奖励帮助','/奖励提交','/奖励审核','/奖励查询','/装备清账'):return False
        stage='处理命令'
        try:
            guild=str(msg.extra.get('guild_id') or '')
            if not guild:raise ValueError('请在服务器文字频道使用此功能。')
            if command=='/奖励帮助':await msg.reply(self.help_text())
            elif command=='/奖励提交':
                parts=[s.strip() for s in arg.split('|')]
                if len(parts) not in (2,3) or not parts[1].isdecimal():raise ValueError(self.help_text())
                if parts[0] in KINDS and self.rates()[parts[0]]<=0:return True      # 后台把这个类别价格设成 0：机器人不回应
                quote=getattr(msg,'quote',None)
                raw_quote=msg.extra.get('quote') or {}
                quote_id=raw_quote.get('id') or raw_quote.get('rong_id') or getattr(quote,'id',None)
                if not quote_id:raise ValueError('先发送截图，再用“回复”自己的截图发送 /奖励提交 紫球 | 1 | @队友')
                mentions=re.findall(r'\(met\)((?:dc:)?\d+)\(met\)',parts[2] if len(parts)==3 else '')
                rest=re.sub(r'\(met\)(?:dc:)?\d+\(met\)','',parts[2] if len(parts)==3 else '').strip(' ,，、')
                names=[n.strip() for n in re.split(r'[,，、;；/&＆+＋和及与\s]+',rest) if n.strip()]
                if len(names)>50:raise ValueError('一次最多写 50 个游戏角色名。')
                mentions=self.link_mentions(mentions+self.resolve_members(names),msg.extra.get('mention_names') or {})      # 游戏角色名 -> 对方绑定的平台账号
                stage='检查账号绑定'
                try:self.bound(msg.author_id)
                except ValueError:
                    raise ValueError('你尚未绑定游戏角色。请先发送 /绑定 你的游戏角色名，等待管理员点击申请卡片通过后，再提交奖励。') from None
                for user in set(mentions)-{str(msg.author_id)}:
                    self.bound(user)
                stage='读取截图'
                quote_id,evidence=await self.read_evidence(msg,quote_id,call)
                if evidence.get('id') and str(evidence['id'])!=str(quote_id):raise ValueError('截图引用不一致，请重新回复原截图提交。')
                stage='识别截图'
                images=evidence_images(evidence,msg.target_id,msg.author_id)
                stage='保存申请'
                identifier=self.submit(guild,str(msg.target_id),str(msg.id),str(quote_id),str(msg.author_id),parts[0],int(parts[1]),mentions,images[0],images)
                stage='保存截图'
                try:await self.cache_images(identifier,images)      # 保存一份，之后链接过期后台也能看
                except Exception:print('奖励截图未能保存，只保留链接。',flush=True)
                stage='发送提交确认'
                await msg.reply('奖励申请 '+identifier+' 已提交，等待管理员审核。')
            elif command=='/奖励审核':
                if not await admin(msg):raise ValueError('仅服主或管理员可以审核。')
                parts=arg.split(maxsplit=2)
                if len(parts)<2 or parts[1] not in ('通过','驳回'):raise ValueError('/奖励审核 编号 通过（或 驳回 原因）')
                status=self.review(parts[0],parts[1]=='通过',str(msg.author_id),parts[2] if len(parts)>2 else '',guild)
                await msg.reply('申请 '+parts[0]+(_T(' 审核通过，⟦coin⟧已入账。') if status=='approved' else ' 已驳回。'))
            elif command=='/奖励查询':
                row=next((r for r in self.claims(guild) if r['id']==arg.strip()),None)
                if not row:raise ValueError('未找到申请。')
                if str(msg.author_id) not in [p['user'] for p in row['data']['people']] and not await admin(msg):raise ValueError('只能查询自己参与的申请。')
                body=f"{row['id']} · "+{'pending':'待审核','approved':'已入账','rejected':'已驳回'}[row['status']]
                body+='\n'+row['data']['kind']+' · 总额 '+money(row['data']['total'])+'\n'+'、'.join(p['name']+' '+money(p['amount']) for p in row['data']['people'])
                await call(api.Message.create(type=1,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=body+'\n'+row['note']))
            else:
                if not await admin(msg):raise ValueError('仅服主或管理员可以清账。')
                parts=[s.strip() for s in arg.split('|')]
                mentions=re.findall(r'\(met\)((?:dc:)?\d+)\(met\)',parts[0]) if parts else []
                if not mentions and parts and parts[0]:mentions=self.resolve_members([parts[0]])      # 也可以直接写游戏角色名
                if len(parts)!=3 or len(mentions)!=1:raise ValueError('/装备清账 @成员(或游戏角色名) | 金额m | 装备说明')
                member,name=self.bound(mentions[0])
                self.clear(member,parse_m(parts[1]),parts[2],str(msg.author_id),str(msg.id))
                await msg.reply(name+' 领装备清账成功，扣除 '+money(parse_m(parts[1]))+'。')
        except ValueError as error:await msg.reply(str(error))
        except Exception as error:
            # 只记异常类别与阶段，不记录用户正文、截图地址、凭据或账号。
            diagnostic={'time':time.time(),'stage':stage,'type':type(error).__name__,'code':getattr(error,'err_code',None)}
            try:
                with brand.data('rewards_errors.log').open('a',encoding='utf-8') as file:
                    file.write(json.dumps(diagnostic,ensure_ascii=False)+'\n')
            except OSError:pass
            if command=='/奖励提交':
                saved=self.db.execute('SELECT id FROM reward_claims WHERE message=?',(str(msg.id),)).fetchone()
                if saved:
                    await msg.reply('奖励申请 '+saved[0]+' 已保存，等待管理员审核。无需重复提交。')
                else:
                    if stage=='读取截图' and getattr(error,'err_code',None)==40012:
                        await msg.reply(_T('⟦bot⟧未能读取被回复的原图（KOOK 40012），申请尚未创建。请确认原图未删除，并直接回复原图提交。'))
                        return True
                    detail='请求超时' if isinstance(error,asyncio.TimeoutError) else type(error).__name__
                    await msg.reply(stage+'未完成（'+detail+'），申请尚未创建。请稍后重试；持续失败请联系管理员。')
            else:
                await msg.reply('操作未能确认完成，请先查询申请或后台流水，勿重复提交。')
        return True
