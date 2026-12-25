"""KOOK 语音在线统计：把“晚上参加 MASS 的 CTA 时间段”里谁在语音频道、连了多久记录下来并保存。

- 监测时段（session）：可以手动建、按每周固定时间自动建、或跟着已发布的 MASS 自动建（开组前 N 分钟起，持续 M 分钟）。
- 记录器每隔 N 秒（默认 60）取一次 KOOK 语音频道里的人，合并成“停留段”（谁、哪个频道、从几点到几点），保存在 mass 存储库的
  voice_* 表里，不碰账本、不碰 albion.sqlite3。机器人读不到 KOOK 的那几次会记成“数据缺口”，不会当成“没人”。
- 统计：每人连接时长、达标（时长≥时段的 X%）、迟到、早退、断线重连、在线人数曲线；
  查缺补漏：报名了没来、没报名却在场、语音达标但战报没出勤、战报有出勤但没进语音。
纯逻辑，不直接访问 KOOK：快照由调用方传入（{'available': bool, 'users': [{kook_id,name,member,channel,channel_id}], 'error': ''}）。
"""
import csv
import io
import json
import re
import time
from datetime import datetime, timedelta, timezone

BJ = timezone(timedelta(hours=8))
MAX_SESSION = 12 * 3600
DEFAULTS = {
    'interval': 60,            # 采样间隔（秒）
    'threshold_pct': 80,       # 达标线：连接时长 ≥ 时段的百分之几
    'late_grace_min': 5,       # 迟到/早退的宽限（分钟）
    'channels': [],            # 只统计这些语音频道（频道 ID）；空 = 全部语音频道
    'auto_mass': True,         # 跟着已发布的 MASS 自动建时段
    'mass_pre_min': 15,        # MASS 开组前多少分钟开始记
    'mass_minutes': 150,       # 一共记多久（分钟）
    'recurring': [],           # 每周固定时段：[{name, weekday(0=周一), start('20:30'), minutes}]
}

SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS voice_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS voice_sessions(
      id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, start REAL NOT NULL, end REAL NOT NULL, mass_id TEXT NOT NULL DEFAULT '',
      interval INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'active', created_at REAL NOT NULL, created_by TEXT NOT NULL DEFAULT '',
      note TEXT NOT NULL DEFAULT '', last_tick REAL NOT NULL DEFAULT 0)''',
    '''CREATE TABLE IF NOT EXISTS voice_stays(
      session_id TEXT NOT NULL, kook_id TEXT NOT NULL, name TEXT NOT NULL, member TEXT NOT NULL DEFAULT '', channel TEXT NOT NULL DEFAULT '',
      start REAL NOT NULL, last REAL NOT NULL, samples INTEGER NOT NULL DEFAULT 1, PRIMARY KEY(session_id, kook_id, start))''',
    '''CREATE TABLE IF NOT EXISTS voice_counts(
      session_id TEXT NOT NULL, ts REAL NOT NULL, total INTEGER, known INTEGER, error TEXT NOT NULL DEFAULT '', PRIMARY KEY(session_id, ts))''',
)


def cell(value):
    """导出给 Excel 看的单元格：成员昵称以 = + - @ 开头时加单引号，不让它当公式执行。"""
    return "'" + value if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r') else value


class VoiceError(ValueError):
    pass


def norm(name):
    return str(name or '').strip().casefold()


def bj(ts):
    return datetime.fromtimestamp(ts, BJ)


def _clean_settings(data, base):
    out = dict(base)
    try:
        if 'interval' in data:
            out['interval'] = int(data['interval'])
            if not 30 <= out['interval'] <= 300:
                raise VoiceError('采样间隔应在 30 到 300 秒之间。')
        if 'threshold_pct' in data:
            out['threshold_pct'] = int(data['threshold_pct'])
            if not 10 <= out['threshold_pct'] <= 100:
                raise VoiceError('达标线应在 10% 到 100% 之间。')
        if 'late_grace_min' in data:
            out['late_grace_min'] = int(data['late_grace_min'])
            if not 0 <= out['late_grace_min'] <= 60:
                raise VoiceError('迟到宽限应在 0 到 60 分钟之间。')
        if 'mass_pre_min' in data:
            out['mass_pre_min'] = int(data['mass_pre_min'])
            if not 0 <= out['mass_pre_min'] <= 120:
                raise VoiceError('开组前记录时间应在 0 到 120 分钟之间。')
        if 'mass_minutes' in data:
            out['mass_minutes'] = int(data['mass_minutes'])
            if not 30 <= out['mass_minutes'] <= 360:
                raise VoiceError('记录时长应在 30 到 360 分钟之间。')
    except (TypeError, ValueError) as error:
        if isinstance(error, VoiceError):
            raise
        raise VoiceError('设置里有不是数字的项。')
    if 'auto_mass' in data:
        out['auto_mass'] = bool(data['auto_mass'])
    if 'channels' in data:
        channels = data['channels'] if isinstance(data['channels'], list) else []
        out['channels'] = [str(c)[:60] for c in channels][:50]
    if 'recurring' in data:
        rules = []
        for rule in (data['recurring'] if isinstance(data['recurring'], list) else [])[:8]:
            try:
                weekday, minutes = int(rule.get('weekday')), int(rule.get('minutes'))
                start = str(rule.get('start') or '')
                if not 0 <= weekday <= 6 or not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', start) or not 30 <= minutes <= 360:
                    raise ValueError
            except (TypeError, ValueError, AttributeError):
                raise VoiceError('每周固定时段的星期、开始时间（24 小时制）或时长不正确。')
            rules.append(dict(name=str(rule.get('name') or '').strip()[:40], weekday=weekday, start=start, minutes=minutes))
        out['recurring'] = rules
    return out


class VoiceLog:
    def __init__(self, db):
        self.db = db
        with db:
            for statement in SCHEMA:
                db.execute(statement)

    # ---- 设置 ----
    def settings(self):
        row = self.db.execute("SELECT value FROM voice_settings WHERE key='all'").fetchone()
        stored = json.loads(row[0]) if row else {}
        return {**DEFAULTS, **stored}

    def save_settings(self, data):
        merged = _clean_settings(data or {}, self.settings())
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO voice_settings VALUES('all',?)", (json.dumps(merged, ensure_ascii=False),))
        return merged

    # ---- 时段 ----
    def create_session(self, name, start, end, kind='manual', mass_id='', operator='', note='', session_id='', now=None):
        name = str(name or '').strip()
        start, end = float(start), float(end)
        if not 1 <= len(name) <= 60:
            raise VoiceError('时段名称需要 1 到 60 个字。')
        if end <= start:
            raise VoiceError('结束时间要晚于开始时间。')
        if end - start > MAX_SESSION:
            raise VoiceError('一个时段最长 12 小时。')
        sid = session_id or f'{kind}:{int(start)}'
        interval = self.settings()['interval']
        with self.db:
            changed = self.db.execute('INSERT OR IGNORE INTO voice_sessions(id,name,kind,start,end,mass_id,interval,status,created_at,created_by,note) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                                      (sid, name, kind, start, end, str(mass_id or ''), interval, 'active', now or time.time(), str(operator or '')[:80], str(note or '')[:200])).rowcount
        if not changed:
            raise VoiceError('这个时段已经存在。')
        return self.session(sid)

    def _row(self, r):
        return dict(id=r[0], name=r[1], kind=r[2], start=r[3], end=r[4], mass_id=r[5], interval=r[6], status=r[7], created_at=r[8], created_by=r[9], note=r[10], last_tick=r[11])

    _COLS = 'id,name,kind,start,end,mass_id,interval,status,created_at,created_by,note,last_tick'

    def session(self, session_id):
        r = self.db.execute(f'SELECT {self._COLS} FROM voice_sessions WHERE id=?', (str(session_id),)).fetchone()
        if not r:
            raise VoiceError('找不到这个时段。')
        return self._row(r)

    def sessions(self, limit=60):
        rows = self.db.execute(f'SELECT {self._COLS} FROM voice_sessions ORDER BY start DESC LIMIT ?', (int(limit),)).fetchall()
        return [self._row(r) for r in rows]

    def state(self, s, now=None):
        now = now or time.time()
        if s['status'] == 'cancelled':
            return 'cancelled'
        if now < s['start']:
            return 'scheduled'
        return 'recording' if now <= s['end'] else 'done'

    def stop(self, session_id, now=None):
        s = self.session(session_id)
        now = now or time.time()
        if not s['start'] <= now <= s['end']:
            raise VoiceError('这个时段当前没有在记录。')
        with self.db:
            self.db.execute('UPDATE voice_sessions SET end=? WHERE id=?', (now, s['id']))
        return self.session(s['id'])

    def delete(self, session_id):
        s = self.session(session_id)
        with self.db:
            for table in ('voice_stays', 'voice_counts'):
                self.db.execute(f'DELETE FROM {table} WHERE session_id=?', (s['id'],))
            self.db.execute('DELETE FROM voice_sessions WHERE id=?', (s['id'],))
        return {'ok': True}

    # ---- 自动建时段：每周固定 + 跟着 MASS ----
    def ensure_sessions(self, now=None, masses=()):
        """masses：[{id, name, start('YYYY-MM-DDTHH:MM' 北京时间)}]。返回本次新建的时段。"""
        now = now or time.time()
        cfg = self.settings()
        created = []

        def overlaps(start, end):
            return any(min(end, s['end']) - max(start, s['start']) >= 0.5 * (end - start) for s in self.sessions(200) if s['end'] > now - 86400)

        if cfg['auto_mass']:
            for m in masses:
                try:
                    start = datetime.strptime(str(m['start'])[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=BJ).timestamp() - cfg['mass_pre_min'] * 60
                except (KeyError, ValueError):
                    continue
                end = start + cfg['mass_minutes'] * 60
                if end < now - 3600 or start > now + 24 * 3600:
                    continue
                sid = f'mass:{m["id"]}'
                if self.db.execute('SELECT 1 FROM voice_sessions WHERE id=?', (sid,)).fetchone():
                    continue
                created.append(self.create_session(f'MASS · {m.get("name") or m["id"]}', start, end, 'mass', m['id'], 'auto', session_id=sid, now=now))
        today = bj(now).replace(hour=0, minute=0, second=0, microsecond=0)
        for rule in cfg['recurring']:
            for offset in (0, 1):
                day = today + timedelta(days=offset)
                if day.weekday() != rule['weekday']:
                    continue
                hour, minute = map(int, rule['start'].split(':'))
                start = day.replace(hour=hour, minute=minute).timestamp()
                end = start + rule['minutes'] * 60
                if end < now - 3600:
                    continue
                sid = f'rec:{day:%Y-%m-%d}:{rule["start"].replace(":", "")}'
                if self.db.execute('SELECT 1 FROM voice_sessions WHERE id=?', (sid,)).fetchone() or overlaps(start, end):
                    continue
                created.append(self.create_session(rule['name'] or f'每周 {"一二三四五六日"[rule["weekday"]]} {rule["start"]}', start, end, 'recurring', '', 'auto', session_id=sid, now=now))
        return created

    # ---- 记录 ----
    def active(self, now=None):
        now = now or time.time()
        return [s for s in self.sessions(50) if s['status'] != 'cancelled' and s['start'] <= now <= s['end']]

    def due(self, now=None):
        now = now or time.time()
        return [s for s in self.active(now) if now - s['last_tick'] >= s['interval'] - 1]

    def tick(self, snapshot, now=None):
        """对所有“到点该采样”的进行中时段记一次。返回本次记录的时段数。"""
        now = now or time.time()
        cfg = self.settings()
        allowed = set(cfg['channels'])
        done = 0
        for s in self.due(now):
            with self.db:
                if snapshot.get('available'):
                    users = [u for u in snapshot.get('users') or [] if not allowed or str(u.get('channel_id')) in allowed]
                    for user in users:
                        key = str(user.get('kook_id') or norm(user.get('name')))
                        if not key:
                            continue
                        row = self.db.execute('SELECT start FROM voice_stays WHERE session_id=? AND kook_id=? AND channel=? AND last>=? ORDER BY start DESC LIMIT 1',
                                              (s['id'], key, str(user.get('channel') or ''), now - s['interval'] * 2.5)).fetchone()
                        if row:
                            self.db.execute('UPDATE voice_stays SET last=?, samples=samples+1, name=?, member=? WHERE session_id=? AND kook_id=? AND start=?',
                                            (now, str(user.get('name') or ''), str(user.get('member') or ''), s['id'], key, row[0]))
                        else:
                            self.db.execute('INSERT OR REPLACE INTO voice_stays VALUES(?,?,?,?,?,?,?,1)', (s['id'], key, str(user.get('name') or ''), str(user.get('member') or ''),
                                                                                                         str(user.get('channel') or ''), now, now))
                    self.db.execute('INSERT OR REPLACE INTO voice_counts VALUES(?,?,?,?,?)', (s['id'], now, len(users), sum(1 for u in users if u.get('member')), ''))
                else:
                    self.db.execute('INSERT OR REPLACE INTO voice_counts VALUES(?,?,?,?,?)', (s['id'], now, None, None, str(snapshot.get('error') or '读取失败')[:80]))
                self.db.execute('UPDATE voice_sessions SET last_tick=? WHERE id=?', (now, s['id']))
            done += 1
        return done

    # ---- 统计 ----
    def _stays(self, s):
        rows = self.db.execute('SELECT kook_id,name,member,channel,start,last,samples FROM voice_stays WHERE session_id=? ORDER BY start', (s['id'],)).fetchall()
        return [dict(kook_id=r[0], name=r[1], member=r[2], channel=r[3], start=r[4], last=r[5], samples=r[6]) for r in rows]

    def members(self, s, now=None):
        cfg = self.settings()
        now = now or time.time()
        finished = now > s['end']
        edge = s['end'] if finished else max(s['start'] + 1.0, now)         # 进行中的时段按“到现在为止”算，百分比才有意义
        length = max(1.0, edge - s['start'])
        grace = cfg['late_grace_min'] * 60
        gap = s['interval'] * 2.5
        people = {}
        for stay in self._stays(s):
            p = people.setdefault(stay['kook_id'], dict(kook_id=stay['kook_id'], name=stay['name'], member='', stays=[]))
            p['name'] = stay['name'] or p['name']
            p['member'] = stay['member'] or p['member']
            p['stays'].append(dict(start=stay['start'], end=stay['last'] + s['interval'], channel=stay['channel']))
        out = []
        for p in people.values():
            seconds = 0.0
            for st in p['stays']:
                seconds += max(0.0, min(st['end'], edge) - max(st['start'], s['start']))
            seconds = min(seconds, length)
            first, last = min(st['start'] for st in p['stays']), max(st['end'] for st in p['stays'])
            gaps = sum(1 for a, b in zip(p['stays'], p['stays'][1:]) if b['start'] - a['end'] > gap)
            p.update(seconds=seconds, minutes=round(seconds / 60, 1), pct=round(100 * seconds / length, 1), first_in=first, last_out=min(last, edge),
                     channels=sorted({st['channel'] for st in p['stays'] if st['channel']}), rejoins=gaps,
                     qualified=seconds / length * 100 >= cfg['threshold_pct'],
                     late_min=round((first - s['start']) / 60) if first > s['start'] + grace else 0,
                     early_min=round((s['end'] - last) / 60) if finished and last < s['end'] - grace else 0)
            out.append(p)
        out.sort(key=lambda p: (-p['seconds'], p['name'].casefold()))
        return out

    def timeline(self, s):
        rows = self.db.execute('SELECT ts,total,known,error FROM voice_counts WHERE session_id=? ORDER BY ts', (s['id'],)).fetchall()
        return [dict(ts=r[0], total=r[1], known=r[2], error=r[3]) for r in rows]

    def summary(self, s, now=None):
        members = self.members(s, now)
        counts = self.timeline(s)
        totals = [c['total'] for c in counts if c['total'] is not None]
        return dict(participants=len(members), qualified=sum(1 for m in members if m['qualified']),
                    avg_minutes=round(sum(m['minutes'] for m in members) / len(members), 1) if members else 0,
                    peak=max(totals) if totals else 0, samples=len(counts), gaps=sum(1 for c in counts if c['total'] is None),
                    late=sum(1 for m in members if m['late_min']), rejoin=sum(1 for m in members if m['rejoins']),
                    spark=[c['total'] for c in self._thin(counts, 40)])

    @staticmethod
    def _thin(counts, n):
        if len(counts) <= n:
            return counts
        step = len(counts) / n
        return [counts[int(i * step)] for i in range(n)]

    def overview(self, now=None, limit=40):
        now = now or time.time()
        items = []
        for s in self.sessions(limit):
            items.append(dict(s, state=self.state(s, now), summary=self.summary(s, now)))
        return items

    def detail(self, session_id, signups=None, battle=None, now=None):
        """signups：{小写角色名: {name, team, slot}}（MASS 报名）；battle：战报里出勤的小写角色名集合；两者没有就传 None。"""
        s = self.session(session_id)
        now = now or time.time()
        members = self.members(s, now)
        counts = self.timeline(s)
        out = dict(session=dict(s, state=self.state(s, now)), settings=self.settings(), members=members, timeline=counts, summary=self.summary(s, now))
        known = {norm(m['member']): m for m in members if m['member']}
        for m in members:
            key = norm(m['member'])
            m['signup'] = (signups or {}).get(key) if signups is not None and key else None
            m['battle'] = (key in battle) if battle is not None and key else None
        out['gaps'] = None
        if signups is not None or battle is not None:
            gaps = {}
            if signups is not None:
                gaps['signed_absent'] = [dict(name=v['name'], team=v.get('team', ''), slot=v.get('slot', '')) for k, v in signups.items() if k not in known]
                gaps['signed_short'] = [dict(name=m['member'], minutes=m['minutes'], pct=m['pct']) for m in members if m['signup'] and not m['qualified']]
                gaps['walk_in'] = [dict(name=m['member'], minutes=m['minutes']) for m in members if m['member'] and not m['signup']]
            if battle is not None:
                gaps['no_battle'] = [dict(name=m['member'], minutes=m['minutes']) for m in members if m['member'] and m['qualified'] and m['battle'] is False]
                gaps['battle_no_voice'] = sorted(n for n in battle if n not in known)
            out['gaps'] = gaps
        out['guests'] = [m['name'] for m in members if not m['member']]
        return out

    def member_history(self, limit=12, now=None):
        """近 limit 个已结束的时段里，每个角色连了几次、达标几次、平均多久（只统计名册里能对上的）。"""
        now = now or time.time()
        done = [s for s in self.sessions(100) if s['status'] != 'cancelled' and s['end'] < now][:limit]
        table = {}
        for s in done:
            for m in self.members(s, now):
                if not m['member']:
                    continue
                row = table.setdefault(m['member'], dict(name=m['member'], sessions=0, qualified=0, minutes=0.0, last=0))
                row['sessions'] += 1
                row['qualified'] += 1 if m['qualified'] else 0
                row['minutes'] += m['minutes']
                row['last'] = max(row['last'], s['start'])
        rows = []
        for row in table.values():
            rows.append(dict(row, minutes=round(row['minutes'] / row['sessions'], 1), rate=round(100 * row['qualified'] / len(done))))
        rows.sort(key=lambda r: (-r['rate'], -r['minutes'], r['name'].casefold()))
        return dict(total_sessions=len(done), rows=rows)

    def export_csv(self, session_id, now=None):
        d = self.detail(session_id, now=now)
        buf = io.StringIO()
        w = csv.writer(buf)
        s = d['session']
        w.writerow(['时段', s['name'], '开始(北京)', bj(s['start']).strftime('%Y-%m-%d %H:%M'), '结束(北京)', bj(s['end']).strftime('%Y-%m-%d %H:%M')])
        w.writerow(['成员', 'KOOK昵称', 'KOOK ID', '连接分钟', '占时段%', '是否达标', '首次进入', '最后离开', '断线重连', '迟到分钟', '早退分钟', '频道'])
        for m in d['members']:
            w.writerow([cell(m['member'] or '(非名册)'), cell(m['name']), m['kook_id'], m['minutes'], m['pct'], '是' if m['qualified'] else '否',
                        bj(m['first_in']).strftime('%H:%M'), bj(m['last_out']).strftime('%H:%M'), m['rejoins'], m['late_min'], m['early_min'], cell(' / '.join(m['channels']))])
        return '﻿' + buf.getvalue()
