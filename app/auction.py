"""拍卖：管理员手填物品，成员用公会币竞拍，成交的 coin 全部销毁。金额一律整数(1m = 1,000,000)，和公会币账本同一个数据库。

- 英式加价：每次出价至少比当前价高一个加价幅度；到点结束，最后 N 分钟(默认 120，即 2 小时)内有人出价就自动延时 N 分钟。
- 出价即冻结：只有当前最高出价者冻结 coin(冻结额 = 他的最高价)，被超过就自动解冻，不写流水；冻结的 coin 不能再出价别处、也不能拿去抽奖。
- 成交：到点后写**一条** coin 流水(-成交价)，成员只收到一条余额变动通知；物品进“待发放”，管理员在游戏里发完点“已发放”。
- 没人出价流拍；成交时赢家余额不够(管理员中途扣过)标记“失败”，管理员处理。
"""
import brand
from brand import T as _T
import base64
import re
import time
import uuid

M = 1000000
IMG = re.compile(r'[A-Za-z0-9_@]{3,60}')
SCHEMA = (
    'CREATE TABLE IF NOT EXISTS auctions (id TEXT PRIMARY KEY,name TEXT NOT NULL,img TEXT NOT NULL DEFAULT "",note TEXT NOT NULL DEFAULT "",start_price INTEGER NOT NULL,step INTEGER NOT NULL,'
    'status TEXT NOT NULL,ends REAL NOT NULL,extend INTEGER NOT NULL DEFAULT 300,created REAL NOT NULL,created_by TEXT NOT NULL,top_member TEXT NOT NULL DEFAULT "",top_bid INTEGER NOT NULL DEFAULT 0,'
    'bids INTEGER NOT NULL DEFAULT 0,final_price INTEGER NOT NULL DEFAULT 0,settled REAL,delivered INTEGER NOT NULL DEFAULT 0,deliver_op TEXT NOT NULL DEFAULT "",deliver_at REAL)',
    'CREATE TABLE IF NOT EXISTS auction_bids (id TEXT PRIMARY KEY,auction TEXT NOT NULL,member TEXT NOT NULL,amount INTEGER NOT NULL,at REAL NOT NULL,who TEXT NOT NULL DEFAULT "")',
    'CREATE INDEX IF NOT EXISTS auction_bids_auction ON auction_bids(auction,at)',
    'CREATE TABLE IF NOT EXISTS auction_images (id TEXT PRIMARY KEY,auction TEXT NOT NULL,mime TEXT NOT NULL,data BLOB NOT NULL,pos INTEGER NOT NULL,created REAL NOT NULL)',
    'CREATE INDEX IF NOT EXISTS auction_images_auction ON auction_images(auction,pos)',
)
MAX_IMAGE = 1_500_000      # 单张图片上限(字节)；网页端上传前会先压缩到 1280 像素
MAX_IMAGES = 6
STATUS = dict(open='竞拍中', sold='已成交', unsold='流拍', cancelled='已取消', failed='成交失败')


def held_coin(db, member):
    """这个成员现在被拍卖冻结的 coin(只有他当前领先的竞拍才冻结)。表还没建时算 0。"""
    try:
        return db.execute("SELECT COALESCE(SUM(top_bid),0) FROM auctions WHERE status='open' AND top_member=?", (member,)).fetchone()[0]
    except Exception:
        return 0


def image_bytes(url):
    """data:image/...;base64 -> (mime, 字节)。只收 JPG/PNG/WebP，校验文件头，限制大小。"""
    match = re.fullmatch(r'data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)', str(url or ''))
    if not match:
        raise ValueError('图片格式只支持 JPG、PNG、WebP。')
    try:
        raw = base64.b64decode(match.group(2), validate=True)
    except ValueError:
        raise ValueError('图片数据损坏，请重新选择。') from None
    if len(raw) > MAX_IMAGE:
        raise ValueError('单张图片不能超过 1.5MB，请换小一点的。')
    head_ok = {'jpeg': raw[:3] == b'\xff\xd8\xff', 'png': raw[:8] == b'\x89PNG\r\n\x1a\n', 'webp': raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'}[match.group(1)]
    if not head_ok:
        raise ValueError('这个文件不是有效的图片。')
    return 'image/' + match.group(1), raw


def money(value):
    return ('%.3f' % (value / M)).rstrip('0').rstrip('.') + 'm'


class Auction:
    def __init__(self, accounts):
        self.accounts = accounts
        self.db = accounts.db
        for sql in SCHEMA:
            self.db.execute(sql)
        if 'who' not in [r[1] for r in self.db.execute('PRAGMA table_info(auction_bids)')]:      # 旧库补列：每次出价记下当时的游戏名(实名留痕，成员改名也查得到)
            self.db.execute('ALTER TABLE auction_bids ADD COLUMN who TEXT NOT NULL DEFAULT ""')

    @staticmethod
    def _int(value, low, high, label):
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError('%s请填整数。' % label) from None
        if not low <= number <= high:
            raise ValueError('%s要在 %s 到 %s 之间。' % (label, low, high))
        return number

    def coin(self, member):
        return self.db.execute('SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind="coin"', (member,)).fetchone()[0]

    # ---- 管理员 ----
    def create(self, data, operator, now=None):
        now = time.time() if now is None else now
        operator = str(operator or '').strip()
        if not operator or len(operator) > 60:
            raise ValueError('请填写经办人。')
        name = str(data.get('name') or '').strip()
        if not 1 <= len(name) <= 40:
            raise ValueError('物品名称请填 1~40 个字。')
        note = str(data.get('note') or '').strip()
        if len(note) > 200:
            raise ValueError('说明最多 200 个字。')
        img = str(data.get('img') or '').strip()
        if img and not IMG.fullmatch(img):
            raise ValueError('图标编号只能是英文、数字、下划线和 @。')
        start = self._int(data.get('start_price'), 1, 10 ** 12, '起拍价')
        step = self._int(data.get('step'), 1, 10 ** 12, '加价幅度')
        minutes = self._int(data.get('minutes'), 1, 60 * 24 * 14, '拍卖时长(分钟)')
        extend = self._int(data.get('extend', 120), 0, 1440, '延时分钟数') * 60
        images = data.get('images') or []
        if not isinstance(images, list) or len(images) > MAX_IMAGES:
            raise ValueError('最多上传 %d 张图片。' % MAX_IMAGES)
        decoded = [image_bytes(x) for x in images]
        auction = uuid.uuid4().hex[:12]
        with self.db:
            self.db.execute('INSERT INTO auctions(id,name,img,note,start_price,step,status,ends,extend,created,created_by) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                            (auction, name, img, note, start, step, 'open', now + minutes * 60, extend, now, operator))
            self._save_images(auction, decoded, 0, now)
        return auction

    def _save_images(self, auction, decoded, start, now):
        for pos, (mime, raw) in enumerate(decoded, start):
            self.db.execute('INSERT INTO auction_images VALUES(?,?,?,?,?,?)', (uuid.uuid4().hex, auction, mime, raw, pos, now))

    def add_images(self, auction_id, images, now=None):
        decoded = [image_bytes(x) for x in (images or [])]
        if not decoded:
            raise ValueError('请先选择图片。')
        with self.db:
            row = self.db.execute('SELECT status FROM auctions WHERE id=?', (auction_id,)).fetchone()
            if not row:
                raise ValueError('找不到这场拍卖。')
            have = self.db.execute('SELECT COUNT(*) FROM auction_images WHERE auction=?', (auction_id,)).fetchone()[0]
            if have + len(decoded) > MAX_IMAGES:
                raise ValueError('每场拍卖最多 %d 张图片，现在已有 %d 张。' % (MAX_IMAGES, have))
            self._save_images(auction_id, decoded, have, time.time() if now is None else now)

    def remove_image(self, image_id):
        with self.db:
            self.db.execute('DELETE FROM auction_images WHERE id=?', (str(image_id),))

    def image(self, image_id):
        row = self.db.execute('SELECT mime,data FROM auction_images WHERE id=?', (str(image_id),)).fetchone()
        if not row:
            raise ValueError('找不到这张图片。')
        return dict(data='data:%s;base64,%s' % (row[0], base64.b64encode(row[1]).decode('ascii')))

    def cancel(self, auction_id, now=None):
        with self.db:
            row = self.db.execute('SELECT status FROM auctions WHERE id=?', (auction_id,)).fetchone()
            if not row:
                raise ValueError('找不到这场拍卖。')
            if row[0] != 'open':
                raise ValueError('只能取消竞拍中的拍卖。')
            self.db.execute("UPDATE auctions SET status='cancelled',settled=? WHERE id=?", (time.time() if now is None else now, auction_id))      # 冻结随状态改变自动解除

    def deliver(self, auction_id, done, operator):
        operator = str(operator or '').strip()
        if not operator:
            raise ValueError('请填写经办人。')
        with self.db:
            row = self.db.execute('SELECT status FROM auctions WHERE id=?', (auction_id,)).fetchone()
            if not row or row[0] != 'sold':
                raise ValueError('只有已成交的拍卖才能标记发放。')
            self.db.execute('UPDATE auctions SET delivered=?,deliver_op=?,deliver_at=? WHERE id=?', (1 if done else 0, operator if done else '', time.time() if done else None, auction_id))

    # ---- 出价与结算 ----
    def bid(self, member, auction_id, amount, now=None):
        now = time.time() if now is None else now
        amount = self._int(amount, 1, 10 ** 13, '出价')
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')
        with self.db:
            who = self.db.execute('SELECT name FROM roster WHERE id=? AND active=1', (member,)).fetchone()
            if not who:
                raise ValueError('只有在会成员可以竞拍。')
            row = self.db.execute('SELECT name,start_price,step,status,ends,extend,top_member,top_bid FROM auctions WHERE id=?', (str(auction_id),)).fetchone()
            if not row or row[3] != 'open':
                raise ValueError('这场拍卖已经结束或不存在。')
            name, start, step, _status, ends, extend, top_member, top_bid = row
            if now >= ends:
                raise ValueError('这场拍卖已经到点，正在结算。')
            least = start if not top_member else top_bid + step
            if amount < least:
                raise ValueError('出价太低：现在至少要出 %s。' % money(least))
            if top_member == member:
                raise ValueError('你已经是最高出价者了。')
            available = self.coin(member) - held_coin(self.db, member)
            if amount > available:
                raise ValueError(_T('可用⟦coin⟧不够：你要出 %s，现在可用 %s(被别的竞拍冻结的不算)。') % (money(amount), money(max(0, available))))
            new_end = max(ends, now + extend) if extend and ends - now < extend else ends
            self.db.execute('UPDATE auctions SET top_member=?,top_bid=?,bids=bids+1,ends=? WHERE id=?', (member, amount, new_end, str(auction_id)))
            self.db.execute('INSERT INTO auction_bids(id,auction,member,amount,at,who) VALUES(?,?,?,?,?,?)', (uuid.uuid4().hex, str(auction_id), member, amount, now, who[0]))
        return dict(price=amount, ends=new_end, extended=new_end != ends, available=available - amount)

    def settle_due(self, now=None):
        """到点的拍卖结算。可重复调用；每场拍卖只会结算一次。返回这次结算的场数。"""
        now = time.time() if now is None else now
        due = [r[0] for r in self.db.execute("SELECT id FROM auctions WHERE status='open' AND ends<=?", (now,)).fetchall()]
        done = 0
        for auction_id in due:
            if not self.db.in_transaction:
                self.db.execute('BEGIN IMMEDIATE')
            with self.db:
                row = self.db.execute("SELECT name,top_member,top_bid FROM auctions WHERE id=? AND status='open' AND ends<=?", (auction_id, now)).fetchone()
                if not row:
                    continue
                name, top_member, top_bid = row
                if not top_member:
                    self.db.execute("UPDATE auctions SET status='unsold',settled=? WHERE id=?", (now, auction_id))
                elif self.coin(top_member) < top_bid:
                    self.db.execute("UPDATE auctions SET status='failed',settled=? WHERE id=?", (now, auction_id))
                else:
                    self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, top_member, 'coin', -top_bid, '拍卖 · %s' % name, '拍卖', now, None, 'auction-%s' % auction_id))
                    self.db.execute("UPDATE auctions SET status='sold',final_price=?,settled=? WHERE id=?", (top_bid, now, auction_id))
                done += 1
        return done

    # ---- 页面数据 ----
    def _row(self, r, names, member=None):
        keys = ('id', 'name', 'img', 'note', 'start_price', 'step', 'status', 'ends', 'extend', 'created', 'created_by', 'top_member', 'top_bid', 'bids', 'final_price', 'settled', 'delivered', 'deliver_op', 'deliver_at')
        row = dict(zip(keys, r))
        row['top_name'] = names.get(row['top_member'], '')
        row['price'] = row['top_bid'] or row['start_price']
        row['least'] = row['start_price'] if not row['top_member'] else row['top_bid'] + row['step']
        row['mine'] = bool(member) and row['top_member'] == member
        row['status_text'] = STATUS.get(row['status'], row['status'])
        return row

    def _rows(self, where, args=(), member=None, limit=100):
        names = dict(self.db.execute('SELECT id,name FROM roster').fetchall())
        cols = 'id,name,img,note,start_price,step,status,ends,extend,created,created_by,top_member,top_bid,bids,final_price,settled,delivered,deliver_op,deliver_at'
        rows = [self._row(r, names, member) for r in self.db.execute('SELECT %s FROM auctions WHERE %s LIMIT ?' % (cols, where), tuple(args) + (limit,)).fetchall()]
        pics = {}
        if rows:
            for auction, image in self.db.execute('SELECT auction,id FROM auction_images WHERE auction IN (%s) ORDER BY pos' % ','.join('?' * len(rows)), [r['id'] for r in rows]).fetchall():
                pics.setdefault(auction, []).append(image)
        for r in rows:
            r['images'] = pics.get(r['id'], [])
        return rows

    def history(self, auction_id, limit=100):
        """这场拍卖的全部出价记录(新的在前)：时间、游戏名(实名，出价当时记下的)、金额。出价记录永远不删，取消和流拍的也保留。"""
        names = dict(self.db.execute('SELECT id,name FROM roster').fetchall())
        return [dict(who=w or names.get(m, ''), member=m, amount=a, at=t) for m, a, t, w in self.db.execute('SELECT member,amount,at,who FROM auction_bids WHERE auction=? ORDER BY at DESC,rowid DESC LIMIT ?', (auction_id, limit)).fetchall()]

    def member_state(self, member, now=None):
        self.settle_due(now)
        coin = self.coin(member)
        held = held_coin(self.db, member)
        live = self._rows("status='open' ORDER BY ends", (), member)
        recent = self._rows("status IN ('sold','unsold') ORDER BY settled DESC", (), member, 10)
        mine = [r for r in self._rows("status='sold' AND top_member=? ORDER BY settled DESC", (member,), member, 20)]
        for r in live + recent:
            r['history'] = [dict(who=h['who'], amount=h['amount'], at=h['at'], me=h['member'] == member) for h in self.history(r['id'], 10)]
        for r in live + recent + mine:
            r.pop('top_member', None)
            r.pop('created_by', None)
        return dict(coin=coin, held=held, available=max(0, coin - held), auctions=live, recent=recent, mine=mine, now=time.time() if now is None else now)

    def admin_state(self, now=None):
        self.settle_due(now)
        live = self._rows("status='open' ORDER BY ends")
        done = self._rows("status<>'open' ORDER BY created DESC", (), None, 60)
        burned = self.db.execute("SELECT COALESCE(SUM(final_price),0),COUNT(*) FROM auctions WHERE status='sold'").fetchone()
        for r in live + done:
            r['history'] = self.history(r['id'], 200)
        return dict(live=live, done=done, burned=burned[0], sold=burned[1], now=time.time() if now is None else now)
