"""补装视频：成员按位置贴对局视频链接，管理员看过后通过/驳回并标注（武器、四档评价、标签、点评）。
后台按位置设“是否需要视频”；需要视频的位置，成员必须有一条“已通过”的视频覆盖这次死亡的时间，才能申请这个位置的补装。
一条已通过的视频覆盖：提交前 GRACE 秒 ~ 提交后 days 天内的死亡（days 后台可改，默认 14）。
另外三种临时开放（天数后台可改）：
- 新人：从第一次参加 MASS 起 newbie_days 天（默认 7）；
- 上线：某位置刚开始要求视频时，所有人从那天起开放 newbie_days 天（之前的死亡也算）；
- 审核中：提交后、管理员审核前，先覆盖提交前 48 小时内的死亡，再往后临时开 temp_days 天（为 0：没审核只管提交前 24 小时），驳回即收回，通过后按 days 天算。
到期前 remind_hours 小时（默认 48）提醒本人一次。
学习库：所有已通过（已标注）的视频全公会可见；待审、被驳回的只有本人看得到。"""
import brand
from brand import T as _T
import json
import re
import secrets
import sqlite3
import time
from urllib.parse import urlsplit

from gear_video_weapons import WEAPONS

TABLE = ('CREATE TABLE IF NOT EXISTS gear_videos (id TEXT PRIMARY KEY,member TEXT NOT NULL,name TEXT NOT NULL,category TEXT NOT NULL,url TEXT NOT NULL,'
         'note TEXT NOT NULL DEFAULT \'\',status TEXT NOT NULL,weapon TEXT NOT NULL DEFAULT \'\',grade TEXT NOT NULL DEFAULT \'\',tags TEXT NOT NULL DEFAULT \'[]\','
         'comment TEXT NOT NULL DEFAULT \'\',reviewer TEXT NOT NULL DEFAULT \'\',created REAL NOT NULL,reviewed REAL)')
RULES = 'CREATE TABLE IF NOT EXISTS gear_video_rules (category TEXT PRIMARY KEY,required INTEGER NOT NULL)'
COMMENTS = ('CREATE TABLE IF NOT EXISTS gear_video_comments (id TEXT PRIMARY KEY,video TEXT NOT NULL,member TEXT NOT NULL,name TEXT NOT NULL,'
            'text TEXT NOT NULL,created REAL NOT NULL,removed_by TEXT NOT NULL DEFAULT \'\')')
COMMENT_LEN = 300          # 成员评论每条最多几个字
COMMENT_GAP = 10           # 同一个人两条评论至少隔几秒
COMMENT_DAY = 50           # 每人每天最多几条评论
GRADES = tuple((str(i), '%d 分' % i) for i in range(10, 0, -1))
LEGACY_GRADES = {'teach': '10', 'good': '8', 'pass': '6', 'improve': '4'}     # 旧的四档评价：之前审过的保留原标签显示；排序/筛选按这个分数算
LEGACY_NAMES = {'teach': '教学级', 'good': '优秀', 'pass': '合格', 'improve': '需改进'}
GRADE_LABEL = {**dict(GRADES), **LEGACY_NAMES}
SCORE_SQL = "(CASE grade WHEN 'teach' THEN 10 WHEN 'good' THEN 8 WHEN 'pass' THEN 6 WHEN 'improve' THEN 4 ELSE CAST(grade AS INTEGER) END)"
OC_DEFAULT = ((6, 10), (8, 30), (9, 50))           # 评分 ≥ 几分 → 另发多少 OC（写进虹吸库存）；后台可改
STATUS = {'pending': '待审核', 'approved': '已通过', 'rejected': '已驳回'}
DEFAULT_DAYS = 14
NUM_SETTINGS = {'newbie_days': (7, 0, 60, '新人开放天数'), 'temp_days': (3, 0, 14, '审核中临时开放天数'), 'remind_hours': (48, 0, 240, '到期前提醒小时数'),
                'per_ticket': (2, 0, 20, '几条通过的视频送 1 张抽卡券'), 'bomb_exempt': (1, 0, 1, '炸弹队免视频'),
                'low_score': (6, 0, 10, 'DPS 视频低于几分算低分（0 = 不区分）'), 'low_days': (7, 1, 90, 'DPS 低分视频解锁天数')}     # DPS 打分低于 6 分（不含 6）只开 7 天，6 分及以上照常 14 天
REWARD_DEFAULT = ('tank', 'support', 'healer')      # 交视频送券的位置（后台可改）
GRACE = 2 * 86400          # 当晚打完再贴视频也算：覆盖提交前 48 小时内的死亡（24 小时统一改成 48 小时）
MAX_PENDING = 5            # 每人同时最多几条待审
MAX_TAGS = 6


def clean_url(url):
    url = str(url or '').strip()
    if len(url) > 400:
        raise ValueError('链接太长了。')
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
        raise ValueError('请贴以 http:// 或 https:// 开头的视频链接。')
    if re.search(r'[\s<>"\']', url):
        raise ValueError('链接里有不允许的字符。')
    return url


def clean_tags(tags):
    if isinstance(tags, str):
        tags = re.split(r'[,，、\s]+', tags)
    out = []
    for t in tags or []:
        t = str(t).strip()[:12]
        if t and t not in out:
            out.append(t)
    return out[:MAX_TAGS]


COMMENT_MAX = 1000   # 管理员点评字数上限
NOTE_MAX = 200       # 成员提交时的标题/说明上限

class GearVideos:
    def __init__(self, db, categories, weapons=None, first_mass=None, in_bomb=None):
        """categories: [(id, 名称)]；weapons: 返回 {武器ID: 中文名} 的函数（用来校验后台选的武器）；
        first_mass: 返回某成员第一次参加 MASS 时间戳（没有返回 None）的函数，用来算新人开放期。"""
        self.db = db
        self.first_mass = first_mass or (lambda member: None)
        self.in_bomb = in_bomb or (lambda member, stamp: False)      # 这次死亡是不是在他被排进炸弹队的那场 MASS 里
        self.categories = tuple(categories)
        self.labels = dict(self.categories)
        self.weapons = weapons or (lambda: {k: v[0] for k, v in WEAPONS.items()})
        db.execute(TABLE)
        db.execute(RULES)
        db.execute(COMMENTS)
        db.execute('CREATE INDEX IF NOT EXISTS gear_video_comments_video ON gear_video_comments(video,created)')
        db.execute('CREATE INDEX IF NOT EXISTS gear_videos_member ON gear_videos(member,category,status)')
        db.execute('CREATE INDEX IF NOT EXISTS gear_videos_status ON gear_videos(status,created)')
        db.execute('CREATE TABLE IF NOT EXISTS gear_video_reminders (member TEXT NOT NULL,category TEXT NOT NULL,until REAL NOT NULL,sent REAL NOT NULL,PRIMARY KEY(member,category,until))')
        db.commit()

    # ---- 规则 ----
    def days(self):
        row = self.db.execute("SELECT value FROM gear_settings WHERE key='video_days'").fetchone()
        try:
            return max(1, min(90, int(row[0]))) if row else DEFAULT_DAYS
        except ValueError:
            return DEFAULT_DAYS

    def num(self, key):
        default, lo, hi, _ = NUM_SETTINGS[key]
        row = self.db.execute('SELECT value FROM gear_settings WHERE key=?', ('video_' + key,)).fetchone()
        try:
            return max(lo, min(hi, int(row[0]))) if row else default
        except ValueError:
            return default

    def oc_tiers(self):
        """[(最低分, OC 数量)]，按分数从低到高。"""
        row = self.db.execute("SELECT value FROM gear_settings WHERE key='video_oc_tiers'").fetchone()
        try:
            tiers = [(int(a), int(b)) for a, b in json.loads(row[0])] if row else list(OC_DEFAULT)
        except (ValueError, TypeError):
            tiers = list(OC_DEFAULT)
        return sorted(tiers)

    def oc_for(self, grade):
        """这个评分应发多少 OC：取它够得着的最高一档。"""
        try:
            score = int(grade)
        except (TypeError, ValueError):
            return 0
        return max([amount for low, amount in self.oc_tiers() if score >= low] or [0])

    @staticmethod
    def clean_oc_tiers(tiers):
        if not isinstance(tiers, list) or len(tiers) > 10:
            raise ValueError('OC 档位格式不对。')
        out = {}
        for item in tiers:
            try:
                low, amount = int(item[0]), int(item[1])
            except (TypeError, ValueError, IndexError, KeyError):
                raise ValueError('OC 档位要填整数。')
            if not 1 <= low <= 10:
                raise ValueError('OC 档位的分数要在 1 到 10 之间。')
            if not 0 <= amount <= 1000000:
                raise ValueError('OC 数量要在 0 到 1000000 之间。')
            if low in out:
                raise ValueError('OC 档位有重复的分数：%d 分。' % low)
            out[low] = amount
        return sorted(out.items())

    def reward_cats(self):
        row = self.db.execute("SELECT value FROM gear_settings WHERE key='video_reward_cats'").fetchone()
        try:
            cats = json.loads(row[0]) if row else list(REWARD_DEFAULT)
        except ValueError:
            cats = list(REWARD_DEFAULT)
        return {k: k in cats for k, _ in self.categories}

    def launches(self):
        """各位置“开始要求视频”那天给全员的开放期截止时间。"""
        out = {}
        for key, value in self.db.execute("SELECT key,value FROM gear_settings WHERE key LIKE 'video_launch_%'"):
            try:
                out[key[len('video_launch_'):]] = float(value)
            except ValueError:
                pass
        return out

    def rules(self):
        saved = {r[0]: bool(r[1]) for r in self.db.execute('SELECT category,required FROM gear_video_rules')}
        return {k: saved.get(k, False) for k, _ in self.categories}

    def save_rules(self, required, days, nums=None, now=None, rewards=None, oc_tiers=None):
        if not isinstance(required, dict):
            raise ValueError('规则格式不对。')
        now = time.time() if now is None else now
        clean = {}
        for key, (default, lo, hi, label) in NUM_SETTINGS.items():
            if nums and key in nums:
                try:
                    value = int(nums[key])
                except (TypeError, ValueError):
                    raise ValueError('%s要填整数。' % label)
                if not lo <= value <= hi:
                    raise ValueError('%s要在 %d 到 %d 之间。' % (label, lo, hi))
                clean[key] = value
        try:
            days = int(days)
        except (TypeError, ValueError):
            raise ValueError('解锁天数要填整数。')
        if not 1 <= days <= 90:
            raise ValueError('解锁天数要在 1 到 90 天之间。')
        before = self.rules()
        tiers = None if oc_tiers is None else self.clean_oc_tiers(oc_tiers)
        with self.db:
            if tiers is not None:
                self.db.execute('INSERT OR REPLACE INTO gear_settings VALUES(?,?)', ('video_oc_tiers', json.dumps(tiers)))
            if isinstance(rewards, dict):
                self.db.execute('INSERT OR REPLACE INTO gear_settings VALUES(?,?)', ('video_reward_cats', json.dumps([k for k, _ in self.categories if rewards.get(k)])))
            for key, value in clean.items():
                self.db.execute('INSERT OR REPLACE INTO gear_settings VALUES(?,?)', ('video_' + key, str(value)))
            newbie = clean.get('newbie_days', self.num('newbie_days'))
            for k, _ in self.categories:
                on = bool(required.get(k))
                self.db.execute('INSERT OR REPLACE INTO gear_video_rules VALUES(?,?)', (k, 1 if on else 0))
                if on and not before.get(k) and newbie:      # 刚开始要求视频：所有人从今天起先开放 newbie_days 天
                    self.db.execute('INSERT OR REPLACE INTO gear_settings VALUES(?,?)', ('video_launch_' + k, str(now + newbie * 86400)))
            self.db.execute("INSERT OR REPLACE INTO gear_settings VALUES('video_days',?)", (str(days),))
        return self.settings()

    def settings(self):
        return dict(rules=self.rules(), days=self.days(), grace_hours=GRACE // 3600, nums={k: self.num(k) for k in NUM_SETTINGS}, launches=self.launches(), rewards=self.reward_cats(), oc_tiers=[list(t) for t in self.oc_tiers()], categories=[dict(id=k, name=v) for k, v in self.categories],
                    grades=[dict(id=k, name=v) for k, v in GRADES], weapons=[dict(id=k, name=v[0], en=v[1], family=v[2], roles=list(v[3])) for k, v in WEAPONS.items()])

    # ---- 资格 ----
    def windows(self, member, category, now=None):
        """这个成员在这个位置的所有开放时段 [(起, 止, 来源)]；来源 video/pending/newbie/launch。"""
        now = time.time() if now is None else now
        out = []
        span, temp = self.days() * 86400, self.num('temp_days') * 86400
        low, low_span = (self.num('low_score'), self.num('low_days') * 86400) if category == 'dps' else (0, span)
        for status, created, grade in self.db.execute("SELECT status,created,grade FROM gear_videos WHERE member=? AND category=? AND status IN ('approved','pending')", (str(member), category)):
            if status == 'approved':
                g = LEGACY_GRADES.get(grade or '', grade or '')
                lowish = low and str(g).isdigit() and int(g) < low
                out.append((created - GRACE, created + (low_span if lowish else span), 'video'))
            else:
                out.append((created - GRACE, created + temp, 'pending'))
        newbie = self.num('newbie_days') * 86400
        first = self.first_mass(member) if newbie else None
        if first:
            out.append((float('-inf'), first + newbie, 'newbie'))
        launch = self.launches().get(category)
        if launch:
            out.append((float('-inf'), launch, 'launch'))
        return out

    def access(self, member, category, now=None):
        """当前开放到什么时候、因为什么开放；没开放返回 (None, '')。"""
        now = time.time() if now is None else now
        live = [(end, src) for start, end, src in self.windows(member, category, now) if start <= now <= end]
        if not live:
            return None, ''
        return max(live)

    def unlocks(self, member):
        """各位置当前的开放截止时间（只列需要视频且现在开放的位置）。"""
        out = {}
        for cat, on in self.rules().items():
            if on:
                until, _ = self.access(member, cat)
                if until:
                    out[cat] = until
        return out

    def covers(self, member, category, stamp):
        if not self.rules().get(category):
            return True
        if self.num('bomb_exempt') and self.in_bomb(member, stamp):      # 炸弹队（BS）不需要交视频
            return True
        return any(start <= stamp <= end for start, end, _ in self.windows(member, category))

    # ---- 到期提醒 ----
    def due_reminders(self, candidates, now=None):
        """需要视频的位置里，开放期在 remind_hours 小时内到期、还没提醒过这一次的人：[(成员, 位置, 截止, 来源)]。
        candidates(位置, 起始时间) 返回最近在这个位置活动过的成员（打过这个岗位的 MASS、申请过这个位置的补装）。"""
        now = time.time() if now is None else now
        hours = self.num('remind_hours')
        if not hours:
            return []
        out = []
        for cat, on in self.rules().items():
            if not on:
                continue
            members = set(candidates(cat, now - 21 * 86400))
            members |= {m for (m,) in self.db.execute("SELECT DISTINCT member FROM gear_videos WHERE category=? AND created>=?", (cat, now - 60 * 86400))}
            for member in sorted(members):
                until, src = self.access(member, cat, now)
                if not until or until - now > hours * 3600:
                    continue
                if self.db.execute('SELECT 1 FROM gear_video_reminders WHERE member=? AND category=? AND until=?', (member, cat, round(until))).fetchone():
                    continue
                out.append((member, cat, until, src))
        return out

    def mark_reminded(self, member, category, until, now=None):
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO gear_video_reminders VALUES(?,?,?,?)', (str(member), category, round(until), time.time() if now is None else now))
            self.db.execute('DELETE FROM gear_video_reminders WHERE sent<?', ((time.time() if now is None else now) - 120 * 86400,))

    def reminder_text(self, category, until, source):
        when = time.strftime('%m-%d %H:%M', time.localtime(until))
        why = {'newbie': '新人开放期', 'launch': '视频规则上线开放期', 'pending': '视频审核中的临时开放', 'video': '视频解锁'}.get(source, '开放期')
        return (_T('【⟦guild⟧补装提醒】你的%s位置补装权限（%s）将在 %s 到期。\n到期后这个位置的死亡要先在成员网站“复盘”里提交对局视频，'
                '%s管理员审核通过后开放 %d 天%s。') % (self.labels.get(category, category), why, when,
                ('提交后先临时开放 %d 天，' % self.num('temp_days')) if self.num('temp_days') else '提交后还没审核也能先申请提交前 %d 小时内的死亡，' % (GRACE // 3600), self.days(),
                ('（评分低于 %d 分只开 %d 天）' % (self.num('low_score'), self.num('low_days'))) if category == 'dps' and self.num('low_score') else ''))

    def check(self, member, category, stamp):
        if not self.covers(member, category, stamp):
            raise ValueError('这个位置需要先在“复盘”里提交对局视频，才能申请补装。')      # 固定句子，成员站能翻译；天数在页面提示里

    # ---- 成员 ----
    def row(self, r, mine=False):
        d = dict(id=r['id'], name=r['name'], category=r['category'], category_name=self.labels.get(r['category'], r['category']), url=r['url'], note=r['note'],
                 status=r['status'], weapon=r['weapon'], weapon_name=self.weapons().get(r['weapon'], ''), grade=r['grade'], grade_name=GRADE_LABEL.get(r['grade'], ''),
                 tags=json.loads(r['tags'] or '[]'), comment=r['comment'], created=r['created'], reviewed=r['reviewed'],
                 weapon_family=WEAPONS.get(r['weapon'], ('', '', ''))[2] if r['weapon'] else '')
        return d   # 备注就是视频标题/说明，成员站标明“公开”，学习库也显示

    def _rows(self, sql, args):
        cur = self.db.execute(sql, args)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def submit(self, member, name, category, url, note=''):
        if category not in self.labels:
            raise ValueError('请选择视频对应的位置。')
        url = clean_url(url)
        note = str(note or '').strip()[:NOTE_MAX]
        with self.db:
            pending = self.db.execute("SELECT COUNT(*) FROM gear_videos WHERE member=? AND status='pending'", (str(member),)).fetchone()[0]
            if pending >= MAX_PENDING:
                raise ValueError('你已经有 %d 条视频在等审核了，审完再交新的。' % MAX_PENDING)
            if self.db.execute("SELECT 1 FROM gear_videos WHERE member=? AND url=? AND status!='rejected'", (str(member), url)).fetchone():
                raise ValueError('这个视频链接已经提交过了。')
            vid = 'V' + secrets.token_hex(4).upper()
            self.db.execute("INSERT INTO gear_videos(id,member,name,category,url,note,status,created) VALUES(?,?,?,?,?,?,'pending',?)",
                            (vid, str(member), name, category, url, note, time.time()))
        return vid

    # ---- 成员评论（复盘大厅里每条已通过的视频下面） ----
    def comment_counts(self, vids):
        vids = [str(v) for v in vids]
        if not vids:
            return {}
        q = 'SELECT video,COUNT(*) FROM gear_video_comments WHERE removed_by=\'\' AND video IN (%s) GROUP BY video' % ','.join('?' * len(vids))
        return dict(self.db.execute(q, vids).fetchall())

    def comments(self, vid, member=None):
        rows = self.db.execute("SELECT id,member,name,text,created FROM gear_video_comments WHERE video=? AND removed_by='' ORDER BY created", (str(vid),)).fetchall()
        return [dict(id=r[0], name=r[2], text=r[3], created=r[4], mine=member is not None and r[1] == str(member)) for r in rows]

    def add_comment(self, vid, member, name, text, now=None):
        now = time.time() if now is None else now
        text = re.sub(r'\n{3,}', '\n\n', str(text or '').replace('\r', '')).strip()
        if not text:
            raise ValueError('评论不能为空。')
        if len(text) > COMMENT_LEN:
            raise ValueError('评论最多 %d 个字。' % COMMENT_LEN)
        with self.db:
            if not self.db.execute("SELECT 1 FROM gear_videos WHERE id=? AND status='approved'", (str(vid),)).fetchone():
                raise ValueError('找不到这条视频。')
            last = self.db.execute('SELECT MAX(created) FROM gear_video_comments WHERE member=?', (str(member),)).fetchone()[0]
            if last and now - last < COMMENT_GAP:
                raise ValueError('发得太快了，过几秒再发。')
            if self.db.execute('SELECT COUNT(*) FROM gear_video_comments WHERE member=? AND created>?', (str(member), now - 86400)).fetchone()[0] >= COMMENT_DAY:
                raise ValueError('今天评论太多了，明天再来。')
            self.db.execute('INSERT INTO gear_video_comments(id,video,member,name,text,created) VALUES(?,?,?,?,?,?)',
                            ('C' + secrets.token_hex(5).upper(), str(vid), str(member), str(name)[:40], text, now))
        return self.comments(vid, member)

    def delete_comment(self, cid, member=None, operator=''):
        """成员只能删自己的；后台（operator）可以删任何一条。删除是标记，不真删。"""
        row = self.db.execute("SELECT video,member FROM gear_video_comments WHERE id=? AND removed_by=''", (str(cid),)).fetchone()
        if not row or (member is not None and row[1] != str(member)):
            raise ValueError('找不到这条评论。')
        with self.db:
            self.db.execute('UPDATE gear_video_comments SET removed_by=? WHERE id=?', ('本人' if member is not None else ('后台:' + str(operator or '管理员')[:40]), str(cid)))
        return row[0]

    def still_covered(self, member):
        """撤掉视频后，靠它提交的补装申请不能还挂着（否则随便贴个链接就能绕过视频要求）。在事务里调用，报错会回滚。"""
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE name='gear_claims'").fetchone():
            return
        for (raw,) in self.db.execute("SELECT data FROM gear_claims WHERE member=? AND status='pending' AND event NOT LIKE 'S%'", (str(member),)).fetchall():
            data = json.loads(raw)
            if data.get('via') != 'raffle' and data.get('category') and data.get('stamp') and not self.covers(member, data['category'], data['stamp']):
                raise ValueError('你有补装申请要靠这条视频，请先撤回那条申请。')

    def withdraw(self, member, vid):
        with self.db:
            row = self.db.execute('SELECT member,status FROM gear_videos WHERE id=?', (str(vid),)).fetchone()
            if not row or row[0] != str(member):
                raise ValueError('找不到这条视频。')
            if row[1] != 'pending':
                raise ValueError('管理员已经审核过这条视频，不能撤回了。')
            self.db.execute('DELETE FROM gear_videos WHERE id=?', (str(vid),))
            self.still_covered(member)

    def member_view(self, member):
        mine = [self.row(r, True) for r in self._rows('SELECT * FROM gear_videos WHERE member=? ORDER BY created DESC LIMIT 50', (str(member),))]
        now = time.time()
        rules = self.rules()
        state = []
        for k, v in self.categories:
            until, src = self.access(member, k, now) if rules[k] else (None, '')
            state.append(dict(id=k, name=v, required=rules[k], until=until, source=src, open=(not rules[k]) or bool(until),
                              expiring=bool(until and until - now <= self.num('remind_hours') * 3600)))
        return dict(mine=mine, positions=state, days=self.days(), grace_hours=GRACE // 3600, low_score=self.num('low_score'), low_days=self.num('low_days'), temp_days=self.num('temp_days'), newbie_days=self.num('newbie_days'), bomb_exempt=self.num('bomb_exempt'),
                    reward=dict(per=self.num('per_ticket'), oc_tiers=[list(t) for t in self.oc_tiers()], cats=[k for k, on in self.reward_cats().items() if on], count=self.reward_progress(member)), grades=[dict(id=k, name=v) for k, v in GRADES])

    def library(self, category='', weapon='', grade='', q='', page=1, size=48):
        sql, args = "SELECT * FROM gear_videos WHERE status='approved'", []
        cats = ['dps', 't10'] if category == 'dps' else [category] if category else []      # 学习库不单列 T10，归入 DPS
        cat_sql = (' AND category IN (%s)' % ','.join('?' * len(cats))) if cats else ''
        sql += cat_sql; args += cats
        if weapon:
            sql += ' AND weapon=?'; args.append(weapon)
        if grade:                                     # 筛选：几分及以上
            try:
                low = int(grade)
            except ValueError:
                low = 0
            sql += ' AND ' + SCORE_SQL + '>=?'; args.append(low)
        if q:
            sql += " AND (name LIKE ? ESCAPE '\\' OR tags LIKE ? ESCAPE '\\' OR comment LIKE ? ESCAPE '\\' OR note LIKE ? ESCAPE '\\')"
            like = '%' + re.sub(r'([%_\\])', r'\\\1', str(q)[:30]) + '%'
            args += [like, like, like, like]
        total = self.db.execute(sql.replace('SELECT *', 'SELECT COUNT(*)', 1), args).fetchone()[0]
        order = SCORE_SQL + ' DESC, reviewed DESC'
        page = max(1, int(page or 1))
        rows = [self.row(r) for r in self._rows(sql + ' ORDER BY ' + order + ' LIMIT ? OFFSET ?', args + [size, (page - 1) * size])]
        cc = self.comment_counts([r['id'] for r in rows])
        for r in rows:
            r['comments'] = cc.get(r['id'], 0)
        weapons = self.weapons()
        used = [dict(id=w, name=weapons.get(w, w)) for (w,) in self.db.execute("SELECT DISTINCT weapon FROM gear_videos WHERE status='approved' AND weapon!=''" + cat_sql, cats)]
        counts = dict(self.db.execute("SELECT category,COUNT(*) FROM gear_videos WHERE status='approved' GROUP BY category").fetchall())
        counts['dps'] = counts.get('dps', 0) + counts.pop('t10', 0)
        tags = {}
        for (t,) in self.db.execute("SELECT tags FROM gear_videos WHERE status='approved'"):
            for x in json.loads(t or '[]'):
                tags[x] = tags.get(x, 0) + 1
        return dict(rows=rows, total=total, page=page, size=size, weapons=sorted(used, key=lambda x: x['name']), counts=counts, all=sum(counts.values()),
                    tags=[k for k, _ in sorted(tags.items(), key=lambda kv: -kv[1])][:30])

    # ---- 后台 ----
    def admin_list(self, status='pending', q=''):
        sql, args = 'SELECT * FROM gear_videos WHERE 1=1', []
        if status in STATUS:
            sql += ' AND status=?'; args.append(status)
        if q:
            sql += ' AND name LIKE ?'; args.append('%' + str(q)[:30] + '%')
        rows = [self.row(r, True) for r in self._rows(sql + ' ORDER BY created DESC LIMIT 200', args)]
        ocs = self._given_oc()
        cc = self.comment_counts([r['id'] for r in rows])
        for r in rows:
            r['oc'] = ocs.get(r['id'], 0)
            r['comments'] = cc.get(r['id'], 0)
        counts = {k: 0 for k in STATUS}
        for s, n in self.db.execute('SELECT status,COUNT(*) FROM gear_videos GROUP BY status'):
            counts[s] = n
        return dict(rows=rows, counts=counts, **self.settings())

    def _given_oc(self):
        """已经发过 OC 的视频：{视频ID: 数量}（记在虹吸库存的手动调整里）。"""
        try:
            return {req[len('adjust-gvoc-'):]: amt for req, amt in self.db.execute(
                "SELECT b.request,e.amount FROM siphon_batches b JOIN siphon_entries e ON e.batch=b.id WHERE b.request LIKE 'adjust-gvoc-%' AND b.state='active'")}
        except sqlite3.OperationalError:
            return {}

    def reward_progress(self, member):
        """交视频送券的进度：已经算过券的通过视频条数。"""
        try:
            return self.db.execute("SELECT COUNT(*) FROM cp_tickets WHERE member=? AND ref LIKE 'gvideo-%'", (str(member),)).fetchone()[0]
        except sqlite3.OperationalError:
            return 0

    def review(self, vid, action, operator, weapon='', grade='', tags=(), comment=''):
        operator = str(operator or '').strip()[:40]
        if not operator:
            raise ValueError('请填写经办人。')
        if action not in ('approve', 'reject'):
            raise ValueError('操作不对。')
        comment = str(comment or '').strip()[:COMMENT_MAX]
        if action == 'approve':
            if weapon and weapon not in self.weapons():
                raise ValueError('武器不在目录里，请从列表里选。')
            if grade not in dict(GRADES):
                raise ValueError('请打分（1–10 分）。')
            tags = clean_tags(tags)
        else:
            weapon, grade, tags = '', '', []
            if not comment:
                raise ValueError('驳回请写一句原因，成员能看到。')
        with self.db:
            if not self.db.execute('SELECT 1 FROM gear_videos WHERE id=?', (str(vid),)).fetchone():
                raise ValueError('找不到这条视频。')
            self.db.execute('UPDATE gear_videos SET status=?,weapon=?,grade=?,tags=?,comment=?,reviewer=?,reviewed=? WHERE id=?',
                            ('approved' if action == 'approve' else 'rejected', weapon, grade, json.dumps(tags, ensure_ascii=False), comment, operator, time.time(), str(vid)))
        return self.row(self._rows('SELECT * FROM gear_videos WHERE id=?', (str(vid),))[0], True)
