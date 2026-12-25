"""补装公告：补装规则文字 + 补装箱位置图片。管理员在后台编辑，成员在补装页顶部点开看（默认折叠）。"""
import base64
import secrets
import time

MAX_RULES = 4000
MAX_IMAGES = 8
MAX_IMAGE = 900 * 1024
MAX_CAPTION = 60


def image_kind(raw):
    if raw[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if raw[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
        return 'image/webp'
    return None


class GearNotice:
    def __init__(self, db):
        self.db = db
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS gear_notice_images (id TEXT PRIMARY KEY,mime TEXT NOT NULL,data BLOB NOT NULL,'
                            "caption TEXT NOT NULL DEFAULT '',sort INTEGER NOT NULL DEFAULT 0,created REAL NOT NULL)")
            self.db.execute('CREATE TABLE IF NOT EXISTS gear_settings (key TEXT PRIMARY KEY,value TEXT)')

    def _get(self, key, default=''):
        row = self.db.execute('SELECT value FROM gear_settings WHERE key=?', (key,)).fetchone()
        return row[0] if row and row[0] is not None else default

    def _set(self, key, value):
        self.db.execute('INSERT INTO gear_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (key, value))

    def _touch(self):
        self._set('notice_updated', str(time.time()))

    def rules(self):
        return self._get('notice_rules')

    def updated(self):
        try:
            return float(self._get('notice_updated', '0') or 0)
        except ValueError:
            return 0.0

    def _images(self, with_data):
        cols = 'id,caption,mime,data' if with_data else 'id,caption'
        out = []
        for row in self.db.execute('SELECT %s FROM gear_notice_images ORDER BY sort,created' % cols):
            d = dict(id=row[0], caption=row[1])
            if with_data:
                d['src'] = 'data:%s;base64,%s' % (row[2], base64.b64encode(bytes(row[3])).decode())
            out.append(d)
        return out

    def summary(self):
        """放进补装页主数据：只给有没有内容和更新时间，图片另取，避免每次刷新都带大图。"""
        count = self.db.execute('SELECT COUNT(*) FROM gear_notice_images').fetchone()[0]
        rules = self.rules()
        return dict(has_rules=bool(rules.strip()), images=count, updated=self.updated())

    def full(self):
        return dict(rules=self.rules(), images=self._images(True), updated=self.updated())

    # ---- 后台 ----
    def save_rules(self, text):
        text = str(text or '').replace('\r\n', '\n').strip()
        if len(text) > MAX_RULES:
            raise ValueError('补装规则最多 %d 字。' % MAX_RULES)
        with self.db:
            self._set('notice_rules', text)
            self._touch()
        return self.full()

    def add_image(self, image, caption=''):
        text = str(image or '')
        if ',' in text[:80]:
            text = text.split(',', 1)[1]
        try:
            raw = base64.b64decode(text, validate=True)
        except Exception:
            raise ValueError('图片格式不正确。')
        if not raw or len(raw) > MAX_IMAGE:
            raise ValueError('图片太大（超过 900KB），请换一张或先裁小。')
        mime = image_kind(raw)
        if not mime:
            raise ValueError('只支持 JPG、PNG、WebP 图片。')
        caption = str(caption or '').strip()[:MAX_CAPTION]
        with self.db:
            if self.db.execute('SELECT COUNT(*) FROM gear_notice_images').fetchone()[0] >= MAX_IMAGES:
                raise ValueError('最多放 %d 张图片，请先删掉不用的。' % MAX_IMAGES)
            top = self.db.execute('SELECT COALESCE(MAX(sort),0) FROM gear_notice_images').fetchone()[0]
            self.db.execute('INSERT INTO gear_notice_images VALUES(?,?,?,?,?,?)', ('N' + secrets.token_hex(6), mime, raw, caption, top + 1, time.time()))
            self._touch()
        return self.full()

    def edit_image(self, image_id, caption=None, move=0, delete=False):
        image_id = str(image_id or '')
        ids = [r[0] for r in self.db.execute('SELECT id FROM gear_notice_images ORDER BY sort,created')]
        if image_id not in ids:
            raise ValueError('这张图片已经不在了，请刷新。')
        with self.db:
            if delete:
                self.db.execute('DELETE FROM gear_notice_images WHERE id=?', (image_id,))
            else:
                if caption is not None:
                    self.db.execute('UPDATE gear_notice_images SET caption=? WHERE id=?', (str(caption).strip()[:MAX_CAPTION], image_id))
                step = int(move or 0)
                if step:
                    i = ids.index(image_id)
                    j = max(0, min(len(ids) - 1, i + (1 if step > 0 else -1)))
                    ids[i], ids[j] = ids[j], ids[i]
                    for n, x in enumerate(ids):
                        self.db.execute('UPDATE gear_notice_images SET sort=? WHERE id=?', (n + 1, x))
            self._touch()
        return self.full()
