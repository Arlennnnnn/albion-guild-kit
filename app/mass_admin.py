"""公会后台的 MASS 管理：发布活动、调整队数/地点/配装、安排成员、管理模板。

数据在 TrialShared（site_trial.sqlite3）里，与成员站是同一份。后台不碰真实账本，也不做封存结算。
所有写入都走 TrialShared.patch 的乐观并发；遇到并发冲突会基于最新数据重算后再试。
"""
import copy
import json
import re
import secrets
import sqlite3
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from trial_shared import SharedConflict, TrialShared

BEIJING = timezone(timedelta(hours=8))
ROLES = ('tank', 'support', 'dps', 'healer', 'battle_mount')
CATALOG = Path(__file__).resolve().parent / 'assets/weapon-catalog/catalog.json'
LOOTER = {'equipment': 'ROLE_LOOTER', 'role': 'looter'}
SCOPE_DEFAULTS = {'reg': None, 'note': '', 'draftTeam': '', 'draftWeapon': 1, 'draftSlot': '', 'arrived': False,
                  'sealed': False, 'battles': 0, 'paid': 0, 'correction': False, 'selectedTeam': '',
                  'sealedSnapshot': None, 'sealedAt': None,
                  'selfSigned': {}}      # 成员自己报过名的人(规范化名字)：管理员代填的不在里面，拆卡券只发给这些人；旧场次没有这个字段，按旧规则


LATE_MINUTES = 20            # 默认组队时间：点“已进队”的时间比开组晚这么多分钟以上，就标“迟到”（每场 MASS 可以在后台单独设“组队时间”）
ROW_TAGS = ('walk_in', 'no_show')                 # 岗位上的人：不填表自己来了 / 填表未来
POOL_TAGS = ('standby', 'no_show', 'walk_in')     # 备选池里的人：备选 / 填表未来 / 不填表自己来了
# 炸弹队：挂在某一场 MASS 下的特殊队伍，存在 massConfig['bombs']，每支有队名、队长、人数(1–100)、名单和“锁定名单”开关。
# 自助报名始终按每场名单分流，锁定额外约束管理员排人；同一晚两场的炸弹队编号相同，队名/队长/名单/锁定在两场同步，报名各场独立。
BOMB_MAX = 4
FREE_ROLES = {'tank': ('坦克', 'Tank'), 'healer': ('奶妈', 'Healer'), 'support': ('辅助', 'Support'), 'dps': ('输出', 'DPS')}     # 自由位：限定岗位，成员报名后在这个岗位的武器里自己选一把


def free_role(equipment):
    """自由位的岗位（tank/healer/support/dps）；不是自由位返回空字符串。"""
    equipment = str(equipment or '')
    return equipment[5:].lower() if equipment.startswith('FREE_') and equipment[5:].lower() in FREE_ROLES else ''


BOMB_SIZES = (1, 100)      # 要求去掉炸弹队人数限制；100 只是防误填的保护上限
BOMB_ROSTER_MAX = 60


class MassError(ValueError):
    pass


def _norm(value):
    return unicodedata.normalize('NFKC', str(value)).strip().lower()


def _diff(before, after, path=()):
    """与成员站 sharedDiff 同义：逐叶子生成 patch 操作。"""
    if before == after:
        return []
    if isinstance(before, dict) and isinstance(after, dict):
        out = []
        for key in sorted(set(before) | set(after)):
            nxt = [*path, key]
            if key not in after:
                out.append({'path': nxt, 'oldExists': True, 'old': before[key], 'delete': True})
            elif key not in before:
                out.append({'path': nxt, 'oldExists': False, 'value': after[key]})
            else:
                out += _diff(before[key], after[key], nxt)
        return out
    return [{'path': list(path), 'oldExists': True, 'old': before, 'value': after}]


def _new_id(prefix):
    return f'{prefix}-{int(time.time() * 1000):x}-{secrets.token_hex(6)}'


class MassAdmin:
    def __init__(self, path, catalog=CATALOG, initialize=False):
        self.path = Path(path)
        self.catalog_path = Path(catalog)
        self.store = None
        self._equipment = None
        self.initialize=initialize

    # ---- 存储 ----
    def _store(self):
        if self.store is None:
            # The old deployment gateway backs up only the bot/ledger databases.
            # Preserve the independent MASS database before its first access after restart.
            if self.path.name=='mass.sqlite3' and self.path.is_file():
                folder=self.path.parent/'mass-backups'
                if folder.is_symlink():raise MassError('MASS备份目录无效。')
                folder.mkdir(exist_ok=True)
                target=folder/('mass-before-start-'+str(time.time_ns())+'.sqlite3')
                source=sqlite3.connect(self.path.resolve().as_uri()+'?mode=ro',uri=True)
                backup=sqlite3.connect(target)
                try:
                    source.backup(backup)
                    if backup.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise MassError('MASS备份完整性检查失败。')
                finally:backup.close();source.close()
                old=sorted(folder.glob('mass-before-start-*.sqlite3'))      # 文件名里是时间戳，按名字排序就是按时间排序
                for stale in old[:-14]:
                    try:stale.unlink()      # 只保留最近 14 份启动备份
                    except OSError:pass
            self.store = TrialShared(self.path)
            if self.initialize and not self.store.state()['initialized']:
                self.store.bootstrap('mass-server','desktop',dict(activities={},templates={},defaultActivityId='',ledger=[]))
        return self.store

    def close(self):
        if self.store:
            self.store.close()
            self.store = None

    def _audit(self, operator, action, detail):
        try:
            line = json.dumps({'at': datetime.now(BEIJING).isoformat(timespec='seconds'), 'operator': str(operator or ''),
                               'action': action, 'detail': detail}, ensure_ascii=False)
            with open(self.path.with_suffix('.mass-audit.jsonl'), 'a', encoding='utf-8') as fh:
                fh.write(line + '\n')
        except OSError:
            pass

    def _mutate(self, change, operator='', action='', detail=None):
        """读取最新数据 → change(data) 原地修改 → 计算差异 → patch；并发冲突时重试。"""
        store = self._store()
        for attempt in range(4):
            snap = store.state()
            if not snap['initialized']:
                raise MassError('共享数据尚未初始化：请先在成员站打开一次页面。')
            data = copy.deepcopy(snap['data'])
            result = change(data)
            operations = _diff(snap['data'], data)
            if not operations:
                return result
            try:
                store.patch(operations)
            except SharedConflict:
                if attempt == 3:
                    raise MassError('另一处刚修改了同一内容，请刷新后重试。')
                continue
            except ValueError as error:
                raise MassError(str(error))
            self._audit(operator, action, detail or {})
            return result

    # ---- 装备目录 ----
    def equipment(self):
        if self._equipment is None:
            items = []
            try:
                raw = json.loads(self.catalog_path.read_text(encoding='utf-8'))
                families = {f['id']: f['names'][0] for f in raw['families']}
                for w in raw['weapons']:
                    items.append({'id': w['id'], 'name': w['names'][0], 'en': w['names'][2], 'roles': w['roles'],
                                  'aliases': w.get('aliases', []), 'family': w['family'],
                                  'familyName': families[w['family']]})
            except (OSError, KeyError, ValueError):
                from mass_assets import EQUIPMENT
                items=copy.deepcopy(EQUIPMENT)
            else:
                from mass_assets import EQUIPMENT
                items.extend(copy.deepcopy(w) for w in EQUIPMENT if 'battle_mount' in w['roles'])
            items.append({'id': 'BATTLE_MOUNT', 'name': '战争坐骑', 'en': 'Battle mount', 'roles': ['battle_mount'], 'aliases': []})
            items.append({'id': 'ROLE_LOOTER', 'name': 'Looter', 'en': 'Looter', 'roles': ['looter'], 'aliases': ['looter', '捡包', '拾取'],
                          'family': 'looter', 'familyName': 'Looter'})      # Looter 和坦克/治疗一样是一种职业，放在队伍岗位里，占这队 20 人名额
            for role, (zh, en) in FREE_ROLES.items():      # 自由位：限定岗位（坦克只能选坦克武器……），成员自己选具体武器
                items.append({'id': 'FREE_' + role.upper(), 'name': '自由位·' + zh, 'en': 'Free · ' + en, 'roles': [role], 'aliases': ['自由位', '自由', 'free'],
                              'family': 'free', 'familyName': '自由位'})
            for item in items:
                if 'battle_mount' in item['roles']:
                    item.update(family='battle_mount', familyName='战争坐骑')
            self._equipment = items
        return self._equipment

    def _allowed(self, equipment, role):
        return any(w['id'] == equipment and role in w['roles'] for w in self.equipment())

    def _clean_alts(self, equipment, role, alts):
        """位置“几选一”：主武器之外最多再加 4 把备选，每把都必须能用于这个岗位类型。"""
        if not alts:
            return []
        if role == 'looter':
            raise MassError('Looter 岗位不能设几选一。')
        if free_role(equipment) or any(free_role(x) for x in alts if isinstance(alts, (list, tuple))):
            raise MassError('自由位已经是成员自己选武器，不能再设几选一。')
        if not isinstance(alts, (list, tuple)):
            raise MassError('备选武器格式不对。')
        out = []
        for item in alts:
            item = str(item)
            if item == equipment or item in out:
                continue
            if not self._allowed(item, role):
                raise MassError('备选武器与岗位类型不匹配：%s' % item)
            out.append(item)
        if len(out) > 4:
            raise MassError('每个位置最多再加 4 把备选武器。')
        return out

    # ---- 配置工具 ----
    @staticmethod
    def _builtin(data):
        base = data['activities'].get('demo-original') or next(iter(data['activities'].values()),None)
        if base:cfg = copy.deepcopy(base['state']['massConfig'])
        else:
            from mass_assets import DEFAULT_CONFIG
            cfg=copy.deepcopy(DEFAULT_CONFIG)
        cfg['special'] = []          # 新发布的场次不再有“独立 Looter 位”；要 Looter 就在模板里把岗位设成 Looter
        cfg.pop('bombs', None)
        return cfg

    def _template_config(self, data, template_id):
        if template_id == 'builtin':
            return self._builtin(data)
        template = data['templates'].get(template_id)
        if not template or template.get('kind') == 'bomb':
            raise MassError('找不到所选模板。')
        cfg = copy.deepcopy(template['config'])
        cfg['special'] = []
        cfg.pop('bombs', None)
        return cfg

    @staticmethod
    def resized(config, count):
        try:
            count = int(count)
        except (TypeError, ValueError):
            raise MassError('队数必须是 1–20。')
        if not 1 <= count <= 20:
            raise MassError('队数必须是 1–20。')
        out = copy.deepcopy(config)      # 旧场次的独立 Looter 位、炸弹队原样保留
        while len(out['teams']) < count:
            out['teams'].append({'id': 'team-%d' % (len(out['teams']) + 1), 'slots': copy.deepcopy(out['teams'][0]['slots'])})
        out['teams'] = out['teams'][:count]
        return out

    def _check_config(self, config):
        teams = config.get('teams') or []
        if not 1 <= len(teams) <= 20:
            raise MassError('每个配置需要 1–20 队。')
        ids = [t.get('id') for t in teams]
        if len(set(ids)) != len(ids) or any(not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', str(i or '')) for i in ids):
            raise MassError('队伍编号无效。')
        bombs = config.get('bombs') or []
        if len(bombs) > BOMB_MAX or len({b.get('id') for b in bombs} | set(ids)) != len(bombs) + len(ids):
            raise MassError('炸弹队编号无效。')
        for team in [*teams, *bombs]:
            if team in bombs:
                if not BOMB_SIZES[0] <= len(team.get('slots', [])) <= BOMB_SIZES[1]:
                    raise MassError('炸弹队人数需为 %d–%d 人。' % BOMB_SIZES)
            elif len(team.get('slots', [])) != 20:
                raise MassError('每队必须有 20 个岗位。')
            for slot in team['slots']:
                if not self._allowed(slot.get('equipment'), slot.get('role')):
                    raise MassError('岗位装备不在目录内：%s' % slot.get('equipment'))
                alts = self._clean_alts(slot['equipment'], slot['role'], slot.get('alts'))
                if alts:
                    slot['alts'] = alts
                else:
                    slot.pop('alts', None)

    @staticmethod
    def _squads(config):
        """大团各队 + 炸弹队（炸弹队排在后面）。"""
        return [*(config.get('teams') or []), *(config.get('bombs') or [])]

    @staticmethod
    def _row_keys(config):
        keys = [f'{t["id"]}:{i}' for t in MassAdmin._squads(config) for i in range(len(t.get('slots') or []))]
        keys += [f'special:{i}' for i in range(len(config.get('special') or []))]      # 只有旧场次还有独立 Looter 位
        return keys

    @staticmethod
    def _bomb_of(config, key):
        team_id = str(key).partition(':')[0]
        return next((b for b in config.get('bombs') or [] if b['id'] == team_id), None)

    @staticmethod
    def _captains(activity):
        """这场各炸弹队队长：{位置: 名字}。"""
        out = {}
        for bomb in (activity.get('state', {}).get('massConfig') or {}).get('bombs') or []:
            cap = bomb.get('captain') or {}
            if cap.get('name') and cap.get('slot'):
                out[cap['slot']] = cap['name']
        return out

    @classmethod
    def _locks(cls, activity):
        locks = set(cls._captains(activity))
        if cls._lock_key(activity):
            locks.add(cls._lock_key(activity))
        return locks

    @classmethod
    def _lock_error(cls, activity, keys):
        for key in keys:
            if key and key == cls._lock_key(activity):
                return '指挥的位置已锁定，请先在“指挥”里更换或取消指挥。'
            if key in cls._captains(activity):
                return '这是炸弹队队长的锁定位置，请先在炸弹队里更换队长。'
        return None

    @staticmethod
    def _in_roster(bomb, name):
        return any(_norm(x) == _norm(name) for x in bomb.get('roster') or [])

    @classmethod
    def _signup_teams(cls, config, name):
        """只看这场实际开组的名单。未随队出动的常驻成员与普通主团成员同样处理。"""
        squads = [b['id'] for b in config.get('bombs') or [] if cls._in_roster(b, name)]
        if squads:
            return squads
        teams = [t['id'] for t in config.get('teams') or []]
        if config.get('special'):
            teams.append('special')
        return teams

    @classmethod
    def _roster_gate(cls, config, key, name, add_roster=False):
        """管理员调配：锁定名单时需确认将名单外成员加入；自助报名另按本场名单校验。"""
        bomb = cls._bomb_of(config, key)
        if not bomb or not bomb.get('locked') or not name or cls._in_roster(bomb, name):
            return
        if not add_roster:
            raise MassError('%s 不在炸弹队「%s」的名单里。' % (name, bomb.get('name', '')))
        bomb.setdefault('roster', []).append(name)

    def free_weapons(self, role):
        """自由位可选的武器：这个岗位能用的所有真实武器（不含战争坐骑、Looter、其他自由位）。"""
        return [w['id'] for w in self.equipment() if role in w['roles'] and not free_role(w['id']) and w.get('family') not in ('battle_mount', 'looter')]

    def _slot_options(self, st, key):
        """这个位置可以用的武器：主武器 + 备选；自由位是这个岗位的全部武器。"""
        team_id, _, index = str(key).partition(':')
        slots = ((st.get('massConfig') or {}).get('special') if team_id == 'special' else next((t['slots'] for t in MassAdmin._squads(st.get('massConfig') or {}) if t['id'] == team_id), [])) or []
        slot = slots[int(index)] if index.isdigit() and int(index) < len(slots) else None
        if slot and free_role(slot.get('equipment')):
            return self.free_weapons(free_role(slot['equipment']))
        return [slot['equipment'], *(slot.get('alts') or [])] if slot else []

    @staticmethod
    def _start_epoch(activity):
        try:
            return datetime.strptime(str(activity.get('start', ''))[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=BEIJING).timestamp()
        except ValueError:
            return 0

    @staticmethod
    def gather_minutes(activity):
        """这场 MASS 的组队时间(分钟)：开组后多少分钟之内进队不算迟到。没单独设就用默认 20。"""
        value = (activity or {}).get('gatherMinutes')
        return value if type(value) is int and 0 <= value <= 180 else LATE_MINUTES

    @staticmethod
    def _row_marks(activity):
        """每个有人的岗位：已进队、进队时间、迟到分钟、标签。进队和标签都记在“这个人”身上，换人自动作废。"""
        st = activity.get('state', {})
        edits, joined, at, tags = (st.get(k) or {} for k in ('rowEdits', 'rowJoined', 'rowJoinedAt', 'rowTags'))
        start = MassAdmin._start_epoch(activity)
        out = {}
        for key, who in edits.items():
            if not who:
                continue
            is_joined = joined.get(key) == who
            stamp = at.get(key) if is_joined else None
            late = 0
            if is_joined and isinstance(stamp, (int, float)) and start:
                minutes = int((stamp - start) // 60)
                if minutes >= MassAdmin.gather_minutes(activity):
                    late = minutes
            tag = tags.get(key) or {}
            out[key] = {'joined': is_joined, 'joinedAt': stamp if is_joined else None, 'late': late, 'tag': tag.get('tag', '') if tag.get('name') == who else ''}
        return out

    @staticmethod
    def _summary(activity):
        st = activity.get('state', {})
        cfg = st.get('massConfig') or {'teams': []}
        edits = st.get('rowEdits') or {}
        keys = [k for k in MassAdmin._row_keys(cfg) if not k.startswith('special:')]
        filled = sum(1 for k in keys if edits.get(k))
        if st.get('reg'):
            filled += 1
        marks = MassAdmin._row_marks(activity)
        pool = st.get('pool') or []
        return {'id': activity['id'], 'name': activity.get('name', ''), 'start': activity.get('start', ''),
                'late': sum(1 for m in marks.values() if m['late']), 'walkIn': sum(1 for m in marks.values() if m['tag'] == 'walk_in') + sum(1 for x in pool if x.get('tag') == 'walk_in'),
                'noShow': sum(1 for m in marks.values() if m['tag'] == 'no_show') + sum(1 for x in pool if x.get('tag') == 'no_show'), 'pool': len(pool),
                'end': activity.get('end', ''), 'location': activity.get('location', ''),
                'templateId': activity.get('templateId', ''), 'sealed': bool(st.get('sealed')),
                'teams': len(cfg['teams']), 'filled': filled, 'total': len(keys),
                'joined': sum(1 for k in keys if edits.get(k) and (st.get('rowJoined') or {}).get(k) == edits.get(k)),
                'commander': (activity.get('commander') or {}).get('name', ''),
                'commanderPos': MassAdmin._commander_pos(activity),
                'bombs': [{'id': b['id'], 'name': b.get('name', ''), 'captain': (b.get('captain') or {}).get('name', ''), 'locked': bool(b.get('locked')),
                           'total': len(b['slots']), 'filled': sum(1 for i in range(len(b['slots'])) if edits.get(f'{b["id"]}:{i}'))} for b in cfg.get('bombs') or []],
                'group': activity.get('group', ''), 'slot': activity.get('slot', 0)}

    @staticmethod
    def _commander_pos(activity):
        """指挥的位置写成 [第几队, 第几位]（都从 1 开始），发布弹窗用它默认沿用上一场的指挥位置。"""
        slot = (activity.get('commander') or {}).get('slot') or ''
        team, _, index = slot.partition(':')
        ids = [t['id'] for t in (activity.get('state', {}).get('massConfig') or {}).get('teams', [])]
        if team in ids and index.isdigit():
            return [ids.index(team) + 1, int(index) + 1]
        return None

    # ---- 读取 ----
    def overview(self):
        snap = self._store().state()
        if not snap['initialized']:
            return {'initialized': False, 'activities': [], 'templates': [], 'revision': 0}
        data = snap['data']
        activities = sorted((self._summary(a) for a in data['activities'].values()), key=lambda a: a['start'], reverse=True)
        builtin = self._builtin(data)
        templates = [{'id': 'builtin', 'name': '标准配置', 'teams': len(builtin['teams'])}]
        templates += [{'id': t['id'], 'name': t.get('name', ''), 'teams': len(t['config']['teams'])} for t in data['templates'].values() if t.get('kind') != 'bomb']
        bomb_templates = [{'id': t['id'], 'name': t.get('name', ''), 'size': len(t['config']['teams'][0]['slots'])} for t in data['templates'].values() if t.get('kind') == 'bomb']
        return {'initialized': True, 'revision': snap['revision'], 'defaultActivityId': data['defaultActivityId'],
                'defaultTemplateId': next((t['id'] for t in data['templates'].values() if t.get('preferred') and t.get('kind') != 'bomb'), 'builtin'),
                'activities': activities, 'templates': templates, 'bombTemplates': bomb_templates}

    def activity(self, activity_id):
        snap = self._store().state()
        if not snap['initialized']:
            raise MassError('共享数据尚未初始化。')
        activity = snap['data']['activities'].get(activity_id)
        if not activity:
            raise MassError('找不到这场 MASS。')
        st = activity['state']
        cfg = st['massConfig']
        edits = st.get('rowEdits') or {}
        weapon_edits = st.get('rowWeaponEdits') or {}
        rows = []
        marks = self._row_marks(activity)
        bombs = {b['id'] for b in cfg.get('bombs') or []}
        locks = self._locks(activity)
        for team in [*self._squads(cfg), {'id': 'special', 'slots': cfg.get('special') or []}]:
            for i, slot in enumerate(team['slots']):
                key = f'{team["id"]}:{i}'
                mark = marks.get(key) or {}
                rows.append({'key': key, 'team': team['id'], 'index': i, 'bomb': team['id'] in bombs, 'equipment': slot['equipment'], 'role': slot['role'], 'alts': slot.get('alts') or [],
                             'tag': mark.get('tag', ''), 'joinedAt': mark.get('joinedAt'), 'late': mark.get('late', 0),
                             'pick': ((st.get('rowPick') or {}).get(key) or {}).get('weapon', '') if ((st.get('rowPick') or {}).get(key) or {}).get('name') == edits.get(key) and edits.get(key) else '',
                             'member': edits.get(key, ''), 'joined': bool(edits.get(key) and (st.get('rowJoined') or {}).get(key) == edits.get(key)), 'weaponOverride': key in weapon_edits,
                             'locked': key in locks})
        return {'activity': self._summary(activity), 'commander': activity.get('commander'), 'rows': rows, 'reg': st.get('reg'), 'bombs': self._bomb_info(cfg),
                'default': snap['data']['defaultActivityId'] == activity_id, 'revision': snap['revision'],
                'pool': st.get('pool') or [], 'lateMinutes': self.gather_minutes(activity), 'gatherMinutes': self.gather_minutes(activity)}

    def template(self, template_id):
        data = self._store().state()['data']
        if template_id == 'builtin':
            return {'id': 'builtin', 'name': '标准配置', 'config': self._builtin(data), 'builtin': True}
        template = data['templates'].get(template_id)
        if not template:
            raise MassError('找不到所选模板。')
        config = copy.deepcopy(template['config'])
        if template.get('kind') != 'bomb':
            config['special'] = []      # 旧模板里存的独立 Looter 位不再使用
        return {'id': template['id'], 'name': template['name'], 'config': config, 'builtin': False, 'kind': template.get('kind', '')}

    # ---- 活动 ----
    @staticmethod
    def _parse_start(month, day, time_text, now=None, year=None):
        now = now or datetime.now(BEIJING)
        if not re.fullmatch(r'\d{2}:\d{2}', str(time_text or '')):
            raise MassError('请填写有效的开组时间。')
        year = int(year) if str(year or '').isdigit() else now.year
        if year not in (now.year, now.year + 1):
            raise MassError('年份只能是今年或明年。')
        try:
            moment = datetime(year, int(month), int(day), int(time_text[:2]), int(time_text[3:]), tzinfo=BEIJING)
        except (TypeError, ValueError):
            raise MassError('请选择有效日期。')
        if moment <= now:
            raise MassError('开组时间必须晚于现在（北京时间）。')
        return moment

    # ---- 指挥：发 MASS 时可指定，直接占一个位置并锁定（成员和后台都不能挪、不能取消，除非先在“指挥”里更换或取消）----
    @staticmethod
    def _lock_key(activity):
        commander = activity.get('commander') or {}
        return commander.get('slot') or None

    def _apply_commander(self, activity, name, key):
        name = str(name or '').strip()
        if not name or len(name) > 100:
            raise MassError('请选择指挥。')
        st = activity['state']
        if st.get('sealed'):
            raise MassError('已封存，不能再调整指挥。')
        keys = self._row_keys(st['massConfig'])
        key = key or next(k for k in keys if k != 'special:0')
        if key not in keys or key.startswith('special:'):
            raise MassError('指挥只能放在队伍的正式位置上。')
        if key in self._captains(activity) or any(_norm(v) == _norm(name) for v in self._captains(activity).values()):
            raise MassError('指挥不能同时是炸弹队队长，也不能放在队长的位置上。')
        edits = st.setdefault('rowEdits', {})
        holder = edits.get(key, '')
        if holder and _norm(holder) != _norm(name):
            raise MassError('这个位置已经有人了，请先清空，或选别的位置。')
        old = activity.get('commander') or {}
        if old.get('slot') and _norm(edits.get(old['slot'], '')) == _norm(old.get('name', '')):
            edits[old['slot']] = ''          # 换指挥：原指挥离开被锁定的位置
        for other, value in list(edits.items()):
            if other != key and value and _norm(value) == _norm(name):
                edits[other] = ''            # 这个人原来在别的位置，挪到指挥位置
        edits[key] = name
        activity['commander'] = {'name': name, 'slot': key}

    def set_commander(self, activity_id, name, key=None, operator=''):
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            self._apply_commander(activity, name, key)

        self._mutate(change, operator, 'set-commander', {'id': activity_id, 'name': name, 'slot': key})
        return {'ok': True}

    def clear_commander(self, activity_id, operator='', remove_member=False):
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            if activity['state'].get('sealed'):
                raise MassError('已封存，不能再调整指挥。')
            commander = activity.pop('commander', None)
            if not commander:
                raise MassError('这场没有设置指挥。')
            if remove_member:
                edits = activity['state'].setdefault('rowEdits', {})
                if _norm(edits.get(commander.get('slot', ''), '')) == _norm(commander.get('name', '')):
                    edits[commander['slot']] = ''

        self._mutate(change, operator, 'clear-commander', {'id': activity_id, 'remove': remove_member})
        return {'ok': True}

    # ---- 组队完成：管理员点一下，这场就锁定（成员不能再报名/换位/取消，后台名单也只读）；需要时可重新开放 ----
    def set_done(self, activity_id, done=True, operator=''):
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            st['sealed'] = bool(done)
            st['sealedAt'] = int(time.time()) if done else None

        self._mutate(change, operator, 'set-done' if done else 'reopen', {'id': activity_id, 'done': bool(done)})
        return {'ok': True, 'done': bool(done)}
    # 同晚两个时间段：两场共用同一份模板配置，但各自是独立的活动/独立的名单，用 group 关联、slot=1/2 区分（按开组时间先后编号）。
    # 指挥默认两场同一个人；需要时第二场可以单独指定另一个指挥（second_commander）。两场时间不限制间隔，只要不是同一时刻。
    def publish(self, month, day, time_text, template_id='builtin', team_count=None, location='', operator='', now=None, commander=None, commander_slot=None, year=None, second_time=None, gather_minutes=None, second_commander=None, second_commander_slot=None, second_location=None):
        moment = self._parse_start(month, day, time_text, now, year)
        location = str(location or '').strip()[:120]
        second_location = str(second_location or '').strip()[:120] or location   # 第二场集合点可以和第一场不同；不填就同第一场
        plan = [(moment, commander, commander_slot, location)]
        if second_time:
            later = self._parse_start(month, day, second_time, now, year)
            if later == moment:
                raise MassError('两场的开组时间不能相同。')
            plan.append((later, second_commander or commander, (second_commander_slot or commander_slot) if second_commander else commander_slot, second_location))
            plan.sort(key=lambda item: item[0])

        def change(data):
            cfg = self._template_config(data, template_id)
            cfg = self.resized(cfg, team_count or len(cfg['teams']))
            self._check_config(cfg)
            group = _new_id('slots') if len(plan) > 1 else ''
            made = []
            for number, (when, who, who_slot, place) in enumerate(plan, 1):
                config = copy.deepcopy(cfg)
                state = copy.deepcopy(SCOPE_DEFAULTS)
                state.update(massConfig=config, selectedTeam=config['teams'][0]['id'], draftTeam=config['teams'][0]['id'],
                             rowEdits={k: '' for k in self._row_keys(config)}, rowWeaponEdits={})
                stamp = when.strftime('%Y-%m-%dT%H:%M')
                label = 'MASS · %s %s' % (when.strftime('%m-%d'), when.strftime('%H:%M'))
                activity = {'id': _new_id('mass'), 'name': label + (' · 第%d场' % number if group else ''),
                            'start': stamp, 'templateId': template_id, 'state': state}
                if gather_minutes is not None:
                    activity['gatherMinutes'] = self._check_gather(gather_minutes)
                if group:
                    activity.update(group=group, slot=number)
                if place:
                    activity['location'] = place
                if who:
                    slot = who_slot
                    if slot and re.fullmatch(r'\d+:\d+', str(slot)):   # 发布前还不知道队伍编号：用“第几队:第几位”（都从 1 开始）
                        team_no, pos_no = (int(x) for x in str(slot).split(':'))
                        if not 1 <= team_no <= len(config['teams']) or not 1 <= pos_no <= 20:
                            raise MassError('指挥位置不在队伍范围内。')
                        slot = '%s:%d' % (config['teams'][team_no - 1]['id'], pos_no - 1)
                    self._apply_commander(activity, who, slot)
                data['activities'][activity['id']] = activity
                made.append(activity['id'])
            data['defaultActivityId'] = made[0]
            return made

        made = self._mutate(change, operator, 'publish', {'start': moment.isoformat(), 'template': template_id, 'teams': team_count, 'slots': len(plan)})
        return {'ok': True, 'id': made[0], 'ids': made}
    # 先发了一场，之后又要在当晚加开第二场：沿用第一场的配装（独立快照）、地点和指挥，另起一张空名单，并和第一场并成同一组。
    def add_slot(self, activity_id, time_text, operator='', now=None, commander=None, commander_slot=None, same_commander=True):
        def change(data):
            first = data['activities'].get(activity_id)
            if not first:
                raise MassError('找不到这场 MASS。')
            if first.get('group'):
                mates = [a for a in data['activities'].values() if a.get('group') == first['group']]
                raise MassError('这一晚已经有 %d 场了，不能再加开。' % len(mates)) if len(mates) >= 2 else MassError('这场已属于同晚多场。')
            day = str(first.get('start', ''))[:10]
            try:
                y, mo, d = (int(x) for x in day.split('-'))
            except ValueError:
                raise MassError('这场的日期无效。')
            moment = self._parse_start(mo, d, time_text, now, y)
            if moment.strftime('%Y-%m-%dT%H:%M') == first['start']:
                raise MassError('两场的开组时间不能相同。')
            config = copy.deepcopy(first['state']['massConfig'])
            state = copy.deepcopy(SCOPE_DEFAULTS)
            state.update(massConfig=config, selectedTeam=config['teams'][0]['id'], draftTeam=config['teams'][0]['id'],
                         rowEdits={k: '' for k in self._row_keys(config)}, rowWeaponEdits={})
            second = {'id': _new_id('mass'), 'name': '', 'start': moment.strftime('%Y-%m-%dT%H:%M'), 'templateId': first.get('templateId', ''), 'state': state}
            if first.get('location'):
                second['location'] = first['location']
            who, slot = (first.get('commander') or {}).get('name'), (first.get('commander') or {}).get('slot')
            if not same_commander:
                who, slot = (str(commander or '').strip() or None), commander_slot
                if who and slot and re.fullmatch(r'\d+:\d+', str(slot)):
                    team_no, pos_no = (int(x) for x in str(slot).split(':'))
                    if not 1 <= team_no <= len(config['teams']) or not 1 <= pos_no <= 20:
                        raise MassError('指挥位置不在队伍范围内。')
                    slot = '%s:%d' % (config['teams'][team_no - 1]['id'], pos_no - 1)
            if who:
                self._apply_commander(second, who, slot)
            for bomb in config.get('bombs') or []:      # 炸弹队跟着复制，队长同样占住自己的位置
                cap = bomb.get('captain') or {}
                if cap.get('name') and cap.get('slot'):
                    if any(_norm(v) == _norm(cap['name']) for v in state['rowEdits'].values() if v):
                        bomb.pop('captain', None)
                    else:
                        state['rowEdits'][cap['slot']] = cap['name']
            group = _new_id('slots')
            ordered = sorted([first, second], key=lambda a: a['start'])
            for number, activity in enumerate(ordered, 1):
                auto = 'MASS · %s %s' % (activity['start'][5:10], activity['start'][11:16])
                if activity is second or activity.get('name', '') in ('', auto):
                    activity['name'] = auto + ' · 第%d场' % number    # 管理员自己改过名字的第一场不动它
                activity.update(group=group, slot=number)
            data['activities'][second['id']] = second
            return second['id']

        new_id = self._mutate(change, operator, 'add-slot', {'id': activity_id, 'time': time_text, 'same_commander': bool(same_commander)})
        return {'ok': True, 'id': new_id, 'ids': [a['id'] for a in sorted([x for x in self._store().state()['data']['activities'].values() if x.get('group') == self._store().state()['data']['activities'][new_id].get('group')], key=lambda a: a['slot'])]}

    @staticmethod
    def _check_gather(value):
        try:
            minutes = int(value)
        except (TypeError, ValueError):
            raise MassError('组队时间请填 0~180 分钟的整数。')
        if not 0 <= minutes <= 180:
            raise MassError('组队时间请填 0~180 分钟的整数。')
        return minutes

    def update_activity(self, activity_id, operator='', location=None, start=None, name=None, team_count=None, make_default=False, template_id=None, gather_minutes=None):
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if template_id is not None:
                if st.get('sealed'):
                    raise MassError('已组队完成的活动不能更换模板，请先重新开放。')
                if team_count is not None:
                    raise MassError('选择模板后，队伍数由模板决定。')
                current = st['massConfig']
                new = self._template_config(data, template_id)
                new['special'] = copy.deepcopy(current.get('special') or [])      # 旧场次的独立 Looter 位、这场的炸弹队都不跟着模板换
                new['bombs'] = copy.deepcopy(current.get('bombs') or [])
                self._check_config(new)
                # Keep activity slot identities by team order, so registrations and caller locks stay put.
                removed = [t['id'] for t in current['teams'][len(new['teams']):]]
                edits = st.get('rowEdits') or {}
                if any(edits.get(f'{tid}:{i}') for tid in removed for i in range(20)) or (st.get('reg') or {}).get('team') in removed:
                    raise MassError('模板会移除已有报名的队伍，请先安排好这些成员。')
                if (self._lock_key(activity) or '').split(':')[0] in removed:
                    raise MassError('模板会移除指挥所在队伍，请先调整指挥位置。')
                used = {t['id'] for t in current['teams'][:len(new['teams'])]}
                for index, team in enumerate(new['teams']):
                    if index < len(current['teams']):
                        team['id'] = current['teams'][index]['id']
                    else:
                        tid = f'team-{index+1}'
                        while tid in used:tid += '-new'
                        team['id'] = tid
                        used.add(tid)
                keys = self._row_keys(new)
                st['massConfig'] = new
                st['rowEdits'] = {key: edits.get(key, '') for key in keys}
                st['rowWeaponEdits'] = {}
                for field in ('selectedTeam', 'draftTeam'):
                    if st.get(field) not in used:st[field] = new['teams'][0]['id']
                activity['templateId'] = template_id
            if location is not None:
                text = str(location).strip()[:120]
                if text:
                    activity['location'] = text
                else:
                    activity.pop('location', None)
            if gather_minutes is not None:
                activity['gatherMinutes'] = self._check_gather(gather_minutes)
            if name is not None:
                text = str(name).strip()
                if not text or len(text) > 80:
                    raise MassError('活动名称需为 1–80 字。')
                activity['name'] = text
            if start is not None:
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}', str(start)):
                    raise MassError('开始时间格式无效。')
                try:
                    datetime.strptime(start, '%Y-%m-%dT%H:%M')
                except ValueError:
                    raise MassError('开始时间无效。')
                activity['start'] = start
            if team_count is not None:
                if st.get('sealed'):
                    raise MassError('已封存的活动不能改队数。')
                current = st['massConfig']
                new = self.resized(current, team_count)
                edits = st.setdefault('rowEdits', {})
                removed = [t['id'] for t in current['teams'][len(new['teams']):]]
                if any(edits.get(f'{tid}:{i}') for tid in removed for i in range(20)):
                    raise MassError('要减少队伍，请先清空将移除队伍中的成员。')
                if st.get('reg') and st['reg'].get('team') in removed:
                    raise MassError('要减少队伍，请先清空将移除队伍中的成员。')
                for tid in removed:
                    for i in range(20):
                        edits.pop(f'{tid}:{i}', None)
                        st.get('rowWeaponEdits', {}).pop(f'{tid}:{i}', None)
                for team in new['teams']:
                    for i in range(20):
                        edits.setdefault(f'{team["id"]}:{i}', '')
                st['massConfig'] = new
                if st.get('selectedTeam') not in [t['id'] for t in new['teams']]:
                    st['selectedTeam'] = new['teams'][0]['id']
                if st.get('draftTeam') not in [t['id'] for t in new['teams']]:
                    st['draftTeam'] = new['teams'][0]['id']
            if make_default:
                data['defaultActivityId'] = activity_id

        self._mutate(change, operator, 'update-activity', {'id': activity_id, 'location': location, 'start': start,
                                                          'teams': team_count, 'default': make_default, 'template': template_id})
        return {'ok': True}

    def delete_activity(self, activity_id, operator='', force=False):
        """最高管理员可以删除任何一场 MASS，包括已有人报名的、已封存的、最后一场。
        没有 force 时，有人报名或已封存的会先被拦下（让界面弹出带人数的确认）；force=True 才真正删除。
        删除前的整份数据会被 TrialShared 自动备份进 trial_backups，审计里记下人数与操作人。"""
        info = {}
        detail = {'id': activity_id, 'force': bool(force)}     # 审计用：同一个字典，删除时再补上名称与人数

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            summary = self._summary(activity)
            info.update(name=summary['name'], filled=summary['filled'], sealed=summary['sealed'])
            detail.update(info)
            if not force:
                if summary['sealed']:
                    raise MassError('这场已封存，需要管理员确认后才能删除。')
                if summary['filled']:
                    raise MassError('活动里已有 %d 人报名，需要管理员确认后才能删除。' % summary['filled'])
            del data['activities'][activity_id]
            if data['defaultActivityId'] == activity_id:
                data['defaultActivityId'] = max(data['activities'].values(), key=lambda a: a.get('start', ''))['id'] if data['activities'] else ''

        self._mutate(change, operator, 'delete-activity', detail)
        return {'ok': True, **info}

    # ---- 岗位 ----
    def set_member(self, activity_id, key, member, operator='', expected_member=None, add_roster=False):
        """member 为空字符串表示清空岗位。重复占位在这里拒绝，不静默挪人。"""
        member = str(member or '').strip()
        if len(member) > 100:
            raise MassError('成员ID过长。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if st.get('sealed'):
                raise MassError('已封存，不能再调整名单。')
            edits = st.setdefault('rowEdits', {})
            if key not in self._row_keys(st['massConfig']):
                raise MassError('岗位不存在。')
            if expected_member is not None and edits.get(key, '') != expected_member:
                raise MassError('这个岗位的报名刚刚发生变化，请核对最新名单后重新选择。')
            if self._lock_error(activity, [key]):
                raise MassError(self._lock_error(activity, [key]))
            self._roster_gate(st['massConfig'], key, member, add_roster)
            if member:
                clash = [k for k, v in edits.items() if k != key and _norm(v) == _norm(member)]
                reg = st.get('reg')
                if clash or (reg and reg.get('slot') and _norm(member) == 'player001'):
                    raise MassError('%s 已在其他岗位，请先清空原岗位。' % member)
            edits[key] = member
            (st.get('rowJoined') or {}).pop(key, None)    # 换人/清空后，原来的“已进队”标记作废
            (st.get('rowTags') or {}).pop(key, None)
            (st.get('rowPick') or {}).pop(key, None)
            if member:                                     # 补位的人原来在备选池里：上场了就从池里拿掉
                st['pool'] = [x for x in (st.get('pool') or []) if _norm(x.get('name', '')) != _norm(member)]

        self._mutate(change, operator, 'set-member', {'id': activity_id, 'key': key, 'member': member})
        return {'ok': True}

    def move_member(self, activity_id, from_key, to_key, operator='', add_roster=False):
        """把已报名的人从一个位置挪到另一个空位（后台拖动用）。一次写入，不会出现人没了或同时占两个位置。"""
        if from_key == to_key:
            raise MassError('请拖到另一个位置。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if st.get('sealed'):
                raise MassError('已封存，不能再调整名单。')
            keys = self._row_keys(st['massConfig'])
            if from_key not in keys or to_key not in keys:
                raise MassError('岗位不存在。')
            if self._lock_error(activity, [from_key, to_key]):
                raise MassError(self._lock_error(activity, [from_key, to_key]))
            edits = st.setdefault('rowEdits', {})
            who = edits.get(from_key, '')
            if not who:
                raise MassError('原位置没有人。')
            self._roster_gate(st['massConfig'], to_key, who, add_roster)
            if edits.get(to_key):
                raise MassError('目标位置已经有人，只能拖到空位。')
            edits[to_key] = who
            edits[from_key] = ''
            joined = st.setdefault('rowJoined', {})
            stamps, tags = st.setdefault('rowJoinedAt', {}), st.setdefault('rowTags', {})
            stamp, tag = stamps.pop(from_key, None), tags.pop(from_key, None)
            if joined.pop(from_key, None) == who:      # 已进队的人被挪到新位置：标记、进队时间跟着走
                joined[to_key] = who
                if stamp is not None:
                    stamps[to_key] = stamp
            if tag and tag.get('name') == who:
                tags[to_key] = tag
            pick = st.setdefault('rowPick', {}).pop(from_key, None)
            if pick and pick.get('name') == who:
                st['rowPick'][to_key] = pick

        self._mutate(change, operator, 'move-member', {'id': activity_id, 'from': from_key, 'to': to_key})
        return {'ok': True}

    ROW_FIELDS = ('rowEdits', 'rowWeaponEdits', 'rowJoined', 'rowJoinedAt', 'rowTags', 'rowPick')

    def swap_slots(self, activity_id, a_key, b_key, operator='', add_roster=False):
        """后台拖武器：两个位置整行对调——武器(含几选一)和这个位置上的人、进队/标签/所选武器一起换过去。
        和拖 ID 一样一次写入；指挥锁定的位置、Looter 位置不能换；组队完成后名单只读。"""
        if a_key == b_key:
            raise MassError('请拖到另一个位置。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if st.get('sealed'):
                raise MassError('已组队完成，名单只读；要调整请先“重新开放”。')
            keys = self._row_keys(st['massConfig'])
            if a_key not in keys or b_key not in keys:
                raise MassError('岗位不存在。')
            if 'special:0' in (a_key, b_key):
                raise MassError('Looter 岗位固定，不能和别的位置交换。')
            if self._lock_error(activity, [a_key, b_key]):
                raise MassError(self._lock_error(activity, [a_key, b_key]))
            edits = st.get('rowEdits') or {}
            self._roster_gate(st['massConfig'], b_key, edits.get(a_key, ''), add_roster)
            self._roster_gate(st['massConfig'], a_key, edits.get(b_key, ''), add_roster)
            teams = {t['id']: t for t in self._squads(st['massConfig'])}
            spots = []
            for key in (a_key, b_key):
                team_id, _, index = key.partition(':')
                slots = teams[team_id]['slots']
                if not index.isdigit() or int(index) >= len(slots):
                    raise MassError('岗位不存在。')
                spots.append((slots, int(index)))
            (sa, ia), (sb, ib) = spots
            sa[ia], sb[ib] = sb[ib], sa[ia]
            for field in self.ROW_FIELDS:
                rows = st.get(field)
                if not isinstance(rows, dict):
                    continue
                va, vb = rows.pop(a_key, None), rows.pop(b_key, None)
                if vb is not None:
                    rows[a_key] = vb
                if va is not None:
                    rows[b_key] = va

        self._mutate(change, operator, 'swap-slots', {'id': activity_id, 'a': a_key, 'b': b_key})
        return {'ok': True}

    def set_joined(self, activity_id, key, joined, operator='', now=None):
        """管理员标记“这个人已经在游戏里进队了”。只记在这个位置当前的人身上：换人、清空、成员取消后自动作废；组队完成后仍可标记。"""
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if key not in self._row_keys(st['massConfig']):
                raise MassError('岗位不存在。')
            who = (st.get('rowEdits') or {}).get(key, '')
            if not who:
                raise MassError('这个位置还没有人。')
            marks, stamps = st.setdefault('rowJoined', {}), st.setdefault('rowJoinedAt', {})
            if joined:
                if marks.get(key) != who or key not in stamps:    # 第一次点“已进队”的时间用来判断迟到；重复点不改时间
                    marks[key] = who
                    stamps[key] = int(time.time() if now is None else now)
            else:
                marks.pop(key, None)
                stamps.pop(key, None)

        self._mutate(change, operator, 'set-joined', {'id': activity_id, 'key': key, 'joined': bool(joined)})
        return {'ok': True, 'joined': bool(joined)}

    def clear_late(self, activity_id, key, operator='', now=None):
        """清除“迟到”：管理员晚点了“已进队”，把这个人的进队时间改成开组时间，按准时算(能领出勤奖励)。
        只改这个位置当前这个人的进队时间；原来的时间写进操作记录。之后取消进队再重新点，会重新按点击时间算。"""
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            who = (st.get('rowEdits') or {}).get(key, '')
            if key not in self._row_keys(st['massConfig']) or not who:
                raise MassError('这个位置还没有人。')
            start = self._start_epoch(activity)
            if not start:
                raise MassError('这场 MASS 没有开组时间。')
            mark = self._row_marks(activity).get(key) or {}
            if not mark.get('late'):
                raise MassError('%s 现在没有迟到标记。' % who)
            detail.update(member=who, was_minutes=mark['late'], was_at=st['rowJoinedAt'][key])
            st['rowJoinedAt'][key] = int(start)

        detail = {'id': activity_id, 'key': key}
        self._mutate(change, operator, 'clear-late', detail)
        return {'ok': True, 'wasMinutes': detail.get('was_minutes', 0)}

    # ---- 出勤标记与备选池 ----
    def set_row_tag(self, activity_id, key, tag, operator=''):
        """给岗位上的人打标签：walk_in=不填表自己来了；no_show=填表未来；空=清除。组队完成后仍可打（事后记录）。"""
        if tag not in ('', *ROW_TAGS):
            raise MassError('标签只能是“不填表自己来了”或“填表未来”。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            who = (st.get('rowEdits') or {}).get(key, '')
            if key not in self._row_keys(st['massConfig']) or not who:
                raise MassError('这个位置还没有人。')
            tags = st.setdefault('rowTags', {})
            if tag:
                tags[key] = {'tag': tag, 'name': who}
            else:
                tags.pop(key, None)

        self._mutate(change, operator, 'set-row-tag', {'id': activity_id, 'key': key, 'tag': tag})
        return {'ok': True}

    def bench_member(self, activity_id, key, tag='standby', operator='', now=None):
        """报名了但没来：把这个人从正队挪进备选池，位置腾出来给在线的人补。组队完成后名单只读，不能挪。"""
        if tag not in POOL_TAGS:
            raise MassError('备选池标签无效。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if st.get('sealed'):
                raise MassError('已组队完成，名单只读，不能再挪。')
            edits = st.setdefault('rowEdits', {})
            who = edits.get(key, '')
            if key not in self._row_keys(st['massConfig']) or not who:
                raise MassError('这个位置还没有人。')
            if self._lock_error(activity, [key]):
                raise MassError(self._lock_error(activity, [key]))
            edits[key] = ''
            for name in ('rowJoined', 'rowJoinedAt', 'rowTags', 'rowPick'):
                (st.get(name) or {}).pop(key, None)
            pool = [x for x in (st.get('pool') or []) if _norm(x.get('name', '')) != _norm(who)]
            pool.append({'name': who, 'tag': tag, 'from': key, 'at': int(time.time() if now is None else now)})
            st['pool'] = pool

        self._mutate(change, operator, 'bench-member', {'id': activity_id, 'key': key, 'tag': tag})
        return {'ok': True}

    def pool_add(self, activity_id, name, tag='walk_in', operator='', now=None):
        """往备选池里直接丢一个ID（比如不填表自己来的人）。已经在某个位置上的人不能重复丢。"""
        name = str(name or '').strip()
        if not name or len(name) > 100:
            raise MassError('请输入成员ID。')
        if tag not in POOL_TAGS:
            raise MassError('备选池标签无效。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if any(v and _norm(v) == _norm(name) for v in (st.get('rowEdits') or {}).values()):
                raise MassError('%s 已经在队伍里了。' % name)
            pool = [x for x in (st.get('pool') or []) if _norm(x.get('name', '')) != _norm(name)]
            pool.append({'name': name, 'tag': tag, 'from': '', 'at': int(time.time() if now is None else now)})
            st['pool'] = pool

        self._mutate(change, operator, 'pool-add', {'id': activity_id, 'name': name, 'tag': tag})
        return {'ok': True}

    def pool_set_tag(self, activity_id, name, tag, operator=''):
        if tag not in POOL_TAGS:
            raise MassError('备选池标签无效。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            item = next((x for x in (activity['state'].get('pool') or []) if _norm(x.get('name', '')) == _norm(name)), None)
            if not item:
                raise MassError('备选池里没有这个人。')
            item['tag'] = tag

        self._mutate(change, operator, 'pool-tag', {'id': activity_id, 'name': name, 'tag': tag})
        return {'ok': True}

    def pool_remove(self, activity_id, name, operator=''):
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            before = st.get('pool') or []
            st['pool'] = [x for x in before if _norm(x.get('name', '')) != _norm(name)]
            if len(st['pool']) == len(before):
                raise MassError('备选池里没有这个人。')

        self._mutate(change, operator, 'pool-remove', {'id': activity_id, 'name': name})
        return {'ok': True}

    def pool_fill(self, activity_id, name, key=None, tail=False, operator='', add_roster=False):
        """把备选池里的人填进空位：指定位置，或 tail=True 进尾队（从最后一队往前找第一个空位）。
        池里标签是“不填表自己来了”的人上场后，岗位上自动带这个标签。"""
        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if st.get('sealed'):
                raise MassError('已组队完成，名单只读。')
            pool = st.get('pool') or []
            item = next((x for x in pool if _norm(x.get('name', '')) == _norm(name)), None)
            if not item:
                raise MassError('备选池里没有这个人。')
            edits = st.setdefault('rowEdits', {})
            lock = self._lock_key(activity)
            target = key
            if tail:
                target = next((f'{t["id"]}:{i}' for t in reversed(st['massConfig']['teams']) for i in range(20) if not edits.get(f'{t["id"]}:{i}') and f'{t["id"]}:{i}' != lock), None)
                if not target:
                    raise MassError('所有队伍都满了，没有空位可进尾队。')
            if target not in self._row_keys(st['massConfig']):
                raise MassError('岗位不存在。')
            if edits.get(target):
                raise MassError('这个位置已经有人了。')
            if target == lock or target in self._captains(activity):
                raise MassError('这是指挥或炸弹队队长的锁定位置。')
            self._roster_gate(st['massConfig'], target, item['name'], add_roster)
            edits[target] = item['name']
            for mark in ('rowJoined', 'rowJoinedAt', 'rowPick'):
                (st.get(mark) or {}).pop(target, None)
            tags = st.setdefault('rowTags', {})
            tags.pop(target, None)
            if item.get('tag') == 'walk_in':
                tags[target] = {'tag': 'walk_in', 'name': item['name']}
            st['pool'] = [x for x in pool if x is not item]
            return target

        target = self._mutate(change, operator, 'pool-fill', {'id': activity_id, 'name': name, 'key': key, 'tail': bool(tail)})
        return {'ok': True, 'key': target}

    def _attendance(self, activity):
        st = activity.get('state', {})
        marks, edits, pool = self._row_marks(activity), st.get('rowEdits') or {}, st.get('pool') or []
        late = sorted(({'name': edits[k], 'minutes': m['late']} for k, m in marks.items() if m['late']), key=lambda x: -x['minutes'])
        # 几选一岗位：每个人这场实际锁定的武器（各场分别记，两场同位置的两个人不会混）
        names = {w['id']: w['name'] for w in self.equipment()}
        cfg = st.get('massConfig') or {}
        flex = {f'{t["id"]}:{i}' for t in self._squads(cfg) for i, s in enumerate(t.get('slots', [])) if s.get('alts') or free_role(s.get('equipment'))}
        picks = st.get('rowPick') or {}
        weapons = [{'name': edits[k], 'weapon': (picks.get(k) or {}).get('weapon', '') if (picks.get(k) or {}).get('name') == edits[k] else '',
                    'weaponName': names.get((picks.get(k) or {}).get('weapon', ''), '') if (picks.get(k) or {}).get('name') == edits[k] else ''}
                   for k in sorted(flex) if edits.get(k)]
        return {'id': activity['id'], 'name': activity.get('name', ''), 'start': activity.get('start', ''),
                'filled': sum(1 for v in edits.values() if v), 'joined': sum(1 for m in marks.values() if m['joined']),
                'late': late, 'lateMinutes': self.gather_minutes(activity), 'weapons': weapons,
                'walk_in': [edits[k] for k, m in marks.items() if m['tag'] == 'walk_in'] + [x['name'] for x in pool if x.get('tag') == 'walk_in'],
                'no_show': [edits[k] for k, m in marks.items() if m['tag'] == 'no_show'] + [x['name'] for x in pool if x.get('tag') == 'no_show'],
                'standby': [x['name'] for x in pool if x.get('tag') == 'standby']}

    def attendance_for_day(self, day):
        snap = self._store().state()
        if not snap['initialized']:
            return []
        rows = [self._attendance(a) for a in sorted(snap['data']['activities'].values(), key=lambda a: a.get('start', '')) if str(a.get('start', ''))[:10] == day]
        return [r for r in rows if r['joined'] or r['late'] or r['walk_in'] or r['no_show'] or r['standby']]

    def signup_payers_for_day(self, day):
        """按填表算出勤奖励，按“场”算：这一天每场 MASS 配装表里填了名字的人，去掉标了“填表未来”和“不填表自己来了”的，每填一场算一次
        (同一晚两场都填了，就算两次)。没填表的(备选/不填表自己来的)不在里面。返回 [{name, activities:[{id, name}]}]。"""
        snap = self._store().state()
        if not snap['initialized']:
            return []
        out = {}
        for activity in sorted(snap['data']['activities'].values(), key=lambda a: a.get('start', '')):
            if str(activity.get('start', ''))[:10] != day or activity.get('cancelled') or activity.get('state', {}).get('cancelled'):
                continue
            edits = (activity.get('state') or {}).get('rowEdits') or {}
            marks = self._row_marks(activity)
            seen = set()
            for key, who in edits.items():
                who = str(who or '').strip()
                mark = marks.get(key, {})
                if not who or mark.get('tag') in ('no_show', 'walk_in') or mark.get('late') or _norm(who) in seen:      # 迟到的(进队时间超过组队时间)不发
                    continue
                seen.add(_norm(who))      # 同一场同一个人只算一次(一个人不会占两个位置，但保险)
                row = out.setdefault(_norm(who), {'name': who, 'activities': []})
                row['activities'].append({'id': str(activity.get('id') or ''), 'name': str(activity.get('name') or 'MASS')})
        return sorted(out.values(), key=lambda r: r['name'].casefold())

    def settlement_plan(self, activity_id):
        """“组队完成”时按这场的组队名单算出勤奖励：返回 {id, name, day, rows:[{name, role, weapon, kind}]}。
        kind：pay = 在名单里、没标“自来”“未到”、没迟到，按岗位/武器分档发；
              no_show = 标了“填表未来”（岗位上的、备选池里的都算），要扣款；
              其余（不填表自己来的、迟到的、备选、没人的位置）都不进来：不发也不扣。
        岗位取这个位置在模板里的类型（坦克/辅助/治疗/输出/战坐/Looter），几选一的位置用这个人实际选的武器。"""
        snap = self._store().state()
        if not snap['initialized']:
            raise MassError('共享数据尚未初始化。')
        activity = snap['data']['activities'].get(activity_id)
        if not activity:
            raise MassError('找不到这场 MASS。')
        st = activity.get('state') or {}
        cfg = st.get('massConfig') or {}
        slots = {}
        for team in [*self._squads(cfg), {'id': 'special', 'slots': cfg.get('special') or []}]:      # 炸弹队和大团同一套奖励规则
            for i, slot in enumerate(team.get('slots', [])):
                slots[f'{team["id"]}:{i}'] = slot
        edits, picks, marks = st.get('rowEdits') or {}, st.get('rowPick') or {}, self._row_marks(activity)
        rows, seen = [], set()
        for key in self._row_keys(cfg) if cfg else []:
            who = str(edits.get(key) or '').strip()
            if not who or _norm(who) in seen:
                continue
            seen.add(_norm(who))
            mark, slot = marks.get(key) or {}, slots.get(key) or {}
            pick = picks.get(key) or {}
            weapon = pick.get('weapon') if pick.get('name') == edits.get(key) and pick.get('weapon') else slot.get('equipment', '')
            if mark.get('tag') == 'no_show':
                kind = 'no_show'
            elif mark.get('tag') == 'walk_in' or mark.get('late'):
                continue
            else:
                kind = 'pay'
            signed = st.get('selfSigned')
            locked = key == (activity.get('commander') or {}).get('slot') or key in self._captains(activity)      # 指挥、炸弹队队长：管理员锁定的位置，也算
            rows.append({'name': who, 'role': slot.get('role', ''), 'weapon': weapon, 'kind': kind, 'key': key,
                         'self': not isinstance(signed, dict) or _norm(who) in signed or locked})      # 自己报名的(旧场次一律算)
        for item in st.get('pool') or []:      # 备选池里标了“填表未来”的人：报了名没来，同样扣款
            who = str(item.get('name') or '').strip()
            if item.get('tag') == 'no_show' and who and _norm(who) not in seen:
                seen.add(_norm(who))
                rows.append({'name': who, 'role': '', 'weapon': '', 'kind': 'no_show', 'key': ''})
        return {'id': str(activity.get('id') or activity_id), 'name': str(activity.get('name') or 'MASS'), 'day': str(activity.get('start', ''))[:10],
                'done': bool(st.get('sealed')), 'rows': rows}

    def done_activity_ids_for_day(self, day):
        """这一天已经“组队完成”、没取消的场次编号（封存时补结算用）。"""
        snap = self._store().state()
        if not snap['initialized']:
            return []
        return [a['id'] for a in sorted(snap['data']['activities'].values(), key=lambda a: a.get('start', ''))
                if str(a.get('start', ''))[:10] == day and (a.get('state') or {}).get('sealed') and not a.get('cancelled') and not (a.get('state') or {}).get('cancelled')]

    def set_slot_equipment(self, activity_id, key, equipment, role, operator='', alts=None):
        if not self._allowed(equipment, role):
            raise MassError('装备与岗位类型不匹配。')
        alts = self._clean_alts(equipment, role, alts)

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            st = activity['state']
            if st.get('sealed'):
                raise MassError('已封存，不能调整配装。')
            team_id, _, index = key.partition(':')
            if team_id == 'special':
                raise MassError('Looter 岗位固定。')
            team = next((t for t in self._squads(st['massConfig']) if t['id'] == team_id), None)
            if not team or not index.isdigit() or int(index) >= len(team['slots']):
                raise MassError('岗位不存在。')
            team['slots'][int(index)] = {'equipment': equipment, 'role': role, **({'alts': alts} if alts else {})}
            st.get('rowWeaponEdits', {}).pop(key, None)
            pick = (st.get('rowPick') or {}).get(key)
            if pick and pick.get('weapon') not in self._slot_options(st, key):      # 换了岗位：成员原来选的武器不再适用就清掉
                st['rowPick'].pop(key, None)

        self._mutate(change, operator, 'set-equipment', {'id': activity_id, 'key': key, 'equipment': equipment, 'role': role, 'alts': alts})
        return {'ok': True}

    # ---- 炸弹队 ----
    @staticmethod
    def _bomb_info(cfg):
        return [{'id': b['id'], 'name': b.get('name', ''), 'captain': (b.get('captain') or {}).get('name', ''), 'captainSlot': (b.get('captain') or {}).get('slot', ''),
                 'locked': bool(b.get('locked')), 'lockedAt': b.get('lockedAt'), 'lockedBy': b.get('lockedBy', ''), 'roster': list(b.get('roster') or []),
                 'profile': b.get('profile', ''), 'size': len(b['slots'])} for b in cfg.get('bombs') or []]

    @staticmethod
    def _clean_names(names):
        out = []
        for name in names or []:
            name = str(name or '').strip()
            if not name:
                continue
            if len(name) > 100:
                raise MassError('成员ID过长。')
            if not any(_norm(x) == _norm(name) for x in out):
                out.append(name)
        if len(out) > BOMB_ROSTER_MAX:
            raise MassError('名单最多 %d 人。' % BOMB_ROSTER_MAX)
        return out

    @staticmethod
    def _bomb_name(value, bombs, own=None):
        name = re.sub(r'\s+', ' ', str(value or '')).strip()
        if not name or len(name) > 20:
            raise MassError('炸弹队名称需为 1–20 个字。')
        if any(b is not own and _norm(b.get('name', '')) == _norm(name) for b in bombs):
            raise MassError('这一场已经有同名的炸弹队了。')
        return name

    @staticmethod
    def _bomb_size(value):
        try:
            size = int(value)
        except (TypeError, ValueError):
            raise MassError('炸弹队人数需为 %d–%d 人。' % BOMB_SIZES)
        if not BOMB_SIZES[0] <= size <= BOMB_SIZES[1]:
            raise MassError('炸弹队人数需为 %d–%d 人。' % BOMB_SIZES)
        return size

    @staticmethod
    def _group_of(data, activity_id):
        """同一晚多场的炸弹队一起改：返回这一组所有场次（没分组就只有自己）。"""
        activity = data['activities'].get(activity_id)
        if not activity:
            raise MassError('找不到这场 MASS。')
        group = activity.get('group')
        mates = sorted((a for a in data['activities'].values() if group and a.get('group') == group), key=lambda a: a.get('slot', 0)) if group else [activity]
        for item in mates:
            if (item.get('state') or {}).get('sealed'):
                raise MassError('%s 已组队完成，名单只读；要调整炸弹队请先“重新开放”。' % (item.get('name') or 'MASS'))
        return mates

    @staticmethod
    def _clear_slot(st, key):
        for field in ('rowJoined', 'rowJoinedAt', 'rowTags', 'rowPick', 'rowWeaponEdits'):
            (st.get(field) or {}).pop(key, None)

    def _bench_outsiders(self, activity, bomb, keep):
        """名单锁定或删人后：占着这支队位置、却不在名单里的人。keep=True 加进名单；否则移到本场备选池。返回被移走的人。"""
        st = activity['state']
        edits = st.setdefault('rowEdits', {})
        moved = []
        for i in range(len(bomb['slots'])):
            key = '%s:%d' % (bomb['id'], i)
            who = edits.get(key, '')
            if not who or self._in_roster(bomb, who):
                continue
            if keep:
                bomb.setdefault('roster', []).append(who)
                continue
            edits[key] = ''
            self._clear_slot(st, key)
            pool = [x for x in (st.get('pool') or []) if _norm(x.get('name', '')) != _norm(who)]
            pool.append({'name': who, 'tag': 'standby', 'from': key, 'at': int(time.time())})
            st['pool'] = pool
            moved.append(who)
        if len(bomb.get('roster') or []) > BOMB_ROSTER_MAX:
            raise MassError('名单最多 %d 人。' % BOMB_ROSTER_MAX)
        return moved

    def _place_captain(self, activity, bomb, name, index):
        st = activity['state']
        edits = st.setdefault('rowEdits', {})
        old = bomb.get('captain') or {}
        if old.get('slot') and _norm(edits.get(old['slot'], '')) == _norm(old.get('name', '')):
            edits[old['slot']] = ''          # 换队长：原队长离开锁定位置
            self._clear_slot(st, old['slot'])
        bomb.pop('captain', None)
        if not name:
            return
        commander = activity.get('commander') or {}
        if commander and _norm(commander.get('name', '')) == _norm(name):
            raise MassError('指挥不能同时当炸弹队队长。')
        if any(_norm(v) == _norm(name) for v in self._captains(activity).values()):
            raise MassError('%s 已经是另一支炸弹队的队长。' % name)
        if not 0 <= index < len(bomb['slots']):
            raise MassError('队长位置不在这支炸弹队里。')
        key = '%s:%d' % (bomb['id'], index)
        holder = edits.get(key, '')
        if holder and _norm(holder) != _norm(name):
            raise MassError('%s：队长位置上已经有 %s，请先挪开或换个位置。' % (activity.get('name') or 'MASS', holder))
        for other, value in list(edits.items()):
            if other != key and value and _norm(value) == _norm(name):
                edits[other] = ''            # 队长原来在别的位置：挪到队长位置
                self._clear_slot(st, other)
        edits[key] = name
        st['pool'] = [x for x in (st.get('pool') or []) if _norm(x.get('name', '')) != _norm(name)]
        bomb['captain'] = {'name': name, 'slot': key}
        if not self._in_roster(bomb, name):
            bomb.setdefault('roster', []).insert(0, name)

    def _bomb_slots(self, data, template_id, size, base):
        if template_id:
            template = data['templates'].get(template_id)
            if not template or template.get('kind') != 'bomb':
                raise MassError('找不到所选炸弹队模板。')
            slots = copy.deepcopy(template['config']['teams'][0]['slots'])
            size = len(slots) if size is None else self._bomb_size(size)
        else:
            size = self._bomb_size(10 if size is None else size)
            slots = copy.deepcopy(base['teams'][0]['slots'][:1]) or [{'equipment': 'BATTLE_MOUNT', 'role': 'battle_mount'}]
        while len(slots) < size:
            slots.append(copy.deepcopy(slots[-1]))
        return slots[:size]

    def bomb_add(self, activity_id, name='', captain='', captain_index=0, size=None, template_id=None, roster=None, lock=False, profile='', operator='', both=True):
        """给一场 MASS 加一支炸弹队。同一晚多场时 both=True 每场都加（编号相同），both=False 只加这一场、只在这一场显示。队长自动占位并锁定，自动进名单。"""
        roster = self._clean_names(roster)
        captain = str(captain or '').strip()

        def change(data):
            mates = [a for a in self._group_of(data, activity_id) if both or a['id'] == activity_id]
            first = data['activities'][activity_id]['state']['massConfig']
            bombs = first.get('bombs') or []
            if len(bombs) >= BOMB_MAX:
                raise MassError('每场最多 %d 支炸弹队。' % BOMB_MAX)
            title = self._bomb_name(name or '炸弹队%d' % (len(bombs) + 1), bombs)
            slots = self._bomb_slots(data, template_id, size, first)
            bid = 'bomb-' + secrets.token_hex(4)
            for activity in mates:
                st = activity['state']
                bomb = {'id': bid, 'name': title, 'slots': copy.deepcopy(slots), 'roster': list(roster)}
                if profile:
                    bomb['profile'] = str(profile)[:120]
                st['massConfig'].setdefault('bombs', []).append(bomb)
                self._check_config(st['massConfig'])
                for i in range(len(slots)):
                    st.setdefault('rowEdits', {})['%s:%d' % (bid, i)] = ''
                if captain:
                    self._place_captain(activity, bomb, captain, int(captain_index or 0))
                if lock:
                    bomb.update(locked=True, lockedAt=int(time.time()), lockedBy=str(operator or ''))
            return bid

        bid = self._mutate(change, operator, 'bomb-add', {'id': activity_id, 'name': name, 'captain': captain, 'size': size, 'template': template_id, 'lock': bool(lock), 'roster': roster, 'both': bool(both)})
        return {'ok': True, 'bomb': bid}

    def _each_bomb(self, data, activity_id, bomb_id):
        out = []
        for activity in self._group_of(data, activity_id):
            bomb = next((b for b in activity['state']['massConfig'].get('bombs') or [] if b['id'] == bomb_id), None)
            if bomb:
                out.append((activity, bomb))
        if not out:
            raise MassError('找不到这支炸弹队。')
        return out

    def bomb_update(self, activity_id, bomb_id, name=None, captain=None, captain_index=None, size=None, operator=''):
        """改队名 / 换队长（空字符串=取消队长，人留在原位） / 改人数（减人时被去掉的位置必须是空的）。同一晚多场一起改。"""
        def change(data):
            for activity, bomb in self._each_bomb(data, activity_id, bomb_id):
                st = activity['state']
                edits = st.setdefault('rowEdits', {})
                if name is not None:
                    bomb['name'] = self._bomb_name(name, st['massConfig'].get('bombs') or [], own=bomb)
                if size is not None:
                    count = self._bomb_size(size)
                    cap = (bomb.get('captain') or {}).get('slot', '')
                    for i in range(count, len(bomb['slots'])):
                        key = '%s:%d' % (bomb_id, i)
                        if edits.get(key):
                            raise MassError('%s：要减少人数，请先挪开第 %d 位上的 %s。' % (activity.get('name') or 'MASS', i + 1, edits[key]))
                    for i in range(count, len(bomb['slots'])):
                        key = '%s:%d' % (bomb_id, i)
                        edits.pop(key, None)
                        self._clear_slot(st, key)
                    while len(bomb['slots']) < count:
                        bomb['slots'].append(copy.deepcopy(bomb['slots'][-1]))
                    del bomb['slots'][count:]
                    for i in range(count):
                        edits.setdefault('%s:%d' % (bomb_id, i), '')
                if captain is not None:
                    who = str(captain or '').strip()
                    old = bomb.get('captain') or {}
                    if not who:
                        bomb.pop('captain', None)        # 取消队长：人留在原位，只是不再锁定
                    else:
                        index = captain_index if captain_index is not None else (int(old['slot'].split(':')[1]) if old.get('slot') else 0)
                        self._place_captain(activity, bomb, who, int(index))
                self._check_config(st['massConfig'])

        self._mutate(change, operator, 'bomb-update', {'id': activity_id, 'bomb': bomb_id, 'name': name, 'captain': captain, 'index': captain_index, 'size': size})
        return {'ok': True}

    def bomb_remove(self, activity_id, bomb_id, operator='', force=False):
        """删除炸弹队：队里有人(队长除外)时需要 force；被删的人不会进备选池，需要的话先挪到大团。"""
        info = {}

        def change(data):
            for activity, bomb in self._each_bomb(data, activity_id, bomb_id):
                st = activity['state']
                edits = st.setdefault('rowEdits', {})
                cap = (bomb.get('captain') or {}).get('slot', '')
                people = [edits.get('%s:%d' % (bomb_id, i)) for i in range(len(bomb['slots'])) if edits.get('%s:%d' % (bomb_id, i)) and '%s:%d' % (bomb_id, i) != cap]
                if people and not force:
                    raise MassError('%s：炸弹队里还有 %d 人报名，需要确认后才能删除。' % (activity.get('name') or 'MASS', len(people)))
                info[activity['id']] = len(people)
                for i in range(len(bomb['slots'])):
                    key = '%s:%d' % (bomb_id, i)
                    edits.pop(key, None)
                    self._clear_slot(st, key)
                st['massConfig']['bombs'] = [b for b in st['massConfig']['bombs'] if b['id'] != bomb_id]

        self._mutate(change, operator, 'bomb-remove', {'id': activity_id, 'bomb': bomb_id, 'force': bool(force)})
        return {'ok': True, 'removed': info}

    def bomb_roster(self, activity_id, bomb_id, add=(), remove=(), operator=''):
        """名单加人 / 删人（同一晚多场一起改）。队长不能删；名单锁定时被删的人如果已经报了名，移到本场备选池。"""
        add, remove = self._clean_names(add), self._clean_names(remove)
        moved = []

        def change(data):
            moved.clear()
            for activity, bomb in self._each_bomb(data, activity_id, bomb_id):
                cap = (bomb.get('captain') or {}).get('name', '')
                if cap and any(_norm(x) == _norm(cap) for x in remove):
                    raise MassError('队长不能移出名单，请先更换队长。')
                roster = [x for x in bomb.get('roster') or [] if not any(_norm(x) == _norm(y) for y in remove)]
                roster += [x for x in add if not any(_norm(x) == _norm(y) for y in roster)]
                if len(roster) > BOMB_ROSTER_MAX:
                    raise MassError('名单最多 %d 人。' % BOMB_ROSTER_MAX)
                bomb['roster'] = roster
                if bomb.get('locked'):
                    moved.extend(self._bench_outsiders(activity, bomb, keep=False))

        self._mutate(change, operator, 'bomb-roster', {'id': activity_id, 'bomb': bomb_id, 'add': add, 'remove': remove})
        return {'ok': True, 'moved': sorted(set(moved), key=str.casefold)}

    def bomb_lock(self, activity_id, bomb_id, locked=True, roster=None, keep_outsiders=False, operator=''):
        """锁定名单：之后只有名单里的人能报名进这支队。roster 给了就先替换名单（队长自动在内）。
        已经报名但不在名单里的人：keep_outsiders=True 加进名单，否则移到本场备选池。解锁时名单保留。"""
        roster = None if roster is None else self._clean_names(roster)
        moved = []

        def change(data):
            moved.clear()
            for activity, bomb in self._each_bomb(data, activity_id, bomb_id):
                if roster is not None:
                    cap = (bomb.get('captain') or {}).get('name', '')
                    bomb['roster'] = ([cap] if cap and not any(_norm(cap) == _norm(x) for x in roster) else []) + list(roster)
                if locked:
                    moved.extend(self._bench_outsiders(activity, bomb, keep=keep_outsiders))
                    bomb.update(locked=True, lockedAt=int(time.time()), lockedBy=str(operator or ''))
                else:
                    bomb['locked'] = False
                    bomb.pop('lockedAt', None)

        self._mutate(change, operator, 'bomb-lock' if locked else 'bomb-unlock', {'id': activity_id, 'bomb': bomb_id, 'roster': roster, 'keep': bool(keep_outsiders)})
        return {'ok': True, 'locked': bool(locked), 'moved': sorted(set(moved), key=str.casefold)}

    def bomb_slot_template(self, activity_id, bomb_id, template_id):
        """把炸弹队模板的岗位套到这支队上（人数跟着模板变；被去掉的位置必须是空的）。"""
        def change(data):
            template = data['templates'].get(template_id)
            if not template or template.get('kind') != 'bomb':
                raise MassError('找不到所选炸弹队模板。')
            slots = template['config']['teams'][0]['slots']
            for activity, bomb in self._each_bomb(data, activity_id, bomb_id):
                st = activity['state']
                edits = st.setdefault('rowEdits', {})
                for i in range(len(slots), len(bomb['slots'])):
                    if edits.get('%s:%d' % (bomb_id, i)):
                        raise MassError('模板人数比现在少，请先挪开第 %d 位上的 %s。' % (i + 1, edits['%s:%d' % (bomb_id, i)]))
                    edits.pop('%s:%d' % (bomb_id, i), None)
                bomb['slots'] = copy.deepcopy(slots)
                for i in range(len(slots)):
                    key = '%s:%d' % (bomb_id, i)
                    edits.setdefault(key, '')
                    (st.get('rowWeaponEdits') or {}).pop(key, None)
                    pick = (st.get('rowPick') or {}).get(key)
                    if pick and pick.get('weapon') not in self._slot_options(st, key):
                        st['rowPick'].pop(key, None)
                self._check_config(st['massConfig'])

        self._mutate(change, '', 'bomb-template', {'id': activity_id, 'bomb': bomb_id, 'template': template_id})
        return {'ok': True}

    def save_bomb_template(self, template_id, name, slots, operator=''):
        name = str(name or '').strip()
        if not name or len(name) > 80:
            raise MassError('请输入 1–80 字的模板名称。')
        cfg = {'teams': [{'id': 'bomb', 'slots': copy.deepcopy(slots or [])}], 'special': []}
        if not BOMB_SIZES[0] <= len(cfg['teams'][0]['slots']) <= BOMB_SIZES[1]:
            raise MassError('炸弹队人数需为 %d–%d 人。' % BOMB_SIZES)
        for slot in cfg['teams'][0]['slots']:
            if not isinstance(slot, dict) or not self._allowed(slot.get('equipment'), slot.get('role')):
                raise MassError('岗位装备不在目录内：%s' % (slot or {}).get('equipment') if isinstance(slot, dict) else slot)
            alts = self._clean_alts(slot['equipment'], slot['role'], slot.get('alts'))
            if alts:
                slot['alts'] = alts
            else:
                slot.pop('alts', None)

        def change(data):
            for other in data['templates'].values():
                if other['id'] != template_id and other.get('kind') == 'bomb' and other['name'].lower() == name.lower():
                    raise MassError('已有同名炸弹队模板，请直接覆盖它。')
            tid = template_id or _new_id('bombtpl')
            if tid in data['templates'] and data['templates'][tid].get('kind') != 'bomb':
                raise MassError('这不是炸弹队模板。')
            data['templates'][tid] = {'id': tid, 'name': name, 'kind': 'bomb', 'config': cfg}
            return tid

        tid = self._mutate(change, operator, 'save-bomb-template', {'id': template_id, 'name': name})
        return {'ok': True, 'id': tid}

    # ---- 成员站（会员）：能看活动与名单，只能给自己报名、取消、换位置，不能改别人 ----
    @staticmethod
    def _member_visible(activity, now=None):
        if activity.get('cancelled') or activity.get('state',{}).get('cancelled'):return False
        try:day=datetime.strptime(str(activity.get('start',''))[:10],'%Y-%m-%d').date()
        except ValueError:return False
        return day >= (now or datetime.now(BEIJING)).date()

    def member_view(self, name, activity_id=None, since=None):
        """since：客户端已有的 revision。没变化就只回 {unchanged, revision}（小程序/网页定时同步，省流量）。"""
        snap = self._store().state()
        now=datetime.now(BEIJING)
        revision=f"{snap['revision']}:{now.date().isoformat()}"
        if since is not None and str(since) == revision and snap['initialized']:
            return {'unchanged': True, 'revision': revision}
        eligible={k:a for k,a in (snap['data']['activities'] if snap['initialized'] else {}).items() if self._member_visible(a,now) and not a.get('state',{}).get('sealed')}
        if not eligible:
            return {'initialized': bool(snap['initialized']), 'activities': [], 'active': None, 'revision': revision}
        data = snap['data']
        origin=data['activities'].get(activity_id or data['defaultActivityId'],{})
        siblings=[k for k,a in eligible.items() if origin.get('group') and a.get('group')==origin['group']]
        fallback=min(siblings,key=lambda k:eligible[k]['start']) if siblings else (data['defaultActivityId'] if data['defaultActivityId'] in eligible else min(eligible,key=lambda k:eligible[k]['start']))
        chosen = activity_id if activity_id in eligible else fallback
        listing = sorted((self._summary(a) for a in eligible.values()), key=lambda a: a['start'], reverse=True)[:30]
        for item in listing:   # 同晚多场时，每一场上显示“我在这场的位置”，成员不用逐场点开才知道报了没
            edits = eligible[item['id']].get('state', {}).get('rowEdits') or {}
            item['mine'] = next((k for k, v in edits.items() if v and _norm(v) == _norm(name)), '')
        info = self.activity(chosen)
        rows = [{k: r[k] for k in ('key', 'team', 'index', 'bomb', 'equipment', 'role', 'alts', 'pick', 'member', 'locked')} for r in info['rows']]
        bombs = [{**{k: b[k] for k in ('id', 'name', 'captain', 'captainSlot', 'locked', 'size', 'roster')}, 'inRoster': any(_norm(x) == _norm(name) for x in b['roster'])} for b in info['bombs']]
        mine = next((r['key'] for r in rows if r['member'] and _norm(r['member']) == _norm(name)), None)
        mates = []
        group = info['activity'].get('group')
        if group:   # 同晚多场：把同一组每一场的名单一起给成员站，一张表里同时显示每个位置在各场的报名人
            for activity in sorted((a for a in eligible.values() if a.get('group') == group), key=lambda a: a.get('slot', 0)):
                summary = self._summary(activity)
                edits = activity.get('state', {}).get('rowEdits') or {}
                mates.append({'id': activity['id'], 'slot': activity.get('slot', 0),
                              'signupTeams': self._signup_teams(activity['state']['massConfig'], name), 'start': activity['start'], 'name': activity.get('name', ''), 'location': activity.get('location', ''),
                              'filled': summary['filled'], 'total': summary['total'], 'open': not summary['sealed'],
                              'bombFilled': sum(b['filled'] for b in summary['bombs']), 'bombTotal': sum(b['total'] for b in summary['bombs']),      # 成员站分开显示主团/炸弹队人数
                              'mine': next((k for k, v in edits.items() if v and _norm(v) == _norm(name)), ''),
                              'members': {k: v for k, v in edits.items() if v}, 'commander': activity.get('commander') or None,
                              'picks': {k: x.get('weapon') for k, x in (activity.get('state', {}).get('rowPick') or {}).items() if x.get('weapon') and edits.get(k) == x.get('name')}})
        own = self._summary(eligible[chosen])
        return {'initialized': True, 'default': chosen, 'activities': listing,
                'active': {**info['activity'], 'commander': (info.get('commander') or {}).get('name', ''), 'rows': rows, 'bombs': bombs,
                           'signupTeams': self._signup_teams(eligible[chosen]['state']['massConfig'], name), 'me': mine, 'open': not info['activity']['sealed'], 'mates': mates,
                           'bombFilled': sum(b['filled'] for b in own['bombs']), 'bombTotal': sum(b['total'] for b in own['bombs'])}, 'revision': revision}

    def member_signup(self, activity_id, key, name, weapon=None):
        name = str(name or '').strip()
        if not name:
            raise MassError('请先登录。')

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            self._signup_into(activity, key, name, weapon=weapon)

        self._mutate(change, 'member:' + name, 'member-signup', {'id': activity_id, 'key': key, 'weapon': weapon})
        return {'ok': True, 'key': key}

    def _signup_into(self, activity, key, name, label='', weapon=None):
        prefix = label + '：' if label else ''
        if not self._member_visible(activity):raise MassError(prefix + '这场 MASS 已过期或取消，不能再报名。')
        st = activity['state']
        if st.get('sealed'):
            raise MassError(prefix + '这场报名已封存，不能再报名或换位置。')
        if key not in self._row_keys(st['massConfig']):
            raise MassError(prefix + '岗位不存在。')
        commander = activity.get('commander') or {}
        if key == commander.get('slot'):
            raise MassError(prefix + '这是指挥的位置，已锁定。')
        if commander and _norm(commander.get('name', '')) == _norm(name):
            raise MassError(prefix + '你是本场指挥，位置已由管理员锁定，不能换位置。')
        captains = self._captains(activity)
        if key in captains:
            raise MassError(prefix + '这是炸弹队队长的位置，已锁定。')
        if any(_norm(v) == _norm(name) for v in captains.values()):
            raise MassError(prefix + '你是炸弹队队长，位置已由管理员锁定，不能换位置。')
        config = st['massConfig']
        if key.partition(':')[0] not in self._signup_teams(config, name):
            bomb = self._bomb_of(config, key)
            if bomb:
                raise MassError(prefix + '仅限炸弹队「%s」名单内成员报名，请联系队长或管理员。' % bomb.get('name', ''))
            raise MassError(prefix + '你的炸弹队本场已开组，请报名自己的炸弹队。')
        edits = st.setdefault('rowEdits', {})
        holder = edits.get(key, '')
        if holder and _norm(holder) != _norm(name):
            raise MassError(prefix + '这个位置已经有人了，请选别的位置。')
        for other, value in list(edits.items()):   # 换位置：先清掉自己原来的岗位
            if other != key and value and _norm(value) == _norm(name):
                edits[other] = ''
                (st.get('rowJoined') or {}).pop(other, None)
                (st.get('rowTags') or {}).pop(other, None)
                (st.get('rowPick') or {}).pop(other, None)
        same = bool(holder) and _norm(holder) == _norm(name)   # 同一个人重复报名同一个位置：已进队、标签和已锁定的武器都保留
        edits[key] = name
        if isinstance(st.get('selfSigned'), dict):      # 记下“自己报的名”；管理员之后换他位置也还算
            st['selfSigned'][_norm(name)] = 1
        if not same:
            (st.get('rowJoined') or {}).pop(key, None)
            (st.get('rowTags') or {}).pop(key, None)
            (st.get('rowPick') or {}).pop(key, None)
        st['pool'] = [x for x in (st.get('pool') or []) if _norm(x.get('name', '')) != _norm(name)]
        if weapon:      # 几选一的位置：报名时选了具体哪把武器（只能在这个位置的可选范围里）
            if weapon not in self._slot_options(st, key):
                raise MassError(prefix + '这把武器不在这个位置的可选范围里。')
            st.setdefault('rowPick', {})[key] = {'name': name, 'weapon': weapon}

    def member_signup_multi(self, activity_ids, key, name, weapon=None):
        """同晚多场（同一 group）一次报名同一个位置：要么每一场都成功，要么一场都不改（任何一场位置被占、已封存等都整体拒绝）。"""
        name = str(name or '').strip()
        if not name:
            raise MassError('请先登录。')
        ids = []
        for item in activity_ids or []:
            if str(item) not in ids:
                ids.append(str(item))
        if not 1 <= len(ids) <= 4:
            raise MassError('请选择要报名的场次。')

        def change(data):
            activities = [data['activities'].get(i) for i in ids]
            if not all(activities):
                raise MassError('找不到这场 MASS。')
            groups = {a.get('group', '') for a in activities}
            if len(ids) > 1 and (len(groups) != 1 or '' in groups):
                raise MassError('只能同时报名同一晚的多个时间段。')
            for activity in sorted(activities, key=lambda a: a.get('start', '')):
                self._signup_into(activity, key, name, label=activity.get('name', '') if len(ids) > 1 else '', weapon=weapon)

        self._mutate(change, 'member:' + name, 'member-signup', {'ids': ids, 'key': key, 'weapon': weapon})
        return {'ok': True, 'key': key, 'ids': ids}

    def member_cancel(self, activity_id, name):
        name = str(name or '').strip()
        if not name:
            raise MassError('请先登录。')
        found = []

        def change(data):
            activity = data['activities'].get(activity_id)
            if not activity:
                raise MassError('找不到这场 MASS。')
            if not self._member_visible(activity):raise MassError('这场 MASS 已过期或取消，历史报名由管理员管理。')
            st = activity['state']
            if st.get('sealed'):
                raise MassError('这场报名已封存，不能再取消。')
            commander = activity.get('commander') or {}
            if commander and _norm(commander.get('name', '')) == _norm(name):
                raise MassError('你是本场指挥，位置已由管理员锁定，需要管理员取消。')
            if any(_norm(v) == _norm(name) for v in self._captains(activity).values()):
                raise MassError('你是炸弹队队长，位置已由管理员锁定，需要管理员取消。')
            edits = st.setdefault('rowEdits', {})
            found.clear()
            for key, value in list(edits.items()):
                if value and _norm(value) == _norm(name):
                    edits[key] = ''
                    (st.get('rowJoined') or {}).pop(key, None)
                    (st.get('rowTags') or {}).pop(key, None)
                    (st.get('rowPick') or {}).pop(key, None)
                    found.append(key)
            if not found:
                raise MassError('你在这场里没有报名。')

        self._mutate(change, 'member:' + name, 'member-cancel', {'id': activity_id})
        return {'ok': True, 'cancelled': list(found)}

    # ---- 战报记录封存（成员的“MASS记录”只显示这里封存的）----
    def _seals(self):
        from mass_seal import MassSeals
        return MassSeals(self._store().db)

    def seal_overview(self, source):
        snap = self._store().state()
        document = snap['data'] if snap['initialized'] else {}
        # 现在只按天封存（用户决定）；按场的统计能力保留在 mass_seal.py，但后台不再提供。
        return {'candidates': [c for c in self._seals().candidates(source, document) if c['kind'] == 'day']}

    def seal_record(self, kind, key, source, operator='', end=None, now=None, squads=None, extra=None):
        from mass_seal import SealError
        if kind != 'day':
            raise MassError('现在只支持按天封存。')
        snap = self._store().state()
        document = snap['data'] if snap['initialized'] else {}
        try:
            result = self._seals().seal(kind, str(key), operator, source, document, end=end or None, now=now, squads=squads, extra=extra, attendance=self.attendance_for_day(str(key)))
        except SealError as error:
            raise MassError(str(error))
        self._audit(operator, 'seal-record', {'kind': kind, 'key': key, 'end': end})
        return {'ok': True, **result}

    def unseal_record(self, seal_id, operator=''):
        from mass_seal import SealError
        try:
            self._seals().unseal(str(seal_id))
        except SealError as error:
            raise MassError(str(error))
        self._audit(operator, 'unseal-record', {'id': seal_id})
        return {'ok': True}

    # ---- 模板 ----
    def save_template(self, template_id, name, config, operator=''):
        name = str(name or '').strip()
        if not name or len(name) > 80:
            raise MassError('请输入 1–80 字的模板名称。')
        if template_id == 'builtin':
            raise MassError('标准配置不能覆盖，请另存为新模板。')
        cfg = copy.deepcopy(config or {})
        cfg['special'] = []
        cfg.pop('bombs', None)
        self._check_config(cfg)

        def change(data):
            for other in data['templates'].values():
                if other['id'] != template_id and other['name'].lower() == name.lower() and other.get('kind') != 'bomb':
                    raise MassError('已有同名模板，请直接编辑它。')
            tid = template_id or _new_id('template')
            preferred = bool(data['templates'].get(tid, {}).get('preferred'))
            if data['templates'].get(tid, {}).get('kind') == 'bomb':
                raise MassError('这是炸弹队模板，请在炸弹队里保存。')
            data['templates'][tid] = {'id': tid, 'name': name, 'config': cfg, 'preferred': preferred}
            return tid

        tid = self._mutate(change, operator, 'save-template', {'id': template_id, 'name': name})
        return {'ok': True, 'id': tid}

    def delete_template(self, template_id, operator=''):
        def change(data):
            if template_id not in data['templates']:
                raise MassError('找不到所选模板。')
            del data['templates'][template_id]

        self._mutate(change, operator, 'delete-template', {'id': template_id})
        return {'ok': True}
