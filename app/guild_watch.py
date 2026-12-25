"""关注其他公会的战报（后台设置，成员站查看）。

- 后台选择要关注的公会，并给每个公会单独设“公会最少出勤”；整场战斗总人数固定要求 ≥100。可以把几个公会合并成一组（例如 Boar Army 的 1 会和 2 会：一个指挥、一起 MASS），按联盟战报显示。
- 概览：每个公会只给出简约的 KD 与出勤人数；点进某一场再看详细出勤。
- 详情：出勤名单取自 AlbionBB（含武器/击杀/死亡/fame），组队用官方击杀事件里的 GroupMembers（每次击杀时那支小队的完整成员）
  合并相近的小队反推；反推只在有击杀记录时可靠，没有击杀的人归入“未识别”。指挥（主/副 caller、炸弹队指挥）在后台设置一次，所有战报通用。
只读调用官方接口；结果存在 mass 存储库（trial_shared 的 SQLite）里，不碰账本、不碰 albion.sqlite3。
"""
import asyncio
import json
import re
import time

GUILD_ID = re.compile(r'[A-Za-z0-9_-]{16,40}')
MAX_GUILDS = 30
DEFAULT_MIN = 40            # 默认的“该公会出勤人数”门槛，后台可按公会自定义
MIN_TOTAL = 100             # 整场战斗总人数至少 100（固定规则）
BATTLE_PAGES = 2            # 每个公会最多翻 2 页（100 场）去找符合条件的战斗
DETAIL_VERSION = 4          # 详情缓存格式版本，改算法时加 1
ROLE_ORDER = {'tank': 0, 'support': 1, 'healer': 2, 'dps': 3, 'battle_mount': 4, 'unknown': 5}   # 和我们 MASS 组队表一样：坦克、辅助、治疗、输出


def display_role(player, team=None):
    """战报里每个人的位置（坦克/辅助/治疗/输出）。以“我们自己的组队配置”为准：武器在公会的组队配置里放在哪个位置，所有公会的战报就按那个位置显示
    （例如召影法杖在我们的配置里是辅助，就一律显示辅助，不再跟着 AlbionBB 的“远程输出”走）。
    team = {武器: [位置…]}（见 GuildWatch.team_roles）：一把武器在配置里只有一个位置就直接用；在多个位置出现过（如锤杖既当坦克也当辅助）
    就看战报给的职责是不是其中之一，是就用它，不是就用配置里最常用的位置。战争坐骑按战报职责，不看武器。"""
    explicit=role_key(player.get('role_key'))
    if explicit=='unknown':explicit=role_key(player.get('role'))
    raw_weapon=player.get('weapon')
    weapon=base_weapon(raw_weapon.get('type') or raw_weapon.get('id') if isinstance(raw_weapon,dict) else raw_weapon)
    if team and weapon in team and explicit!='battle_mount':
        roles=team[weapon]
        return roles[0] if len(roles)==1 else explicit if explicit in roles else roles[0]
    if explicit!='unknown':return explicit
    # Display-only fallback for old AlbionBB records without a role; no reward/achievement changes.
    if not weapon:return 'unknown'
    if 'HOLYSTAFF' in weapon or 'NATURESTAFF' in weapon:return 'healer'
    if any(k in weapon for k in ('ARCANE','ENIGMATICORB','DUALMACE_AVALON','CURSEDSTAFF_UNDEAD','ICECRYSTAL_UNDEAD','SHAPESHIFTER_SET2')):return 'support'
    if any(k in weapon for k in ('MACE','HAMMER','QUARTERSTAFF','DOUBLEBLADEDSTAFF')):return 'tank'
    if 'BATTLE_MOUNT' in weapon or '_MOUNT_' in weapon:return 'battle_mount'
    return 'dps'


def role_key(role):
    """AlbionBB 的职责（tank/healer/support/range/melee…）归并成 MASS 表里的四种。"""
    value = str(role or '').strip().lower().replace(' ', '')
    if value in ('tank', 'healer', 'support'):
        return value
    if value in ('range', 'melee', 'dps', 'ranged', 'damage'):
        return 'dps'
    if value in ('battlemount', 'battle_mount', 'mount'):
        return 'battle_mount'
    return 'unknown'

_team_cache = {}
ROLE_PRIORITY = ('tank', 'support', 'healer', 'dps', 'battle_mount')


def team_weapon_roles(data):
    """从组队配置（所有模板 + 所有活动当前的配置，含主武器和备选武器）统计：每把武器放在哪个位置，按出现次数从多到少。"""
    counts = {}
    configs = [t.get('config') or {} for t in (data.get('templates') or {}).values()]
    configs += [((a.get('state') or {}).get('massConfig') or {}) for a in (data.get('activities') or {}).values()]
    for cfg in configs:
        for team in cfg.get('teams') or []:
            for slot in team.get('slots') or []:
                role = role_key(slot.get('role'))
                if role == 'unknown':
                    continue
                for item in [slot.get('equipment'), *(slot.get('alts') or [])]:
                    weapon = base_weapon(item)
                    if weapon and weapon != 'ROLE_LOOTER':
                        counts.setdefault(weapon, {}).setdefault(role, 0)
                        counts[weapon][role] += 1
    return {w: sorted(c, key=lambda r: (-c[r], ROLE_PRIORITY.index(r) if r in ROLE_PRIORITY else 9)) for w, c in counts.items()}


EVENT_PAGE = 51
EVENT_PAGES = 10            # 最多读 510 条击杀事件；超出会标记 truncated
SUMMARY_TTL = 300           # 超过这么久没取过新战报，成员打开页面时在后台取一次
SUMMARY_WARM = 600          # 后台每个公会隔这么久取一次新战报
KEEP_DAYS = 30              # 概览显示并保存最近多少天
PAGE_SIZE = 50
LIVE_WINDOW = 7200          # 开战两小时内官方数据还在变，之后存下就不再改
CATCH_UP_PAGES = 10         # 取新战报一次最多往回读几页
MAX_OFFSET = 6000           # 补历史最多翻到这里
BACKFILL_PAGES = 15         # 后台每轮补几页历史
BACKFILL_GAP = 12           # 两页之间歇多久，避免官方接口限流
MAX_SHOWN = 300
_sync_inflight = {}

SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS watch_guilds(
      guild_id TEXT PRIMARY KEY, name TEXT NOT NULL, alliance TEXT NOT NULL DEFAULT '',
      min_players INTEGER NOT NULL, added_at REAL NOT NULL, added_by TEXT NOT NULL DEFAULT '')''',
    '''CREATE TABLE IF NOT EXISTS watch_roles(
      guild_id TEXT NOT NULL, role TEXT NOT NULL, name TEXT NOT NULL, position INTEGER NOT NULL,
      PRIMARY KEY(guild_id, role, name))''',
    '''CREATE TABLE IF NOT EXISTS watch_detail_cache(
      battle_id TEXT NOT NULL, guild_id TEXT NOT NULL, fetched_at REAL NOT NULL, data TEXT NOT NULL,
      PRIMARY KEY(battle_id, guild_id))''',
)


class WatchError(ValueError):
    pass


def norm(name):
    return str(name or '').strip().casefold()


def base_weapon(item_type):
    """T8_2H_LONGBOW@1 -> T8_2H_LONGBOW；统一成 T8 方便和网站的武器图标/名称对上。"""
    value = str(item_type or '').split('@')[0]
    return re.sub(r'^T\d_', 'T8_', value) if value else ''


def iso_to_epoch(value):
    from datetime import datetime, timezone
    try:
        return datetime.strptime(str(value)[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0.0


def infer_squads(events, guild_ids):
    """从击杀事件反推小队：每次击杀的 GroupMembers 就是当时那支小队的完整名单。
    名单相互重叠 ≥60%（按较小者算）就合并，得到若干队；返回 [set(小写名字), ...]，按人数从多到少。"""
    groups = []
    for event in events:
        killer = event.get('Killer') or {}
        if killer.get('GuildId') not in guild_ids:
            continue
        names = {norm(m.get('Name')) for m in (event.get('GroupMembers') or []) if m.get('Name')}
        names.add(norm(killer.get('Name')))
        names.discard('')
        if names:
            groups.append(names)
    groups.sort(key=len, reverse=True)
    clusters = []
    for group in groups:
        best, ratio = None, 0.0
        for cluster in clusters:
            overlap = len(group & cluster) / min(len(group), len(cluster))
            if overlap > ratio:
                best, ratio = cluster, overlap
        if best is not None and ratio >= 0.6:
            best |= group
        else:
            clusters.append(set(group))
    clusters.sort(key=len, reverse=True)
    return clusters


def event_weapons(events):
    """从事件里按名字统计出现次数最多的主手武器，作为 AlbionBB 缺武器时的补充。"""
    tally = {}
    for event in events:
        people = [event.get('Killer'), event.get('Victim')] + list(event.get('Participants') or []) + list(event.get('GroupMembers') or [])
        for person in people:
            if not isinstance(person, dict) or not person.get('Name'):
                continue
            weapon = base_weapon(((person.get('Equipment') or {}).get('MainHand') or {}).get('Type'))
            if weapon:
                counts = tally.setdefault(norm(person['Name']), {})
                counts[weapon] = counts.get(weapon, 0) + 1
    return {name: max(counts, key=counts.get) for name, counts in tally.items()}


class GuildWatch:
    def __init__(self, db):
        self.db = db

        with db:
            for statement in SCHEMA:
                db.execute(statement)
            db.execute('CREATE TABLE IF NOT EXISTS watch_battles (guild_id TEXT NOT NULL,battle_id TEXT NOT NULL,started REAL NOT NULL,start TEXT NOT NULL,total INTEGER NOT NULL,attendance INTEGER NOT NULL,kills INTEGER NOT NULL,deaths INTEGER NOT NULL,fame INTEGER NOT NULL,names TEXT NOT NULL,PRIMARY KEY(guild_id,battle_id))')
            db.execute('CREATE TABLE IF NOT EXISTS watch_sync (guild_id TEXT PRIMARY KEY,newest REAL NOT NULL,offset INTEGER NOT NULL,done INTEGER NOT NULL,updated REAL NOT NULL,error TEXT NOT NULL)')
            db.execute('DROP TABLE IF EXISTS watch_summary_cache')      # 旧的整份概览缓存，已被逐场保存取代
            columns = {row[1] for row in db.execute('PRAGMA table_info(watch_guilds)')}
            if 'merge_into' not in columns:      # 老库升级：合并公会
                db.execute("ALTER TABLE watch_guilds ADD COLUMN merge_into TEXT NOT NULL DEFAULT ''")

    # ---- 后台：关注的公会 ----

    def team_roles(self):
        """我们自己的组队配置里的“武器 -> 位置”。组队配置没变（共享库的 revision 没变）就用缓存。读不到就返回空（退回原来的判断）。"""
        try:
            row = self.db.execute('SELECT revision FROM trial_state ORDER BY id LIMIT 1').fetchone()
            if not row:
                return {}
            key = (id(self.db), row[0])
            if _team_cache.get('key') != key:
                data = json.loads(self.db.execute('SELECT data FROM trial_state ORDER BY id LIMIT 1').fetchone()[0])
                _team_cache.update(key=key, map=team_weapon_roles(data))
            return _team_cache['map']
        except Exception:
            return {}
    def guilds(self):
        rows = self.db.execute('SELECT guild_id,name,alliance,min_players,added_at,added_by,merge_into FROM watch_guilds ORDER BY name COLLATE NOCASE').fetchall()
        return [dict(guild_id=r[0], name=r[1], alliance=r[2], min_players=r[3], added_at=r[4], added_by=r[5], merge_into=r[6], roles=self.roles(r[0])) for r in rows]

    def groups(self):
        """合并后的“战报单位”：没有被合并的公会各自是一组；被合并的公会并入它所属的那一组（共用门槛、指挥、战报）。"""
        guilds = self.guilds()
        known = {g['guild_id'] for g in guilds}
        primaries = [g for g in guilds if not g['merge_into'] or g['merge_into'] not in known or g['merge_into'] == g['guild_id']]
        out = []
        for primary in primaries:
            members = [primary] + [g for g in guilds if g['merge_into'] == primary['guild_id'] and g['guild_id'] != primary['guild_id']]
            out.append(dict(primary, members=members, ids={m['guild_id'] for m in members}, names=[m['name'] for m in members],
                            display=' + '.join(m['name'] for m in members)))
        return out

    @staticmethod
    def _min(value):
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise WatchError('最少参战人数请输入整数。')
        if not 1 <= number <= 500:
            raise WatchError('最少参战人数应在 1 到 500 之间。')
        return number

    def add(self, guild_id, name, alliance='', min_players=DEFAULT_MIN, operator=''):
        guild_id = str(guild_id or '').strip()
        name = str(name or '').strip()
        if not GUILD_ID.fullmatch(guild_id) or not 1 <= len(name) <= 80:
            raise WatchError('公会信息不正确，请重新搜索后选择。')
        minimum = self._min(min_players)
        if self.db.execute('SELECT 1 FROM watch_guilds WHERE guild_id=?', (guild_id,)).fetchone():
            raise WatchError('这个公会已经在关注列表里。')
        if self.db.execute('SELECT COUNT(*) FROM watch_guilds').fetchone()[0] >= MAX_GUILDS:
            raise WatchError(f'最多关注 {MAX_GUILDS} 个公会。')
        with self.db:
            self.db.execute('INSERT INTO watch_guilds(guild_id,name,alliance,min_players,added_at,added_by) VALUES(?,?,?,?,?,?)',
                            (guild_id, name, str(alliance or '')[:80], minimum, time.time(), str(operator or '')[:80]))
        return {'ok': True}

    def set_min(self, guild_id, min_players):
        minimum = self._min(min_players)
        with self.db:
            changed = self.db.execute('UPDATE watch_guilds SET min_players=? WHERE guild_id=?', (minimum, str(guild_id))).rowcount
        if not changed:
            raise WatchError('找不到这个关注的公会。')
        return {'ok': True}

    def set_merge(self, guild_id, into=''):
        """把一个公会并入另一个公会（例如 Boar Army II 并入 Boar Army：一个指挥、一起 MASS）；into 为空 = 取消合并。"""
        guild_id, into = str(guild_id), str(into or '')
        guilds = {g['guild_id']: g for g in self.guilds()}
        if guild_id not in guilds:
            raise WatchError('找不到这个关注的公会。')
        if into:
            if into == guild_id or into not in guilds:
                raise WatchError('请选择另一个已关注的公会来合并。')
            if guilds[into]['merge_into']:
                raise WatchError('目标公会本身已经被合并，请选它所在的那一组。')
            if any(g['merge_into'] == guild_id for g in guilds.values()):
                raise WatchError('这个公会下面已经合并了别的公会，请先取消那些合并。')
        with self.db:
            self.db.execute('UPDATE watch_guilds SET merge_into=? WHERE guild_id=?', (into, guild_id))
            self.db.execute('DELETE FROM watch_detail_cache WHERE guild_id IN (?,?)', (guild_id, into or guild_id))
            if into:
                self.db.execute('DELETE FROM watch_roles WHERE guild_id=?', (guild_id,))       # 被合并的公会用主公会的指挥
        return {'ok': True}

    def remove(self, guild_id):
        guild_id = str(guild_id)
        with self.db:
            changed = self.db.execute('DELETE FROM watch_guilds WHERE guild_id=?', (guild_id,)).rowcount
            self.db.execute("UPDATE watch_guilds SET merge_into='' WHERE merge_into=?", (guild_id,))
            self.db.execute('DELETE FROM watch_roles WHERE guild_id=?', (guild_id,))
            self.db.execute('DELETE FROM watch_detail_cache WHERE guild_id=?', (guild_id,))
            self.db.execute('DELETE FROM watch_battles WHERE guild_id=?', (guild_id,))
            self.db.execute('DELETE FROM watch_sync WHERE guild_id=?', (guild_id,))
        if not changed:
            raise WatchError('找不到这个关注的公会。')
        return {'ok': True}

    # ---- 指挥（公会/合并组级，设置一次，所有战报通用）：主 caller 1 人；副 caller 可选、可多个；炸弹队指挥可多个 ----
    # 看战报时：主 caller 在场 → 他所在的队默认 1 队；主 caller 不在 → 第一个在场的副 caller 当指挥（所在队 1 队）；
    # 炸弹队指挥所在的队自动标为炸弹队，指挥就是他。
    def roles(self, guild_id):
        out = {'main': '', 'deputies': [], 'bombs': []}
        for role, name in self.db.execute('SELECT role,name FROM watch_roles WHERE guild_id=? ORDER BY position', (str(guild_id),)):
            if role == 'main':
                out['main'] = name
            else:
                out['deputies' if role == 'deputy' else 'bombs'].append(name)
        return out

    @staticmethod
    def _names(value):
        if isinstance(value, str):
            value = re.split(r'[,，、\n]+', value)
        names, seen = [], set()
        for name in value or ():
            name = str(name or '').strip()
            if name and norm(name) not in seen:
                seen.add(norm(name))
                names.append(name)
        return names

    def set_roles(self, guild_id, main='', deputies=(), bombs=(), operator=''):
        guild_id = str(guild_id)
        row = self.db.execute('SELECT merge_into FROM watch_guilds WHERE guild_id=?', (guild_id,)).fetchone()
        if not row:
            raise WatchError('这个公会不在关注列表里。')
        if row[0]:
            raise WatchError('这个公会已合并到别的公会，请在合并后的那一组里设置指挥。')
        main = str(main or '').strip()
        deputies, bombs = self._names(deputies), self._names(bombs)
        everyone = ([main] if main else []) + deputies + bombs
        if any(len(n) > 100 for n in everyone):
            raise WatchError('ID 太长。')
        if len(deputies) > 8 or len(bombs) > 12:
            raise WatchError('副 caller 最多 8 人，炸弹队指挥最多 12 人。')
        if len({norm(n) for n in everyone}) != len(everyone):
            raise WatchError('同一个 ID 不能同时担任多个指挥。')
        with self.db:
            self.db.execute('DELETE FROM watch_roles WHERE guild_id=?', (guild_id,))
            rows = ([('main', main)] if main else []) + [('deputy', n) for n in deputies] + [('bomb', n) for n in bombs]
            for position, (role, name) in enumerate(rows):
                self.db.execute('INSERT INTO watch_roles VALUES(?,?,?,?)', (guild_id, role, name, position))
        return {'ok': True}

    def _apply_roles(self, result, guild_id, roles=None):
        roles = roles if roles is not None else self.roles(guild_id)
        main, deputies, bombs = norm(roles['main']), [norm(n) for n in roles['deputies']], {norm(n) for n in roles['bombs']}
        owner = {norm(p['name']): s for s in result['squads'] for p in s['players']}      # 名字 -> 所在小队
        commander, kind = '', ''
        if main and main in owner:
            commander, kind = main, 'main'
        else:
            for name in deputies:
                if name in owner:
                    commander, kind = name, 'deputy'
                    break
        for squad in result['squads']:
            team = self.team_roles()
            for p in squad['players']:
                p['role_key'] = display_role(p, team)
            squad['players'].sort(key=lambda p: (ROLE_ORDER[p['role_key']], -int(p.get('kills') or 0), p['name'].casefold()))
            real = squad['key'] != 'unassigned'
            squad['caller'], squad['bomb'] = '', False
            for p in squad['players']:
                n = norm(p['name'])
                p['call'] = 'main' if n == main else 'deputy' if n in deputies else 'bomb' if n in bombs else ''
            if not real:
                continue
            lead = next((p['name'] for p in squad['players'] if norm(p['name']) == commander), '')
            bomb_leads = [p['name'] for p in squad['players'] if p['call'] == 'bomb']
            if lead:
                squad['caller'] = lead
            elif bomb_leads:
                squad['caller'], squad['bomb'] = bomb_leads[0], True
        real_squads = [s for s in result['squads'] if s['key'] != 'unassigned']
        rest = [s for s in result['squads'] if s['key'] == 'unassigned']
        # 默认顺序：指挥所在的主团是 1 队，其余普通队伍按人数，炸弹队统一放在所有队伍最后；指挥排在自己那一队的第一位
        is_lead = lambda s: bool(commander and s['caller'] and norm(s['caller']) == commander)
        lead_squads = [s for s in real_squads if is_lead(s)]
        bomb_squads = [s for s in real_squads if s['bomb'] and not is_lead(s)]
        others = [s for s in real_squads if not is_lead(s) and not s['bomb']]
        real_squads = lead_squads + others + bomb_squads      # 主团 1 队 → 其余普通队按人数 → 炸弹队统一放在所有队伍最后
        for number, squad in enumerate(real_squads, 1):
            squad['label'] = str(number)
            if squad['caller']:
                squad['players'].sort(key=lambda p: 0 if norm(p['name']) == norm(squad['caller']) else 1)    # 稳定排序：其余人保持 坦克→辅助→治疗→输出
        result['squads'] = real_squads + rest
        result['roles'] = roles
        result['main_caller'] = next((p['name'] for s in result['squads'] for p in s['players'] if norm(p['name']) == commander), '')
        result['commander_role'] = kind
        return result

    # ---- 官方接口：搜索公会 / 概览 / 详情 ----
    @staticmethod
    async def search(source, name):
        name = str(name or '').strip()
        if not 2 <= len(name) <= 80:
            raise WatchError('请输入至少 2 个字符的公会名称。')
        data = await source.get('/search', {'q': name}, ttl=300)
        found = data.get('guilds') if isinstance(data, dict) else None
        if not isinstance(found, list):
            raise WatchError('搜索数据格式异常，请稍后再试。')
        return [dict(guild_id=g.get('Id'), name=g.get('Name'), alliance=g.get('AllianceName') or '') for g in found[:10] if GUILD_ID.fullmatch(str(g.get('Id', '')))]

    # ---- 概览：战斗逐场存进库里，成员看的是最近一个月的累积记录；每次只向官方接口要新的 ----
    def _state(self, guild_id):
        row = self.db.execute('SELECT newest,offset,done,updated,error FROM watch_sync WHERE guild_id=?', (guild_id,)).fetchone()
        return dict(zip(('newest', 'offset', 'done', 'updated', 'error'), row)) if row else None

    def _save_state(self, guild_id, state):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO watch_sync VALUES(?,?,?,?,?,?)', (guild_id, state['newest'], state['offset'], state['done'], state['updated'], state['error']))

    def _store(self, guild_id, battles, now):
        """只存总人数 ≥100 且该公会有人参战的场次。存过的不再改；开战不到 LIVE_WINDOW 的数据官方还在变，允许覆盖。"""
        with self.db:
            for battle in battles:
                players = battle.get('players') or {}
                started = iso_to_epoch(battle.get('startTime'))
                if len(players) < MIN_TOTAL or not started or started < now - KEEP_DAYS * 86400:
                    continue
                mine = [p for p in players.values() if p.get('guildId') == guild_id]
                if not mine:
                    continue
                stats = (battle.get('guilds') or {}).get(guild_id) or {}
                verb = 'REPLACE' if now - started < LIVE_WINDOW else 'IGNORE'
                self.db.execute('INSERT OR %s INTO watch_battles VALUES(?,?,?,?,?,?,?,?,?,?)' % verb,
                                (guild_id, str(battle['id']), started, battle.get('startTime') or '', len(players), len(mine), int(stats.get('kills') or 0), int(stats.get('deaths') or 0),
                                 sum(int(p.get('killFame') or 0) for p in mine), json.dumps([p.get('name') for p in mine if p.get('name')], ensure_ascii=False)))

    async def _sync_new(self, source, guild_id):
        """从最新一页往回读，读到上次已经覆盖的时间就停。第一次只读一页，更早的交给后台补历史。"""
        now = time.time()
        state = self._state(guild_id) or dict(newest=0.0, offset=PAGE_SIZE, done=0, updated=0.0, error='')
        stop = state['newest'] - LIVE_WINDOW if state['newest'] else None
        newest, reached = state['newest'], False
        try:
            for page in range(CATCH_UP_PAGES):
                chunk = await source.battles(guild_id, offset=page * PAGE_SIZE, limit=PAGE_SIZE)
                self._store(guild_id, chunk, now)
                times = [t for t in (iso_to_epoch(b.get('startTime')) for b in chunk) if t]
                newest = max([newest] + times)
                if stop is None or len(chunk) < PAGE_SIZE or (times and min(times) <= stop):
                    reached = True
                    if stop is None:
                        state['done'] = int(len(chunk) < PAGE_SIZE)
                    break
        except Exception as error:      # 接口限流/超时：保留已存的记录，下次再取
            state.update(error=str(error)[:120], updated=now)
            self._save_state(guild_id, state)
            return False
        if not reached:      # 隔得太久，新增超过上限：让补历史从这里接着往回读，不留空档
            state.update(done=0, offset=CATCH_UP_PAGES * PAGE_SIZE)
        state.update(newest=newest, updated=now, error='')
        self._save_state(guild_id, state)
        with self.db:
            self.db.execute('DELETE FROM watch_battles WHERE started<?', (now - KEEP_DAYS * 86400,))
        return True

    def _sync_once(self, source, guild_id):
        task = _sync_inflight.get((id(self.db), guild_id))
        if task and not task.done():
            return task
        task = asyncio.ensure_future(self._sync_new(source, guild_id))
        task.add_done_callback(lambda t: t.cancelled() or t.exception())
        _sync_inflight[(id(self.db), guild_id)] = task
        return task

    async def _backfill_page(self, source, guild_id):
        """往回补一页历史。返回 False 表示这次没读到。"""
        state = self._state(guild_id)
        if not state or state['done']:
            return True
        now = time.time()
        try:
            chunk = await source.battles(guild_id, offset=state['offset'], limit=PAGE_SIZE)
        except Exception:
            return False
        self._store(guild_id, chunk, now)
        state = self._state(guild_id)
        times = [t for t in (iso_to_epoch(b.get('startTime')) for b in chunk) if t]
        state['offset'] += PAGE_SIZE
        if len(chunk) < PAGE_SIZE or (times and min(times) < now - KEEP_DAYS * 86400) or state['offset'] >= MAX_OFFSET:
            state['done'] = 1
        self._save_state(guild_id, state)
        return True

    def _summary(self, group):
        ids = sorted(group['ids'])
        marks = ','.join('?' * len(ids))
        rows = self.db.execute('SELECT battle_id,started,start,total,attendance,kills,deaths,fame,names FROM watch_battles WHERE guild_id IN (%s) AND started>=?' % marks,
                               ids + [time.time() - KEEP_DAYS * 86400]).fetchall()
        merged = {}
        for bid, started, start, total, attendance, kills, deaths, fame, names in rows:      # 合并的公会同一场只算一次，人数和击杀相加
            item = merged.setdefault(bid, dict(id=bid, started=started, start=start, total_players=total, attendance=0, kills=0, deaths=0, fame=0, names=[]))
            item['total_players'] = max(item['total_players'], total)
            item['attendance'] += attendance
            item['kills'] += kills
            item['deaths'] += deaths
            item['fame'] += fame
            item['names'].append(names)
        battles = sorted((b for b in merged.values() if b['attendance'] >= group['min_players']), key=lambda b: -b['started'])[:MAX_SHOWN]
        people = {}
        for battle in battles:
            for raw in battle.pop('names'):
                for name in json.loads(raw):
                    people[norm(name)] = name
            battle.pop('started')
            battle['kd'] = round(battle['kills'] / battle['deaths'], 2) if battle['deaths'] else None
        total_k = sum(b['kills'] for b in battles)
        total_d = sum(b['deaths'] for b in battles)
        states = [self._state(i) for i in ids]
        error = next((s['error'] for s in states if s and s['error']), '')
        return dict(guild_id=group['guild_id'], name=group['display'], alliance=group['alliance'], min_players=group['min_players'], roles=group['roles'],
                    merged=[dict(guild_id=m['guild_id'], name=m['name']) for m in group['members'][1:]], battles=battles,
                    error=error if not battles else '', members=sorted(people.values(), key=str.casefold)[:400],
                    days=KEEP_DAYS, loading_history=any(not s or not s['done'] for s in states),
                    summary=dict(battles=len(battles), kills=total_k, deaths=total_d, kd=round(total_k / total_d, 2) if total_d else None,
                                 avg_attendance=round(sum(b['attendance'] for b in battles) / len(battles)) if battles else 0,
                                 unique_players=len(people), min_total=MIN_TOTAL))

    async def overview(self, source):
        """直接读库返回；很久没更新的公会在后台取新战报。只有从没读过的公会才让这次请求等第一页。"""
        out = []
        for group in self.groups():
            waiting = []
            for guild_id in sorted(group['ids']):
                state = self._state(guild_id)
                if not state or not state['newest']:
                    waiting.append(self._sync_once(source, guild_id))
                elif time.time() - state['updated'] >= SUMMARY_TTL:
                    self._sync_once(source, guild_id)
            if waiting:
                await asyncio.shield(asyncio.gather(*waiting))
            out.append(self._summary(group))
        return {'guilds': out}

    async def warm(self, source, pages=BACKFILL_PAGES, gap=BACKFILL_GAP):
        """后台定时任务：先给每个公会取新战报，再慢慢往回补一个月的历史。返回 (更新了几个公会, 补了几页)。"""
        ids = [g['guild_id'] for g in self.guilds()]
        blocked = lambda: getattr(source, 'blocked_until', 0) > time.monotonic()
        updated = 0
        for guild_id in ids:
            if blocked():
                return updated, 0
            state = self._state(guild_id)
            if state and state['newest'] and time.time() - state['updated'] < SUMMARY_WARM:
                continue
            updated += bool(await self._sync_once(source, guild_id))
        filled, failed = 0, set()
        while filled < pages:
            pending = [(s['offset'], g) for g in ids if g not in failed for s in [self._state(g)] if s and not s['done']]
            if not pending or blocked():
                break
            guild_id = min(pending)[1]      # 补得最少的先补，各公会齐头并进
            if filled:
                await asyncio.sleep(gap)
            if await self._backfill_page(source, guild_id):
                filled += 1
            else:
                failed.add(guild_id)
        return updated, filled

    async def detail(self, source, battle_id, guild_id, force=False):
        battle_id, guild_id = str(battle_id), str(guild_id)
        if not (battle_id.isascii() and battle_id.isdecimal() and len(battle_id) <= 20):
            raise WatchError('战斗编号无效。')
        group = next((g for g in self.groups() if g['guild_id'] == guild_id), None)
        if not group:
            raise WatchError('这个公会不在关注列表里。')
        row = self.db.execute('SELECT fetched_at,data FROM watch_detail_cache WHERE battle_id=? AND guild_id=?', (battle_id, guild_id)).fetchone()
        result = None
        if row and not force:
            result = json.loads(row[1])
            started = iso_to_epoch(result['battle'].get('start'))
            if result.get('v') != DETAIL_VERSION or time.time() - row[0] > (300 if time.time() - started < 3600 else 10 ** 9):   # 刚打完的战斗 5 分钟后重取，打完一小时以上的不再变
                result = None
        if result is None:
            result = await self._build(source, battle_id, group)
            with self.db:
                self.db.execute('INSERT OR REPLACE INTO watch_detail_cache VALUES(?,?,?,?)', (battle_id, guild_id, time.time(), json.dumps(result, ensure_ascii=False)))
        return self._apply_roles(result, guild_id)

    async def _build(self, source, battle_id, group):
        ids, names = group['ids'], {norm(n) for n in group['names']}
        info = await source.get('/battles/' + battle_id, ttl=300)
        if not isinstance(info, dict):
            raise WatchError('战斗数据格式异常，请稍后再试。')
        events, truncated = [], False
        for page in range(EVENT_PAGES):
            chunk = await source.get('/events/battle/' + battle_id, {'offset': page * EVENT_PAGE, 'limit': EVENT_PAGE}, ttl=600)
            if not isinstance(chunk, list):
                break
            events.extend(e for e in chunk if isinstance(e, dict))
            if len(chunk) < EVENT_PAGE:
                break
        else:
            truncated = True
        weapons = event_weapons(events)
        players = {}
        try:   # AlbionBB：武器 / 职责 / 击杀死亡 / fame 一次拿全
            bb = await source.get('/bb/battles/' + battle_id, ttl=300)
        except Exception:
            bb = None
        if isinstance(bb, dict) and isinstance(bb.get('players'), list):
            for p in bb['players']:
                if norm(p.get('guildName')) in names and p.get('name'):
                    weapon = base_weapon((p.get('weapon') or {}).get('type') if isinstance(p.get('weapon'), dict) else p.get('weapon'))
                    players[norm(p['name'])] = dict(name=p['name'], guild=p.get('guildName') or '', kills=int(p.get('kills') or 0), deaths=int(p.get('deaths') or 0),
                                                    fame=int(p.get('killFame') or 0), weapon=weapon or weapons.get(norm(p['name']), ''), role=str(p.get('role') or ''), ip=int(p.get('ip') or 0))
        if not players:   # 回退：官方战斗里只有击杀/死亡/fame，武器靠事件补
            for p in (info.get('players') or {}).values():
                if p.get('guildId') in ids and p.get('name'):
                    players[norm(p['name'])] = dict(name=p['name'], guild=p.get('guildName') or '', kills=int(p.get('kills') or 0), deaths=int(p.get('deaths') or 0),
                                                    fame=int(p.get('killFame') or 0), weapon=weapons.get(norm(p['name']), ''), role='', ip=0)
        clusters = infer_squads(events, ids)
        member_of = {}
        for index, cluster in enumerate(clusters):
            for name in cluster:
                if name in players and name not in member_of:
                    member_of[name] = index
        # 没出现在击杀小队名单里的人（例如没有击杀的奶/辅助）：按 killFame 归队——同一支小队参与同样的击杀，fame 相同
        owners_by_fame = {}
        for name, index in member_of.items():
            counts = owners_by_fame.setdefault(players[name]['fame'], {})
            counts[index] = counts.get(index, 0) + 1
        leftovers, next_index = {}, len(clusters)
        for name, player in players.items():
            if name in member_of or player['fame'] <= 0:
                continue
            owners = owners_by_fame.get(player['fame'])
            if owners:
                member_of[name] = max(owners, key=owners.get)
            else:
                leftovers.setdefault(player['fame'], []).append(name)
        for names_left in leftovers.values():
            if len(names_left) >= 2:                      # 两人以上 fame 完全一样，且不属于任何已识别小队 → 另成一队
                for name in names_left:
                    member_of[name] = next_index
                next_index += 1
        squads = {}
        for name, player in players.items():
            index = member_of.get(name)
            squads.setdefault(index, []).append(player)

        team = self.team_roles()

        def by_role(p):   # 队内排序和 MASS 组队表一致：坦克、辅助、治疗、输出，同职责按击杀多到少
            p['role_key'] = display_role(p, team)
            return (ROLE_ORDER[p['role_key']], -p['kills'], p['name'].casefold())
        ordered = sorted((k for k in squads if k is not None), key=lambda k: -len(squads[k]))
        out_squads, number = [], 0
        for k in ordered:
            members = sorted(squads[k], key=by_role)
            number += 1
            out_squads.append(dict(key=min(norm(p['name']) for p in members), label=str(number), kills=sum(p['kills'] for p in members),
                                   deaths=sum(p['deaths'] for p in members), size=len(members), players=members))
        if None in squads:
            members = sorted(squads[None], key=by_role)
            out_squads.append(dict(key='unassigned', label='未识别', kills=sum(p['kills'] for p in members), deaths=sum(p['deaths'] for p in members), size=len(members), players=members))
        kills = sum(int(((info.get('guilds') or {}).get(i) or {}).get('kills') or 0) for i in ids)
        deaths = sum(int(((info.get('guilds') or {}).get(i) or {}).get('deaths') or 0) for i in ids)
        return dict(v=DETAIL_VERSION,
                    battle=dict(id=battle_id, start=info.get('startTime') or '', total_players=len(info.get('players') or {}), total_kills=int(info.get('totalKills') or 0),
                                guild_kills=kills, guild_deaths=deaths, guild_kd=round(kills / deaths, 2) if deaths else None),
                    guild=dict(guild_id=group['guild_id'], name=group['display'], guilds=group['names']), attendance=len(players), squads=out_squads, events_used=len(events), truncated=truncated)
