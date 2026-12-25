"""盲盒：一期一期上架(默认 20 个)，成员用公会币买盲盒，每个盲盒里就是一份公会 loot。金额一律整数(1m = 1,000,000)。

- 一期(series)：管理员配好奖品(名称、稀有度、数量、价值、图片)，数量加起来就是这一期盲盒总数。开放时把整期洗牌存进库(安全随机)，
  成员自己挑编号开盒；整期总数公开，每个奖品有几份不公开；卖完这一期就结束，所以最后一定恰好开完全部奖品，不是纯概率。
- 每人每期限购 1 个，不允许多买。开出的奖品直接进“待发放”，管理员在游戏里发完点“已发放”。
- 没卖完之前，别人开出了什么、是谁开的一律不公开(自己开的自己知道)；卖完才一起公布。
- 买盲盒只写**一条** coin 流水(成员只收到一条余额变动通知)，整个购买是一个事务；coin 直接销毁，不退。
- 图鉴、集卡兑换功能先不上线：exchange/decompose 保留接口但不开放。
"""
import brand
from brand import T as _T
import re
import secrets
import time
import uuid

from auction import held_coin, image_bytes, money, M

SCHEMA = (
    'CREATE TABLE IF NOT EXISTS bb_series (id TEXT PRIMARY KEY,name TEXT NOT NULL,note TEXT NOT NULL DEFAULT "",price INTEGER NOT NULL,per_limit INTEGER NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,created_by TEXT NOT NULL,opened REAL,'
    'dup_n INTEGER NOT NULL DEFAULT 0,dup_r INTEGER NOT NULL DEFAULT 0,dup_s INTEGER NOT NULL DEFAULT 0)',
    'CREATE TABLE IF NOT EXISTS bb_cards (series TEXT NOT NULL,key TEXT NOT NULL,name TEXT NOT NULL,rarity TEXT NOT NULL,count INTEGER NOT NULL,img TEXT NOT NULL DEFAULT "",value INTEGER NOT NULL DEFAULT 0,note TEXT NOT NULL DEFAULT "",PRIMARY KEY(series,key))',
    'CREATE TABLE IF NOT EXISTS bb_slots (series TEXT NOT NULL,no INTEGER NOT NULL,card TEXT NOT NULL,member TEXT NOT NULL DEFAULT "",at REAL,PRIMARY KEY(series,no))',
    'CREATE TABLE IF NOT EXISTS bb_owned (member TEXT NOT NULL,series TEXT NOT NULL,card TEXT NOT NULL,qty INTEGER NOT NULL,PRIMARY KEY(member,series,card))',
    'CREATE TABLE IF NOT EXISTS bb_prizes (id TEXT PRIMARY KEY,series TEXT NOT NULL,name TEXT NOT NULL,value INTEGER NOT NULL,need TEXT NOT NULL,stock INTEGER NOT NULL,left INTEGER NOT NULL,note TEXT NOT NULL DEFAULT "")',
    'CREATE TABLE IF NOT EXISTS bb_images (id TEXT PRIMARY KEY,prize TEXT NOT NULL,mime TEXT NOT NULL,data BLOB NOT NULL,pos INTEGER NOT NULL)',
    'CREATE TABLE IF NOT EXISTS bb_exchanges (id TEXT PRIMARY KEY,prize TEXT NOT NULL,member TEXT NOT NULL,at REAL NOT NULL,delivered INTEGER NOT NULL DEFAULT 0,operator TEXT NOT NULL DEFAULT "",done_at REAL)',
    'CREATE TABLE IF NOT EXISTS bb_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS bb_log (id TEXT PRIMARY KEY,series TEXT NOT NULL,member TEXT NOT NULL,at REAL NOT NULL,card TEXT NOT NULL,rarity TEXT NOT NULL,name TEXT NOT NULL)',
)
RARITY = dict(N='普通', R='稀有', S='大奖')
LETTERS = 'abcdefghijklmnopqrstuvwxyz'
PER_LIMIT = 1
MAX_CARDS = 24
MAX_TOTAL = 200
MAX_IMAGES = 3
STATUS = dict(draft='草稿', open='售卖中', ended='已卖完', closed='已收起')


def shuffled(items):
    items = list(items)
    for i in range(len(items) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        items[i], items[j] = items[j], items[i]
    return items


class BlindBox:
    def __init__(self, accounts, raffle=None):
        self.accounts = accounts
        self.db = accounts.db
        self.raffle = raffle
        for sql in SCHEMA:
            self.db.execute(sql)
        have = [r[1] for r in self.db.execute('PRAGMA table_info(bb_cards)')]
        for column, ddl in (('value', 'INTEGER NOT NULL DEFAULT 0'), ('note', 'TEXT NOT NULL DEFAULT ""')):
            if column not in have:
                self.db.execute('ALTER TABLE bb_cards ADD COLUMN %s %s' % (column, ddl))

    @staticmethod
    def _int(value, low, high, label):
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError('%s请填整数。' % label) from None
        if not low <= number <= high:
            raise ValueError('%s要在 %s 到 %s 之间。' % (label, low, high))
        return number

    def _limit(self):
        """每人每期限购个数：正式环境永远是 1。只有手工往 bb_settings 写了 test_per_limit(只在测试库里写，后台没有入口)才会放开，方便一个测试账号开完整期。"""
        row = self.db.execute("SELECT value FROM bb_settings WHERE key='test_per_limit'").fetchone()
        try:
            return max(PER_LIMIT, min(int(row[0]), MAX_TOTAL)) if row else PER_LIMIT
        except (TypeError, ValueError):
            return PER_LIMIT

    def coin(self, member):
        return self.db.execute('SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind="coin"', (member,)).fetchone()[0]

    # ---- 管理员 ----
    def save_series(self, data, operator):
        """新建或修改草稿。cards=[{name,rarity N/R/S,count,value,note,img(可空,图标编号),images:[dataURL]}]；每一项就是盲盒里的一份奖品。"""
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        name = str(data.get('name') or '').strip()
        if not 1 <= len(name) <= 40:
            raise ValueError('这一期的名称请填 1~40 个字。')
        note = str(data.get('note') or '').strip()
        if len(note) > 200:
            raise ValueError('说明最多 200 个字。')
        price = self._int(data.get('price'), 1, 10 ** 10, '每个盲盒的价格')
        cards = data.get('cards')
        if not isinstance(cards, list) or not 2 <= len(cards) <= MAX_CARDS:
            raise ValueError('请配置 2~%d 种奖品。' % MAX_CARDS)
        rows, names = [], set()
        for i, c in enumerate(cards):
            cname = str(c.get('name') or '').strip()
            if not 1 <= len(cname) <= 30 or cname in names:
                raise ValueError('奖品名称要 1~30 个字且不能重复。')
            names.add(cname)
            rarity = c.get('rarity')
            if rarity not in RARITY:
                raise ValueError('奖品稀有度只能是 普通/稀有/大奖。')
            count = self._int(c.get('count'), 1, 200, '奖品「%s」的数量' % cname)
            value = self._int(c.get('value', 0), 0, 10 ** 13, '奖品「%s」的价值' % cname)
            img = str(c.get('img') or '').strip()
            if img and not re.fullmatch(r'[A-Za-z0-9_@]{3,60}', img):
                raise ValueError('图标编号只能是英文、数字、下划线和 @。')
            cnote = str(c.get('note') or '').strip()
            if len(cnote) > 120:
                raise ValueError('奖品说明最多 120 个字。')
            decoded = [image_bytes(x) for x in (c.get('images') or [])]
            if len(decoded) > MAX_IMAGES:
                raise ValueError('每个奖品最多 %d 张图片。' % MAX_IMAGES)
            rows.append(dict(key=LETTERS[i], name=cname, rarity=rarity, count=count, img=img, value=value, note=cnote, images=decoded))
        total = sum(r['count'] for r in rows)
        if total > MAX_TOTAL:
            raise ValueError('这一期盲盒总数最多 %d 个。' % MAX_TOTAL)
        series = str(data.get('id') or '')
        now = time.time()
        with self.db:
            if series:
                old = self.db.execute('SELECT status FROM bb_series WHERE id=?', (series,)).fetchone()
                if not old:
                    raise ValueError('找不到这一期。')
                if old[0] != 'draft':
                    raise ValueError('只有草稿可以修改；已经开放的奖品和数量不能再改。')
                self.db.execute('UPDATE bb_series SET name=?,note=?,price=?,per_limit=? WHERE id=?', (name, note, price, PER_LIMIT, series))
                self._clear(series)
            else:
                series = uuid.uuid4().hex[:12]
                self.db.execute('INSERT INTO bb_series(id,name,note,price,per_limit,status,created,created_by) VALUES(?,?,?,?,?,?,?,?)', (series, name, note, price, PER_LIMIT, 'draft', now, operator))
            for r in rows:
                self.db.execute('INSERT INTO bb_cards(series,key,name,rarity,count,img,value,note) VALUES(?,?,?,?,?,?,?,?)', (series, r['key'], r['name'], r['rarity'], r['count'], r['img'], r['value'], r['note']))
                prize = uuid.uuid4().hex[:12]
                self.db.execute('INSERT INTO bb_prizes VALUES(?,?,?,?,?,?,?,?)', (prize, series, r['name'], r['value'], r['key'], r['count'], r['count'], r['note']))
                for pos, (mime, raw) in enumerate(r['images']):
                    self.db.execute('INSERT INTO bb_images VALUES(?,?,?,?,?)', (uuid.uuid4().hex, prize, mime, raw, pos))
        return series

    def _clear(self, series):
        for (pid,) in self.db.execute('SELECT id FROM bb_prizes WHERE series=?', (series,)).fetchall():
            self.db.execute('DELETE FROM bb_images WHERE prize=?', (pid,))
        for table in ('bb_prizes', 'bb_slots', 'bb_cards'):
            self.db.execute('DELETE FROM %s WHERE series=?' % table, (series,))

    def action(self, series, action):
        with self.db:
            row = self.db.execute('SELECT status FROM bb_series WHERE id=?', (series,)).fetchone()
            if not row:
                raise ValueError('找不到这一期。')
            if action == 'open':
                if row[0] != 'draft':
                    raise ValueError('这一期已经开放过了。')
                cards = self.db.execute('SELECT key,count FROM bb_cards WHERE series=?', (series,)).fetchall()
                slots = shuffled(k for k, n in cards for _ in range(n))
                self.db.executemany('INSERT INTO bb_slots(series,no,card) VALUES(?,?,?)', [(series, i + 1, k) for i, k in enumerate(slots)])
                self.db.execute("UPDATE bb_series SET status='open',opened=? WHERE id=?", (time.time(), series))
            elif action == 'close':
                if row[0] != 'open':
                    raise ValueError('只能收起售卖中的这一期。')
                self.db.execute("UPDATE bb_series SET status='closed' WHERE id=?", (series,))
            elif action == 'delete':
                if row[0] not in ('draft', 'closed') or self.db.execute("SELECT 1 FROM bb_slots WHERE series=? AND member<>''", (series,)).fetchone():
                    raise ValueError('已经有人买过的不能删除。')
                self._clear(series)
                self.db.execute('DELETE FROM bb_series WHERE id=?', (series,))
            else:
                raise ValueError('不认识的操作。')

    def deliver(self, exchange_id, done, operator):
        operator = str(operator or '').strip()
        if not operator:
            raise ValueError('请填写经办人。')
        with self.db:
            if not self.db.execute('SELECT 1 FROM bb_exchanges WHERE id=?', (exchange_id,)).fetchone():
                raise ValueError('找不到这条记录。')
            self.db.execute('UPDATE bb_exchanges SET delivered=?,operator=?,done_at=? WHERE id=?', (1 if done else 0, operator if done else '', time.time() if done else None, exchange_id))

    # ---- 成员操作 ----
    def buy(self, member, series, count=None, now=None, numbers=None):
        """买 1 个盲盒。numbers=[编号]：成员自己挑的盒子(整期已洗牌，挑哪个都公平)；不传就拿下一个。每人每期只能买 1 个。"""
        now = time.time() if now is None else now
        if numbers is not None:
            if not isinstance(numbers, list) or len(numbers) != 1 or type(numbers[0]) is not int:
                raise ValueError('每人每期只能买 1 个盲盒。')
        elif count not in (None, 1):
            raise ValueError('每人每期只能买 1 个盲盒。')
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            who = self.db.execute('SELECT name FROM roster WHERE id=? AND active=1', (member,)).fetchone()
            if not who:
                raise ValueError('只有在会成员可以买盲盒。')
            row = self.db.execute('SELECT name,price,status FROM bb_series WHERE id=?', (str(series),)).fetchone()
            if not row or row[2] != 'open':
                raise ValueError('这一期没有在售卖。')
            name, price, _ = row
            limit = self._limit()
            if self.db.execute("SELECT COUNT(*) FROM bb_slots WHERE series=? AND member=?", (str(series), member)).fetchone()[0] >= limit:
                raise ValueError('每人每期只能买 %d 个，你已经买过了。' % limit)
            if numbers is not None:
                slot = self.db.execute("SELECT no,card FROM bb_slots WHERE series=? AND no=? AND member=''", (str(series), numbers[0])).fetchone()
                if not slot:
                    raise ValueError('这个盲盒刚被别人买走了，请重新选一个。')
            else:
                slot = self.db.execute("SELECT no,card FROM bb_slots WHERE series=? AND member='' ORDER BY no LIMIT 1", (str(series),)).fetchone()
                if not slot:
                    raise ValueError('这一期已经卖完了。')
            available = self.coin(member) - held_coin(self.db, member)
            if price > available:
                raise ValueError(_T('可用⟦coin⟧不够：这个盲盒要 %s，你现在可用 %s。') % (money(price), money(max(0, available))))
            no, card = slot
            cname, rarity, img, value, note = self.db.execute('SELECT name,rarity,img,value,note FROM bb_cards WHERE series=? AND key=?', (str(series), card)).fetchone()
            prize = self.db.execute('SELECT id FROM bb_prizes WHERE series=? AND need=?', (str(series), card)).fetchone()[0]
            images = [r[0] for r in self.db.execute('SELECT id FROM bb_images WHERE prize=? ORDER BY pos', (prize,))]
            self.db.execute('UPDATE bb_slots SET member=?,at=? WHERE series=? AND no=?', (member, now, str(series), no))
            self.db.execute('UPDATE bb_prizes SET left=left-1 WHERE id=?', (prize,))
            self.db.execute('INSERT INTO bb_exchanges(id,prize,member,at) VALUES(?,?,?,?)', (uuid.uuid4().hex[:12], prize, member, now))
            self.db.execute('INSERT INTO bb_log VALUES(?,?,?,?,?,?,?)', (uuid.uuid4().hex, str(series), member, now, card, rarity, cname))
            self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, member, 'coin', -price, '盲盒 · %s（%d号）' % (name, no), '盲盒', now, None, 'blindbox-%s' % uuid.uuid4().hex))
            left = self.db.execute("SELECT COUNT(*) FROM bb_slots WHERE series=? AND member=''", (str(series),)).fetchone()[0]
            if not left:
                self.db.execute("UPDATE bb_series SET status='ended' WHERE id=?", (str(series),))
        result = dict(no=no, card=card, name=cname, rarity=rarity, rarity_text=RARITY[rarity], img=img, value=value, note=note, images=images, new=True)
        return dict(results=[result], result=result, spent=price, left=left, coin=self.coin(member) - held_coin(self.db, member))

    def exchange(self, member, prize_id, now=None):
        raise ValueError('图鉴和集卡兑换暂未开放。')

    def decompose(self, member, series, card, qty, now=None):
        raise ValueError('图鉴和集卡兑换暂未开放。')

    def image(self, image_id):
        import base64
        row = self.db.execute('SELECT mime,data FROM bb_images WHERE id=?', (str(image_id),)).fetchone()
        if not row:
            raise ValueError('找不到这张图片。')
        return dict(data='data:%s;base64,%s' % (row[0], base64.b64encode(row[1]).decode('ascii')))

    # ---- 页面数据 ----
    def _images(self, series, key):
        return [r[0] for r in self.db.execute('SELECT i.id FROM bb_images i JOIN bb_prizes p ON p.id=i.prize WHERE p.series=? AND p.need=? ORDER BY i.pos', (series, key))]

    def reveal(self, sid):
        """卖完以后的开奖总览：谁开出了什么(大奖、稀有排前面)。没卖完返回 None。"""
        left = self.db.execute("SELECT COUNT(*) FROM bb_slots WHERE series=? AND member=''", (sid,)).fetchone()[0]
        total = self.db.execute('SELECT COUNT(*) FROM bb_slots WHERE series=?', (sid,)).fetchone()[0]
        if left or not total:
            return None
        order = dict(S=0, R=1, N=2)
        rows = [dict(who=who, name=name, rarity=rarity, rarity_text=RARITY[rarity], no=no) for no, who, name, rarity in self.db.execute(
            'SELECT s.no,r.name,c.name,c.rarity FROM bb_slots s JOIN bb_cards c ON c.series=s.series AND c.key=s.card JOIN roster r ON r.id=s.member WHERE s.series=?', (sid,))]
        rows.sort(key=lambda r: (order[r['rarity']], r['no']))
        return rows

    def member_state(self, member, now=None):
        coin = self.coin(member)
        held = held_coin(self.db, member)
        series_out = []
        for sid, name, note, price, status in self.db.execute("SELECT id,name,note,price,status FROM bb_series WHERE status IN ('open','ended','closed') ORDER BY opened DESC LIMIT 6").fetchall():
            size = self.db.execute('SELECT COUNT(*) FROM bb_slots WHERE series=?', (sid,)).fetchone()[0]
            sold = self.db.execute("SELECT COUNT(*) FROM bb_slots WHERE series=? AND member<>''", (sid,)).fetchone()[0]
            cards = {k: dict(key=k, name=n, rarity=r, rarity_text=RARITY[r], img=i, value=v, note=nt) for k, n, r, i, v, nt in self.db.execute('SELECT key,name,rarity,img,value,note FROM bb_cards WHERE series=?', (sid,))}
            end = size > 0 and sold == size      # 没卖完之前，谁开出了什么一律不公开(自己开的自己知道)；卖完才一起公布
            wall, mine_prize = [], None
            for no, card, owner, owner_name in self.db.execute("SELECT s.no,s.card,s.member,COALESCE(r.name,'') FROM bb_slots s LEFT JOIN roster r ON r.id=s.member WHERE s.series=? ORDER BY s.no", (sid,)).fetchall():
                c = cards[card]
                if owner == member:
                    mine_prize = dict(no=no, name=c['name'], rarity=c['rarity'], rarity_text=c['rarity_text'], img=c['img'], value=c['value'], note=c['note'], images=self._images(sid, card),
                                      delivered=bool(self.db.execute('SELECT e.delivered FROM bb_exchanges e JOIN bb_prizes p ON p.id=e.prize WHERE e.member=? AND p.series=? AND p.need=?', (member, sid, card)).fetchone()[0]))
                if owner and end:
                    wall.append(dict(no=no, sold=True, mine=owner == member, who=owner_name, name=c['name'], rarity=c['rarity'], rarity_text=c['rarity_text']))
                elif owner:
                    wall.append(dict(no=no, sold=True, mine=owner == member))
                else:
                    wall.append(dict(no=no, sold=False))
            showcase = [dict(name=c['name'], rarity=c['rarity'], rarity_text=c['rarity_text'], img=c['img'], note=c['note'], images=self._images(sid, k)) for k, c in sorted(cards.items(), key=lambda kv: ('SRN'.index(kv[1]['rarity']), kv[0]))]
            feed = [] if not end else [dict(who=w, name=cn, rarity=r, at=t) for w, cn, r, t in self.db.execute("SELECT r.name,l.name,l.rarity,l.at FROM bb_log l JOIN roster r ON r.id=l.member WHERE l.series=? AND l.rarity IN ('R','S') ORDER BY l.at DESC LIMIT 10", (sid,))]
            series_out.append(dict(id=sid, name=name, note=note, price=price, status=status, status_text=STATUS[status], size=size, sold=sold, mine=self.db.execute('SELECT COUNT(*) FROM bb_slots WHERE series=? AND member=?', (sid, member)).fetchone()[0], wall=wall, my_prize=mine_prize,
                                   showcase=showcase, reveal=self.reveal(sid), feed=feed, per_limit=self._limit()))
        mine = [dict(name=n, at=t, delivered=bool(d)) for n, t, d in self.db.execute('SELECT p.name,e.at,e.delivered FROM bb_exchanges e JOIN bb_prizes p ON p.id=e.prize WHERE e.member=? ORDER BY e.at DESC LIMIT 20', (member,))]
        return dict(coin=coin, held=held, available=max(0, coin - held), series=series_out, exchanges=mine, max_buy=1)

    def admin_state(self):
        out = []
        for sid, name, note, price, status, created in self.db.execute('SELECT id,name,note,price,status,created FROM bb_series ORDER BY created DESC LIMIT 30').fetchall():
            prizes = []
            for key, pname, rarity, count, img, value, pnote in self.db.execute('SELECT key,name,rarity,count,img,value,note FROM bb_cards WHERE series=? ORDER BY key', (sid,)).fetchall():
                left = self.db.execute('SELECT left FROM bb_prizes WHERE series=? AND need=?', (sid, key)).fetchone()[0]
                prizes.append(dict(key=key, name=pname, rarity=rarity, rarity_text=RARITY[rarity], count=count, left=left, img=img, value=value, note=pnote, images=self._images(sid, key)))
            size = sum(p['count'] for p in prizes)
            sold = self.db.execute("SELECT COUNT(*) FROM bb_slots WHERE series=? AND member<>''", (sid,)).fetchone()[0]
            cost = sum(p['count'] * p['value'] for p in prizes)
            out.append(dict(id=sid, name=name, note=note, price=price, per_limit=self._limit(), status=status, status_text=STATUS[status], created=created, size=size, sold=sold, prizes=prizes,
                            revenue=sold * price, full_revenue=size * price, full_cost=cost, margin=size * price - cost))
        waiting = [dict(id=i, who=w, prize=p, series=s, at=t, delivered=bool(d), operator=o, done_at=dt) for i, w, p, s, t, d, o, dt in self.db.execute(
            'SELECT e.id,r.name,p.name,s.name,e.at,e.delivered,e.operator,e.done_at FROM bb_exchanges e JOIN roster r ON r.id=e.member JOIN bb_prizes p ON p.id=e.prize JOIN bb_series s ON s.id=p.series ORDER BY e.delivered,e.at DESC LIMIT 80')]
        burned = self.db.execute("SELECT COALESCE(SUM(-amount),0) FROM journal WHERE kind='coin' AND request_id LIKE 'blindbox-%'").fetchone()[0]
        return dict(series=out, exchanges=waiting, burned=burned)
