"""MASS 战报记录封存：管理员按场或按天，把一段时间内的战报汇总冻结成一条记录，成员只能看到已封存的记录。

只读战报库（squad_snapshots），封存结果存在试用库 site_trial.sqlite3 的 mass_record_seals 表。不碰账本和奖励。
战报沿用成员站同一条资格规则：整场至少 100 人、公会所属联盟至少 60 人（guild_battles.evaluate_battle）。
"""
import brand
from brand import T as _T
import json
import time
from datetime import datetime, timedelta, timezone

from guild_battles import evaluate_battle, moment, own

BJ = timezone(timedelta(hours=8))
SCHEMA = '''CREATE TABLE IF NOT EXISTS mass_record_seals(
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, key TEXT NOT NULL, title TEXT NOT NULL,
  start REAL NOT NULL, end REAL NOT NULL, sealed_at REAL NOT NULL, sealed_by TEXT NOT NULL, snapshot TEXT NOT NULL)'''


class SealError(ValueError):
    pass


def stamp(value):
    if not isinstance(value, str) or not value:
        return 0
    if len(value) == 16:
        value += ':00+08:00'
    return moment(value)


def day_bounds(day):
    try:
        start = datetime.strptime(day, '%Y-%m-%d').replace(tzinfo=BJ)
    except (TypeError, ValueError):
        raise SealError('日期格式应为 YYYY-MM-DD。')
    return start.timestamp(), (start + timedelta(days=1)).timestamp()


_battles_cache = {}


def load_battles(source):
    """符合资格规则的已保存战报；每场带公会成员与整个联盟的击杀/死亡。
    解析全部战报 JSON 很慢（约 0.25 秒），所以按“战报库有没有变”缓存：行数和最大 rowid 不变就直接用上次的结果（调用方不修改返回的数据）。"""
    tables = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if 'squad_snapshots' not in tables:
        return []
    stamp = (id(source), *source.execute('SELECT COUNT(*),COALESCE(MAX(rowid),0) FROM squad_snapshots').fetchone())
    if _battles_cache.get('stamp') == stamp:
        return _battles_cache['rows']
    rows = _load_battles(source)
    _battles_cache.update(stamp=stamp, rows=rows)
    return rows


def _load_battles(source):
    out = []
    for bid, raw in source.execute('SELECT battle,data FROM squad_snapshots'):
        try:
            data = json.loads(raw)
            eligible, _ = evaluate_battle(data)
            if not eligible or str(data.get('albionId')) != str(bid):
                continue
            at = moment(data.get('startedAt'))
            if not at:
                continue
            guild, allied = {}, {}
            seen = set()
            for player in data['players']:
                key = str(player.get('name') or '').casefold()
                if not key or key in seen:
                    continue
                seen.add(key)
                if str(player.get('allianceName') or '').strip().casefold() == eligible['alliance']:
                    allied[key] = int(player.get('kills') or 0)
            for key, player in eligible['players'].items():
                guild[key] = (str(player['name']), int(player['kills']), int(player['deaths']))
            out.append(dict(id=str(bid), at=at, alliance=eligible['alliance'], guild=guild, allied=allied))
        except (ValueError, TypeError, KeyError):
            continue
    out.sort(key=lambda b: (b['at'], b['id']))
    return out


def manual_battle(data):
    """管理员手动补充的战报：不要求达到 100 人/60 人的资格线，也不限制在当天时间窗内，只要求里面有公会成员。"""
    players = data.get('players') if isinstance(data, dict) else None
    if not isinstance(players, list) or not players:
        raise SealError('这场战报没有玩家数据。')
    unique = {}
    for player in players:
        key = str(player.get('name') or '').casefold()
        if key and key not in unique:
            unique[key] = player
    mine = {k: pl for k, pl in unique.items() if own(pl)}
    if not mine:
        raise SealError(_T('这场战报里没有⟦guild⟧成员。'))
    counts = {}
    for pl in mine.values():
        name = str(pl.get('allianceName') or '').strip().casefold()
        counts[name] = counts.get(name, 0) + 1
    alliance = max(counts, key=counts.get)
    guild = {k: (str(pl.get('name')), int(pl.get('kills') or 0), int(pl.get('deaths') or 0)) for k, pl in mine.items()}
    allied = {k: int(pl.get('kills') or 0) for k, pl in unique.items() if alliance and str(pl.get('allianceName') or '').strip().casefold() == alliance}
    return dict(id=str(data.get('albionId')), at=moment(data.get('startedAt')) or 0, alliance=alliance, guild=guild, allied=allied, manual=True)


def aggregate(battles):
    members, allied_all = {}, set()
    guild_kills = alliance_kills = guild_deaths = 0
    for battle in battles:
        allied_all.update(battle['allied'])
        alliance_kills += sum(battle['allied'].values())
        for key, (name, kills, deaths) in battle['guild'].items():
            row = members.setdefault(key, dict(name=name, kills=0, deaths=0, battles=0))
            row['kills'] += kills
            row['deaths'] += deaths
            row['battles'] += 1
            guild_kills += kills
            guild_deaths += deaths
    ranked = sorted(members.values(), key=lambda m: (-m['kills'], m['deaths'], m['name'].casefold()))
    alliance = next((b['alliance'] for b in battles if b['alliance']), '')
    return dict(battles=len(battles), guild_players=len(members), alliance_players=len(allied_all), guild_kills=guild_kills,
                alliance_kills=alliance_kills, guild_deaths=guild_deaths, alliance=alliance, members=ranked)


def activity_windows(document, now=None):
    """每场 MASS 的统计区间：开始到结束；没有结束时间就取“下一场开始”与“当天 24 点”中较早者（临时边界）。"""
    now = time.time() if now is None else now
    rows = []
    for mid, value in (document or {}).get('activities', {}).items():
        start = stamp(value.get('start'))
        if not start:
            continue
        state = value.get('state') or {}
        end = stamp(state.get('sealedAt') or value.get('sealedAt') or value.get('end'))
        rows.append(dict(id=mid, name=str(value.get('name') or 'MASS'), start=start, end=end if end >= start else 0))
    rows.sort(key=lambda a: (a['start'], a['id']))
    for i, row in enumerate(rows):
        midnight = (datetime.fromtimestamp(row['start'], BJ).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).timestamp()
        row['provisional'] = not row['end']
        if not row['end']:
            row['end'] = min(now, midnight)
        if i + 1 < len(rows):
            row['end'] = min(row['end'], rows[i + 1]['start'])
    return rows


class MassSeals:
    def __init__(self, db):
        self.db = db
        db.execute(SCHEMA)
        db.commit()

    @staticmethod
    def seal_id(kind, key):
        return f'{kind}:{key}'

    def sealed_map(self):
        return {r[0]: r[1] for r in self.db.execute('SELECT id,sealed_at FROM mass_record_seals')}

    def candidates(self, source, document, now=None):
        battles = load_battles(source)
        sealed = self.sealed_map()
        out = []
        for a in activity_windows(document, now):
            inside = [b for b in battles if a['start'] <= b['at'] < a['end']]
            sid = self.seal_id('mass', a['id'])
            out.append(dict(kind='mass', key=a['id'], id=sid, title=a['name'], start=a['start'], end=a['end'], provisional=a['provisional'],
                            battles=len(inside), sealed=sid in sealed, sealed_at=sealed.get(sid)))
        days = {}
        for b in battles:
            days.setdefault(datetime.fromtimestamp(b['at'], BJ).strftime('%Y-%m-%d'), []).append(b)
        for day, items in sorted(days.items(), reverse=True):
            start, end = day_bounds(day)
            sid = self.seal_id('day', day)
            out.append(dict(kind='day', key=day, id=sid, title=day, start=start, end=end, provisional=False, battles=len(items), sealed=sid in sealed, sealed_at=sealed.get(sid)))
        out.sort(key=lambda r: r['start'], reverse=True)
        return out

    def seal(self, kind, key, operator, source, document, end=None, now=None, squads=None, extra=None, attendance=None):
        now = time.time() if now is None else now
        if kind == 'mass':
            window = next((a for a in activity_windows(document, now) if a['id'] == key), None)
            if not window:
                raise SealError('找不到这场 MASS。')
            start, stop, title = window['start'], window['end'], window['name']
            if end:
                stop = stamp(end)
                if not stop or stop <= start:
                    raise SealError('结束时间必须晚于开始时间。')
        elif kind == 'day':
            start, stop = day_bounds(key)
            title = key
        else:
            raise SealError('封存类型只能是按场或按天。')
        if kind == 'day':
            if start > now:
                raise SealError('这一天还没开始，不能封存。')
            stop = min(stop, now + 1)    # 当天可以随时封存：只统计到现在已经刷新出来的战报；之后又有战报，重新封存即可刷新
        elif stop > now + 60:
            raise SealError('这段时间还没结束，不能封存。')
        battles = [b for b in load_battles(source) if start <= b['at'] < stop]
        have = {b['id'] for b in battles}
        added = [b for b in (extra or []) if b['id'] not in have]      # 管理员补充的战报（已在窗内的不重复算）
        battles = sorted(battles + added, key=lambda b: (b['at'], b['id']))
        if not battles:
            raise SealError(_T('这段时间内没有符合规则的战报（整场 ≥100 人、⟦guild⟧所属联盟 ≥60 人）。可以在下面补充战报编号。'))
        snapshot = aggregate(battles)
        if added:
            snapshot['extra_battles'] = [b['id'] for b in added]
        if attendance:      # 出勤标记：迟到、填表未来、不填表自己来了、备选
            snapshot['attendance'] = attendance
        if squads:      # 封存时一并保存公会各队配置（谁在几队、什么武器、指挥/炸弹队），成员站“MASS记录”左右滑动查看
            snapshot['squads'] = squads
        sid = self.seal_id(kind, key)
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO mass_record_seals VALUES(?,?,?,?,?,?,?,?,?)',
                            (sid, kind, str(key), title, start, stop, now, str(operator or ''), json.dumps(snapshot, ensure_ascii=False)))
        return dict(id=sid, sealed_at=now, **{k: v for k, v in snapshot.items() if k not in ('members', 'squads', 'attendance')})

    def unseal(self, seal_id):
        with self.db:
            if not self.db.execute('DELETE FROM mass_record_seals WHERE id=?', (seal_id,)).rowcount:
                raise SealError('这条记录没有封存。')

    def records(self):
        """成员可见：已封存的记录，新的在前。不含封存人（后台操作人的 KOOK 账号不给成员看）。"""
        rows = self.db.execute('SELECT id,kind,key,title,start,end,sealed_at,snapshot FROM mass_record_seals ORDER BY start DESC, sealed_at DESC').fetchall()
        return [dict(id=r[0], kind=r[1], key=r[2], title=r[3], start=r[4], end=r[5], sealed_at=r[6], **json.loads(r[7])) for r in rows]
