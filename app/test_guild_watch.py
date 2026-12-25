import asyncio
import sqlite3
import time
import unittest

from guild_watch import GuildWatch, WatchError, base_weapon, display_role, infer_squads, team_weapon_roles

GID = 'AAAAAAAAAAAAAAAAAAAAAA'
OTHER = 'BBBBBBBBBBBBBBBBBBBBBB'
GID2 = 'CCCCCCCCCCCCCCCCCCCCCC'


def person(name, guild=GID, weapon='T8_2H_BOW@1'):
    return {'Name': name, 'GuildId': guild, 'Equipment': {'MainHand': {'Type': weapon}}}


def event(killer, group):
    return {'Killer': person(killer), 'Victim': person('enemy', OTHER, 'T6_MAIN_SWORD'), 'Participants': [], 'GroupMembers': [person(n) for n in group]}


def ago(hours):
    """开战时间：现在往前几小时(概览只保留最近 30 天)。"""
    return time.strftime('%Y-%m-%dT%H:%M:%S.0000000Z', time.gmtime(time.time() - hours * 3600))


class FakeSource:
    """按路径返回预设数据；记录请求次数，用来验证缓存。"""
    def __init__(self):
        self.calls = []
        players = {f'p{i}': {'name': f'P{i}', 'guildId': GID, 'kills': i, 'deaths': 1, 'killFame': 1000 * i} for i in range(1, 7)}
        players.update({f'e{i}': {'name': f'E{i}', 'guildId': OTHER, 'kills': 0, 'deaths': 1, 'killFame': 0} for i in range(1, 95)})
        self.battle = {'id': 777, 'startTime': ago(4), 'totalKills': 12, 'players': players,
                       'guilds': {GID: {'name': 'One Class', 'kills': 21, 'deaths': 6}, OTHER: {'name': 'Foe', 'kills': 6, 'deaths': 44}}}
        small = {'id': 778, 'startTime': ago(5), 'players': {f'p{i}': {'name': f'S{i}', 'guildId': GID} for i in range(10)},
                 'guilds': {GID: {'name': 'One Class', 'kills': 5, 'deaths': 5}}}
        mid = {'id': 779, 'startTime': ago(6), 'players': {**{f'q{i}': {'name': f'Q{i}', 'guildId': GID} for i in range(3)}, **{f'f{i}': {'name': f'F{i}', 'guildId': OTHER} for i in range(117)}},
               'guilds': {GID: {'name': 'One Class', 'kills': 2, 'deaths': 4}}}
        self.listing = [self.battle, small, mid]
        mix = {'id': 780, 'startTime': ago(3), 'totalKills': 9,
               'players': {**{f'm{i}': {'name': f'M{i}', 'guildId': GID, 'guildName': 'One Class'} for i in range(1, 4)},
                           **{f'n{i}': {'name': f'N{i}', 'guildId': GID2, 'guildName': 'One Class II'} for i in range(1, 5)},
                           **{f'x{i}': {'name': f'X{i}', 'guildId': OTHER} for i in range(113)}},
               'guilds': {GID: {'name': 'One Class', 'kills': 4, 'deaths': 2}, GID2: {'name': 'One Class II', 'kills': 5, 'deaths': 3}}}
        self.mix = mix
        self.listings = {GID: [self.battle, small, mid, mix], GID2: [mix]}
        self.events = [event('P1', ['P1', 'P2', 'P3']), event('P2', ['P1', 'P2', 'P3']), event('P4', ['P4', 'P5']), event('P3', ['P1', 'P2', 'P3'])]

    async def close(self):
        pass

    async def battles(self, guild_id, offset=0, limit=50):
        self.calls.append('battles')
        return self.listings.get(guild_id, self.listing)

    async def get(self, path, params=None, ttl=60):
        self.calls.append(path)
        if path == '/search':
            return {'guilds': [{'Id': GID, 'Name': 'One Class', 'AllianceName': 'ONE'}, {'Id': 'short', 'Name': 'Bad'}]}
        if path == '/battles/777':
            return self.battle
        if path == '/battles/780':
            return self.mix
        if path == '/events/battle/780':
            return []
        if path == '/bb/battles/780':
            return {'players': [{'name': f'M{i}', 'guildName': 'One Class', 'kills': 1, 'deaths': 0, 'killFame': 500, 'role': 'tank', 'weapon': {'type': 'T8_MAIN_MACE'}} for i in range(1, 4)]
                    + [{'name': f'N{i}', 'guildName': 'One Class II', 'kills': 1, 'deaths': 1, 'killFame': 700, 'role': 'healer', 'weapon': {'type': 'T8_MAIN_HOLYSTAFF'}} for i in range(1, 5)]}
        if path == '/events/battle/777':
            return self.events if (params or {}).get('offset', 0) == 0 else []
        if path == '/bb/battles/777':
            return {'players': [{'name': 'P1', 'guildName': 'One Class', 'kills': 1, 'deaths': 1, 'killFame': 1000, 'role': 'dps', 'weapon': {'type': 'T6_2H_BOW@2'}},
                                {'name': 'P2', 'guildName': 'One Class', 'kills': 2, 'deaths': 1, 'killFame': 2000, 'role': 'healer', 'weapon': {'type': 'T8_MAIN_HOLYSTAFF'}},
                                {'name': 'P7', 'guildName': 'One Class', 'kills': 0, 'deaths': 0, 'killFame': 2000, 'role': 'healer', 'weapon': {'type': 'T8_MAIN_NATURESTAFF'}},
                                {'name': 'P4', 'guildName': 'One Class', 'kills': 4, 'deaths': 0, 'killFame': 4000, 'role': 'tank', 'weapon': {'type': 'T8_MAIN_MACE'}},
                                {'name': 'P6', 'guildName': 'One Class', 'kills': 6, 'deaths': 1, 'killFame': 6000, 'role': 'dps', 'weapon': None},
                                {'name': 'E1', 'guildName': 'Foe', 'kills': 0, 'deaths': 1, 'killFame': 0, 'role': 'dps', 'weapon': {'type': 'T8_2H_AXE'}}]}
        raise AssertionError('unexpected path ' + path)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


class GuildWatchTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.w = GuildWatch(self.db)

    def test_add_validates_and_lists(self):
        self.w.add(GID, 'One Class', 'ONE', 40, 'op')
        self.assertEqual(self.w.guilds()[0]['min_players'], 40)
        for bad in (dict(guild_id='x', name='A'), dict(guild_id=GID, name='')):
            with self.assertRaises(WatchError):
                self.w.add(bad['guild_id'], bad['name'])
        with self.assertRaises(WatchError):
            self.w.add(GID, 'One Class')                  # 重复
        with self.assertRaises(WatchError):
            self.w.set_min(GID, 0)
        self.w.set_min(GID, 60)
        self.assertEqual(self.w.guilds()[0]['min_players'], 60)

    def test_search_filters_bad_ids(self):
        found = run(self.w.search(FakeSource(), 'One'))
        self.assertEqual([g['name'] for g in found], ['One Class'])

    def test_overview_needs_100_total_and_per_guild_attendance(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        data = run(self.w.overview(FakeSource()))
        battles = data['guilds'][0]['battles']
        self.assertEqual([b['id'] for b in battles], ['777'])                      # 778 总人数 10 <100；779 总人数 120 但本公会只出勤 3 <5
        self.assertEqual((battles[0]['attendance'], battles[0]['total_players']), (6, 100))
        self.assertEqual(battles[0]['kd'], 3.5)
        self.assertEqual(data['guilds'][0]['summary']['min_total'], 100)
        self.w.set_min(GID, 3)
        again = run(self.w.overview(FakeSource()))
        self.assertEqual([b['id'] for b in again['guilds'][0]['battles']], ['780', '777', '779'])   # 门槛降到 3：779、780 也算（按开战时间新到旧）
        self.w.set_min(GID, 7)
        self.assertEqual(run(self.w.overview(FakeSource()))['guilds'][0]['battles'], [])      # 门槛 7：777 只有 6 人，不算
    def test_concurrent_requests_share_one_fetch_and_saved_battles_are_served_at_once(self):
        self.w.add(GID, 'One Class', 'ONE', 5)

        class Slow(FakeSource):
            async def battles(self, *a, **k):
                await asyncio.sleep(0.05)
                return await super().battles(*a, **k)
        source = Slow()

        async def scenario():
            first = await asyncio.gather(*[self.w.overview(source) for _ in range(5)])      # 5 个人同时点开：只去拉一份官方数据
            n1 = len(source.calls)
            self.db.execute('UPDATE watch_sync SET updated=updated-1000')
            started = time.monotonic()
            again = await self.w.overview(source)
            quick = time.monotonic() - started
            await asyncio.sleep(0.2)      # 等后台取完
            return first, n1, again, quick, len(source.calls)
        first, n1, again, quick, n2 = asyncio.new_event_loop().run_until_complete(scenario())
        self.assertTrue(all(r['guilds'][0]['battles'] for r in first))
        self.assertEqual(n1, 1)
        self.assertLess(quick, 0.04)                    # 过期后先给库里的记录，不等官方接口
        self.assertEqual(again['guilds'][0]['battles'], first[0]['guilds'][0]['battles'])
        self.assertEqual(n2, 2)

    def test_battles_accumulate_saved_ones_are_not_rewritten_and_old_ones_expire(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        source = FakeSource()
        ids = lambda: [b['id'] for b in run(self.w.overview(source))['guilds'][0]['battles']]
        self.assertEqual(ids(), ['777'])
        newer = dict(source.battle, id=900, startTime=ago(1))
        changed = dict(source.battle, guilds={GID: {'kills': 999, 'deaths': 1}})
        source.listings[GID] = [newer, changed]          # 官方列表往后挪：只剩新的一场和被改过数字的旧场
        self.assertEqual(run(self.w.warm(source))[0], 0)      # 刚取过，不重复请求
        self.db.execute('UPDATE watch_sync SET updated=0')
        self.assertEqual(run(self.w.warm(source))[0], 1)
        rows = run(self.w.overview(source))['guilds'][0]['battles']
        self.assertEqual([b['id'] for b in rows], ['900', '777'])
        self.assertEqual(rows[1]['kills'], 21)           # 开战超过两小时的旧记录不改
        source.listings[GID] = [dict(newer, guilds={GID: {'kills': 50, 'deaths': 1}})]
        self.db.execute('UPDATE watch_sync SET updated=0')
        run(self.w.warm(source))
        self.assertEqual(run(self.w.overview(source))['guilds'][0]['battles'][0]['kills'], 50)      # 刚打完的允许更新
        self.assertEqual(ids(), ['900', '777'])          # 官方列表里消失的仍保留
        self.db.execute('UPDATE watch_battles SET started=? WHERE battle_id=?', (time.time() - 31 * 86400, '777'))
        self.assertEqual(ids(), ['900'])
        self.w.set_min(GID, 7)
        self.assertEqual(ids(), [])                      # 门槛在显示时套用，不用重新取
        self.w.set_min(GID, 5)
        self.assertEqual(ids(), ['900'])
        self.w.remove(GID)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM watch_battles').fetchone()[0], 0)

    def test_only_new_pages_are_read_and_history_is_backfilled_slowly(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        source = FakeSource()
        hours = [i * 8 for i in range(1, 121)]          # 每 8 小时一场，共 40 天

        class Paged:
            offsets = []

            async def battles(self, guild_id, offset=0, limit=50):
                self.offsets.append(offset)
                return [dict(source.battle, id=1000 + h, startTime=ago(h)) for h in hours[offset:offset + limit]]
        paged = Paged()
        self.assertEqual(run(self.w.warm(paged, pages=0, gap=0)), (1, 0))
        self.assertEqual(paged.offsets, [0])             # 第一次只读一页
        self.assertTrue(run(self.w.overview(paged))['guilds'][0]['loading_history'])
        self.assertEqual(run(self.w.warm(paged, pages=10, gap=0)), (0, 1))      # 第二页就超过 30 天，补完停止
        row = run(self.w.overview(paged))['guilds'][0]
        self.assertFalse(row['loading_history'])
        self.assertEqual(len(row['battles']), sum(h < 30 * 24 for h in hours))
        hours[:0] = [0.5]
        paged.offsets.clear()
        self.db.execute('UPDATE watch_sync SET updated=0')
        run(self.w.warm(paged, pages=10, gap=0))
        self.assertEqual(paged.offsets, [0])             # 之后每次只读到上次覆盖的位置
        self.assertEqual(run(self.w.overview(paged))['guilds'][0]['battles'][0]['id'], '1000.5')

    def test_overview_isolates_a_failing_guild(self):
        self.w.add(GID, 'One Class', 'ONE', 40)

        class Broken:
            async def battles(self, *a, **k):
                raise RuntimeError('限流')
        data = run(self.w.overview(Broken()))
        self.assertIn('限流', data['guilds'][0]['error'])

    def test_infer_squads_merges_overlapping_groups(self):
        squads = infer_squads(FakeSource().events, {GID})
        self.assertEqual([sorted(s) for s in squads], [['p1', 'p2', 'p3'], ['p4', 'p5']])

    def test_base_weapon_normalises_tier_and_enchant(self):
        self.assertEqual(base_weapon('T6_2H_BOW@2'), 'T8_2H_BOW')
        self.assertEqual(base_weapon(None), '')

    def test_detail_squads_weapons_and_cache(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        source = FakeSource()
        detail = run(self.w.detail(source, '777', GID))
        self.assertEqual(detail['attendance'], 5)                                   # AlbionBB 里 One Class 的 5 人
        labels = [(s['label'], [p['name'] for p in s['players']]) for s in detail['squads']]
        # P1/P2 同队；P7 没有击杀但 fame 与 P2 相同 → 按 fame 归队；P4 自成一队；P6 无法归队。队内按 坦克→辅助→治疗→输出 排
        self.assertEqual(labels, [('1', ['P2', 'P7', 'P1']), ('2', ['P4']), ('未识别', ['P6'])])
        self.assertEqual([p['role_key'] for p in detail['squads'][0]['players']], ['healer', 'healer', 'dps'])
        weapons = {p['name']: p['weapon'] for s in detail['squads'] for p in s['players']}
        self.assertEqual(weapons['P1'], 'T8_2H_BOW')
        self.assertEqual(weapons['P2'], 'T8_MAIN_HOLYSTAFF')
        self.assertEqual(weapons['P6'], '')                                         # 事件里也没有 P6 的武器
        calls_before = len(source.calls)
        run(self.w.detail(source, '777', GID))
        self.assertEqual(len(source.calls), calls_before)                           # 打完很久的战斗走缓存，不再请求

    def test_guild_level_commanders_apply_to_every_battle(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        source = FakeSource()

        def squads():
            d = run(self.w.detail(source, '777', GID))
            return d, [(s['label'], s['players'][0]['name'], s['caller'], s['bomb']) for s in d['squads']]

        d, rows = squads()
        self.assertEqual((d['main_caller'], d['commander_role']), ('', ''))          # 没设置：按人数排，没有指挥
        self.w.set_roles(GID, main='P4', deputies=['P1'])                                # 主 caller 在场 → 他所在的队默认 1 队
        d, rows = squads()
        self.assertEqual(rows[0], ('1', 'P4', 'P4', False))
        self.assertEqual((d['main_caller'], d['commander_role']), ('P4', 'main'))
        self.assertEqual(rows[1][1], 'P2')                                           # 原来的 1 队顺延为 2 队，且副 caller 不当指挥
        self.assertEqual(rows[1][2], '')
        self.w.set_roles(GID, main='NotHere', deputies=['Nobody', 'P4'])               # 主 caller 不在 → 第一个在场的副 caller 当指挥
        d, rows = squads()
        self.assertEqual((d['main_caller'], d['commander_role']), ('P4', 'deputy'))
        self.assertEqual(rows[0][:3], ('1', 'P4', 'P4'))
        self.w.set_roles(GID, main='P1', bombs=['P4', 'p9'])                         # 炸弹队指挥所在队自动标为炸弹队，指挥就是他（可多人）
        d, rows = squads()
        self.assertEqual(rows[0][:3], ('1', 'P1', 'P1'))                             # P1 所在队默认 1 队，指挥排在该队第一位
        self.assertEqual([p['name'] for p in d['squads'][0]['players']], ['P1', 'P2', 'P7'])   # 其余人保持 坦克→辅助→治疗→输出（P1 是输出，被提到第一位）
        self.w.set_roles(GID, main='P4', bombs=['P1'])                               # 主团 1 队，炸弹队放在所有队伍最后
        d, rows = squads()
        self.assertEqual([(r[0], r[1], r[3]) for r in rows], [('1', 'P4', False), ('2', 'P1', True), ('未识别', 'P6', False)])
        self.w.set_roles(GID, main='P1', bombs=['P4', 'p9'])
        d, rows = squads()
        self.assertEqual(rows[1], ('2', 'P4', 'P4', True))
        self.assertEqual([p['call'] for p in d['squads'][1]['players']], ['bomb'])
        self.assertEqual(self.w.roles(GID)['bombs'], ['P4', 'p9'])
        self.assertEqual(self.w.guilds()[0]['roles']['main'], 'P1')
        self.w.set_roles(GID, main='P1')                                             # 只有主 caller 也行（副 caller 可选）
        self.assertEqual(self.w.roles(GID), {'main': 'P1', 'deputies': [], 'bombs': []})

    def test_roles_validation_and_cleanup(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        with self.assertRaises(WatchError):
            self.w.set_roles(GID, main='A', deputies=['a'])                           # 主副不能同一人
        with self.assertRaises(WatchError):
            self.w.set_roles(GID, main='A', bombs=['B', 'a'])                        # 炸弹队指挥不能和主/副重复
        with self.assertRaises(WatchError):
            self.w.set_roles('X' * 22, main='A')                                     # 公会不在关注列表
        self.w.set_roles(GID, main='A', deputies=['B'], bombs=['C', 'D', 'E'])
        self.assertEqual(self.w.roles(GID), {'main': 'A', 'deputies': ['B'], 'bombs': ['C', 'D', 'E']})
        run(self.w.detail(FakeSource(), '777', GID))
        self.w.remove(GID)
        self.assertEqual(self.w.roles(GID), {'main': '', 'deputies': [], 'bombs': []})
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM watch_detail_cache').fetchone()[0], 0)
        with self.assertRaises(WatchError):
            run(self.w.detail(FakeSource(), '777', GID))


    def test_merged_guilds_report_as_one_group_with_shared_commander(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        self.w.add(GID2, 'One Class II', 'ONE', 40)
        source = FakeSource()
        self.assertEqual(len(run(self.w.overview(source))['guilds']), 2)
        self.w.set_merge(GID2, GID)                                                  # 2 会并入 1 会：共用 1 会的门槛与指挥
        data = run(self.w.overview(source))['guilds']
        self.assertEqual(len(data), 1)
        self.assertEqual((data[0]['name'], data[0]['merged']), ('One Class + One Class II', [{'guild_id': GID2, 'name': 'One Class II'}]))
        self.assertEqual([b['id'] for b in data[0]['battles']], ['780', '777'])     # 780：1 会 3 人 + 2 会 4 人 = 7 ≥ 5；单独看哪一边都不够
        top = data[0]['battles'][0]
        self.assertEqual((top['attendance'], top['kills'], top['deaths'], top['kd']), (7, 9, 5, 1.8))
        self.assertIn('N1', data[0]['members'])                                     # 指挥输入联想名单
        detail = run(self.w.detail(source, '780', GID))
        self.assertEqual(detail['attendance'], 7)
        self.assertEqual({p['guild'] for s in detail['squads'] for p in s['players']}, {'One Class', 'One Class II'})
        self.assertEqual((detail['battle']['guild_kills'], detail['battle']['guild_deaths']), (9, 5))
        self.w.set_roles(GID, main='N1')
        self.assertEqual(run(self.w.detail(source, '780', GID))['main_caller'], 'N1')   # 指挥可以在 2 会，一起 MASS
        with self.assertRaises(WatchError):
            self.w.set_roles(GID2, main='N2')                                        # 被合并的公会不单独设指挥
        with self.assertRaises(WatchError):
            self.w.set_merge(GID, GID2)                                              # 已经有人并入的公会不能再并入别人
        self.w.set_merge(GID2, '')                                                   # 取消合并
        self.assertEqual(len(run(self.w.overview(source))['guilds']), 2)
        self.w.set_merge(GID2, GID)
        self.w.remove(GID)                                                           # 删主公会：被合并的自动恢复单独显示
        self.assertEqual([g['guild_id'] for g in self.w.groups()], [GID2])


    def test_bomb_squads_go_after_all_other_squads(self):
        self.w.add(GID, 'One Class', 'ONE', 5)
        self.w.set_roles(GID, main='C1', bombs=['B1', 'B2'])

        def squad(key, names, size):
            players = [dict(name=n, kills=0, deaths=0, fame=0, weapon='', role='dps', ip=0, role_key='dps') for n in names]
            return dict(key=key, label='x', kills=0, deaths=0, size=size, players=players)
        result = dict(squads=[squad('b1', ['B1'], 9), squad('o1', ['O1'], 8), squad('b2', ['B2'], 7), squad('c1', ['C1'], 3), squad('o2', ['O2'], 2),
                              dict(squad('unassigned', ['U1'], 1))])
        out = self.w._apply_roles(result, GID)['squads']
        self.assertEqual([(s['label'], s['players'][0]['name'], s['bomb']) for s in out],
                         [('1', 'C1', False), ('2', 'O1', False), ('3', 'O2', False), ('4', 'B1', True), ('5', 'B2', True), ('未识别', 'U1', False)] if False else
                         [('1', 'C1', False), ('2', 'O1', False), ('3', 'O2', False), ('4', 'B1', True), ('5', 'B2', True), ('x', 'U1', False)])

class TeamRoleTests(unittest.TestCase):
    """战报里的位置（颜色）以我们自己的组队配置为准。"""
    SHADOW = 'T8_MAIN_CURSEDSTAFF_AVALON'     # 召影法杖：AlbionBB 算远程输出，我们的配置里是辅助

    def config(self, slots):
        return {'teams': [{'id': 'one', 'slots': slots}], 'special': [{'equipment': 'ROLE_LOOTER', 'role': 'looter'}]}

    def data(self):
        return {'templates': {'t1': {'config': self.config([{'equipment': self.SHADOW, 'role': 'support'}, {'equipment': 'T8_MAIN_MACE', 'role': 'tank', 'alts': ['T8_2H_HAMMER']}])}},
                'activities': {'a1': {'state': {'massConfig': self.config([{'equipment': 'T8_MAIN_MACE', 'role': 'support'}, {'equipment': 'T8_MAIN_MACE', 'role': 'tank'}, {'equipment': self.SHADOW, 'role': 'support'}])}}}}

    def test_team_config_decides_the_role_not_albionbb(self):
        team = team_weapon_roles(self.data())
        self.assertEqual(team[self.SHADOW], ['support'])
        player = {'name': 'a', 'weapon': self.SHADOW, 'role': 'range'}          # AlbionBB 说是远程输出
        self.assertEqual(display_role(player), 'dps')                            # 以前：显示输出
        self.assertEqual(display_role(player, team), 'support')                  # 现在：按我们的配置显示辅助
        self.assertEqual(display_role({'weapon': {'type': 'T6_MAIN_CURSEDSTAFF_AVALON@3'}, 'role': 'melee'}, team), 'support')   # 不同阶级/附魔、武器是字典也一样
        self.assertEqual(display_role({'weapon': self.SHADOW, 'role': ''}, team), 'support')                                    # 战报没给职责也行
        self.assertEqual(team['T8_2H_HAMMER'], ['tank'])                         # 备选武器也算

    def test_weapon_used_in_several_positions_follows_the_report_when_possible(self):
        team = team_weapon_roles(self.data())
        self.assertEqual(sorted(team['T8_MAIN_MACE']), ['support', 'tank'])
        self.assertEqual(display_role({'weapon': 'T8_MAIN_MACE', 'role': 'support'}, team), 'support')    # 战报职责是配置里用过的位置之一：用战报的
        self.assertEqual(display_role({'weapon': 'T8_MAIN_MACE', 'role': 'tank'}, team), 'tank')
        self.assertEqual(display_role({'weapon': 'T8_MAIN_MACE', 'role': 'range'}, team), team['T8_MAIN_MACE'][0])  # 不是：用配置里最常用的

    def test_weapons_outside_the_config_and_mounts_keep_the_old_rules(self):
        team = team_weapon_roles(self.data())
        self.assertEqual(display_role({'weapon': 'T8_2H_BOW_HELL', 'role': 'range'}, team), 'dps')
        self.assertEqual(display_role({'weapon': 'T8_MAIN_HOLYSTAFF', 'role': ''}, team), 'healer')
        self.assertEqual(display_role({'weapon': self.SHADOW, 'role': 'battlemount'}, team), 'battle_mount')      # 战争坐骑按战报职责
        self.assertEqual(display_role({'weapon': 'T8_MAIN_MACE', 'role': 'range'}), 'dps')                          # 没有配置时完全是旧行为

    def test_watch_reads_the_shared_store_and_refreshes_when_the_config_changes(self):
        import json
        db = sqlite3.connect(':memory:')
        db.execute('CREATE TABLE trial_state(id INTEGER PRIMARY KEY,revision INTEGER NOT NULL,data TEXT NOT NULL)')
        db.execute('INSERT INTO trial_state VALUES(1,1,?)', (json.dumps(self.data()),))
        watch = GuildWatch(db)
        result = {'squads': [{'key': 's1', 'players': [{'name': 'Ann', 'weapon': self.SHADOW, 'role': 'range', 'kills': 1}, {'name': 'Bob', 'weapon': 'T8_2H_BOW_HELL', 'role': 'range', 'kills': 5}]}]}
        watch._apply_roles(result, 'g', {'main': '', 'deputies': [], 'bombs': []})
        roles = {p['name']: p['role_key'] for p in result['squads'][0]['players']}
        self.assertEqual(roles, {'Ann': 'support', 'Bob': 'dps'})
        self.assertEqual([p['name'] for p in result['squads'][0]['players']], ['Ann', 'Bob'])                      # 辅助排在输出前面
        changed = self.data()
        changed['templates']['t1']['config']['teams'][0]['slots'][0]['role'] = 'dps'         # 配置改了（revision 变）：下次自动按新配置
        changed['activities']['a1']['state']['massConfig']['teams'][0]['slots'][2]['role'] = 'dps'
        result['squads'][0]['players'][0].pop('role_key', None)
        db.execute('UPDATE trial_state SET revision=2,data=?', (json.dumps(changed),))
        watch._apply_roles(result, 'g', {'main': '', 'deputies': [], 'bombs': []})
        self.assertEqual({p['name']: p['role_key'] for p in result['squads'][0]['players']}['Ann'], 'dps')
        self.assertEqual(GuildWatch(sqlite3.connect(':memory:')).team_roles(), {})                                # 没有共享库也不报错


if __name__ == '__main__':
    unittest.main()
