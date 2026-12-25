"""网站抽奖（）：管理员在后台发一期抽奖，所有在册成员免费参加，到点自动开奖。规则照 KOOK 的 /抽奖：每人一次、截止前可以退出、每人最多中一个奖。

- 奖品分两种：coin = 公会币，开奖时自动进账本；item = 实物，进待发名单，管理员发完点“已发放”。
- 开奖用系统安全随机，参与名单、中奖人、入账在同一个 BEGIN IMMEDIATE 事务里，流水 request_id 唯一，重启或两个进程同时跑都不会重复开奖、重复发奖。
- 参加人数比名额少时，每人都中一个，排在前面的奖品先发，多出来的奖品不发。
"""
import brand
from brand import T as _T
import base64
import re
import secrets
import time
import uuid

from auction import image_bytes

M = 1000000
MAX_PRIZES = 6
MAX_WINNERS = 100
MAX_LIVE = 10
RANDOM = secrets.SystemRandom()
SCHEMA = (
    'CREATE TABLE IF NOT EXISTS draws (id TEXT PRIMARY KEY,title TEXT NOT NULL,note TEXT NOT NULL,ends REAL NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,closed REAL,operator TEXT NOT NULL,closed_by TEXT NOT NULL DEFAULT "",request TEXT NOT NULL UNIQUE)',
    'CREATE INDEX IF NOT EXISTS draws_status ON draws(status,ends)',
    'CREATE TABLE IF NOT EXISTS draw_prizes (draw TEXT NOT NULL,pos INTEGER NOT NULL,kind TEXT NOT NULL,name TEXT NOT NULL,amount INTEGER NOT NULL,count INTEGER NOT NULL,mime TEXT NOT NULL DEFAULT "",image BLOB,PRIMARY KEY(draw,pos))',
    'CREATE TABLE IF NOT EXISTS draw_entries (draw TEXT NOT NULL,member TEXT NOT NULL,at REAL NOT NULL,PRIMARY KEY(draw,member))',
    'CREATE TABLE IF NOT EXISTS draw_wins (draw TEXT NOT NULL,member TEXT NOT NULL,name TEXT NOT NULL,pos INTEGER NOT NULL,done REAL,done_by TEXT NOT NULL DEFAULT "",PRIMARY KEY(draw,member))',
)


def money(value):
    return ('%.2f' % (value / M)).rstrip('0').rstrip('.') + 'm'


def line(value, limit, label, required=True):
    text = ' '.join(str(value or '').split())
    if (required and not text) or len(text) > limit:
        raise ValueError('%s请填 1 到 %d 个字。' % (label, limit) if required else '%s最多 %d 个字。' % (label, limit))
    return text


class Draws:
    def __init__(self, accounts):
        self.accounts = accounts
        self.db = accounts.db
        for sql in SCHEMA:
            self.db.execute(sql)
        self.db.commit()

    def _begin(self):
        if not self.db.in_transaction:
            self.db.execute('BEGIN IMMEDIATE')

    @staticmethod
    def _operator(value):
        return line(value, 60, '经办人')

    # ---- 管理员发起 ----
    def _prize(self, data):
        if not isinstance(data, dict):
            raise ValueError('奖品格式不对，请刷新页面重试。')
        kind, count = data.get('kind'), data.get('count')
        if type(count) is not int or not 1 <= count <= MAX_WINNERS:
            raise ValueError('每种奖品的名额请填 1 到 %d。' % MAX_WINNERS)
        if kind == 'coin':
            amount = data.get('amount')
            if type(amount) is not int or not M // 10 <= amount <= 1000 * M or amount % (M // 100):
                raise ValueError(_T('每人发的⟦coin⟧ 请填 0.1m 到 1000m，最多两位小数。'))
            return dict(kind='coin', name=_T('⟦coin⟧ ') + money(amount), amount=amount, count=count, mime='', image=None)
        if kind != 'item':
            raise ValueError(_T('奖品种类请选⟦coin⟧ 或实物。'))
        mime, raw = image_bytes(data['image']) if data.get('image') else ('', None)
        return dict(kind='item', name=line(data.get('name'), 40, '实物名称'), amount=0, count=count, mime=mime, image=raw)

    def create(self, data, operator, now=None):
        now = time.time() if now is None else now
        operator = self._operator(operator)
        title, note = line(data.get('title'), 40, '抽奖标题'), line(data.get('note'), 200, '说明', False)
        ends, request = data.get('ends'), str(data.get('request') or '')
        if type(ends) not in (int, float) or not 60 <= ends - now <= 60 * 86400:
            raise ValueError('开奖时间需在 1 分钟之后、60 天以内。')
        if not re.fullmatch(r'[A-Za-z0-9-]{8,60}', request):
            raise ValueError('缺少有效的请求编号，请刷新页面重试。')
        prizes = data.get('prizes')
        if not isinstance(prizes, list) or not 1 <= len(prizes) <= MAX_PRIZES:
            raise ValueError('请填 1 到 %d 种奖品。' % MAX_PRIZES)
        prizes = [self._prize(p) for p in prizes]
        if sum(p['count'] for p in prizes) > MAX_WINNERS:
            raise ValueError('一期最多 %d 个中奖名额。' % MAX_WINNERS)
        self._begin()
        with self.db:
            old = self.db.execute('SELECT id FROM draws WHERE request=?', (request,)).fetchone()
            if old:      # 网络断了又点一次，不会发成两期
                return old[0]
            if self.db.execute("SELECT COUNT(*) FROM draws WHERE status='open'").fetchone()[0] >= MAX_LIVE:
                raise ValueError('同时进行的抽奖最多 %d 期。' % MAX_LIVE)
            draw = secrets.token_hex(6)
            self.db.execute('INSERT INTO draws(id,title,note,ends,status,created,operator,request) VALUES(?,?,?,?,?,?,?,?)', (draw, title, note, float(ends), 'open', now, operator, request))
            for pos, p in enumerate(prizes):
                self.db.execute('INSERT INTO draw_prizes VALUES(?,?,?,?,?,?,?,?)', (draw, pos, p['kind'], p['name'], p['amount'], p['count'], p['mime'], p['image']))
        return draw

    def cancel(self, draw, operator, now=None):
        operator = self._operator(operator)
        self._begin()
        with self.db:
            if not self.db.execute("UPDATE draws SET status='cancelled',closed=?,closed_by=? WHERE id=? AND status='open'", (time.time() if now is None else now, operator, str(draw))).rowcount:
                raise ValueError('这期抽奖已经结束了，不能取消。')

    def deliver(self, draw, member, done, operator, now=None):
        operator = self._operator(operator)
        self._begin()
        with self.db:
            if not self.db.execute("UPDATE draw_wins SET done=?,done_by=? WHERE draw=? AND member=? AND EXISTS(SELECT 1 FROM draw_prizes p WHERE p.draw=draw_wins.draw AND p.pos=draw_wins.pos AND p.kind='item')",
                                   ((time.time() if now is None else now) if done else None, operator if done else '', str(draw), str(member))).rowcount:
                raise ValueError('找不到这条实物奖品。')

    # ---- 成员参加 / 退出 ----
    def _open(self, draw, now):
        row = self.db.execute('SELECT status,ends FROM draws WHERE id=?', (draw,)).fetchone()
        if not row:
            raise ValueError('找不到这期抽奖。')
        if row[0] == 'cancelled':
            raise ValueError('这期抽奖已经取消。')
        if row[0] != 'open' or now >= row[1]:
            raise ValueError('这期抽奖已经截止。')

    def join(self, member, draw, now=None):
        now = time.time() if now is None else now
        member, draw = str(member), str(draw)
        self._begin()
        with self.db:
            self._open(draw, now)
            who = self.db.execute('SELECT COALESCE(kook,""),COALESCE(discord,"") FROM roster WHERE id=? AND active=1', (member,)).fetchone()
            if not who:
                raise ValueError('只有在册成员可以参加抽奖。')
            if self.db.execute('SELECT 1 FROM draw_entries e JOIN roster r ON r.id=e.member WHERE e.draw=? AND e.member<>? AND ((?<>"" AND r.kook=?) OR (?<>"" AND r.discord=?))', (draw, member, who[0], who[0], who[1], who[1])).fetchone():
                raise ValueError('你已经用别的角色参加了这期抽奖。')
            self.db.execute('INSERT OR IGNORE INTO draw_entries VALUES(?,?,?)', (draw, member, now))

    def leave(self, member, draw, now=None):
        self._begin()
        with self.db:
            self._open(str(draw), time.time() if now is None else now)
            self.db.execute('DELETE FROM draw_entries WHERE draw=? AND member=?', (str(draw), str(member)))

    # ---- 开奖 ----
    def _settle(self, draw, now):
        self._begin()
        with self.db:
            row = self.db.execute("SELECT title,ends FROM draws WHERE id=? AND status='open'", (draw,)).fetchone()
            if not row or now < row[1]:
                return False
            # 开奖时已经退会的人不参与
            people = self.db.execute('SELECT e.member,r.name FROM draw_entries e JOIN roster r ON r.id=e.member AND r.active=1 WHERE e.draw=? ORDER BY e.member', (draw,)).fetchall()
            slots = [(pos, kind, amount) for pos, kind, amount, count in self.db.execute('SELECT pos,kind,amount,count FROM draw_prizes WHERE draw=? ORDER BY pos', (draw,)).fetchall() for _ in range(count)]
            for (member, name), (pos, kind, amount) in zip(RANDOM.sample(people, min(len(people), len(slots))), slots):
                self.db.execute('INSERT INTO draw_wins(draw,member,name,pos,done,done_by) VALUES(?,?,?,?,?,?)', (draw, member, name, pos, now if kind == 'coin' else None, '自动入账' if kind == 'coin' else ''))
                if kind == 'coin':
                    self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)', (uuid.uuid4().hex, member, 'coin', amount, '抽奖中奖 · %s #%s' % (row[0], draw), '抽奖', now, None, 'draw-%s-%s' % (draw, member)))
            self.db.execute("UPDATE draws SET status='done',closed=? WHERE id=?", (now, draw))
        return True

    def settle_due(self, now=None):
        now = time.time() if now is None else now
        due = [r[0] for r in self.db.execute("SELECT id FROM draws WHERE status='open' AND ends<=? ORDER BY ends", (now,)).fetchall()]
        return sum(self._settle(draw, now) for draw in due)

    # ---- 查看 ----
    def _rows(self, where, args=()):
        keys = ('id', 'title', 'note', 'ends', 'status', 'created', 'closed', 'operator', 'closed_by')
        out = [dict(zip(keys, r)) for r in self.db.execute('SELECT ' + ','.join(keys) + ' FROM draws ' + where, args).fetchall()]
        for row in out:
            row['prizes'] = [dict(zip(('pos', 'kind', 'name', 'amount', 'count', 'image'), r)) for r in self.db.execute("SELECT pos,kind,name,amount,count,mime<>'' FROM draw_prizes WHERE draw=? ORDER BY pos", (row['id'],))]
            for p in row['prizes']:
                p['image'] = bool(p['image'])
            row['entries'] = [dict(member=r[0], name=r[1]) for r in self.db.execute('SELECT e.member,r.name FROM draw_entries e JOIN roster r ON r.id=e.member WHERE e.draw=? ORDER BY e.at,e.rowid', (row['id'],))]
            row['wins'] = [dict(zip(('member', 'name', 'pos', 'done', 'done_by'), r)) for r in self.db.execute('SELECT member,name,pos,done,done_by FROM draw_wins WHERE draw=? ORDER BY pos,rowid', (row['id'],))]
        return out

    def image(self, draw, pos):
        row = self.db.execute("SELECT mime,image FROM draw_prizes WHERE draw=? AND pos=? AND mime<>''", (str(draw), str(pos))).fetchone()
        if not row:
            raise ValueError('没有这张图片。')
        return dict(data='data:%s;base64,%s' % (row[0], base64.b64encode(row[1]).decode()))

    def member_state(self, member, now=None):
        now = time.time() if now is None else now
        self.settle_due(now)
        member = str(member)
        rows = self._rows("WHERE status='open' ORDER BY ends") + self._rows("WHERE status='done' AND closed>? ORDER BY closed DESC LIMIT 20", (now - 30 * 86400,))
        for row in rows:
            for key in ('operator', 'closed_by', 'created'):
                row.pop(key)
            row['joined'] = any(e['member'] == member for e in row['entries'])
            win = next((w for w in row['wins'] if w['member'] == member), None)
            row['won'] = dict(pos=win['pos'], done=bool(win['done'])) if win else None
            row['count'] = len(row['entries'])
            row['entries'] = [e['name'] for e in row['entries']] if row['status'] == 'open' else []      # 开过奖的只给人数，少传一大串名字
            row['wins'] = [dict(name=w['name'], pos=w['pos']) for w in row['wins']]
        return dict(now=now, draws=rows)

    def admin_state(self, now=None):
        now = time.time() if now is None else now
        self.settle_due(now)
        return dict(now=now, draws=self._rows("WHERE status='open' ORDER BY ends") + self._rows("WHERE status<>'open' ORDER BY closed DESC LIMIT 60"))
