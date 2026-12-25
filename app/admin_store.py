"""本地后台持久化资料及成员账本；金额使用整数，不修改历史流水。"""
import brand
from brand import T as _T
import json
import re
import sqlite3
import time
import uuid

KINDS = {'coin': _T('⟦coin⟧')}


def parse_m(value):
    from decimal import Decimal, InvalidOperation
    try:
        n = Decimal(str(value).lower().removesuffix('m')) * 1000000
        if not n.is_finite() or n != n.to_integral_value() or not 0 < n <= 10**12:
            raise ValueError()
        return int(n)
    except (InvalidOperation, ValueError):
        raise ValueError('金额请用m填写，最多6位小数，且大于0。') from None


def money(value):
    from decimal import Decimal
    text = format(Decimal(int(value)) / 1000000, 'f')
    return (text.rstrip('0').rstrip('.') if '.' in text else text)+'m'


class AdminStore:
    def __init__(self, db):
        self.db = db
        self.listeners = []      # 名册同步后要通知的函数（补装箱：退会清箱、新成员自动分箱）
        db.execute('CREATE TABLE IF NOT EXISTS roster (id TEXT PRIMARY KEY,name TEXT NOT NULL,active INTEGER DEFAULT 1,kook TEXT DEFAULT "",note TEXT DEFAULT "")')
        db.execute('CREATE TABLE IF NOT EXISTS journal (id TEXT PRIMARY KEY,member TEXT NOT NULL,kind TEXT NOT NULL,amount INTEGER NOT NULL,reason TEXT NOT NULL,operator TEXT NOT NULL,created REAL NOT NULL,reversal TEXT UNIQUE,request_id TEXT UNIQUE)')
        if 'discord' not in {r[1] for r in db.execute('PRAGMA table_info(roster)')}:      # 同一个游戏角色可以同时绑定 KOOK 和 Discord
            db.execute('ALTER TABLE roster ADD COLUMN discord TEXT DEFAULT ""')
        db.execute('CREATE TABLE IF NOT EXISTS bomb_teams (id TEXT PRIMARY KEY,captain TEXT UNIQUE NOT NULL,created REAL NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS bomb_members (member TEXT PRIMARY KEY,team TEXT NOT NULL)')
        if 'title' not in {r[1] for r in db.execute('PRAGMA table_info(bomb_teams)')}:      # 常驻炸弹队自定义队名；旧队不填仍显示队长ID
            db.execute('ALTER TABLE bomb_teams ADD COLUMN title TEXT DEFAULT ""')
        db.execute('CREATE TABLE IF NOT EXISTS account_migrations (id TEXT PRIMARY KEY)')
        db.execute('CREATE TABLE IF NOT EXISTS roster_left (member TEXT PRIMARY KEY,operator TEXT NOT NULL,created REAL NOT NULL)')      # 管理员手动标记的离会：官方接口有时迟迟不清掉离会的人
        # 银币余额按原数量转入公会币；原积分与补损留档，不擅自兑换。
        if not db.execute('SELECT 1 FROM account_migrations WHERE id="coin-v1"').fetchone():
            db.execute(_T("INSERT INTO journal SELECT 'migration-'||member,member,'coin',SUM(amount),'原银币账户余额转入⟦coin⟧','系统迁移',?,NULL,'migration-'||member FROM journal WHERE kind='silver' GROUP BY member HAVING SUM(amount)<>0"), (time.time(),))
            db.execute('INSERT INTO account_migrations VALUES("coin-v1")')
        for sql in ('CREATE INDEX IF NOT EXISTS journal_member_kind ON journal(member,kind)','CREATE INDEX IF NOT EXISTS roster_kook ON roster(kook)','CREATE INDEX IF NOT EXISTS roster_discord ON roster(discord)'):
            db.execute(sql)      # 余额汇总、按平台账号找成员、清账查余额都走这些列
        db.commit()

    def import_members(self, members):
        if not isinstance(members, list) or any(not m.get('Id') or not m.get('Name') for m in members):
            raise ValueError('成员列表不完整，未修改本地资料。')
        # 只更新名称及在会标记，保留个人绑定、备注及历史账户。
        with self.db:
            self.db.execute('UPDATE roster SET active=0')
            self.db.executemany('INSERT INTO roster(id,name,active) VALUES(?,?,1) ON CONFLICT(id) DO UPDATE SET name=excluded.name,active=1', [(m['Id'], m['Name']) for m in members])
            self.db.execute('UPDATE roster SET active=0 WHERE id IN (SELECT member FROM roster_left)')
        for listener in self.listeners:
            listener()

    def manual_left(self):
        return {r[0] for r in self.db.execute('SELECT member FROM roster_left')}

    def mark_left(self, member, left, operator):
        """手动标记离会/恢复在会。只改在会标记，绑定、余额和流水都保留；标记后名册同步不会把人改回在会。"""
        member, operator = str(member), str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        row = self.db.execute('SELECT name,active FROM roster WHERE id=?', (member,)).fetchone()
        if not row:
            raise ValueError('找不到这个成员。')
        marked = member in self.manual_left()
        if left:
            if not marked and not row[1]:
                raise ValueError('这个成员已经不在公会名册里。')
        elif not marked:
            raise ValueError('只能恢复手动标记离会的成员。')
        with self.db:
            if left:
                self.db.execute('INSERT OR REPLACE INTO roster_left VALUES(?,?,?)', (member, operator, time.time()))
            else:
                self.db.execute('DELETE FROM roster_left WHERE member=?', (member,))
            self.db.execute('UPDATE roster SET active=? WHERE id=?', (0 if left else 1, member))
        for listener in self.listeners:
            listener()
        return row[0]

    def roster(self):
        rows = self.db.execute('SELECT id,name,active,kook,note,COALESCE(discord,"") FROM roster ORDER BY active DESC,name COLLATE NOCASE').fetchall()
        balances = {(m,k):v for m,k,v in self.db.execute('SELECT member,kind,SUM(amount) FROM journal GROUP BY member,kind')}
        teams={m:t for m,t in self.db.execute('SELECT member,team FROM bomb_members')}
        left=self.manual_left()
        return [dict(manual_left=r[0] in left,id=r[0],name=r[1],active=bool(r[2]),kook=r[3],discord=r[5],note=r[4],team=teams.get(r[0],''),balances={k:balances.get((r[0],k),0) for k in KINDS}) for r in rows]

    def teams(self):
        """常驻炸弹队。name 仍是队长的游戏ID（战报靠它认炸弹队指挥），title 是显示用的队名（没起名就是队长ID）。"""
        rows=self.db.execute('SELECT t.id,t.captain,r.name,COALESCE(t.title,"") FROM bomb_teams t JOIN roster r ON r.id=t.captain ORDER BY t.created').fetchall()
        return [dict(id=t,captain=c,name=n,title=title or n,custom=bool(title),members=[m for m, in self.db.execute('SELECT member FROM bomb_members WHERE team=?',(t,))]) for t,c,n,title in rows]

    @staticmethod
    def _team_title(title):
        title=' '.join(str(title or '').split())
        if len(title)>20:raise ValueError('炸弹队名称最多 20 个字。')
        return title

    def create_team(self,captain,title=''):
        title=self._team_title(title)
        if not self.db.execute('SELECT 1 FROM roster WHERE id=?',(captain,)).fetchone():
            raise ValueError('请先同步并选择队长的游戏角色。')
        if self.db.execute('SELECT 1 FROM bomb_members WHERE member=?',(captain,)).fetchone():
            raise ValueError('该队长已属于一个炸弹队，请先调整原队伍。')
        if title and self.db.execute('SELECT 1 FROM bomb_teams WHERE lower(title)=lower(?)',(title,)).fetchone():
            raise ValueError('已经有同名的炸弹队了。')
        team=captain if not self.db.execute('SELECT 1 FROM bomb_teams WHERE id=?',(captain,)).fetchone() else 'bs-%x'%int(time.time()*1000)
        with self.db:
            self.db.execute('INSERT INTO bomb_teams(id,captain,created,title) VALUES(?,?,?,?)',(team,captain,time.time(),title))
            self.db.execute('INSERT INTO bomb_members VALUES(?,?)',(captain,team))
        return team

    def rename_team(self,team,title):
        title=self._team_title(title)
        if not self.db.execute('SELECT 1 FROM bomb_teams WHERE id=?',(team,)).fetchone():raise ValueError('炸弹队不存在。')
        if title and self.db.execute('SELECT 1 FROM bomb_teams WHERE lower(title)=lower(?) AND id!=?',(title,team)).fetchone():
            raise ValueError('已经有同名的炸弹队了。')
        with self.db:self.db.execute('UPDATE bomb_teams SET title=? WHERE id=?',(title,team))

    def set_team_captain(self,team,member):
        """换队长：新队长必须已经是这支队的队员。队伍编号不变，已保存的战报分组不受影响。"""
        if not self.db.execute('SELECT 1 FROM bomb_teams WHERE id=?',(team,)).fetchone():raise ValueError('炸弹队不存在。')
        if not self.db.execute('SELECT 1 FROM bomb_members WHERE member=? AND team=?',(member,team)).fetchone():
            raise ValueError('新队长必须先是这支炸弹队的队员。')
        with self.db:self.db.execute('UPDATE bomb_teams SET captain=? WHERE id=?',(member,team))

    def assign_team(self,members,team):
        if not isinstance(members,list) or not members or len(members)>1000:
            raise ValueError('请勾选需要标记的成员。')
        if team and not self.db.execute('SELECT 1 FROM bomb_teams WHERE id=?',(team,)).fetchone():
            raise ValueError('炸弹队不存在。')
        for member in set(members):
            if not self.db.execute('SELECT 1 FROM roster WHERE id=?',(member,)).fetchone():
                raise ValueError('成员不存在，请刷新名单。')
            captain=self.db.execute('SELECT id FROM bomb_teams WHERE captain=?',(member,)).fetchone()
            if captain and captain[0]!=team:
                raise ValueError('队长不能移出自己的炸弹队；请先解散该队。')
        with self.db:
            for member in set(members):
                self.db.execute('DELETE FROM bomb_members WHERE member=?',(member,))
                if team:self.db.execute('INSERT INTO bomb_members VALUES(?,?)',(member,team))

    def dissolve_team(self,team):
        with self.db:
            self.db.execute('DELETE FROM bomb_members WHERE team=?',(team,))
            self.db.execute('DELETE FROM bomb_teams WHERE id=?',(team,))

    def update(self, member, kook, note, discord=None):
        if kook and not kook.isdecimal():
            raise ValueError('KOOK用户ID只能填写数字。')
        if discord and not (discord.isdecimal() and 15 <= len(discord) <= 22):
            raise ValueError('Discord用户ID应为15–22位数字。')
        if len(note)>500 or len(kook)>30:
            raise ValueError('备注或用户ID过长。')
        with self.db:
            current = self.db.execute('SELECT kook,COALESCE(discord,"") FROM roster WHERE id=?',(member,)).fetchone()
            if current and kook and (discord if discord is not None else current[1]):
                raise ValueError(self.BOTH_PLATFORMS)
            if kook and self.db.execute('SELECT 1 FROM roster WHERE kook=? AND id<>?',(kook,member)).fetchone():
                raise ValueError('该KOOK账号已绑定其他角色。')
            if discord and self.db.execute('SELECT 1 FROM roster WHERE discord=? AND id<>?',(discord,member)).fetchone():
                raise ValueError('该Discord账号已绑定其他角色。')
            if not self.db.execute('UPDATE roster SET kook=?,note=? WHERE id=?',(kook,note,member)).rowcount:
                raise ValueError('成员不存在。')
            if discord is not None:        # None = 不改；空字符串 = 解除绑定
                self.db.execute('UPDATE roster SET discord=? WHERE id=?',(discord,member))

    # ---- 平台用户身份：KOOK 用户 ID 就是纯数字；Discord 用户 ID 一律写成 "dc:<id>"，这样两个平台的 ID 不会撞车，也能直接存进各个模块原有的 user 字段。----
    BOTH_PLATFORMS = '同一个游戏角色只能绑定 KOOK 或 Discord 其中一个平台，不能两边同时绑定。如需换平台，请先解除原来的绑定。'

    @staticmethod
    def split_user(user):
        user = str(user or '').strip()
        return ('discord', user[3:]) if user.startswith('dc:') else ('kook', user)

    @staticmethod
    def valid_user(user):
        """平台用户 ID 是否合法：KOOK 纯数字（≤30 位）；Discord 是 dc: 加 15–22 位数字。"""
        platform, value = AdminStore.split_user(user)
        if platform == 'discord':
            return value.isdecimal() and 15 <= len(value) <= 22
        return value.isdecimal() and len(value) <= 30

    @staticmethod
    def platform_name(user):
        return 'Discord' if AdminStore.split_user(user)[0] == 'discord' else 'KOOK'

    def member_for_user(self, user):
        platform, value = self.split_user(user)
        if not value:
            return None
        row = self.db.execute('SELECT id FROM roster WHERE %s=?' % ('discord' if platform == 'discord' else 'kook'), (value,)).fetchone()
        return row[0] if row else None

    def user_ids(self, member):
        """一个成员在各个平台上的用户 ID（用于通知等）：[('kook','123'),('discord','456')]，没绑定的平台不出现。"""
        row = self.db.execute('SELECT kook,COALESCE(discord,"") FROM roster WHERE id=?', (member,)).fetchone() or ('', '')
        return [(p, v) for p, v in zip(('kook', 'discord'), row) if v]

    def entry(self, member, kind, amount, reason, operator, request_id):
        if kind not in KINDS or type(amount) is not int or amount==0 or abs(amount)>10**12:
            raise ValueError('请填写有效账户和非零整数，单笔不超过一万亿。')
        reason, operator = reason.strip(), operator.strip()
        if not reason or len(reason)>300 or not operator or len(operator)>60:
            raise ValueError('请填写用途及经办人。')
        if not request_id or len(request_id)>80:
            raise ValueError('缺少有效的请求编号，请刷新页面重试。')
        if not self.db.execute('SELECT 1 FROM roster WHERE id=?',(member,)).fetchone():
            raise ValueError('请先同步或选择成员。')
        existing = self.db.execute('SELECT id,member,kind,amount,reason,operator FROM journal WHERE request_id=?',(request_id,)).fetchone()
        if existing:
            if tuple(existing[1:]) != (member,kind,amount,reason,operator):
                raise ValueError('请求编号已用于另一条流水，请刷新重试。')
            return existing[0]
        identifier=uuid.uuid4().hex
        with self.db:
            self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(identifier,member,kind,amount,reason,operator,time.time(),None,request_id))
        return identifier

    def reverse(self, identifier, operator):
        row=self.db.execute('SELECT member,kind,amount,reversal,request_id FROM journal WHERE id=?',(identifier,)).fetchone()
        if not row or row[3] is not None:
            raise ValueError('此流水不存在或本身是撤销记录。')
        if not operator.strip() or len(operator)>60:
            raise ValueError('请填写经办人。')
        if self.db.execute('SELECT 1 FROM journal WHERE reversal=?',(identifier,)).fetchone():
            raise ValueError('该流水已撤销。')
        with self.db:
            self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,row[0],row[1],-row[2],'撤销原流水 '+identifier[:8],operator,time.time(),identifier,uuid.uuid4().hex))

    # ---- 按名单发放公会币：一次给一批人发，平分总额或每人固定金额；整批在一个事务里，同一请求编号只发一次，可整批撤销 ----
    def _batch_table(self):
        self.db.execute('CREATE TABLE IF NOT EXISTS coin_batches (id TEXT PRIMARY KEY,mode TEXT NOT NULL,amount INTEGER NOT NULL,reason TEXT NOT NULL,operator TEXT NOT NULL,people TEXT NOT NULL,created REAL NOT NULL,reversed_by TEXT NOT NULL DEFAULT "",reversed_at REAL)')

    def grant_batch(self, members, mode, amount, reason, operator, request_id):
        """mode='split'：amount 是总额，按人数均分(除不尽的零头从名单前面起每人多 1 个最小单位)；mode='each'：amount 是每人金额。"""
        if mode not in ('split','each'):raise ValueError('请选择“平分总额”或“每人固定金额”。')
        if not isinstance(members,list) or not 1<=len(members)<=300:raise ValueError('名单请选 1~300 人。')
        members=[str(m) for m in members]
        if len(set(members))!=len(members):raise ValueError('名单里有重复的人，请刷新后重选。')
        if type(amount) is not int or not 0<amount<=10**12:raise ValueError('请填写大于 0 的金额。')
        reason,operator=str(reason or '').strip(),str(operator or '').strip()
        if not reason or len(reason)>200 or not operator or len(operator)>60:raise ValueError('请填写用途(200字以内)及经办人。')
        if not re.fullmatch(r'[A-Za-z0-9-]{8,60}',str(request_id or '')):raise ValueError('缺少有效的请求编号，请刷新页面重试。')
        share,rest=divmod(amount,len(members)) if mode=='split' else (amount,0)
        if share<=0:raise ValueError('总额太小，不够每人分到。')
        people=[]
        for i,member in enumerate(members):
            row=self.db.execute('SELECT name FROM roster WHERE id=?',(member,)).fetchone()
            if not row:raise ValueError('名单里有找不到的成员，请刷新后重选。')
            people.append(dict(member=member,name=row[0],amount=share+(1 if i<rest else 0)))
        if sum(p['amount'] for p in people)>10**12:raise ValueError('这一批总额超过一万亿，请拆分。')
        self._batch_table()
        if not self.db.in_transaction:self.db.execute('BEGIN IMMEDIATE')      # 两次连点或两个进程同时发时，后到的等前一个提交后只会看到“已发过”
        with self.db:
            old=self.db.execute('SELECT mode,amount,reason,operator,people FROM coin_batches WHERE id=?',(request_id,)).fetchone()
            if old:
                if (old[0],old[1],old[2],old[3],[p['member'] for p in json.loads(old[4])])!=(mode,amount,reason,operator,members):
                    raise ValueError('这个请求编号已经发过另一批，请刷新页面重试。')
                people=json.loads(old[4])
            else:
                now=time.time()
                label='%s · 批量发放 #%s（%d人）'%(reason,request_id[:8],len(people))
                for i,p in enumerate(people):
                    self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,p['member'],'coin',p['amount'],label,operator,now,None,'batch-%s-%d'%(request_id,i)))
                self.db.execute('INSERT INTO coin_batches(id,mode,amount,reason,operator,people,created) VALUES(?,?,?,?,?,?,?)',(request_id,mode,amount,reason,operator,json.dumps(people,ensure_ascii=False),now))
        return dict(id=request_id,count=len(people),total=sum(p['amount'] for p in people))

    def reverse_batch(self, identifier, operator):
        """整批撤销：给这一批里还没单独撤销过的流水各记一条反向流水。"""
        operator=str(operator or '').strip()
        if not operator or len(operator)>60:raise ValueError('请填写经办人。')
        self._batch_table()
        if not self.db.in_transaction:self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            row=self.db.execute('SELECT people,reversed_at FROM coin_batches WHERE id=?',(str(identifier),)).fetchone()
            if not row:raise ValueError('找不到这一批发放记录。')
            if row[1]:raise ValueError('这一批已经撤销过了。')
            count=total=0
            for i in range(len(json.loads(row[0]))):
                entry=self.db.execute('SELECT id,member,kind,amount FROM journal WHERE request_id=?',('batch-%s-%d'%(identifier,i),)).fetchone()
                if not entry or self.db.execute('SELECT 1 FROM journal WHERE reversal=?',(entry[0],)).fetchone():continue
                self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,entry[1],entry[2],-entry[3],'撤销批量发放 #'+str(identifier)[:8],operator,time.time(),entry[0],uuid.uuid4().hex))
                count+=1;total+=entry[3]
            self.db.execute('UPDATE coin_batches SET reversed_by=?,reversed_at=? WHERE id=?',(operator,time.time(),str(identifier)))
        return dict(count=count,total=total)

    def batches(self, limit=10):
        self._batch_table()
        keys=('id','mode','amount','reason','operator','people','created','reversed_by','reversed_at')
        out=[dict(zip(keys,r)) for r in self.db.execute('SELECT '+','.join(keys)+' FROM coin_batches ORDER BY created DESC LIMIT ?',(limit,))]
        for row in out:
            row['people']=json.loads(row['people']);row['total']=sum(p['amount'] for p in row['people'])
        return out

    # ---- 公会经济看板：只读汇总。公会币按用途归类，补装按估价(银币)，出勤取战报场次和 MASS 配装表 ----
    ISSUE = (('reward', '球与风奖励'), ('attendance', '出勤奖励'), ('duty', '岗位补贴'), ('batch', '按名单发放'), ('draw', '网站抽奖'), ('auto', '抽奖等自动入账'), ('cardsilver', '战卡银币卡'), ('regear', '补装缺件折现'), ('manual_in', '手动增加'))
    SPEND = (('gear', '装备清账'), ('raffle', '抽奖消费'), ('auction', '拍卖消费'), ('blindbox', '盲盒消费'), ('cardpack', '战卡抽卡'), ('manual_out', '手动扣减'))

    @staticmethod
    def _coin_category(request_id, amount):
        key = str(request_id or '')
        for prefix, name in (('claim-', 'reward'), ('mass-att-', 'attendance'), ('attendance', 'attendance'), ('duty', 'duty'), ('batch-', 'batch'), ('credit-', 'auto'), ('regear-coin-', 'regear'), ('gear-', 'gear'), ('raffle-', 'raffle'), ('draw-', 'draw'), ('auction-', 'auction'), ('blindbox-', 'blindbox'), ('cardsilver-', 'cardsilver'), ('cardpack-', 'cardpack'), ('migration-', None)):      # cardpack-refund- 退款也归战卡抽卡，消费按净额
            if key.startswith(prefix):
                return name
        return 'manual_in' if amount > 0 else 'manual_out'

    def _has(self, table):
        return bool(self.db.execute('SELECT 1 FROM sqlite_master WHERE name=?', (table,)).fetchone())

    def economy(self, start, end, battles=None, activities=(), now=None):
        """start/end 是时间戳(含头不含尾)。battles = 历史战报汇总(WarHistory.overview 的结果)，activities = MASS 场次列表。
        撤销流水记回原流水的类别，所以各类金额是撤销后的净额。"""
        now = time.time() if now is None else now
        issue_keys, spend_keys = [k for k, _ in self.ISSUE], [k for k, _ in self.SPEND]
        totals = {k: 0 for k in issue_keys + spend_keys}
        people = {}

        def person(member, name=''):
            row = people.get(member)
            if not row:
                row = people[member] = dict(member=member, name=name, active=False, gear_value=0, gear_claims=0, gear_pieces=0, gear_unpriced=0, zvz=0, mass=0, coin_in=0, coin_out=0, balance=0)
            return row

        roster = self.db.execute('SELECT id,name,active FROM roster').fetchall()
        info = {r[0]: (r[1], bool(r[2])) for r in roster}
        by_name = {}
        for rid, name, active in sorted(roster, key=lambda r: bool(r[2])):      # 同名时在会的覆盖退会的
            by_name[str(name).casefold()] = rid
        original = {r[0]: (r[1], r[2]) for r in self.db.execute("SELECT id,request_id,amount FROM journal WHERE kind='coin'")}
        for member, amount, request_id, reversal in self.db.execute("SELECT member,amount,request_id,reversal FROM journal WHERE kind='coin' AND created>=? AND created<?", (start, end)):
            source = original.get(reversal) if reversal else (request_id, amount)
            category = self._coin_category(*source) if source else None
            if category is None:
                continue
            totals[category] += amount
            row = person(member)
            if category in issue_keys:
                row['coin_in'] += amount
            else:
                row['coin_out'] -= amount

        gear = dict(value=0, claims=0, pieces=0, unpriced=0, since=None)      # unpriced = 还没查到价的件数
        if self._has('gear_claims'):
            first = self.db.execute("SELECT MIN(created) FROM gear_claims WHERE status IN ('approved','done') AND data LIKE '%\"priced_at\"%'").fetchone()
            gear['since'] = first[0] if first else None
            for member, name, raw in self.db.execute("SELECT member,name,data FROM gear_claims WHERE status IN ('approved','done') AND created>=? AND created<?", (start, end)):
                data = json.loads(raw)
                if data.get('via') == 'raffle':      # 抽奖奖品不是死亡补装，不算补装估价
                    continue
                row = person(member, name)
                pieces = sum(i.get('count', 1) for i in data.get('items', []))
                value = int(data.get('value') or 0)
                unpriced = int(data.get('unpriced') or 0) if data.get('priced_at') else pieces
                row['gear_value'] += value; row['gear_claims'] += 1; row['gear_pieces'] += pieces; row['gear_unpriced'] += unpriced
                gear['value'] += value; gear['claims'] += 1; gear['pieces'] += pieces; gear['unpriced'] += unpriced

        included = 0
        if battles:
            included = battles.get('included', 0)
            for b in battles.get('members', []):
                member = by_name.get(str(b.get('name', '')).casefold())
                if member and b.get('attendance'):
                    person(member)['zvz'] += b['attendance']

        sessions, unknown = 0, set()
        local = lambda t: time.strftime('%Y-%m-%dT%H:%M', time.gmtime(t + 8 * 3600))
        low, high = local(max(start, 0)), local(min(end, now))
        for activity in activities:
            state = activity.get('state') or {}
            begin = str(activity.get('start', ''))[:16]
            if not begin or not low <= begin < high or activity.get('cancelled') or state.get('cancelled'):
                continue
            sessions += 1
            tags = state.get('rowTags') or {}
            came = {}
            for key, who in (state.get('rowEdits') or {}).items():
                tag = tags.get(key) or {}
                if who and not (tag.get('tag') == 'no_show' and tag.get('name') == who):      # 填表未来的不算到场
                    came[str(who).strip().casefold()] = str(who)
            for extra in state.get('pool') or []:
                if isinstance(extra, dict) and extra.get('tag') == 'walk_in' and extra.get('name'):
                    came[str(extra['name']).strip().casefold()] = str(extra['name'])
            for key, who in came.items():
                member = by_name.get(key)
                if member:
                    person(member)['mass'] += 1
                else:
                    unknown.add(who)

        balances = dict(self.db.execute("SELECT member,SUM(amount) FROM journal WHERE kind='coin' GROUP BY member").fetchall())
        for member, row in people.items():
            name, active = info.get(member, (row['name'] or member, False))
            row.update(name=name, active=active, balance=balances.get(member, 0))
        held = dict(active=sum(v for m, v in balances.items() if info.get(m, ('', False))[1]),
                    left=sum(v for m, v in balances.items() if not info.get(m, ('', False))[1]))

        siphon = None
        if self._has('siphon_entries'):
            utc = lambda t: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(min(max(t, 0), 4102444800)))
            exempt = {r[0] for r in self.db.execute('SELECT member_key FROM siphon_exemptions WHERE enabled=1')} if self._has('siphon_exemptions') else set()
            siphon = dict(deposit=0, withdraw=0, net=0, net_without_exempt=0, count=0, latest=None)
            for key, amount in self.db.execute("SELECT e.member_key,e.amount FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch WHERE b.state='active' AND e.at>=? AND e.at<?", (utc(start), utc(end))):
                siphon['deposit' if amount > 0 else 'withdraw'] += abs(amount)
                siphon['net'] += amount; siphon['count'] += 1
                if key not in exempt:
                    siphon['net_without_exempt'] += amount
            latest = self.db.execute("SELECT MAX(e.at) FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch WHERE b.state='active'").fetchone()
            siphon['latest'] = latest[0] if latest else None

        return dict(start=start, end=end,
                    issued=[dict(key=k, label=label, amount=totals[k]) for k, label in self.ISSUE],
                    spent=[dict(key=k, label=label, amount=-totals[k]) for k, label in self.SPEND],
                    issued_total=sum(totals[k] for k in issue_keys), spent_total=-sum(totals[k] for k in spend_keys),
                    held=held, gear=gear, zvz=dict(battles=included), mass=dict(sessions=sessions, unknown=sorted(unknown, key=str.casefold)), siphon=siphon,
                    members=sorted(people.values(), key=lambda r: (-r['gear_value'], -r['coin_in'], str(r['name']).casefold())))

    def entries(self, member=None):
        where,args=(' WHERE j.kind="coin" AND j.member=?',[member]) if member else (' WHERE j.kind="coin"',[])
        rows=self.db.execute('SELECT j.id,j.member,r.name,j.kind,j.amount,j.reason,j.operator,j.created,j.reversal,EXISTS(SELECT 1 FROM journal x WHERE x.reversal=j.id),j.request_id FROM journal j JOIN roster r ON r.id=j.member'+where+' ORDER BY created DESC LIMIT 200',args).fetchall()
        keys=('id','member','name','kind','amount','reason','operator','created','reversal','reversed','request_id')
        return [dict(zip(keys,r)) for r in rows]
