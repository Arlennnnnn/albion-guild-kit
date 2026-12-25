"""捐精（Focus Donate）：成员自己报用了多少专注、做了什么装备、多少件，直接计入，只做统计和排行。

不审核、不发奖励。成员只能删自己 24 小时内报的记录；排行按北京时间的本周（周一起）、本月、全部统计。
"""
import asyncio
import base64
import hashlib
import io
import json
import time
from datetime import datetime, timedelta, timezone

BJ = timezone(timedelta(hours=8))
MAX_FOCUS = 200000      # 单笔上限：专注上限 3 万，攒多天一次交也够
MAX_QTY = 9999
MAX_ITEM = 40
UNDO_SECONDS = 86400
MAX_IMAGES = 3          # 每笔捐精要带 1~3 张截图
MAX_SHOT = 900 * 1024
UPLOADS_PER_HOUR = 40
PERIODS = ('week', 'month', 'all')


def period_start(period, now=None):
    """本周（周一 0 点）/本月（1 号 0 点）的开始时间，北京时间；all 返回 0。"""
    if period == 'all':
        return 0.0
    d = datetime.fromtimestamp(now if now is not None else time.time(), BJ).replace(hour=0, minute=0, second=0, microsecond=0)
    d = d - timedelta(days=d.weekday()) if period == 'week' else d.replace(day=1)
    return d.timestamp()


class FocusDonate:
    def __init__(self, db):
        self.db = db
        self.db.execute('CREATE TABLE IF NOT EXISTS focus_donations (id INTEGER PRIMARY KEY AUTOINCREMENT,member TEXT NOT NULL,name TEXT NOT NULL,focus INTEGER NOT NULL,item TEXT NOT NULL,qty INTEGER NOT NULL,created REAL NOT NULL,deleted REAL)')
        self.db.execute('CREATE INDEX IF NOT EXISTS focus_donations_member ON focus_donations(member,created)')
        cols = [r[1] for r in self.db.execute('PRAGMA table_info(focus_donations)')]
        for col, ddl in (('images', "TEXT NOT NULL DEFAULT '[]'"), ('tier', 'INTEGER'), ('ench', 'INTEGER'), ('item_id', "TEXT NOT NULL DEFAULT ''"),
                         ('void_by', "TEXT NOT NULL DEFAULT ''"), ('void_note', "TEXT NOT NULL DEFAULT ''")):
            if col not in cols:
                self.db.execute(f'ALTER TABLE focus_donations ADD COLUMN {col} {ddl}')
        # 截图传到 KOOK 图床；donation 为空表示传了还没登记
        self.db.execute('CREATE TABLE IF NOT EXISTS focus_uploads (url TEXT PRIMARY KEY,member TEXT NOT NULL,sha TEXT NOT NULL,created REAL NOT NULL,donation INTEGER)')

        self.db.execute('CREATE TABLE IF NOT EXISTS focus_shots (url TEXT PRIMARY KEY,mime TEXT NOT NULL,data BLOB NOT NULL)')
        self.db.commit()

    async def upload(self, member, image, send=None):
        """成员上传一张截图（base64），存进本库，返回图片编号 local:<sha>。不再传 KOOK 图床（会被清掉）。"""
        text = str(image or '')
        if ',' in text[:80]:
            text = text.split(',', 1)[1]
        try:
            raw = base64.b64decode(text, validate=True)
        except Exception:
            raise ValueError('截图格式不正确。')
        if not raw or len(raw) > MAX_SHOT:
            raise ValueError('截图太大，请换一张更小的。')
        if raw[:3] == b'\xff\xd8\xff':
            mime = 'image/jpeg'
        elif raw[:8] == b'\x89PNG\r\n\x1a\n':
            mime = 'image/png'
        elif raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
            mime = 'image/webp'
        else:
            raise ValueError('只支持 JPG、PNG、WebP 截图。')
        sha = hashlib.sha256(raw).hexdigest()
        if self.db.execute('SELECT 1 FROM focus_uploads u JOIN focus_donations d ON d.id=u.donation WHERE u.sha=? AND d.deleted IS NULL', (sha,)).fetchone():
            raise ValueError('这张截图已经登记过捐精了。')
        old = self.db.execute('SELECT url FROM focus_uploads WHERE sha=? AND member=? AND donation IS NULL', (sha, str(member))).fetchone()
        if old:
            return old[0]
        if self.db.execute('SELECT COUNT(*) FROM focus_uploads WHERE member=? AND created>?', (str(member), time.time() - 3600)).fetchone()[0] >= UPLOADS_PER_HOUR:
            raise ValueError('一小时内上传太多了，请稍后再试。')
        url = 'local:' + sha[:32]
        # 传了两天还没登记的截图清掉
        stale = [r[0] for r in self.db.execute('SELECT url FROM focus_uploads WHERE donation IS NULL AND created<?', (time.time() - 2 * 86400,))]
        for item in stale:
            self.db.execute('DELETE FROM focus_shots WHERE url=?', (item,))
            self.db.execute('DELETE FROM focus_uploads WHERE url=? AND donation IS NULL', (item,))
        self.db.execute('INSERT OR REPLACE INTO focus_shots (url,mime,data) VALUES (?,?,?)', (url, mime, raw))
        self.db.execute('INSERT OR REPLACE INTO focus_uploads (url,member,sha,created,donation) VALUES (?,?,?,?,NULL)', (url, str(member), sha, time.time()))
        self.db.commit()
        return url

    @staticmethod
    def _int(value, label, high):
        try:
            n = int(str(value).replace(',', '').strip())
        except (TypeError, ValueError):
            raise ValueError(f'{label}要填整数。')
        if n < 1 or n > high:
            raise ValueError(f'{label}要在 1 到 {high:,} 之间。')
        return n

    def submit(self, member, name, focus, item, qty, images=None, level=None, item_id='', now=None):
        """level 是装备等级 T8~T11（等效等级），按 T8 底子存：T9=8.1、T10=8.2、T11=8.3，图标照这个取。"""
        focus = self._int(focus, '专注点数', MAX_FOCUS)
        try:
            level = int(str(level).strip().upper().lstrip('T'))
        except (TypeError, ValueError):
            raise ValueError('请选择装备等级。')
        if not 8 <= level <= 11:
            raise ValueError('装备等级要在 T8 到 T11 之间。')
        tier, ench = 8, level - 8
        item_id = str(item_id or '').strip()[:60]
        if item_id and not all(c.isalnum() or c in '_@' for c in item_id):
            item_id = ''
        qty = self._int(qty, '件数', MAX_QTY)
        item = ' '.join(str(item or '').split())
        if not item:
            raise ValueError('请填写做了什么装备。')
        if len(item) > MAX_ITEM:
            raise ValueError(f'装备名称最多 {MAX_ITEM} 个字。')
        urls = [str(u) for u in (images or []) if str(u or '').strip()] if isinstance(images, list) else []
        urls = list(dict.fromkeys(urls))
        if not urls:
            raise ValueError('请上传至少 1 张截图。')
        if len(urls) > MAX_IMAGES:
            raise ValueError(f'截图最多 {MAX_IMAGES} 张。')
        for u in urls:
            row = self.db.execute('SELECT member,donation FROM focus_uploads WHERE url=?', (u,)).fetchone()
            if not row or row[0] != str(member):
                raise ValueError('截图没有上传成功，请重新上传。')
            if row[1] is not None:
                raise ValueError('这张截图已经登记过捐精了。')
        at = now if now is not None else time.time()
        cur = self.db.execute('INSERT INTO focus_donations (member,name,focus,item,qty,created,images,tier,ench,item_id) VALUES (?,?,?,?,?,?,?,?,?,?)', (str(member), str(name), focus, item, qty, at, json.dumps(urls), tier, ench, item_id))
        self.db.executemany('UPDATE focus_uploads SET donation=? WHERE url=?', [(cur.lastrowid, u) for u in urls])
        self.db.commit()
        return dict(id=cur.lastrowid, focus=focus, item=item, qty=qty, created=at, images=urls, tier=tier, ench=ench, level=level, item_id=item_id)

    def delete(self, member, record_id, now=None):
        row = self.db.execute('SELECT member,created,deleted FROM focus_donations WHERE id=?', (int(record_id),)).fetchone()
        if not row or row[2] or row[0] != str(member):
            raise ValueError('找不到这条记录。')
        at = now if now is not None else time.time()
        if at - row[1] > UNDO_SECONDS:
            raise ValueError('超过 24 小时的记录不能自己删除，请联系管理员。')
        self.db.execute('UPDATE focus_donations SET deleted=? WHERE id=?', (at, int(record_id)))
        self.db.execute('UPDATE focus_uploads SET donation=NULL WHERE donation=?', (int(record_id),))      # 删掉后截图可以重新登记
        self.db.commit()
        return True

    def image(self, url, member=None):
        """取一张截图：(mime, bytes)。member 给了就只能看自己传的（后台不传 member）。老的 KOOK 地址没有存底，返回 None。"""
        url = str(url or '')
        if member is not None:
            row = self.db.execute('SELECT member FROM focus_uploads WHERE url=?', (url,)).fetchone()
            if not row or row[0] != str(member):
                return None
        row = self.db.execute('SELECT mime,data FROM focus_shots WHERE url=?', (url,)).fetchone()
        return (row[0], bytes(row[1])) if row else None

    def admin_list(self, status='all', q='', limit=300):
        """后台查看：每条捐精和截图。status: all / active / deleted(成员自己删的) / void(管理员作废)。"""
        sql = 'SELECT id,member,name,focus,item,qty,created,deleted,images,tier,ench,item_id,void_by,void_note FROM focus_donations'
        where, args = [], []
        if status == 'active':
            where.append('deleted IS NULL')
        elif status == 'void':
            where.append("deleted IS NOT NULL AND void_by!=''")
        elif status == 'deleted':
            where.append("deleted IS NOT NULL AND void_by=''")
        q = str(q or '').strip()[:30]
        if q:
            where.append("(name LIKE ? ESCAPE '\\' OR item LIKE ? ESCAPE '\\')")
            like = '%' + q.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
            args += [like, like]
        rows = self.db.execute(sql + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY created DESC LIMIT ?', (*args, int(limit))).fetchall()
        out = []
        for r in rows:
            state = 'active' if r[7] is None else ('void' if r[12] else 'deleted')
            out.append(dict(id=r[0], member=r[1], name=r[2], focus=r[3], item=r[4], qty=r[5], created=r[6], deleted=r[7], images=json.loads(r[8] or '[]'),
                            tier=r[9], ench=r[10], level=(r[9] + (r[10] or 0)) if r[9] else None, item_id=r[11], state=state, void_by=r[12], void_note=r[13]))
        act = self.db.execute('SELECT COUNT(*),COALESCE(SUM(focus),0) FROM focus_donations WHERE deleted IS NULL').fetchone()
        week = self.db.execute('SELECT COUNT(*),COALESCE(SUM(focus),0) FROM focus_donations WHERE deleted IS NULL AND created>=?', (period_start('week'),)).fetchone()
        void = self.db.execute("SELECT COUNT(*) FROM focus_donations WHERE deleted IS NOT NULL AND void_by!=''").fetchone()[0]
        return dict(rows=out, summary=dict(count=act[0], focus=act[1], week_count=week[0], week_focus=week[1], void=void))

    def void(self, record_id, operator, note='', now=None):
        """管理员作废一条：不再计入排行，成员自己的记录里也不显示；截图不放回，不能再拿同一张图重报。"""
        operator = str(operator or '').strip()[:40]
        note = str(note or '').strip()[:200]
        if not operator:
            raise ValueError('请填写经办人。')
        if not note:
            raise ValueError('请写一句作废原因。')
        try:
            rid = int(record_id)
        except (TypeError, ValueError):
            raise ValueError('找不到这条记录。')
        row = self.db.execute('SELECT deleted FROM focus_donations WHERE id=?', (rid,)).fetchone()
        if not row:
            raise ValueError('找不到这条记录。')
        if row[0] is not None:
            raise ValueError('这条已经不在排行里了。')
        self.db.execute('UPDATE focus_donations SET deleted=?,void_by=?,void_note=? WHERE id=?', (now if now is not None else time.time(), operator, note, rid))
        self.db.commit()
        return True

    def board(self, period='week', limit=50, now=None):
        """排行：按专注点数从高到低；名字用这个人最近一次提交时的名字。"""
        start = period_start(period if period in PERIODS else 'week', now)
        rows = self.db.execute('SELECT member,SUM(focus),SUM(qty),COUNT(*),MAX(created) FROM focus_donations WHERE deleted IS NULL AND created>=? GROUP BY member ORDER BY 2 DESC,5 ASC', (start,)).fetchall()
        names = dict(self.db.execute('SELECT member,name FROM focus_donations f WHERE created=(SELECT MAX(created) FROM focus_donations g WHERE g.member=f.member)').fetchall())
        out = [dict(rank=i + 1, member=r[0], name=names.get(r[0], r[0]), focus=r[1], qty=r[2], count=r[3]) for i, r in enumerate(rows)]
        totals = dict(focus=sum(r['focus'] for r in out), qty=sum(r['qty'] for r in out), people=len(out))
        return out[:limit], totals

    def mine(self, member, limit=50, now=None):
        at = now if now is not None else time.time()
        sums = {}
        for p in PERIODS:
            r = self.db.execute('SELECT COALESCE(SUM(focus),0),COALESCE(SUM(qty),0),COUNT(*) FROM focus_donations WHERE member=? AND deleted IS NULL AND created>=?', (str(member), period_start(p, at))).fetchone()
            sums[p] = dict(focus=r[0], qty=r[1], count=r[2])
        rows = self.db.execute('SELECT id,focus,item,qty,created,images,tier,ench,item_id FROM focus_donations WHERE member=? AND deleted IS NULL ORDER BY created DESC LIMIT ?', (str(member), int(limit))).fetchall()
        recent = [dict(id=r[0], focus=r[1], item=r[2], qty=r[3], created=r[4], images=json.loads(r[5] or '[]'), tier=r[6], ench=r[7], level=(r[6] + (r[7] or 0)) if r[6] else None, item_id=r[8],
                       can_delete=at - r[4] <= UNDO_SECONDS) for r in rows]
        items = [r[0] for r in self.db.execute('SELECT item FROM focus_donations WHERE member=? AND deleted IS NULL GROUP BY item ORDER BY MAX(created) DESC LIMIT 12', (str(member),))]
        return dict(totals=sums, recent=recent, items=items, max_images=MAX_IMAGES)

    def view(self, member, period='week', now=None):
        period = period if period in PERIODS else 'week'
        board, totals = self.board(period, now=now)
        me = self.mine(member, now=now)
        rank = next((r['rank'] for r in self.board(period, limit=10 ** 6, now=now)[0] if r['member'] == str(member)), None)
        return dict(period=period, board=[{k: r[k] for k in ('rank', 'name', 'focus', 'qty', 'count')} | {'me': r['member'] == str(member)} for r in board], guild=totals, my_rank=rank, **me)
