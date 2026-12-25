"""新增有效ZvZ自动奖励；启用后新战报才入账，历史奖励留作核对。"""
import brand
from brand import T as _T
import asyncio
import json
import re
import time
from albion import timestamp
from squads import OWN_GUILD_ID
from zvz_policy import evaluate,ATTENDANCE_COIN
from admin_store import money
from khl import api


class AttendanceAuto:
    def __init__(self,engine):
        self.engine=engine;self.db=engine.db;self.lock=asyncio.Lock()
        self.db.execute('CREATE TABLE IF NOT EXISTS attendance_auto_config (id INTEGER PRIMARY KEY,enabled INTEGER,activated REAL,last_scan REAL,summary TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS attendance_auto_reports (battle TEXT PRIMARY KEY,status TEXT,own INTEGER,paid INTEGER,amount INTEGER,note TEXT,updated REAL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS attendance_payouts (battle TEXT,member_key TEXT,member TEXT,amount INTEGER,batch TEXT,PRIMARY KEY(battle,member_key))')
        self.db.execute('CREATE TABLE IF NOT EXISTS attendance_payout_batches (id TEXT PRIMARY KEY,plan_hash TEXT UNIQUE,summary TEXT,created REAL)')
        self.db.execute('CREATE UNIQUE INDEX IF NOT EXISTS attendance_payout_member ON attendance_payouts(battle,member)')
        self.db.execute('INSERT OR IGNORE INTO attendance_auto_config VALUES(1,1,?,NULL,?)',(time.time(),''))
        self.db.execute('CREATE INDEX IF NOT EXISTS attendance_payouts_member ON attendance_payouts(member)')
        self.db.commit()

    def summary(self):
        enabled,activated,last,note=self.db.execute('SELECT enabled,activated,last_scan,summary FROM attendance_auto_config WHERE id=1').fetchone()
        count,amount=self.db.execute("SELECT COUNT(*),COALESCE(SUM(amount),0) FROM attendance_payouts WHERE batch LIKE 'auto:%'").fetchone()
        pending=self.db.execute("SELECT COUNT(*) FROM attendance_auto_reports WHERE status='pending'").fetchone()[0]
        return dict(enabled=bool(enabled),activated=activated,last_scan=last,note=note,rate=ATTENDANCE_COIN,paid=count,amount=amount,pending=pending)

    def historical_audit(self):
        """只读核对旧规则已发奖励；差异不自动扣回。"""
        excluded=[];unverified=[];people={}
        rows=self.db.execute('SELECT p.battle,p.member,p.amount,r.name,s.data FROM attendance_payouts p LEFT JOIN roster r ON r.id=p.member LEFT JOIN squad_snapshots s ON s.battle=p.battle').fetchall()
        verdict={}
        for bid,member,amount,name,raw in rows:
            if bid not in verdict:
                try:
                    if not raw:raise ValueError('战报详情缺失')
                    own,valid,reason=evaluate(json.loads(raw));verdict[bid]=(valid,len(own),reason)
                except Exception:verdict[bid]=(None,0,'战报详情不足，待核对')
            valid,count,reason=verdict[bid]
            if valid is None:unverified.append({'battle':bid,'member':member,'amount':amount});continue
            if not valid:
                excluded.append({'battle':bid,'member':member,'name':name or member,'amount':amount,'own':count,'reason':reason})
                row=people.setdefault(member,dict(member=member,name=name or member,attendance=0,amount=0))
                row['attendance']+=1;row['amount']+=amount
        return dict(excluded_attendance=len(excluded),excluded_battles=len({r['battle'] for r in excluded}),
            amount=sum(r['amount'] for r in excluded),unverified=len(unverified),people=sorted(people.values(),key=lambda r:(-r['amount'],r['name'])),
            rows=excluded,note='核对结果，不自动撤销旧奖励')

    async def handle(self,msg):
        command=(msg.content or '').strip()
        if command not in ('/出勤规则','/出勤核对','/我的出勤'):return False
        try:
            if command=='/出勤规则':
                await msg.reply(_T('有效ZvZ：整场≥100人，⟦guild⟧去重后≥20人（按战报当时公会归属）。\n每人每场100k＝0.1m⟦coin⟧。启用后新开始的战报，结束10分钟后核对；每10分钟自动检查。\n不足20人的战报不计正常KD、出勤和奖励。旧奖励不自动扣回。'))
            elif command=='/出勤核对':
                if not await self.engine.admin(msg):raise ValueError('仅服务器服主或管理员可核对旧奖励。')
                h=self.historical_audit();s=self.summary()
                content=_T('出勤奖励核对\n整场≥100，⟦guild⟧≥20；每次0.1m。\n当前环境自动发放：')+money(s['amount'])+' · '+str(s['paid'])+'次\n旧记录不符新规则：'+str(h['excluded_battles'])+'场 · '+str(h['excluded_attendance'])+'次 · '+money(h['amount'])+'\n尚未核实：'+str(h['unverified'])+'条。以上差额未扣回。'
                await self.engine.send(api.Message.create(type=1,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=content))
            else:
                owner=self.engine.accounts.member_for_user(msg.author_id)
                row=self.db.execute('SELECT id,name FROM roster WHERE id=?',(owner,)).fetchone() if owner else None
                if not row:raise ValueError('请先发送 /绑定 游戏角色名，并等待审批通过。')
                stats=self.engine.history.overview();member=next((m for m in stats['members'] if m['id']==row[0]),None)
                paid,amount=self.db.execute("SELECT COUNT(*),COALESCE(SUM(amount),0) FROM attendance_payouts WHERE member=? AND batch LIKE 'auto:%'",(row[0],)).fetchone()
                content=row[1]+'\n近30天有效ZvZ出勤：'+str(member['attendance'] if member else 0)+'场\n本规则启用后自动到账：'+money(amount)+' · '+str(paid)+_T('次\n余额请发送 /⟦coin⟧。')
                await self.engine.send(api.Message.create(type=1,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=content))
        except ValueError as error:await msg.reply(str(error))
        except Exception:await msg.reply('出勤资料暂未读取完成，请稍后重试。')
        return True

    def record(self,bid,status,own=0,paid=0,amount=0,note=''):
        with self.db:self.db.execute('INSERT OR REPLACE INTO attendance_auto_reports VALUES(?,?,?,?,?,?,?)',(bid,status,own,paid,amount,note[:180],time.time()))

    def pay(self,data,official):
        own,valid,reason=evaluate(data)
        if not valid:return dict(paid=0,amount=0,excluded=reason)
        bid=str(data['albionId'])
        if str(official.get('id'))!=bid or not isinstance(official.get('players'),dict):raise ValueError('游戏官方战报身份资料尚未完整返回')
        actors={}
        for member,player in official['players'].items():
            key=str(player.get('name','')).casefold()
            if str(player.get('guildId',''))!=OWN_GUILD_ID or key not in own:continue
            if not re.fullmatch('[A-Za-z0-9_-]{16,40}',str(member)) or key in actors:raise ValueError('角色ID缺失或同名冲突，等待核对')
            actors[key]=str(member)
        if set(actors)!=set(own) or len(set(actors.values()))!=len(actors):raise ValueError('战报名单与角色ID未完全对应，暂不发奖励')
        paid=0;batch='auto:'+bid
        with self.db:
            for key,p in own.items():
                member=actors[key]
                if self.db.execute('SELECT 1 FROM attendance_payouts WHERE battle=? AND (member_key=? OR member=?)',(bid,key,member)).fetchone():continue
                conflict=self.db.execute('SELECT id FROM roster WHERE lower(name)=? AND id<>?',(key,member)).fetchone()
                if conflict:raise ValueError('已有账户与战报角色ID冲突，暂停本场奖励')
                self.db.execute('INSERT OR IGNORE INTO roster(id,name,active) VALUES(?,?,0)',(member,p['name']))
                request='attendance-auto:'+bid+':'+member
                import uuid
                self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,'coin',ATTENDANCE_COIN,'ZvZ出勤奖励 · #'+bid+' · 1次×100k',_T('⟦bot⟧自动出勤'),time.time(),None,request))
                self.db.execute('INSERT INTO attendance_payouts VALUES(?,?,?,?,?)',(bid,key,member,ATTENDANCE_COIN,batch))
                paid+=1
        return dict(paid=paid,amount=paid*ATTENDANCE_COIN)

    async def process(self,data,now=None,refresh=True):
        now=time.time() if now is None else now
        enabled,activated=self.db.execute('SELECT enabled,activated FROM attendance_auto_config WHERE id=1').fetchone()
        if not enabled or timestamp(data.get('startedAt'))<activated:return
        bid=str(data.get('albionId',''))
        if not bid.isdecimal():return
        archive=getattr(self.engine,'archive',None)
        frozen=bool(archive and archive.frozen(bid))
        previous=self.db.execute('SELECT status FROM attendance_auto_reports WHERE battle=?',(bid,)).fetchone()
        if frozen and previous and previous[0] in ('paid','excluded'):return
        finished=timestamp(data.get('finishedAt'))
        # 确认结束至少10分钟后重取详情；仍在变动的战报不结算。
        if not finished or finished>now-600:return
        try:
            fresh=await self.engine.source.get('/bb/battles/'+bid,ttl=60) if refresh and not frozen else data
            if str(fresh.get('albionId'))!=bid:raise ValueError('刷新战报编号不一致')
            if timestamp(fresh.get('startedAt'))<activated:return
            finished=timestamp(fresh.get('finishedAt'))
            if not finished or finished>now-600:return
            own,valid,reason=evaluate(fresh)
            if not frozen:
                with self.db:self.db.execute('INSERT OR REPLACE INTO squad_snapshots VALUES(?,?)',(bid,json.dumps(fresh,ensure_ascii=False)))
                if archive:archive.capture(fresh)
            self.engine.history.index(fresh)
            if not valid:
                self.record(bid,'excluded',len(own),note=reason);return
            official=await self.engine.source.get('/battles/'+bid,ttl=60)
            result=self.pay(fresh,official)
            self.engine.duties.collect(fresh,official)
            paid,amount=self.db.execute("SELECT COUNT(*),COALESCE(SUM(amount),0) FROM attendance_payouts WHERE battle=? AND batch LIKE 'auto:%'",(bid,)).fetchone()
            self.record(bid,'paid',len(own),paid,amount,'本轮新增 '+str(result['paid'])+' 次')
        except asyncio.CancelledError:raise
        except Exception as error:
            self.record(bid,'pending',note=str(error) if isinstance(error,ValueError) else type(error).__name__)

    async def tick(self):
        async with self.lock:
            # 只发现新增战报并补全近期记录，归档历史不联网刷新。
            self.engine.history.ensure_latest()
            if self.engine.history.task:await asyncio.shield(self.engine.history.task)
            activated=self.summary()['activated']
            rows=self.db.execute("SELECT s.data FROM battle_index i JOIN squad_snapshots s ON s.battle=i.id LEFT JOIN attendance_auto_reports r ON r.battle=i.id WHERE i.started>=? AND i.players>=100 AND (r.battle IS NULL OR r.status='pending') ORDER BY i.started",(activated,)).fetchall()
            for raw, in rows:await self.process(json.loads(raw),refresh=False)
            with self.db:self.db.execute('UPDATE attendance_auto_config SET last_scan=?,summary=? WHERE id=1',(time.time(),'每10分钟检查；有效战报结束10分钟后核对入账'))

    async def worker(self):
        while True:
            try:await self.tick()
            except asyncio.CancelledError:raise
            except Exception:print('自动出勤检查暂缓，下轮重试；未确认的奖励不会重复发放。',flush=True)
            await asyncio.sleep(600)
