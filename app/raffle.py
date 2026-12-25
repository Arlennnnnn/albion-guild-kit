"""抽奖：一番赏式抽签箱 + 免费抽奖券 + 公会大奖进度 + 奖品袋。金额一律整数(1m = 1,000,000)，和公会币账本同一个数据库。

- 抽签箱：管理员配好奖品和数量，开放时把全部签洗好存进库(安全随机)；成员挑号撕签，奖品当场揭晓，抽走就没了。
- 抽奖券：出勤发的免费券，撕签时先用券，没券才扣公会币(价格由箱子定)。
- 公会大奖(大象)：只有付费抽才算一张签，全公会累计满格就在本轮所有签里抽一个，先收够 coin 再送。
- 奖品袋：药水这类小奖记账，攒够一组才能申请领取；装备坐骑直接进待发名单，管理员发完点“已发放”。
一次撕签只写一条 coin 流水(所以成员只收到一条余额变动通知)，整个过程是一个事务：要么全做要么都不做。
"""
import brand
from brand import T as _T
import calendar
import json
import re
import secrets
import time
import uuid

from auction import held_coin

M = 1000000
IMG = re.compile(r'[A-Za-z0-9_@]{3,60}')
TIERS = ('特等奖', '一等奖', '二等奖', '三等奖', '四等奖', '五等奖', '参与奖')      # 奖级。大象(公会大奖)开着时算特等奖，箱子里的奖从一等奖排起
LETTERS = 'ABCDEFGHJKLMNQRSTUVWXYZ'
MASTERY = ('iron', 'bronze', 'silver', 'gold', 'diamond')      # 武器成就段位(和成员网站一致)：老手/专家/大师/宗师/禅师
MASTERY_LABEL = dict(iron='老手', bronze='专家', silver='大师', gold='宗师', diamond='禅师')      # 大奖标号；P 留给参与奖(药水)
MAX_SIZE = 2000
MAX_PER_DRAW = 20
DEFAULTS = dict(potion_claim=20, big_on=1, big_name='大象', big_value=350 * M, big_img='T8_MOUNT_MAMMOTH_BATTLE', big_days=28, big_count='all', big_ratio=100, big_min_tier='gold', siphon_value=10000)      # 大奖：每 big_days 天开一次；big_count=all 每张撕过的签(免费也算)都是一张，paid 只算付费；big_ratio=本轮付费收入至少是大奖价值的百分之几才开(0=不要求)      # siphon_value = 1 点虹吸能量折多少银币(算奖品价值/不亏线用)
SCHEMA = (
    'CREATE TABLE IF NOT EXISTS raffle_boxes (id TEXT PRIMARY KEY,name TEXT NOT NULL,price INTEGER NOT NULL,size INTEGER NOT NULL,limit_per INTEGER NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,opened REAL,closed REAL,created_by TEXT NOT NULL DEFAULT "",cap INTEGER NOT NULL DEFAULT 0)',
    'CREATE TABLE IF NOT EXISTS raffle_prizes (box TEXT NOT NULL,key TEXT NOT NULL,name TEXT NOT NULL,count INTEGER NOT NULL,value INTEGER NOT NULL,kind TEXT NOT NULL,img TEXT NOT NULL DEFAULT "",bottles INTEGER NOT NULL DEFAULT 0,energy INTEGER NOT NULL DEFAULT 0,lo INTEGER NOT NULL DEFAULT 0,hi INTEGER NOT NULL DEFAULT 0,energy_hi INTEGER NOT NULL DEFAULT 0,parts TEXT NOT NULL DEFAULT "",tier TEXT NOT NULL DEFAULT "",grade TEXT NOT NULL DEFAULT "",PRIMARY KEY(box,key))',
    'CREATE TABLE IF NOT EXISTS raffle_tickets (box TEXT NOT NULL,no INTEGER NOT NULL,prize TEXT NOT NULL,member TEXT,drawn REAL,paid INTEGER NOT NULL DEFAULT 0,journal TEXT NOT NULL DEFAULT "",amount INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(box,no))',
    'CREATE INDEX IF NOT EXISTS raffle_tickets_member ON raffle_tickets(member)',
    'CREATE TABLE IF NOT EXISTS raffle_ticket_ledger (id TEXT PRIMARY KEY,member TEXT NOT NULL,amount INTEGER NOT NULL,reason TEXT NOT NULL,operator TEXT NOT NULL,ref TEXT UNIQUE,created REAL NOT NULL)',
    'CREATE INDEX IF NOT EXISTS raffle_ledger_member ON raffle_ticket_ledger(member)',
    'CREATE TABLE IF NOT EXISTS raffle_awards (id TEXT PRIMARY KEY,member TEXT NOT NULL,source TEXT NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL,qty INTEGER NOT NULL,value INTEGER NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,done_at REAL,operator TEXT NOT NULL DEFAULT "",img TEXT NOT NULL DEFAULT "",ref TEXT NOT NULL DEFAULT "")',
    'CREATE INDEX IF NOT EXISTS raffle_awards_member ON raffle_awards(member,status)',
    'CREATE TABLE IF NOT EXISTS raffle_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS raffle_big_entries (cycle INTEGER NOT NULL,member TEXT NOT NULL,n INTEGER NOT NULL,PRIMARY KEY(cycle,member))',
    'CREATE TABLE IF NOT EXISTS raffle_big_wins (cycle INTEGER PRIMARY KEY,member TEXT NOT NULL,total INTEGER NOT NULL,won REAL NOT NULL)',
    # 和 siphon.py 里同样的两张表：抽到虹吸能量时直接记进个人虹吸账户(siphon.py 初始化时也会建，重复建无影响)
    'CREATE TABLE IF NOT EXISTS siphon_batches (id TEXT PRIMARY KEY,request TEXT UNIQUE,filename TEXT,created REAL,operator TEXT,state TEXT,void_reason TEXT,void_by TEXT,void_at REAL,report TEXT)',
    'CREATE TABLE IF NOT EXISTS siphon_entries (id TEXT PRIMARY KEY,batch TEXT,identity TEXT,name TEXT,member_key TEXT,at TEXT,amount INTEGER,reason TEXT,sources TEXT)',
)


POOL_SCHEMA = (
    'CREATE TABLE IF NOT EXISTS raffle_pools (id TEXT PRIMARY KEY,name TEXT NOT NULL,price INTEGER NOT NULL,status TEXT NOT NULL,week_budget INTEGER NOT NULL DEFAULT 0,day_budget INTEGER NOT NULL DEFAULT 0,pity INTEGER NOT NULL DEFAULT 0,part_lo INTEGER NOT NULL DEFAULT 3,part_hi INTEGER NOT NULL DEFAULT 10,created REAL NOT NULL,created_by TEXT NOT NULL DEFAULT "")',
    'CREATE TABLE IF NOT EXISTS raffle_pool_prizes (pool TEXT NOT NULL,key TEXT NOT NULL,tier TEXT NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL,weight INTEGER NOT NULL,week_limit INTEGER NOT NULL DEFAULT 0,parts TEXT NOT NULL DEFAULT "",grade TEXT NOT NULL DEFAULT "",lo INTEGER NOT NULL DEFAULT 0,hi INTEGER NOT NULL DEFAULT 0,value INTEGER NOT NULL DEFAULT 0,img TEXT NOT NULL DEFAULT "",PRIMARY KEY(pool,key))',
    'CREATE TABLE IF NOT EXISTS raffle_pool_pity (member TEXT PRIMARY KEY,streak INTEGER NOT NULL DEFAULT 0)',
    'CREATE TABLE IF NOT EXISTS raffle_pool_log (id TEXT PRIMARY KEY,pool TEXT NOT NULL,member TEXT NOT NULL,at REAL NOT NULL,key TEXT NOT NULL,tier TEXT NOT NULL,kind TEXT NOT NULL,value INTEGER NOT NULL,paid INTEGER NOT NULL,forced INTEGER NOT NULL DEFAULT 0,name TEXT NOT NULL DEFAULT "")',
    'CREATE INDEX IF NOT EXISTS raffle_pool_log_at ON raffle_pool_log(pool,at)',
)


def money(value):
    text = format(int(value) / M, '.6f').rstrip('0').rstrip('.')
    return (text or '0') + 'm'


def secure_int(n):
    return secrets.randbelow(n)


def secure_shuffle(items):
    for i in range(len(items) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        items[i], items[j] = items[j], items[i]


class Raffle:
    def __init__(self, accounts):
        self.a = accounts
        self.db = accounts.db
        for sql in SCHEMA:
            self.db.execute(sql)
        have = {r[1] for r in self.db.execute('PRAGMA table_info(raffle_prizes)')}      # 早先建的表补上新列
        for column in ('energy', 'lo', 'hi', 'energy_hi'):
            if column not in have:
                self.db.execute('ALTER TABLE raffle_prizes ADD COLUMN %s INTEGER NOT NULL DEFAULT 0' % column)
        for column in ('parts', 'tier', 'grade'):
            if column not in have:
                self.db.execute('ALTER TABLE raffle_prizes ADD COLUMN %s TEXT NOT NULL DEFAULT ""' % column)
        for table, column in (('raffle_tickets', 'amount'), ('raffle_boxes', 'cap')):
            if column not in {r[1] for r in self.db.execute('PRAGMA table_info(%s)' % table)}:
                self.db.execute('ALTER TABLE %s ADD COLUMN %s INTEGER NOT NULL DEFAULT 0' % (table, column))
        if 'ref' not in {r[1] for r in self.db.execute('PRAGMA table_info(raffle_awards)')}:
            self.db.execute('ALTER TABLE raffle_awards ADD COLUMN ref TEXT NOT NULL DEFAULT ""')
        self.gear = None      # 补装模块(albion.py 创建后挂上来)：抽中的装备推给它，由补装管理发放
        self._book = (0, {})
        self._prefs = {}
        self._elig = {}
        for sql in POOL_SCHEMA:
            self.db.execute(sql)
        self.db.commit()

    # ---- 设置 ----
    def settings(self):
        stored = dict(self.db.execute('SELECT key,value FROM raffle_settings'))
        out = {}
        for key, default in DEFAULTS.items():
            raw = stored.get(key)
            out[key] = default if raw is None else (raw if isinstance(default, str) else int(raw))
        return out

    def save_settings(self, data, operator):
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        clean = {}
        if 'potion_claim' in data:
            clean['potion_claim'] = self._int(data['potion_claim'], 1, 1000, '药水领取门槛')
        if 'big_on' in data:
            clean['big_on'] = 1 if data['big_on'] else 0
        if 'big_name' in data:
            name = str(data['big_name']).strip()
            if not 1 <= len(name) <= 30:
                raise ValueError('公会大奖名称请填 1~30 个字。')
            clean['big_name'] = name
        if 'big_value' in data:
            clean['big_value'] = self._int(data['big_value'], 0, 10 ** 12, '公会大奖价值')
        if 'big_days' in data:
            clean['big_days'] = self._int(data['big_days'], 1, 365, '公会大奖开奖周期(天)')
        if 'big_count' in data:
            if data['big_count'] not in ('all', 'paid'):
                raise ValueError('大奖签只能选“全部撕签都算”或“只算付费”。')
            clean['big_count'] = data['big_count']
        if 'big_min_tier' in data:
            if data['big_min_tier'] not in MASTERY:
                raise ValueError('大象的最低武器段位只能是：老手/专家/大师/宗师/禅师。')
            clean['big_min_tier'] = data['big_min_tier']
        if 'big_ratio' in data:
            clean['big_ratio'] = self._int(data['big_ratio'], 0, 1000, '开奖所需的付费收入(占大奖价值的百分比)')
        if 'siphon_value' in data:
            clean['siphon_value'] = self._int(data['siphon_value'], 0, 10 ** 9, '1 点虹吸能量折多少银币')
        if 'big_img' in data:
            img = str(data['big_img']).strip()
            if img and not IMG.fullmatch(img):
                raise ValueError('公会大奖图标编号只能是英文、数字、下划线和 @。')
            clean['big_img'] = img
        with self.db:
            self.db.executemany('INSERT OR REPLACE INTO raffle_settings VALUES(?,?)', [(k, str(v)) for k, v in clean.items()])
        return self.settings()

    @staticmethod
    def _int(value, low, high, label):
        if type(value) is not int or not low <= value <= high:
            raise ValueError('%s不正确(%d~%d 的整数)。' % (label, low, high))
        return value

    # ---- 免费抽奖券(按自然月有效) ----
    @staticmethod
    def _stamp(now, kind):
        """北京时间的 日('day')/周(周一 0 点,'week')/月('month')起点时间戳。"""
        t = time.gmtime(now + 8 * 3600)
        day = calendar.timegm((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0)) - 8 * 3600
        if kind == 'day':
            return day
        if kind == 'week':
            return day - t.tm_wday * 86400
        return calendar.timegm((t.tm_year, t.tm_mon, 1, 0, 0, 0)) - 8 * 3600

    def balance(self, member, now=None):
        """免费券余额：只算本自然月(北京时间)发的和用的，月底没用完的券作废，不跨月累计。"""
        start = self._stamp(time.time() if now is None else now, 'month')
        return self.db.execute('SELECT COALESCE(SUM(amount),0) FROM raffle_ticket_ledger WHERE member=? AND created>=?', (member, start)).fetchone()[0]

    def grant(self, member, amount, reason, operator, ref=None, commit=True):
        """发券(amount>0)或扣券(amount<0，余额不够不扣)。ref 相同只记一次，返回是否新记了一条。"""
        if type(amount) is not int or amount == 0 or abs(amount) > 1000:
            raise ValueError('券数请填 1~1000 的整数。')
        reason, operator = str(reason or '').strip(), str(operator or '').strip()
        if not reason or len(reason) > 200 or not operator or len(operator) > 60:
            raise ValueError('请填写原因和经办人。')
        if not self.db.execute('SELECT 1 FROM roster WHERE id=?', (member,)).fetchone():
            raise ValueError('找不到这个成员。')
        if amount < 0 and self.balance(member) + amount < 0:
            raise ValueError('这个成员的抽奖券不够扣。')
        ref = ref or 'grant-' + uuid.uuid4().hex
        if self.db.execute('SELECT 1 FROM raffle_ticket_ledger WHERE ref=?', (ref,)).fetchone():
            return False
        self.db.execute('INSERT INTO raffle_ticket_ledger VALUES(?,?,?,?,?,?,?)', (uuid.uuid4().hex, member, amount, reason, operator, ref, time.time()))
        if commit:
            self.db.commit()
        return True

    # ---- 抽签箱(管理员) ----
    def save_box(self, data, operator):
        """新建或修改草稿箱。prizes = [{name,count,value,kind('item'|'potion'),img,bottles}]；value 单位是最小单位。"""
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        name = str(data.get('name') or '').strip()
        if not 1 <= len(name) <= 40:
            raise ValueError('箱子名称请填 1~40 个字。')
        price = self._int(data.get('price'), 1, 10 ** 10, '每张签的价格')
        limit = self._int(data.get('limit'), 1, 1000, '每人每箱上限')
        cap = self._int(data.get('cap', 0), 0, 10 ** 13, '奖品总值上限(0 = 不限)')
        prizes = data.get('prizes')
        if not isinstance(prizes, list) or not 1 <= len(prizes) <= 20:
            raise ValueError('请配置 1~20 种奖品。')
        rows, items, potions = [], 0, 0
        for p in prizes:
            pname = str(p.get('name') or '').strip()
            kind = p.get('kind')
            count = self._int(p.get('count'), 1, MAX_SIZE, '奖品「%s」的数量' % pname)
            value = self._int(p.get('value'), 0, 10 ** 12, '奖品「%s」的价值' % pname)
            img = str(p.get('img') or '').strip()
            if not 1 <= len(pname) <= 30:
                raise ValueError('奖品名称请填 1~30 个字。')
            if kind not in ('item', 'potion', 'siphon', 'gear'):
                raise ValueError('奖品类型只能是“估价档位装备”、“固定奖品”、“虹吸能量”或“药水”。')
            if img and not IMG.fullmatch(img):
                raise ValueError('奖品图标编号只能是英文、数字、下划线和 @。')
            bottles = self._int(p.get('bottles', 0), 1, 999, '药水每张的瓶数') if kind == 'potion' else 0
            energy = self._int(p.get('energy', 0), 1, 10 ** 9, '虹吸能量最少数量') if kind == 'siphon' else 0
            energy_hi = self._int(p.get('energy_hi', 0), 0, 10 ** 9, '虹吸能量最多数量') if kind == 'siphon' else 0
            if kind == 'siphon' and energy_hi and energy_hi < energy:
                raise ValueError('虹吸能量“最多”不能比“最少”小。')
            if kind == 'siphon':      # 价值按区间平均数 × 单点折价(不亏线里“期望”用它)
                value = int(((energy + (energy_hi or energy)) / 2) * self.settings()['siphon_value'])
            lo = hi = 0
            tier = str(p.get('tier') or '')
            if tier and tier not in TIERS:
                raise ValueError('奖级只能是：%s。' % '、'.join(TIERS))
            parts = str(p.get('parts') or '') if kind == 'gear' else ''
            if parts not in ('', 'all', 'wear', 'weapon', 'armor', 'headshoes'):
                raise ValueError('装备部位只能是：不限、头盔衣服鞋子、武器、防具(衣服)、头盔鞋子。')
            if parts == 'all':
                parts = ''
            grade = str(p.get('grade') or '').strip() if kind == 'gear' else ''
            if grade and not re.fullmatch(r'[4-8](\.[0-4])?', grade):
                raise ValueError('品阶请写成 8.3(8 阶 .3 附魔)或 8(8 阶不限附魔)。')
            if kind == 'gear':      # 档位两种写法：填品阶(如 8.3 武器)，或只填价值区间；具体抽到哪件由系统按成员常用装备挑
                if grade and not p.get('lo'):      # 品阶档：估价簿里同品阶同部位的装备估价，算出区间和平均值给“不亏线”用
                    est = self.grade_estimate(parts, grade)
                    if not est:
                        raise ValueError('估价簿里没有 T%s 的%s装备估价，算不出成本；请手动填估价下限和上限。' % (grade, self.PART_TEXT.get(parts, '')))
                    lo, hi, value = est
                else:
                    lo = self._int(p.get('lo'), 1, 10 ** 12, '估价下限')
                    hi = self._int(p.get('hi'), lo, 10 ** 12, '估价上限(不能低于下限)')
                    value = (lo + hi) // 2      # 算“不亏线”时按区间中间值
            rows.append(dict(name=pname, count=count, value=value, kind=kind, img=img, bottles=bottles, energy=energy, lo=lo, hi=hi, energy_hi=energy_hi, parts=parts, tier=tier, grade=grade))
            potions += kind == 'potion'
        if potions > 1:
            raise ValueError('每个箱子最多一种药水(参与奖)。')
        size = sum(r['count'] for r in rows)
        if size > MAX_SIZE:
            raise ValueError('一个箱子最多 %d 张签。' % MAX_SIZE)
        # 参与奖(标号 P)：药水，或者占了半箱以上的虹吸能量
        participation = next((r for r in rows if r['kind'] == 'potion'), None)
        if participation is None:
            big = max((r for r in rows if r['kind'] == 'siphon'), key=lambda r: r['count'], default=None)
            participation = big if big and big['count'] * 2 >= size else None
        rows.sort(key=lambda r: (r is participation, -r['value'], r['name']))
        letters = iter(LETTERS)
        auto = [t for t in TIERS if t != '参与奖'][(1 if self.settings()['big_on'] else 0):]      # 没写奖级的按价值从高到低依次排：大象开着从一等奖排起，关了从特等奖排起
        used = iter(auto)
        last = auto[-1]
        for r in rows:
            if r is participation:
                r['tier'] = r['tier'] or '参与奖'
            elif not r['tier']:
                r['tier'] = next(used, last)
        try:
            for r in rows:
                r['key'] = 'P' if r is participation else next(letters)
        except StopIteration:
            raise ValueError('装备/坐骑类奖品最多 %d 种。' % len(LETTERS)) from None
        box_id = str(data.get('id') or '')
        with self.db:
            if box_id:
                old = self.db.execute('SELECT status FROM raffle_boxes WHERE id=?', (box_id,)).fetchone()
                if not old:
                    raise ValueError('找不到这个箱子。')
                if old[0] != 'draft':
                    raise ValueError('只有草稿箱可以修改；已开放的箱子不能改奖品。')
                self.db.execute('UPDATE raffle_boxes SET name=?,price=?,size=?,limit_per=?,cap=? WHERE id=?', (name, price, size, limit, cap, box_id))
                self.db.execute('DELETE FROM raffle_prizes WHERE box=?', (box_id,))
            else:
                box_id = uuid.uuid4().hex[:12]
                self.db.execute('INSERT INTO raffle_boxes(id,name,price,size,limit_per,status,created,opened,closed,created_by,cap) VALUES(?,?,?,?,?,?,?,?,?,?,?)', (box_id, name, price, size, limit, 'draft', time.time(), None, None, operator, cap))
            self.db.executemany('INSERT INTO raffle_prizes(box,key,name,count,value,kind,img,bottles,energy,lo,hi,energy_hi,parts,tier,grade) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', [(box_id, r['key'], r['name'], r['count'], r['value'], r['kind'], r['img'], r['bottles'], r['energy'], r['lo'], r['hi'], r['energy_hi'], r['parts'], r['tier'], r['grade']) for r in rows])
        return box_id

    def open_box(self, box_id):
        """开放：把整箱的签洗好存进库，之后奖品位置就定了。"""
        with self.db:
            box = self.db.execute('SELECT status FROM raffle_boxes WHERE id=?', (box_id,)).fetchone()
            if not box:
                raise ValueError('找不到这个箱子。')
            if box[0] != 'draft':
                raise ValueError('这个箱子已经开放过了。')
            prizes = self._prizes(box_id)
            keys = [p['key'] for p in prizes for _ in range(p['count'])]
            secure_shuffle(keys)
            by = {p['key']: p for p in prizes}
            sv = self.settings()['siphon_value']
            cap = self.db.execute('SELECT cap FROM raffle_boxes WHERE id=?', (box_id,)).fetchone()[0]
            fixed = sum((p['hi'] if p['kind'] == 'gear' else p['value']) * p['count'] for p in prizes if p['kind'] != 'siphon')      # 装备档位按区间上限算(最坏情况)
            for _ in range(500):      # 虹吸每张的数量在开放时就随机定好；设了总值上限就重抽到不超为止，所以整箱成本有硬上限
                amounts = [self._roll(by[k]) if by[k]['kind'] == 'siphon' else 0 for k in keys]
                if not cap or fixed + sum(amounts) * sv <= cap:
                    break
            else:
                raise ValueError('按这个配置开不出不超过总值上限的箱子：装备按估价上限算就要 %s，虹吸最少也要 %s，请调高上限或减少奖品。' % (money(fixed), money(sum(by[k]['energy'] for k in keys if by[k]['kind'] == 'siphon') * sv)))
            self.db.executemany('INSERT INTO raffle_tickets(box,no,prize,amount) VALUES(?,?,?,?)', [(box_id, i + 1, k, a) for i, (k, a) in enumerate(zip(keys, amounts))])
            self.db.execute('UPDATE raffle_boxes SET status=?,opened=? WHERE id=?', ('open', time.time(), box_id))

    @staticmethod
    def _roll(prize):
        low, high = prize['energy'], prize['energy_hi'] or prize['energy']
        return low + secure_int(high - low + 1)

    def close_box(self, box_id):
        with self.db:
            if not self.db.execute('UPDATE raffle_boxes SET status=?,closed=? WHERE id=? AND status=?', ('closed', time.time(), box_id, 'open')).rowcount:
                raise ValueError('只能收起开放中的箱子。')

    def delete_box(self, box_id):
        with self.db:
            row = self.db.execute('SELECT status FROM raffle_boxes WHERE id=?', (box_id,)).fetchone()
            if not row:
                raise ValueError('找不到这个箱子。')
            if row[0] == 'open' or self.db.execute('SELECT 1 FROM raffle_tickets WHERE box=? AND member IS NOT NULL', (box_id,)).fetchone():
                raise ValueError('已经有人抽过的箱子不能删除；开放中的请先收起。')
            for table in ('raffle_tickets', 'raffle_prizes', 'raffle_boxes'):
                self.db.execute('DELETE FROM %s WHERE %s=?' % (table, 'id' if table == 'raffle_boxes' else 'box'), (box_id,))

    # ---- 查看 ----
    def _prizes(self, box_id):
        keys = ('key', 'name', 'count', 'value', 'kind', 'img', 'bottles', 'energy', 'lo', 'hi', 'energy_hi', 'parts', 'tier', 'grade')
        return [dict(zip(keys, r)) for r in self.db.execute('SELECT key,name,count,value,kind,img,bottles,energy,lo,hi,energy_hi,parts,tier,grade FROM raffle_prizes WHERE box=? ORDER BY CASE key WHEN "P" THEN 1 ELSE 0 END,value DESC,key', (box_id,))]

    def _box_row(self, row, admin=False):
        box = dict(zip(('id', 'name', 'price', 'size', 'limit', 'status', 'created', 'opened', 'closed', 'cap'), row))
        left = dict(self.db.execute('SELECT prize,COUNT(*) FROM raffle_tickets WHERE box=? AND member IS NULL GROUP BY prize', (box['id'],)).fetchall())
        box['prizes'] = [{**p, 'left': left.get(p['key'], p['count'] if box['status'] == 'draft' else 0)} for p in self._prizes(box['id'])]
        box['sold'] = box['size'] - sum(p['left'] for p in box['prizes']) if box['status'] != 'draft' else 0
        if admin:
            paid, free = self.db.execute('SELECT COALESCE(SUM(paid),0),COALESCE(SUM(1-paid),0) FROM raffle_tickets WHERE box=? AND member IS NOT NULL', (box['id'],)).fetchone()
            sv = self.settings()['siphon_value']
            by = {p['key']: p for p in box['prizes']}
            given = 0
            for key, n, amount in self.db.execute('SELECT prize,COUNT(*),SUM(amount) FROM raffle_tickets WHERE box=? AND member IS NOT NULL GROUP BY prize', (box['id'],)):
                given += (amount or 0) * sv if by[key]['kind'] == 'siphon' else by[key]['value'] * n
            expected = sum(p['value'] * p['count'] for p in box['prizes'])      # 期望：虹吸按区间平均数，装备按区间中间值
            worst = sum(((p['energy_hi'] or p['energy']) * sv if p['kind'] == 'siphon' else p['hi'] if p['kind'] == 'gear' else p['value']) * p['count'] for p in box['prizes'])      # 最坏：虹吸全抽到上限，装备全按区间上限
            exact = None
            if box['status'] != 'draft':      # 开放后虹吸每张的数量已经定死：整箱总值是确定的数(装备按区间中间值)
                exact = sum(p['value'] * p['count'] for p in box['prizes'] if p['kind'] != 'siphon') + sv * (self.db.execute("SELECT COALESCE(SUM(amount),0) FROM raffle_tickets WHERE box=?", (box['id'],)).fetchone()[0])
            total = exact if exact is not None else expected
            ref = self.attendance_ref()
            price, size = box['price'], box['size']
            box.update(free=free, paid=paid, recovered=paid * price, given=given, total_value=total, expected_value=expected, worst_value=worst, exact=exact is not None, ref=ref,
                       break_even=-(-total // price) if price else 0,
                       break_even_ref=(max(0, -(-(total - size * ref) // (price - ref))) if price > ref else None))      # 含“免费券替代了原来的出勤 coin”后，付费至少多少张才不比原来亏
        return box

    def attendance_ref(self):
        """原来每场出勤发的 coin(后台出勤奖励金额，默认 100k)：免费券等于省下了这笔，算不亏线时抵扣。"""
        try:
            row = self.db.execute("SELECT value FROM reward_settings WHERE key='mass_attendance_amount'").fetchone()
            return int(row[0]) if row else 100000
        except Exception:
            return 100000

    def boxes(self, admin=False, statuses=('draft', 'open', 'closed'), limit=30):
        marks = ','.join('?' * len(statuses))
        rows = self.db.execute('SELECT id,name,price,size,limit_per,status,created,opened,closed,cap FROM raffle_boxes WHERE status IN (%s) ORDER BY created DESC LIMIT ?' % marks, (*statuses, limit)).fetchall()
        return [self._box_row(r, admin) for r in rows]

    def wall(self, box_id):
        """已被抽走的签：{号码: 奖品标号}。没抽的不透露奖品。"""
        return {no: prize for no, prize in self.db.execute('SELECT no,prize FROM raffle_tickets WHERE box=? AND member IS NOT NULL', (box_id,))}

    def feed(self, limit=30):
        rows = self.db.execute("SELECT t.drawn,r.name,t.box,t.no,COALESCE(a.name,p.name),p.key,p.kind,p.bottles,CASE WHEN p.kind='siphon' AND t.amount>0 THEN t.amount ELSE p.energy END,p.tier FROM raffle_tickets t JOIN roster r ON r.id=t.member JOIN raffle_prizes p ON p.box=t.box AND p.key=t.prize LEFT JOIN raffle_awards a ON a.source='box:'||t.box||'#'||t.no WHERE t.member IS NOT NULL ORDER BY t.drawn DESC,t.no DESC LIMIT ?", (limit,)).fetchall()
        return [dict(at=a, who=b, box=c, no=d, prize=e, key=f, kind=g, bottles=h, energy=i, tier=j) for a, b, c, d, e, f, g, h, i, j in rows]

    # ---- 公会大奖(大象)：按周期开奖。周期内撕过的签才算(没撕的券不算，所以囤券没好处)，到期在本轮所有签里按张数抽 1 位 ----
    def _get(self, key):
        row = self.db.execute('SELECT value FROM raffle_settings WHERE key=?', (key,)).fetchone()
        return row[0] if row else None

    def _set(self, key, value):
        self.db.execute('INSERT OR REPLACE INTO raffle_settings VALUES(?,?)', (key, str(value)))

    def big(self, member=None):
        s = self.settings()
        cycle = self._cycle()
        total = self.db.execute('SELECT COALESCE(SUM(n),0) FROM raffle_big_entries WHERE cycle=?', (cycle,)).fetchone()[0]
        mine = self.db.execute('SELECT COALESCE(SUM(n),0) FROM raffle_big_entries WHERE cycle=? AND member=?', (cycle, member)).fetchone()[0] if member else 0
        wins = [dict(cycle=c, name=n, total=t, won=w) for c, n, t, w in self.db.execute('SELECT w.cycle,r.name,w.total,w.won FROM raffle_big_wins w JOIN roster r ON r.id=w.member ORDER BY w.cycle DESC LIMIT 5')]
        start = self._get('big_cycle_start')
        start = float(start) if start else None
        return dict(on=bool(s['big_on']), name=s['big_name'], value=s['big_value'], img=s['big_img'], days=s['big_days'], count=s['big_count'], ratio=s['big_ratio'], min_tier=s['big_min_tier'], min_label=MASTERY_LABEL[s['big_min_tier']],
                    total=total, mine=mine, cycle=cycle, start=start, ends=(start + s['big_days'] * 86400) if start else None,
                    revenue=int(self._get('big_cycle_revenue') or 0), need=s['big_value'] * s['big_ratio'] // 100, wins=wins)

    def _cycle(self):
        return self.db.execute('SELECT COALESCE(MAX(cycle),0)+1 FROM raffle_big_wins').fetchone()[0]

    def big_eligible(self, member, name):
        """大象只有拥有“大师”(默认，可改)及以上武器成就的成员才算签：任意一把武器的成就段位够了就行。结果缓存 10 分钟；算不出来按不够处理。"""
        need = MASTERY.index(self.settings()['big_min_tier'])
        at, ok = self._elig.get(member, (0, None))
        if ok is not None and time.time() - at < 600:
            return ok
        try:
            from member_progress import MemberProgress
            rows = MemberProgress(self.db).report(member, name)['weapons']
            ok = any(r.get('tier') in MASTERY and MASTERY.index(r['tier']) >= need for r in rows)
        except Exception:
            return False
        self._elig[member] = (time.time(), ok)
        if len(self._elig) > 400:
            self._elig.pop(next(iter(self._elig)))
        return ok

    def _big_add(self, member, entries, revenue, now, eligible=True):
        """这次撕签带来的大奖签张数和付费收入，记进本轮。资格不够的成员，签不算，但付费收入照算(coin 确实收回了)。"""
        s = self.settings()
        if not s['big_on']:
            return
        if self._get('big_cycle_start') is None:
            self._set('big_cycle_start', now)
        if entries > 0 and eligible:
            self.db.execute('INSERT INTO raffle_big_entries VALUES(?,?,?) ON CONFLICT(cycle,member) DO UPDATE SET n=n+excluded.n', (self._cycle(), member, entries))
        if revenue > 0:
            self._set('big_cycle_revenue', int(self._get('big_cycle_revenue') or 0) + revenue)

    def _big_settle(self, now):
        """周期到了就开奖：本轮有人撕过签、且本轮付费收入够抵大奖价值(设置的百分比)才开，否则顺延(下次再看)。返回中奖信息或 None。事务由调用方管。"""
        s = self.settings()
        if not s['big_on']:
            return None
        start = self._get('big_cycle_start')
        if start is None:
            self._set('big_cycle_start', now)      # 第一次：从现在起算一个周期
            return None
        if now - float(start) < s['big_days'] * 86400:
            return None
        cycle = self._cycle()
        entries = self.db.execute('SELECT member,n FROM raffle_big_entries WHERE cycle=? ORDER BY member', (cycle,)).fetchall()
        total = sum(c for _, c in entries)
        revenue = int(self._get('big_cycle_revenue') or 0)
        if total <= 0 or revenue < s['big_value'] * s['big_ratio'] // 100:
            return None
        pick = secure_int(total)
        winner = next(m for m, c in entries if (pick := pick - c) < 0)
        self.db.execute('INSERT INTO raffle_big_wins VALUES(?,?,?,?)', (cycle, winner, total, now))
        self.db.execute('INSERT INTO raffle_awards(id,member,source,name,kind,qty,value,status,created,done_at,operator,img) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, winner, 'big:%d' % cycle, s['big_name'], 'big', 1, s['big_value'], 'pending', now, None, '', s['big_img']))
        self._set('big_cycle_start', now)
        self._set('big_cycle_revenue', 0)
        return dict(cycle=cycle, member=winner, name=s['big_name'], total=total)

    def settle_big(self, now=None):
        """单独触发一次到期检查(成员打开页面、后台看页面时都会调用，不用等有人撕签)。"""
        now = time.time() if now is None else now
        if self.db.in_transaction:
            return self._big_settle(now)
        self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            return self._big_settle(now)

    # ---- 撕签(成员) ----
    def draw(self, member, box_id, numbers):
        if not isinstance(numbers, list) or not 1 <= len(numbers) <= MAX_PER_DRAW:
            raise ValueError('一次最多撕 %d 张签。' % MAX_PER_DRAW)
        if any(type(n) is not int for n in numbers) or len(set(numbers)) != len(numbers):
            raise ValueError('签号不正确。')
        big_ok = False
        if self.settings()['big_on']:      # 大象资格要读成员的武器成就(会写成就证据)，必须在抽签事务开始前算好，不能在事务里算
            who = self.db.execute('SELECT name FROM roster WHERE id=? AND active=1', (member,)).fetchone()
            big_ok = bool(who) and self.big_eligible(member, who[0])
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')      # 先拿写锁再查券和余额：两个人同时撕同一张，后到的会等前一个提交后看到“已被抽走”
        with self.db:
            box = self.db.execute('SELECT name,price,size,limit_per,status FROM raffle_boxes WHERE id=?', (str(box_id),)).fetchone()
            if not box or box[4] != 'open':
                raise ValueError('这个箱子没有开放。')
            name, price, size, limit, _ = box
            who = self.db.execute('SELECT name FROM roster WHERE id=? AND active=1', (member,)).fetchone()
            if not who:
                raise ValueError('只有在会成员可以抽奖。')
            if any(not 1 <= n <= size for n in numbers):
                raise ValueError('签号不在这个箱子里。')
            mine = self.db.execute('SELECT COUNT(*) FROM raffle_tickets WHERE box=? AND member=?', (box_id, member)).fetchone()[0]
            if mine + len(numbers) > limit:
                raise ValueError('每人每箱最多抽 %d 张，你已经抽了 %d 张。' % (limit, mine))
            free = min(len(numbers), self.balance(member))
            paid = len(numbers) - free
            cost = paid * price
            coin = self.db.execute('SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind="coin"', (member,)).fetchone()[0] - held_coin(self.db, member)
            if cost > coin:
                raise ValueError(_T('⟦coin⟧不够：这次要 %s，你现有 %s。') % (money(cost), money(coin)))
            now = time.time()
            settled = self._big_settle(now)      # 到期了先开奖，这次撕的签算下一轮
            prizes = {p['key']: p for p in self._prizes(box_id)}
            journal = uuid.uuid4().hex
            order = sorted(numbers)
            results = []
            for i, no in enumerate(order):
                row = self.db.execute('SELECT prize,amount FROM raffle_tickets WHERE box=? AND no=? AND member IS NULL', (box_id, no)).fetchone()
                if not row:
                    raise ValueError('第 %d 号签已经被抽走了，请换一张。' % no)
                is_free = i < free
                self.db.execute('UPDATE raffle_tickets SET member=?,drawn=?,paid=?,journal=? WHERE box=? AND no=?', (member, now, 0 if is_free else 1, '' if is_free else journal, box_id, no))
                p = prizes[row[0]]
                if is_free:
                    self.db.execute('INSERT INTO raffle_ticket_ledger VALUES(?,?,?,?,?,?,?)', (uuid.uuid4().hex, member, -1, '撕签 · %s #%d' % (name, no), '抽奖', 'raffle-%s-%d' % (box_id, no), now))
                bag = p['kind'] == 'potion'
                auto = p['kind'] == 'siphon'      # 虹吸能量直接进个人虹吸账户，不用管理员再发
                source = 'box:%s#%d' % (box_id, no)
                energy = (row[1] or p['energy']) if auto else 0      # 虹吸这张签的数量是开放时就定好的
                sv = self.settings()['siphon_value']
                shown = dict(name=p['name'], img=p['img'], value=energy * sv if auto else p['value'], item=None)
                award = dict(name=p['name'], kind=p['kind'], qty=p['bottles'] if bag else energy if auto else 1, value=energy * sv if auto else p['value'], status='bag' if bag else 'done' if auto else 'pending', img=p['img'], ref='', operator='系统自动' if auto else '', done=now if auto else None)
                if auto:
                    self._credit_siphon(who[0], energy, '%s #%d' % (name, no), 'raffle-siphon-%s-%d' % (box_id, no), now)
                elif p['kind'] == 'gear':
                    pick = self.pick_gear(member, who[0], p['lo'], p['hi'], p['parts'], p['grade'])
                    if pick and self.gear:      # 具体装备已经挑好：记成一条“已核验”的补装申请，补装管理在补装名单里发放
                        pick['price'] = pick['price'] or p['value']      # 估价簿里没有这件的价就按档位平均估价记
                        claim = self.gear.raffle_claim(member, who[0], pick['type'], '%s#%d' % (box_id, no), pick['price'])
                        shown.update(name=pick['name'], img=pick['type'], value=pick['price'], item=pick)
                        award.update(name=pick['name'], kind='gear', value=pick['price'], status='claim', img=pick['type'], ref=claim, operator='补装系统')
                    else:      # 挑不出：退回成管理员手动发的待发放奖品，不让这张签白抽
                        what = ('T%s %s' % (p['grade'], self.PART_TEXT.get(p['parts'], '装备'))) if p['grade'] else '估价 %s–%s 装备' % (money(p['lo']), money(p['hi']))
                        award.update(name='%s(请管理员挑选)' % what, kind='item')
                        shown.update(name=award['name'], img='')
                self.db.execute('INSERT INTO raffle_awards(id,member,source,name,kind,qty,value,status,created,done_at,operator,img,ref) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, member, source, award['name'], award['kind'], award['qty'], award['value'], award['status'], now, award['done'], award['operator'], award['img'], award['ref']))
                results.append(dict(no=no, key=p['key'], tier=p['tier'], name=shown['name'], kind=p['kind'], bottles=p['bottles'], energy=energy if auto else p['energy'], value=shown['value'], img=shown['img'], free=is_free, item=shown['item']))
            if cost:
                nums = '、'.join('#%d' % r['no'] for r in results if not r['free'])
                self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)', (journal, member, 'coin', -cost, '抽奖 · %s %s（%d张）' % (name, nums, paid), '抽奖', now, None, 'raffle-%s-%s' % (box_id, journal)))
            self._big_add(member, len(numbers) if self.settings()['big_count'] == 'all' else paid, cost, now, big_ok)
            big = settled if settled and settled['member'] == member else None
            if not self.db.execute('SELECT 1 FROM raffle_tickets WHERE box=? AND member IS NULL', (box_id,)).fetchone():
                self.db.execute('UPDATE raffle_boxes SET status=?,closed=? WHERE id=?', ('closed', now, box_id))      # 注意：SQL 里别写 "closed"，会被当成同名的列
        return dict(results=results, used_tickets=free, spent=cost, big=dict(big, mine=True) if big else None,
                    tickets=self.balance(member), coin=coin - cost)

    # ---- 估价档位抽装备：按补装估价体系，优先中成员日常会穿的武器和配件 ----
    EQUIP = (('MAIN_', 'MainHand'), ('2H_', 'MainHand'), ('OFF_', 'OffHand'), ('HEAD_', 'Head'), ('ARMOR_', 'Armor'), ('SHOES_', 'Shoes'), ('CAPEITEM_', 'Cape'))
    TYPE = re.compile(r'T([4-8])_(.+?)(?:@([0-4]))?')

    def _has(self, table):
        return bool(self.db.execute('SELECT 1 FROM sqlite_master WHERE name=?', (table,)).fetchone())

    def price_book(self):
        """{装备编号: 估价(最小单位)}：补装的行情表，再用补装里手动填的估价覆盖。缓存 5 分钟(抽装备是少数签，不用每次重算)。"""
        at, book = self._book
        if time.time() - at < 300 and book:
            return book
        book = {}
        if self._has('item_prices'):
            book.update({k: v for k, v in self.db.execute('SELECT type,price FROM item_prices WHERE price>0')})
        if self._has('item_price_manual'):
            book.update({k: v for k, v in self.db.execute('SELECT type,price FROM item_price_manual WHERE price>0')})
        if self._has('gear_claims'):
            for (raw,) in self.db.execute("SELECT data FROM gear_claims WHERE data LIKE '%price_manual%'"):
                try:
                    for i in json.loads(raw).get('items', []):
                        if i.get('price_manual') and i.get('price') and i.get('type'):
                            book[i['type']] = int(i['price'])
                except (ValueError, TypeError):
                    continue
        book = {k: v for k, v in book.items() if self.TYPE.fullmatch(k) and any(self.TYPE.fullmatch(k).group(2).startswith(prefix) for prefix, _ in self.EQUIP)}
        self._book = (time.time(), book)
        return book

    def preferences(self, member, name):
        """{基础编号(不含品阶附魔): 权重}，成员日常会穿的：战报里用过的武器(按出勤次数) + 以前补装申请里穿过的装备(按次数)。缓存 10 分钟。"""
        at, cached = self._prefs.get(member, (0, None))
        if cached is not None and time.time() - at < 600:
            return cached
        weights = {}
        try:      # 武器：战报出勤
            from guild_battles import GuildBattleStats
            row = self.db.execute('SELECT data FROM siphon_config WHERE id=1').fetchone() if self._has('siphon_config') else None
            guild = (json.loads(row[0]).get('guild') if row else '') or ''
            for w in GuildBattleStats(self.db, guild).report(name)['weapons']:
                base = str(w['id'])[3:] if str(w['id']).startswith('T8_') else ''
                if base and w.get('attendance'):
                    weights[base] = weights.get(base, 0) + int(w['attendance']) * 3      # 武器比配件更看重：权重 ×3
        except Exception:
            pass
        if self._has('gear_claims'):      # 配件(和武器)：以前补装申请里穿过的
            for (raw,) in self.db.execute("SELECT data FROM gear_claims WHERE member=? AND status IN ('approved','done') AND data NOT LIKE '%\"via\": \"raffle\"%'", (member,)):
                try:
                    for i in json.loads(raw).get('items', []):
                        m = self.TYPE.fullmatch(str(i.get('type') or ''))
                        if m:
                            weights[m.group(2)] = weights.get(m.group(2), 0) + 1
                except (ValueError, TypeError):
                    continue
        self._prefs[member] = (time.time(), weights)
        if len(self._prefs) > 300:
            self._prefs.pop(next(iter(self._prefs)))
        return weights

    PARTS = {'wear': ('HEAD_', 'ARMOR_', 'SHOES_'), 'weapon': ('MAIN_', '2H_'), 'armor': ('ARMOR_',), 'headshoes': ('HEAD_', 'SHOES_')}      # 档位的部位限制；空 = 不限
    PART_TEXT = {'': '', 'wear': '头盔/衣服/鞋子', 'weapon': '武器', 'armor': '防具', 'headshoes': '头盔/鞋子'}

    @staticmethod
    def _grade(grade):
        tier, _, ench = str(grade).partition('.')
        return int(tier), (int(ench) if ench else None)

    def grade_estimate(self, parts, grade):
        """估价簿里同品阶(同部位)的装备估价：(最低, 上限, 中位数)。上限取第 90 百分位(最贵的少数几件不算，挑装备时也不会挑比上限更贵的)；成本期望按中位数算，不让个别贵的拉高。没有返回 None。"""
        tier, ench = self._grade(grade)
        prices = []
        for item_type, price in self.price_book().items():
            m = self.TYPE.fullmatch(item_type)
            if int(m.group(1)) == tier and (ench is None or int(m.group(3) or 0) == ench) and (parts not in self.PARTS or m.group(2).startswith(self.PARTS[parts])):
                prices.append(price)
        if not prices:
            return None
        prices.sort()
        high = prices[-1] if len(prices) < 5 else prices[int(0.9 * (len(prices) - 1))]      # 太少(<5 种)就直接取最贵的；多了才去掉最贵的 10%
        return prices[0], high, prices[len(prices) // 2]

    def _pick_grade(self, member, name, parts, grade, hi=0):
        """品阶档：成员常用的武器/配件里(部位符合的)按权重挑一个基础款，拼成指定品阶(附魔)；常用的没有符合部位的，退到估价簿里同品阶的装备随机挑。"""
        tier, ench = self._grade(grade)
        book = self.price_book()
        prefix = self.PARTS.get(parts) or tuple(p for p, _ in self.EQUIP)
        favourites = [(base, w) for base, w in self.preferences(member, name).items() if base.startswith(prefix)]
        cheap = lambda item_type: not hi or not book.get(item_type) or book[item_type] <= hi      # 估价簿里知道价钱的，不挑比档位上限还贵的
        for _ in range(12 if favourites else 0):      # 常用的里按权重抽，抽到太贵的就重抽
            pick = secure_int(sum(w for _, w in favourites))
            base = next(b for b, w in favourites if (pick := pick - w) < 0)
            known = [int(self.TYPE.fullmatch(k).group(3) or 0) for k in book if self.TYPE.fullmatch(k).group(2) == base and int(self.TYPE.fullmatch(k).group(1)) == tier]
            level = ench if ench is not None else (known[secure_int(len(known))] if known else 0)
            item_type = 'T%d_%s%s' % (tier, base, '@%d' % level if level else '')
            if cheap(item_type):
                return item_type, book.get(item_type, 0), 'favourite'
        general = [k for k in book if int(self.TYPE.fullmatch(k).group(1)) == tier and (ench is None or int(self.TYPE.fullmatch(k).group(3) or 0) == ench) and self.TYPE.fullmatch(k).group(2).startswith(prefix) and cheap(k)]
        if not general:
            return None
        item_type = general[secure_int(len(general))]
        return item_type, book[item_type], 'general'

    def pick_gear(self, member, name, lo, hi, parts='', grade=''):
        """在估价区间 [lo,hi] 里挑一件装备：先在成员常穿的武器/配件里按权重挑(品阶附魔里估价落在区间内的)，
        没有就退到全公会都有估价的装备里挑，再没有就挑估价最接近区间的；估价簿完全是空的返回 None。"""
        if grade:
            found = self._pick_grade(member, name, parts, grade, hi)
            if not found:
                return None
            item_type, price, reason = found
        else:
            item_type, price, reason = self._pick_band(member, name, lo, hi, parts)
            if not item_type:
                return None
        m = self.TYPE.fullmatch(item_type)
        names = {}
        try:
            from gear_names import NAMES as names
        except Exception:
            pass
        return dict(type=item_type, tier=int(m.group(1)), ench=int(m.group(3) or 0), name='T%s.%s %s' % (m.group(1), m.group(3) or 0, names.get(m.group(2), m.group(2))), price=price, reason=reason)

    def _pick_band(self, member, name, lo, hi, parts=''):
        book = self.price_book()
        if parts in self.PARTS:
            book = {k: v for k, v in book.items() if self.TYPE.fullmatch(k).group(2).startswith(self.PARTS[parts])}
        if not book:
            return None, 0, ''
        by_base = {}
        for item_type, price in book.items():
            by_base.setdefault(self.TYPE.fullmatch(item_type).group(2), []).append((item_type, price))
        prefs = self.preferences(member, name)
        pool = [(base, [x for x in by_base.get(base, []) if lo <= x[1] <= hi], weight) for base, weight in prefs.items()]
        pool = [(base, hits, weight) for base, hits, weight in pool if hits]
        reason = 'favourite'
        if pool:
            pick = secure_int(sum(w for _, _, w in pool))
            base, hits, _ = next(x for x in pool if (pick := pick - x[2]) < 0)
            item_type, price = hits[secure_int(len(hits))]
        else:
            general = [x for x in book.items() if lo <= x[1] <= hi]
            reason = 'general'
            if not general:
                mid = (lo + hi) // 2
                general = [min(book.items(), key=lambda x: (abs(x[1] - mid), x[0]))]
                reason = 'nearest'
            item_type, price = general[secure_int(len(general))]
        return item_type, price, reason

    def _credit_siphon(self, name, amount, what, request, now):
        """给个人虹吸账户加一笔(和后台“调整”同样的流水，但不触发补缴提醒通知：撕签可能一次很多笔)。同一请求编号只记一次。"""
        if self.db.execute('SELECT 1 FROM siphon_batches WHERE request=?', (request,)).fetchone():
            return
        batch = uuid.uuid4().hex[:16]
        at = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(now + 8 * 3600))
        report = json.dumps(dict(inserted=1, raw=1, duplicates=0, net=amount, start=at, end=at))
        self.db.execute('INSERT INTO siphon_batches VALUES(?,?,?,?,?,?,?,?,?,?)', (batch, request, '抽奖奖励', now, '抽奖', 'active', '', '', None, report))
        self.db.execute('INSERT INTO siphon_entries VALUES(?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, batch, request, name, name.strip().casefold(), at, amount, '抽奖：' + what, '[]'))

    # ---- 奖品袋 ----
    def bag(self, member):
        s = self.settings()
        bottles = self.db.execute("SELECT COALESCE(SUM(qty),0) FROM raffle_awards WHERE member=? AND kind='potion' AND status='bag'", (member,)).fetchone()[0]
        return dict(potions=bottles, claim_at=s['potion_claim'])

    def claim_potions(self, member):
        """药水攒够门槛，整袋转成一条待发放。"""
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            rows = self.db.execute("SELECT id,qty FROM raffle_awards WHERE member=? AND kind='potion' AND status='bag'", (member,)).fetchall()
            total = sum(q for _, q in rows)
            need = self.settings()['potion_claim']
            if total < need:
                raise ValueError('药水攒够 %d 瓶才能申请领取，现在 %d 瓶。' % (need, total))
            claim = uuid.uuid4().hex
            now = time.time()
            self.db.executemany("UPDATE raffle_awards SET status='claimed',operator=? WHERE id=?", [(claim, i) for i, _ in rows])
            img = self.db.execute("SELECT img FROM raffle_awards WHERE id=?", (rows[0][0],)).fetchone()[0]
            self.db.execute('INSERT INTO raffle_awards(id,member,source,name,kind,qty,value,status,created,done_at,operator,img) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', (claim, member, 'potion-claim', '巨化药水', 'potion', total, 0, 'pending', now, None, '', img))
        return dict(bottles=total)

    def my_awards(self, member, limit=30):
        keys = ('id', 'name', 'kind', 'qty', 'status', 'created', 'done_at', 'img')
        gear = self._has('gear_claims')
        sql = ("SELECT a.id,a.name,a.kind,a.qty,CASE WHEN a.kind='gear' THEN CASE c.status WHEN 'done' THEN 'done' ELSE 'pending' END ELSE a.status END,a.created,"
               "CASE WHEN a.kind='gear' THEN c.done ELSE a.done_at END,a.img FROM raffle_awards a LEFT JOIN gear_claims c ON c.id=a.ref WHERE a.member=? AND a.status IN ('pending','done','claim') ORDER BY a.created DESC LIMIT ?") if gear else \
              ("SELECT id,name,kind,qty,CASE WHEN status='claim' THEN 'pending' ELSE status END,created,done_at,img FROM raffle_awards WHERE member=? AND status IN ('pending','done','claim') ORDER BY created DESC LIMIT ?")
        return [dict(zip(keys, r)) for r in self.db.execute(sql, (member, limit))]

    # ---- 发放 ----
    def awards(self, status='pending', limit=200):
        keys = ('id', 'member', 'who', 'source', 'name', 'kind', 'qty', 'value', 'status', 'created', 'done_at', 'operator')
        rows = self.db.execute("SELECT a.id,a.member,r.name,a.source,a.name,a.kind,a.qty,a.value,a.status,a.created,a.done_at,a.operator FROM raffle_awards a JOIN roster r ON r.id=a.member WHERE a.status=? ORDER BY a.created DESC LIMIT ?", (status, limit)).fetchall()
        return [dict(zip(keys, r)) for r in rows]

    def deliver(self, award_id, done, operator):
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        before, after = ('pending', 'done') if done else ('done', 'pending')
        with self.db:
            if not self.db.execute('UPDATE raffle_awards SET status=?,done_at=?,operator=? WHERE id=? AND status=? AND kind<>\'siphon\'', (after, time.time() if done else None, operator, str(award_id), before)).rowcount:
                raise ValueError('这条奖品状态已经变化，请刷新。')

    # ---- 常驻概率池：没有箱子，每次撕签按固定概率表抽。大奖有周限量，奖品总值有周/日预算(用完只出参与奖)，
    #      连续没出装备到保底次数，下一次必出最低档装备。券按自然月有效；周一 0 点限量和预算重置。 ----
    def _pool_prizes(self, pool_id):
        keys = ('key', 'tier', 'name', 'kind', 'weight', 'week_limit', 'parts', 'grade', 'lo', 'hi', 'value', 'img')
        return [dict(zip(keys, r)) for r in self.db.execute('SELECT key,tier,name,kind,weight,week_limit,parts,grade,lo,hi,value,img FROM raffle_pool_prizes WHERE pool=? ORDER BY value DESC,key', (pool_id,))]

    def save_pool(self, data, operator):
        """新建或修改草稿池。prizes=[{tier,name,kind('gear'|'item'),weight(万分比 1~9999),week_limit,parts,grade,lo,hi,value,img}]；剩下的概率就是参与奖(虹吸 part_lo~part_hi 点)。"""
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        name = str(data.get('name') or '').strip()
        if not 1 <= len(name) <= 40:
            raise ValueError('奖池名称请填 1~40 个字。')
        price = self._int(data.get('price'), 1, 10 ** 10, '每次撕签的价格')
        week_budget = self._int(data.get('week_budget', 0), 0, 10 ** 13, '每周奖品总值预算(0=不限)')
        day_budget = self._int(data.get('day_budget', 0), 0, 10 ** 13, '每天奖品总值预算(0=不限)')
        pity = self._int(data.get('pity', 0), 0, 200, '保底次数(0=不保底)')
        part_lo = self._int(data.get('part_lo', 3), 1, 10 ** 6, '参与奖虹吸最少点数')
        part_hi = self._int(data.get('part_hi', part_lo), part_lo, 10 ** 6, '参与奖虹吸最多点数(不能比最少小)')
        prizes = data.get('prizes')
        if not isinstance(prizes, list) or not 1 <= len(prizes) <= 15:
            raise ValueError('请配置 1~15 个奖项。')
        rows = []
        for p in prizes:
            pname = str(p.get('name') or '').strip()
            if not 1 <= len(pname) <= 30:
                raise ValueError('奖项备注名请填 1~30 个字。')
            kind = p.get('kind')
            if kind not in ('gear', 'item'):
                raise ValueError('奖项类型只能是“品阶/估价档装备”或“固定奖品”。')
            tier = str(p.get('tier') or '')
            if tier and (tier not in TIERS or tier == '参与奖'):
                raise ValueError('奖级只能是：特等奖、一等奖、二等奖、三等奖、四等奖、五等奖。')
            weight = self._int(p.get('weight'), 1, 9999, '奖项「%s」的中奖概率' % pname)
            limit = self._int(p.get('week_limit', 0), 0, 1000, '奖项「%s」的每周限量(0=不限)' % pname)
            parts, grade, lo, hi, value, img = str(p.get('parts') or ''), '', 0, 0, 0, str(p.get('img') or '').strip()
            if parts == 'all':
                parts = ''
            if kind == 'gear':
                if parts not in ('', 'wear', 'weapon', 'armor', 'headshoes'):
                    raise ValueError('装备部位只能是：不限、头盔衣服鞋子、武器、防具、头盔鞋子。')
                grade = str(p.get('grade') or '').strip()
                if grade and not re.fullmatch(r'[4-8](\.[0-4])?', grade):
                    raise ValueError('品阶请写成 8.3(8 阶 .3 附魔)或 8(8 阶不限附魔)。')
                if grade and not p.get('lo'):
                    est = self.grade_estimate(parts, grade)
                    if not est:
                        raise ValueError('估价簿里没有 T%s 的%s装备估价，算不出成本；请手动填估价下限和上限。' % (grade, self.PART_TEXT.get(parts, '')))
                    lo, hi, value = est
                else:
                    lo = self._int(p.get('lo'), 1, 10 ** 12, '估价下限')
                    hi = self._int(p.get('hi'), lo, 10 ** 12, '估价上限(不能低于下限)')
                    value = (lo + hi) // 2
            else:
                parts, value = '', self._int(p.get('value'), 0, 10 ** 12, '奖项「%s」的价值' % pname)
                if img and not IMG.fullmatch(img):
                    raise ValueError('图标编号只能是英文、数字、下划线和 @。')
            rows.append(dict(tier=tier, name=pname, kind=kind, weight=weight, week_limit=limit, parts=parts, grade=grade, lo=lo, hi=hi, value=value, img=img))
        if sum(r['weight'] for r in rows) > 9900:
            raise ValueError('所有奖项的概率加起来不能超过 99%，剩下的才是参与奖(虹吸)。')
        for label, cap in (('每周', week_budget), ('每天', day_budget)):
            big = [r['name'] for r in rows if cap and r['value'] > cap]
            if big:
                raise ValueError('%s奖品总值预算 %s 比奖项「%s」的价值还低，它永远抽不出来；请提高预算。' % (label, money(cap), big[0]))
        rows.sort(key=lambda r: (-r['value'], r['name']))
        auto = [x for x in TIERS if x not in ('参与奖',)][(1 if self.settings()['big_on'] else 0):]      # 没写奖级的按价值从高到低排：大象开着从一等奖排起
        used, last, letters = iter(auto), auto[-1], iter(LETTERS)
        try:
            for r in rows:
                r['tier'] = r['tier'] or next(used, last)
                r['key'] = next(letters)
        except StopIteration:
            raise ValueError('奖项最多 %d 个。' % len(LETTERS)) from None
        pool_id = str(data.get('id') or '')
        with self.db:
            if pool_id:
                old = self.db.execute('SELECT status FROM raffle_pools WHERE id=?', (pool_id,)).fetchone()
                if not old:
                    raise ValueError('找不到这个奖池。')
                if old[0] != 'draft':
                    raise ValueError('只有草稿奖池可以修改；开放中的要改概率，请新建一个再切换(这样每个池的记录是干净的)。')
                self.db.execute('UPDATE raffle_pools SET name=?,price=?,week_budget=?,day_budget=?,pity=?,part_lo=?,part_hi=? WHERE id=?', (name, price, week_budget, day_budget, pity, part_lo, part_hi, pool_id))
                self.db.execute('DELETE FROM raffle_pool_prizes WHERE pool=?', (pool_id,))
            else:
                pool_id = uuid.uuid4().hex[:12]
                self.db.execute('INSERT INTO raffle_pools(id,name,price,status,week_budget,day_budget,pity,part_lo,part_hi,created,created_by) VALUES(?,?,?,?,?,?,?,?,?,?,?)', (pool_id, name, price, 'draft', week_budget, day_budget, pity, part_lo, part_hi, time.time(), operator))
            self.db.executemany('INSERT INTO raffle_pool_prizes(pool,key,tier,name,kind,weight,week_limit,parts,grade,lo,hi,value,img) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)', [(pool_id, r['key'], r['tier'], r['name'], r['kind'], r['weight'], r['week_limit'], r['parts'], r['grade'], r['lo'], r['hi'], r['value'], r['img']) for r in rows])
        return pool_id

    def pool_action(self, pool_id, action):
        with self.db:
            row = self.db.execute('SELECT status FROM raffle_pools WHERE id=?', (pool_id,)).fetchone()
            if not row:
                raise ValueError('找不到这个奖池。')
            if action == 'open':
                if row[0] != 'draft':
                    raise ValueError('这个奖池已经开放过了。')
                self.db.execute("UPDATE raffle_pools SET status=? WHERE id=?", ('open', pool_id))
            elif action == 'close':
                if row[0] != 'open':
                    raise ValueError('只能关闭开放中的奖池。')
                self.db.execute("UPDATE raffle_pools SET status=? WHERE id=?", ('closed', pool_id))
            elif action == 'delete':
                if row[0] == 'open' or self.db.execute('SELECT 1 FROM raffle_pool_log WHERE pool=?', (pool_id,)).fetchone():
                    raise ValueError('已经有人抽过的奖池不能删除；开放中的请先关闭。')
                self.db.execute('DELETE FROM raffle_pool_prizes WHERE pool=?', (pool_id,))
                self.db.execute('DELETE FROM raffle_pools WHERE id=?', (pool_id,))
            else:
                raise ValueError('不认识的操作。')

    def _pool_week(self, pool_id, now):
        week, day = self._stamp(now, 'week'), self._stamp(now, 'day')
        spent_week = self.db.execute('SELECT COALESCE(SUM(value),0) FROM raffle_pool_log WHERE pool=? AND at>=?', (pool_id, week)).fetchone()[0]
        spent_day = self.db.execute('SELECT COALESCE(SUM(value),0) FROM raffle_pool_log WHERE pool=? AND at>=?', (pool_id, day)).fetchone()[0]
        used = dict(self.db.execute('SELECT key,COUNT(*) FROM raffle_pool_log WHERE pool=? AND at>=? AND key<>? GROUP BY key', (pool_id, week, 'P')).fetchall())
        return week, spent_week, spent_day, used

    def pools(self, admin=False, statuses=('draft', 'open', 'closed'), now=None):
        now = time.time() if now is None else now
        out = []
        for row in self.db.execute('SELECT id,name,price,status,week_budget,day_budget,pity,part_lo,part_hi,created FROM raffle_pools WHERE status IN (%s) ORDER BY created DESC' % ','.join('?' * len(statuses)), statuses).fetchall():
            pool = dict(zip(('id', 'name', 'price', 'status', 'week_budget', 'day_budget', 'pity', 'part_lo', 'part_hi', 'created'), row))
            pool['prizes'] = self._pool_prizes(pool['id'])
            sv = self.settings()['siphon_value']
            share = 10000 - sum(p['weight'] for p in pool['prizes'])
            part_value = int((pool['part_lo'] + pool['part_hi']) / 2 * sv)
            ev = sum(p['weight'] * p['value'] for p in pool['prizes']) / 10000 + share / 10000 * part_value
            pool.update(part_share=share, part_value=part_value, ev=int(ev), hit=sum(p['weight'] for p in pool['prizes']), rtp=ev / pool['price'] if pool['price'] else 0)
            if admin:
                week, spent_week, spent_day, used = self._pool_week(pool['id'], now)
                draws, paid = self.db.execute('SELECT COUNT(*),COALESCE(SUM(paid),0) FROM raffle_pool_log WHERE pool=? AND at>=?', (pool['id'], week)).fetchone()
                for p in pool['prizes']:
                    p['used'] = used.get(p['key'], 0)
                pool['week'] = dict(start=week, draws=draws, paid=paid, spent=spent_week, spent_day=spent_day, recovered=paid * pool['price'])
            out.append(pool)
        return out

    def pool_view(self, member, now=None):
        """成员页：第一个开放的概率池。概率公开；有周限量的奖项只显示“本周还有/已发完”，不透露剩余张数；保底进度。"""
        now = time.time() if now is None else now
        rows = self.pools(statuses=('open',), now=now)
        if not rows:
            return None
        pool = rows[0]
        week, spent_week, spent_day, used = self._pool_week(pool['id'], now)
        streak = (self.db.execute('SELECT streak FROM raffle_pool_pity WHERE member=?', (member,)).fetchone() or (0,))[0]
        for p in pool['prizes']:
            p['available'] = not ((p['week_limit'] and used.get(p['key'], 0) >= p['week_limit']) or (pool['week_budget'] and spent_week + p['value'] > pool['week_budget']) or (pool['day_budget'] and spent_day + p['value'] > pool['day_budget']))
            p['pct'] = p['weight'] / 100
            for hidden in ('week_limit',):
                p[hidden] = bool(p[hidden])
        for hidden in ('week_budget', 'day_budget', 'ev', 'rtp', 'part_value'):
            pool.pop(hidden, None)
        pool.update(streak=streak, pity_left=max(0, pool['pity'] - streak) if pool['pity'] else 0, week_ends=week + 7 * 86400, part_pct=pool['part_share'] / 100)
        return pool

    def pool_feed(self, limit=30):
        rows = self.db.execute('SELECT l.at,r.name,l.tier,l.key,l.kind,l.name FROM raffle_pool_log l JOIN roster r ON r.id=l.member ORDER BY l.at DESC,l.rowid DESC LIMIT ?', (limit,)).fetchall()
        return [dict(at=a, who=b, tier=c, key=d, kind=e, name=f) for a, b, c, d, e, f in rows]

    def _pool_roll(self, prizes, streak, pity):
        r, acc = secure_int(10000), 0
        for p in prizes:
            acc += p['weight']
            if r < acc:
                return p, False
        if pity and streak + 1 >= pity:      # 连续没出装备到保底次数：这一次必出最低档装备(被限量/预算挡住就不保，下次继续)
            return min(prizes, key=lambda p: (p['value'], p['key'])), True
        return None, False

    def draw_pool(self, member, pool_id, count):
        if type(count) is not int or not 1 <= count <= MAX_PER_DRAW:
            raise ValueError('一次最多抽 %d 次。' % MAX_PER_DRAW)
        big_ok = False
        if self.settings()['big_on']:
            who = self.db.execute('SELECT name FROM roster WHERE id=? AND active=1', (member,)).fetchone()
            big_ok = bool(who) and self.big_eligible(member, who[0])
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            pool = self.db.execute('SELECT name,price,week_budget,day_budget,pity,part_lo,part_hi FROM raffle_pools WHERE id=? AND status=?', (str(pool_id), 'open')).fetchone()
            if not pool:
                raise ValueError('这个奖池没有开放。')
            pname, price, week_budget, day_budget, pity, part_lo, part_hi = pool
            who = self.db.execute('SELECT name FROM roster WHERE id=? AND active=1', (member,)).fetchone()
            if not who:
                raise ValueError('只有在会成员可以抽奖。')
            now = time.time()
            settled = self._big_settle(now)
            free = min(count, self.balance(member, now))
            paid = count - free
            cost = paid * price
            coin = self.db.execute('SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind="coin"', (member,)).fetchone()[0] - held_coin(self.db, member)
            if cost > coin:
                raise ValueError(_T('⟦coin⟧不够：这次要 %s，你现有 %s。') % (money(cost), money(coin)))
            prizes = self._pool_prizes(str(pool_id))
            week, spent_week, spent_day, used = self._pool_week(str(pool_id), now)
            streak = (self.db.execute('SELECT streak FROM raffle_pool_pity WHERE member=?', (member,)).fetchone() or (0,))[0]
            sv = self.settings()['siphon_value']
            journal = uuid.uuid4().hex
            results = []
            for i in range(count):
                is_free = i < free
                if is_free:
                    self.db.execute('INSERT INTO raffle_ticket_ledger VALUES(?,?,?,?,?,?,?)', (uuid.uuid4().hex, member, -1, '抽奖 · %s' % pname, '抽奖', 'raffle-pool-%s-%d' % (journal, i), now))
                chosen, forced = self._pool_roll(prizes, streak, pity)
                if chosen and ((chosen['week_limit'] and used.get(chosen['key'], 0) >= chosen['week_limit'])
                               or (week_budget and spent_week + chosen['value'] > week_budget) or (day_budget and spent_day + chosen['value'] > day_budget)):
                    chosen, forced = None, False      # 限量发完或预算熔断：这一抽只出参与奖
                log_id = uuid.uuid4().hex
                source = 'pool:%s#%s' % (pool_id, log_id[:10])
                award = dict(name='', kind='siphon', qty=0, value=0, status='done', img='', ref='', operator='系统自动', done=now)
                item = None
                if chosen is None:
                    amount = part_lo + secure_int(part_hi - part_lo + 1)
                    self._credit_siphon(who[0], amount, '%s 抽奖' % pname, 'raffle-pool-siphon-%s' % log_id, now)
                    key, tier, kind, value = 'P', '参与奖', 'siphon', amount * sv
                    shown = '虹吸 +%d' % amount
                    award.update(name='参与奖 虹吸', qty=amount, value=value)
                    img = ''
                else:
                    key, tier, kind, value, img = chosen['key'], chosen['tier'], chosen['kind'], chosen['value'], chosen['img']
                    shown = chosen['name']
                    if chosen['kind'] == 'gear':
                        pick = self.pick_gear(member, who[0], chosen['lo'], chosen['hi'], chosen['parts'], chosen['grade'])
                        if pick and self.gear:
                            pick['price'] = pick['price'] or chosen['value']
                            claim = self.gear.raffle_claim(member, who[0], pick['type'], '%s#%s' % (pool_id, log_id[:10]), pick['price'])
                            item, shown, img, value = pick, pick['name'], pick['type'], pick['price']
                            award.update(name=pick['name'], kind='gear', qty=1, value=value, status='claim', img=pick['type'], ref=claim, operator='补装系统', done=None)
                        else:
                            what = ('T%s %s' % (chosen['grade'], self.PART_TEXT.get(chosen['parts'], '装备'))) if chosen['grade'] else '估价 %s–%s 装备' % (money(chosen['lo']), money(chosen['hi']))
                            shown = '%s(请管理员挑选)' % what
                            award.update(name=shown, kind='item', qty=1, value=value, status='pending', operator='', done=None)
                    else:
                        award.update(name=chosen['name'], kind='item', qty=1, value=value, status='pending', img=img, operator='', done=None)
                    used[key] = used.get(key, 0) + 1
                spent_week += value
                spent_day += value
                streak = streak + 1 if chosen is None else 0
                self.db.execute('INSERT INTO raffle_pool_log(id,pool,member,at,key,tier,kind,value,paid,forced,name) VALUES(?,?,?,?,?,?,?,?,?,?,?)', (log_id, str(pool_id), member, now, key, tier, kind, value, 0 if is_free else 1, 1 if forced else 0, shown))
                self.db.execute('INSERT INTO raffle_awards(id,member,source,name,kind,qty,value,status,created,done_at,operator,img,ref) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, member, source, award['name'], award['kind'], award['qty'], award['value'], award['status'], now, award['done'], award['operator'], award['img'] if award['kind'] != 'siphon' else '', award['ref']))
                results.append(dict(no=i + 1, key=key, tier=tier, name=shown, kind=kind, energy=award['qty'] if kind == 'siphon' else 0, value=value, img=img, free=is_free, item=item, forced=forced))
            self.db.execute('INSERT OR REPLACE INTO raffle_pool_pity VALUES(?,?)', (member, streak))
            if cost:
                self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)', (journal, member, 'coin', -cost, '抽奖 · %s（%d次）' % (pname, paid), '抽奖', now, None, 'raffle-pool-%s' % journal))
            self._big_add(member, count if self.settings()['big_count'] == 'all' else paid, cost, now, big_ok)
            big = settled if settled and settled['member'] == member else None
        return dict(results=results, used_tickets=free, spent=cost, big=dict(big, mine=True) if big else None, tickets=self.balance(member), coin=coin - cost,
                    streak=streak, pity_left=max(0, pity - streak) if pity else 0)

    # ---- 页面数据 ----
    def member_state(self, member):
        try:
            self.settle_big()
        except Exception:      # 到期检查失败不影响看页面
            pass
        coin = self.db.execute('SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind="coin"', (member,)).fetchone()[0] - held_coin(self.db, member)
        boxes = self.boxes(statuses=('open',), limit=6)
        for box in boxes:
            box['wall'] = self.wall(box['id'])
            box['mine'] = self.db.execute('SELECT COUNT(*) FROM raffle_tickets WHERE box=? AND member=?', (box['id'], member)).fetchone()[0]
        big = self.big(member)
        who = self.db.execute('SELECT name FROM roster WHERE id=?', (member,)).fetchone()
        big['eligible'] = bool(big['on'] and who and self.big_eligible(member, who[0]))
        now = time.time()
        month_end = self._stamp(self._stamp(now, 'month') + 40 * 86400, 'month')      # 下个月 1 号 0 点：券到这时作废
        return dict(tickets=self.balance(member), tickets_expire=month_end, coin=coin, boxes=boxes, pool=self.pool_view(member, now), big=big, bag=self.bag(member), awards=self.my_awards(member), feed=self.feed(), pool_feed=self.pool_feed(30), max_per_draw=MAX_PER_DRAW)

    def admin_state(self):
        try:
            self.settle_big()
        except Exception:
            pass
        awards = self.awards('pending')
        return dict(settings=self.settings(), boxes=self.boxes(admin=True), big=self.big(), awards=awards, done=self.awards('done', 30),
                    ticket_total=self.db.execute('SELECT COALESCE(SUM(amount),0) FROM raffle_ticket_ledger WHERE created>=?', (self._stamp(time.time(), 'month'),)).fetchone()[0], feed=self.feed(20),
                    pools=self.pools(admin=True), pool_feed=self.pool_feed(20))
