import copy
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import mass_admin
from mass_admin import BEIJING, MassAdmin, MassError
from trial_shared import TrialShared

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=BEIJING)


class _FrozenDatetime(datetime):
    """把 mass_admin 里的“现在”固定在 NOW：这些用例的场次写死在 2026-11-20，不固定的话过了那天就会被当成过期场次。"""
    @classmethod
    def now(cls, tz=None):
        return NOW if tz is None else NOW.astimezone(tz)


def base_data():
    slots = [{'equipment': 'T8_MAIN_MACE', 'role': 'tank'}] * 20
    cfg = {'teams': [{'id': 'one', 'slots': copy.deepcopy(slots)}, {'id': 'two', 'slots': copy.deepcopy(slots)}],
           'special': [{'equipment': 'ROLE_LOOTER', 'role': 'looter'}]}
    state = {'reg': None, 'note': '', 'draftTeam': 'one', 'draftWeapon': 1, 'draftSlot': '', 'arrived': False,
             'sealed': False, 'battles': 0, 'paid': 0, 'correction': False, 'selectedTeam': 'one',
             'sealedSnapshot': None, 'sealedAt': None, 'massConfig': cfg, 'rowWeaponEdits': {},
             'rowEdits': {**{f'{t}:{i}': '' for t in ('one', 'two') for i in range(20)}, 'special:0': ''}}
    return {'activities': {'demo-original': {'id': 'demo-original', 'name': 'Saturday ZvZ', 'start': '2026-11-14T20:30',
                                             'state': state}},
            'templates': {}, 'defaultActivityId': 'demo-original', 'ledger': []}


class MassAdminTests(unittest.TestCase):
    def setUp(self):
        real = mass_admin.datetime
        mass_admin.datetime = _FrozenDatetime
        self.addCleanup(setattr, mass_admin, 'datetime', real)
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'trial.sqlite3'
        seed = TrialShared(self.path)
        seed.bootstrap('c', 'desktop', base_data())
        seed.close()
        self.admin = MassAdmin(self.path)

    def tearDown(self):
        self.admin.close()
        self.dir.cleanup()

    def test_uninitialized(self):
        other = MassAdmin(Path(self.dir.name) / 'empty.sqlite3')
        self.assertFalse(other.overview()['initialized'])
        with self.assertRaises(MassError):
            other.publish(11, 20, '21:30', now=NOW)
        other.close()

    def test_publish_builds_activity_from_template(self):
        result = self.admin.publish(11, 20, '21:30', 'builtin', 3, ' 星月城 ', 'KOOK:1', now=NOW)
        info = self.admin.activity(result['id'])
        self.assertEqual(info['activity']['name'], 'MASS · 11-20 21:30')
        self.assertEqual(info['activity']['teams'], 3)
        self.assertEqual(info['activity']['location'], '星月城')
        self.assertEqual(len(info['rows']), 60)      # 新场次不再带独立 Looter 位
        self.assertTrue(info['default'])
        self.assertEqual(self.admin.overview()['defaultActivityId'], result['id'])

    def test_publish_two_slots_makes_two_independent_tables(self):
        result = self.admin.publish(11, 20, '20:30', 'builtin', None, '星月城', 'KOOK:1', now=NOW, second_time='22:30', commander='Boss', commander_slot='1:1')
        first, second = result['ids']
        self.assertEqual(result['id'], first)
        a, b = self.admin.activity(first), self.admin.activity(second)
        self.assertEqual((a['activity']['group'], a['activity']['slot']), (b['activity']['group'], 1))
        self.assertEqual(b['activity']['slot'], 2)
        self.assertTrue(a['activity']['group'])
        self.assertEqual((a['activity']['name'], b['activity']['name']), ('MASS · 11-20 20:30 · 第1场', 'MASS · 11-20 22:30 · 第2场'))
        self.assertEqual((a['activity']['start'], b['activity']['start']), ('2026-11-20T20:30', '2026-11-20T22:30'))
        self.assertEqual(self.admin.overview()['defaultActivityId'], first)
        self.assertEqual(a['activity']['location'], b['activity']['location'])
        self.assertEqual(a['commander']['name'], 'Boss')
        self.assertEqual(b['commander']['name'], 'Boss')                      # 指挥两场都锁定
        self.admin.set_member(first, 'one:3', 'Ann')
        self.assertEqual(next(r for r in self.admin.activity(second)['rows'] if r['key'] == 'one:3')['member'], '')   # 两张表名单互不影响
        single = self.admin.publish(11, 21, '20:30', 'builtin', None, now=NOW)
        self.assertEqual(self.admin.activity(single['id'])['activity']['group'], '')
        self.assertEqual(single['ids'], [single['id']])

    def test_second_slot_has_no_gap_rule_but_must_differ_and_is_ordered_by_time(self):
        with self.assertRaises(MassError):
            self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='20:30')
        close = self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='20:45')['ids']       # 间隔不限制
        self.assertEqual([self.admin.activity(i)['activity']['start'][-5:] for i in close], ['20:30', '20:45'])
        early = self.admin.publish(11, 21, '22:00', 'builtin', None, now=NOW, second_time='19:00')['ids']       # 第二场填得更早：按时间重新编号
        self.assertEqual([(self.admin.activity(i)['activity']['slot'], self.admin.activity(i)['activity']['start'][-5:]) for i in early], [(1, '19:00'), (2, '22:00')])

    def test_commander_defaults_to_one_for_both_slots_and_second_can_differ(self):
        same = self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='22:30', commander='Boss', commander_slot='1:1')['ids']
        self.assertEqual([self.admin.activity(i)['commander']['name'] for i in same], ['Boss', 'Boss'])
        diff = self.admin.publish(11, 21, '20:30', 'builtin', None, now=NOW, second_time='22:30', commander='Boss', commander_slot='1:1', second_commander='Cleo', second_commander_slot='2:3')['ids']
        first, second = (self.admin.activity(i) for i in diff)
        self.assertEqual((first['commander']['name'], first['commander']['slot']), ('Boss', 'one:0'))
        self.assertEqual((second['commander']['name'], second['commander']['slot']), ('Cleo', 'two:2'))
        self.admin.set_commander(diff[1], 'Dan', 'one:5')                    # 之后可以单独更换某一场的指挥
        self.assertEqual(self.admin.activity(diff[0])['commander']['name'], 'Boss')
        self.assertEqual(self.admin.activity(diff[1])['commander']['name'], 'Dan')
    def test_member_signup_multi_is_all_or_nothing(self):
        first, second = self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='22:30')['ids']
        self.assertEqual(self.admin.member_signup_multi([first, second], 'one:5', 'Ann')['ids'], [first, second])
        rows = lambda a: {r['key']: r['member'] for r in self.admin.activity(a)['rows'] if r['member']}
        self.assertEqual((rows(first), rows(second)), ({'one:5': 'Ann'}, {'one:5': 'Ann'}))
        self.admin.set_member(second, 'one:6', 'Bob')                         # 第 2 场的 one:6 被别人占了
        with self.assertRaises(MassError) as ctx:
            self.admin.member_signup_multi([first, second], 'one:6', 'Ann')
        self.assertIn('第2场', str(ctx.exception))
        self.assertEqual((rows(first), rows(second)), ({'one:5': 'Ann'}, {'one:5': 'Ann', 'one:6': 'Bob'}))   # 一场都没改
        self.admin.member_signup_multi([first], 'one:7', 'Ann')                 # 只报一场也行，只换那一场的位置
        self.assertEqual((rows(first), rows(second)), ({'one:7': 'Ann'}, {'one:5': 'Ann', 'one:6': 'Bob'}))
        self.admin.set_done(second)
        with self.assertRaises(MassError):
            self.admin.member_signup_multi([first, second], 'one:8', 'Ann')   # 有一场已组队完成：整体拒绝
        self.assertEqual(rows(first), {'one:7': 'Ann'})
        other = self.admin.publish(11, 22, '20:30', 'builtin', None, now=NOW)['id']
        with self.assertRaises(MassError):
            self.admin.member_signup_multi([first, other], 'one:9', 'Ann')    # 不同晚/不同组不能合并报名
        with self.assertRaises(MassError):
            self.admin.member_signup_multi([], 'one:9', 'Ann')

    def test_add_second_slot_to_an_already_published_mass(self):
        first = self.admin.publish(11, 20, '20:30', 'builtin', 2, '星月城', now=NOW, commander='Boss', commander_slot='1:1')['id']
        self.admin.set_member(first, 'one:3', 'Ann')
        result = self.admin.add_slot(first, '22:30', 'KOOK:1', now=NOW)
        self.assertEqual(result['ids'][0], first)
        second = result['id']
        a, b = self.admin.activity(first), self.admin.activity(second)
        self.assertEqual((a['activity']['slot'], b['activity']['slot'], a['activity']['group'] == b['activity']['group'] != ''), (1, 2, True))
        self.assertEqual((a['activity']['name'], b['activity']['name']), ('MASS · 11-20 20:30 · 第1场', 'MASS · 11-20 22:30 · 第2场'))
        self.assertEqual((b['activity']['location'], b['activity']['teams'], b['commander']['name']), ('星月城', 2, 'Boss'))   # 地点、队数、指挥沿用第一场
        self.assertEqual(next(r for r in a['rows'] if r['key'] == 'one:3')['member'], 'Ann')
        self.assertEqual(next(r for r in b['rows'] if r['key'] == 'one:3')['member'], '')                                 # 第二场是空名单
        self.assertEqual(self.admin.member_view('Ann', first)['active']['mates'][1]['id'], second)                         # 成员站并成一组
        with self.assertRaises(MassError):
            self.admin.add_slot(first, '23:30', now=NOW)                                                                   # 已经是两场，不能再加
        with self.assertRaises(MassError):
            self.admin.add_slot(second, '23:30', now=NOW)

    def test_add_slot_rules_custom_name_earlier_time_and_different_commander(self):
        first = self.admin.publish(11, 21, '21:00', 'builtin', 2, now=NOW)['id']
        self.admin.update_activity(first, name='周六大团')
        with self.assertRaises(MassError):
            self.admin.add_slot(first, '21:00', now=NOW)                                                                   # 同一时间
        with self.assertRaises(MassError):
            self.admin.add_slot(first, '25:00', now=NOW)
        second = self.admin.add_slot(first, '19:00', now=NOW, same_commander=False, commander='Cleo', commander_slot='2:3')['id']   # 第二场比第一场早：按时间重新编号
        a, b = self.admin.activity(first), self.admin.activity(second)
        self.assertEqual((b['activity']['slot'], a['activity']['slot']), (1, 2))
        self.assertEqual(a['activity']['name'], '周六大团')                                                                  # 管理员改过名的不被覆盖
        self.assertEqual(b['activity']['name'], 'MASS · 11-21 19:00 · 第1场')
        self.assertIsNone(a['commander'])
        self.assertEqual((b['commander']['name'], b['commander']['slot']), ('Cleo', 'two:2'))
        lonely = self.admin.publish(11, 22, '20:30', 'builtin', 2, now=NOW)['id']
        with self.assertRaises(MassError):
            self.admin.add_slot(lonely, '20:00', now=datetime(2026, 11, 22, 20, 10, tzinfo=BEIJING))                       # 加的时间要晚于现在
        with self.assertRaises(MassError):
            self.admin.add_slot('nope', '22:00', now=NOW)

    def test_joined_flag_follows_the_person_not_the_position(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        joined = lambda key: next(r for r in self.admin.activity(aid)['rows'] if r['key'] == key)['joined']
        with self.assertRaises(MassError):
            self.admin.set_joined(aid, 'one:0', True)                       # 空位置不能标记
        self.admin.set_member(aid, 'one:0', 'Ann')
        self.admin.set_member(aid, 'one:1', 'Bob')
        self.assertEqual(self.admin.set_joined(aid, 'one:0', True)['joined'], True)
        self.assertEqual((joined('one:0'), joined('one:1')), (True, False))
        self.assertEqual(self.admin.overview()['activities'][0]['joined'], 1)
        self.admin.move_member(aid, 'one:0', 'one:5')                        # 已进队的人被挪走：标记跟着走
        self.assertEqual((joined('one:0'), joined('one:5')), (False, True))
        self.admin.set_member(aid, 'one:5', 'Cat')                           # 换人：作废
        self.assertFalse(joined('one:5'))
        self.admin.set_joined(aid, 'one:1', True)
        self.admin.set_member(aid, 'one:1', '')                              # 清空：作废，再回来也不是已进队
        self.admin.set_member(aid, 'one:1', 'Bob')
        self.assertFalse(joined('one:1'))
        self.admin.member_signup(aid, 'two:0', 'Dan')
        self.admin.set_joined(aid, 'two:0', True)
        self.admin.member_signup(aid, 'two:1', 'Dan')                        # 成员自己换位置：旧位置标记作废，新位置不继承
        self.assertEqual((joined('two:0'), joined('two:1')), (False, False))
        self.admin.set_joined(aid, 'two:1', True)
        self.admin.member_cancel(aid, 'Dan')
        self.admin.member_signup(aid, 'two:1', 'Dan')
        self.assertFalse(joined('two:1'))
        self.admin.set_joined(aid, 'one:1', True)
        self.admin.set_joined(aid, 'one:1', False)                           # 可以取消标记
        self.assertFalse(joined('one:1'))
        self.admin.set_done(aid)                                             # 组队完成后仍可标记（开打时用）
        self.assertTrue(self.admin.set_joined(aid, 'one:1', True)['joined'])
        with self.assertRaises(MassError):
            self.admin.set_joined(aid, 'nope:1', True)

    def test_flexible_slot_with_alternative_weapons(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.set_slot_equipment(aid, 'one:2', 'T8_MAIN_MACE', 'tank', alts=['T8_2H_AXE'] if False else [])
        weapon = next(w for w in self.admin.equipment() if 'tank' in w['roles'] and w['id'] != 'T8_MAIN_MACE')
        other = next(w for w in self.admin.equipment() if 'tank' in w['roles'] and w['id'] not in ('T8_MAIN_MACE', weapon['id']))
        self.admin.set_slot_equipment(aid, 'one:2', 'T8_MAIN_MACE', 'tank', alts=[weapon['id'], other['id'], weapon['id'], 'T8_MAIN_MACE'])   # 重复和与主武器相同的自动去掉
        row = next(r for r in self.admin.activity(aid)['rows'] if r['key'] == 'one:2')
        self.assertEqual((row['equipment'], row['alts']), ('T8_MAIN_MACE', [weapon['id'], other['id']]))
        view = self.admin.member_view('Ann', aid)['active']['rows']
        self.assertEqual(next(r for r in view if r['key'] == 'one:2')['alts'], [weapon['id'], other['id']])      # 成员站能看到几选一
        self.assertEqual(next(r for r in view if r['key'] == 'one:3')['alts'], [])
        with self.assertRaises(MassError):
            self.admin.set_slot_equipment(aid, 'one:2', 'T8_MAIN_MACE', 'tank', alts=['NOT_A_WEAPON'])
        with self.assertRaises(MassError):
            self.admin.set_slot_equipment(aid, 'one:2', 'T8_MAIN_MACE', 'tank', alts=[w['id'] for w in self.admin.equipment() if 'tank' in w['roles']][:7])   # 最多 4 把备选
        self.admin.set_slot_equipment(aid, 'one:2', 'T8_MAIN_MACE', 'tank')                                          # 不带备选：回到单武器
        self.assertEqual(next(r for r in self.admin.activity(aid)['rows'] if r['key'] == 'one:2')['alts'], [])
        cfg = self.admin.template('builtin')['config']
        cfg['teams'][0]['slots'][1]['alts'] = [weapon['id']]
        self.admin.save_template(None, '灵活模板', cfg)
        tid = next(t['id'] for t in self.admin.overview()['templates'] if t['name'] == '灵活模板')
        made = self.admin.publish(11, 21, '21:30', tid, None, now=NOW)['id']
        self.assertEqual(next(r for r in self.admin.activity(made)['rows'] if r['key'] == 'one:1')['alts'], [weapon['id']])   # 模板里的几选一带到新活动

    def test_member_picks_a_specific_weapon_on_a_flexible_slot(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        tanks = [w['id'] for w in self.admin.equipment() if 'tank' in w['roles']][:3]
        self.admin.set_slot_equipment(aid, 'one:2', tanks[0], 'tank', alts=tanks[1:])
        pick = lambda key: next(r for r in self.admin.activity(aid)['rows'] if r['key'] == key)['pick']
        self.admin.member_signup(aid, 'one:2', 'Ann')
        self.assertEqual(pick('one:2'), '')                                            # 没选就是空，界面显示主武器
        self.admin.member_signup(aid, 'one:2', 'Ann', weapon=tanks[2])                  # 已经报名的人，再选一把
        self.assertEqual(pick('one:2'), tanks[2])
        self.assertEqual(next(r for r in self.admin.member_view('Ann', aid)['active']['rows'] if r['key'] == 'one:2')['pick'], tanks[2])
        with self.assertRaises(MassError):
            self.admin.member_signup(aid, 'one:2', 'Ann', weapon='NOT_ALLOWED')         # 不在可选范围
        with self.assertRaises(MassError):
            self.admin.member_signup(aid, 'one:4', 'Bob', weapon=tanks[1])              # 这个位置没有几选一
        self.assertEqual(self.admin.member_view('Ann', aid)['active'].get('mates'), [])      # 单场没有 mates；同晚两场时 mates[].picks 带每个人选的武器（见下一条测试）
        self.admin.member_signup(aid, 'one:3', 'Ann')                                  # 换位置：旧位置的选择作废
        self.assertEqual(pick('one:2'), '')
        self.admin.member_signup(aid, 'one:2', 'Cat', weapon=tanks[1])
        self.admin.set_member(aid, 'one:2', 'Dan')                                     # 管理员换人：选择作废
        self.assertEqual(pick('one:2'), '')
        self.admin.member_signup(aid, 'one:5', 'Eve')
        self.admin.set_slot_equipment(aid, 'one:5', tanks[0], 'tank', alts=tanks[1:])
        self.admin.member_signup(aid, 'one:5', 'Eve', weapon=tanks[1])
        self.admin.move_member(aid, 'one:5', 'one:6')
        self.assertEqual(pick('one:5'), '')
        self.admin.set_slot_equipment(aid, 'one:6', tanks[0], 'tank', alts=tanks[1:])
        self.admin.member_cancel(aid, 'Eve')
        self.assertEqual(pick('one:6'), '')

    def test_group_mates_carry_the_viewers_weapon_pick(self):
        first, second = self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='22:30')['ids']
        tanks = [w['id'] for w in self.admin.equipment() if 'tank' in w['roles']][:3]
        for aid in (first, second):
            self.admin.set_slot_equipment(aid, 'one:2', tanks[0], 'tank', alts=tanks[1:])
        self.admin.member_signup_multi([first, second], 'one:2', 'Ann', weapon=tanks[1])
        self.admin.member_signup(first, 'one:3', 'Bob')
        mates = {m['slot']: m for m in self.admin.member_view('Ann', first)['active']['mates']}
        self.assertEqual((mates[1]['picks'], mates[2]['picks']), ({'one:2': tanks[1]}, {'one:2': tanks[1]}))
        self.assertEqual(mates[1]['mine'], 'one:2')
        self.admin.member_signup(second, 'one:2', 'Ann', weapon=tanks[2])                # 只改第2场的选择
        mates = {m['slot']: m for m in self.admin.member_view('Ann', first)['active']['mates']}
        self.assertEqual((mates[1]['picks']['one:2'], mates[2]['picks']['one:2']), (tanks[1], tanks[2]))

    def test_two_slots_same_position_keep_each_persons_weapon_apart(self):
        first, second = self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='22:30')['ids']
        tanks = [w['id'] for w in self.admin.equipment() if 'tank' in w['roles']][:3]
        for aid in (first, second):
            self.admin.set_slot_equipment(aid, 'one:2', tanks[0], 'tank', alts=tanks[1:])
        self.admin.member_signup(first, 'one:2', 'Ann', weapon=tanks[1])
        self.admin.member_signup(second, 'one:2', 'Bob', weapon=tanks[2])
        row = lambda aid: next(r for r in self.admin.activity(aid)['rows'] if r['key'] == 'one:2')
        self.assertEqual((row(first)['member'], row(first)['pick']), ('Ann', tanks[1]))
        self.assertEqual((row(second)['member'], row(second)['pick']), ('Bob', tanks[2]))
        data = self.admin._store().state()['data']['activities']
        self.assertEqual([(x['name'], x['weapon']) for x in self.admin._attendance(data[first])['weapons']], [('Ann', tanks[1])])
        self.assertEqual([(x['name'], x['weapon']) for x in self.admin._attendance(data[second])['weapons']], [('Bob', tanks[2])])
        self.assertTrue(self.admin._attendance(data[first])['weapons'][0]['weaponName'])
        # 成员站：同一位置两场各有一个人，每场的选择都能看到（前台按场次颜色区分）
        both = {m['slot']: m['picks'] for m in self.admin.member_view('Ann', first)['active']['mates']}
        self.assertEqual(both, {1: {'one:2': tanks[1]}, 2: {'one:2': tanks[2]}})

    def test_one_person_in_both_slots_keeps_weapons_and_joined_when_resigning(self):
        first, second = self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='22:30')['ids']
        tanks = [w['id'] for w in self.admin.equipment() if 'tank' in w['roles']][:3]
        for aid in (first, second):
            self.admin.set_slot_equipment(aid, 'one:2', tanks[0], 'tank', alts=tanks[1:])
        self.admin.member_signup_multi([first, second], 'one:2', 'Ann', weapon=tanks[1])
        self.admin.set_joined(first, 'one:2', True, now=1_000_000)
        self.admin.member_signup(second, 'one:2', 'Ann', weapon=tanks[2])      # 只改第2场
        self.admin.member_signup_multi([first, second], 'one:2', 'Ann')        # 再次报名同一个位置：不丢已锁定的武器
        mates = {m['slot']: m['picks'] for m in self.admin.member_view('Ann', first)['active']['mates']}
        self.assertEqual(mates, {1: {'one:2': tanks[1]}, 2: {'one:2': tanks[2]}})
        self.assertTrue(next(r for r in self.admin.activity(first)['rows'] if r['key'] == 'one:2')['joined'])

    def test_two_slots_can_have_different_meeting_points(self):
        first, second = self.admin.publish(11, 20, '20:30', 'builtin', None, '星月城', now=NOW, second_time='22:30', second_location='卡莱恩')['ids']
        data = self.admin._store().state()['data']['activities']
        self.assertEqual((data[first]['location'], data[second]['location']), ('星月城', '卡莱恩'))
        mates = {m['slot']: m['location'] for m in self.admin.member_view('Ann', first)['active']['mates']}
        self.assertEqual(mates, {1: '星月城', 2: '卡莱恩'})
        # 不填第二场地点：沿用第一场
        a, b = self.admin.publish(11, 21, '20:30', 'builtin', None, '星月城', now=NOW, second_time='22:30')['ids']
        data = self.admin._store().state()['data']['activities']
        self.assertEqual((data[a]['location'], data[b]['location']), ('星月城', '星月城'))

    def test_gather_minutes_is_per_activity_and_late_people_get_no_attendance_reward(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW, gather_minutes=10)['id']
        default = self.admin.publish(11, 21, '21:30', 'builtin', 2, now=NOW)['id']      # 没设：用默认 20
        self.assertEqual((self.admin.activity(aid)['gatherMinutes'], self.admin.activity(default)['gatherMinutes']), (10, 20))
        start = datetime(2026, 11, 20, 21, 30, tzinfo=BEIJING).timestamp()
        for key, name in (('one:0', 'Ann'), ('one:1', 'Bob'), ('one:2', 'Cat')):
            self.admin.set_member(aid, key, name)
        self.admin.set_joined(aid, 'one:0', True, now=start + 9 * 60 + 59)      # 组队时间 10 分钟：9分59秒不迟到
        self.admin.set_joined(aid, 'one:1', True, now=start + 10 * 60)          # 刚好 10 分钟：迟到
        # Cat 报名了但没点进队：不算迟到，照发
        payers = {r['name']: [a['id'] for a in r['activities']] for r in self.admin.signup_payers_for_day('2026-11-20')}
        self.assertEqual(sorted(payers), ['Ann', 'Cat'])      # Bob 迟到：不发
        self.admin.update_activity(aid, gather_minutes=30)       # 后台改成 30 分钟：Bob 不再迟到
        self.assertEqual(sorted(r['name'] for r in self.admin.signup_payers_for_day('2026-11-20')), ['Ann', 'Bob', 'Cat'])
        for bad in (-1, 181, 'x'):
            with self.assertRaises(MassError):
                self.admin.update_activity(aid, gather_minutes=bad)
        with self.assertRaises(MassError):
            self.admin.publish(11, 22, '21:30', 'builtin', 2, now=NOW, gather_minutes=999)

    def test_late_is_measured_from_the_joined_click_against_start_time(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        start = datetime(2026, 11, 20, 21, 30, tzinfo=BEIJING).timestamp()
        for key, name in (('one:0', 'Ann'), ('one:1', 'Bob'), ('one:2', 'Cat'), ('one:3', 'Dan')):
            self.admin.set_member(aid, key, name)
        self.admin.set_joined(aid, 'one:0', True, now=start - 300)            # 提前进队
        self.admin.set_joined(aid, 'one:1', True, now=start + 19 * 60 + 59)   # 19分59秒：不算迟到
        self.admin.set_joined(aid, 'one:2', True, now=start + 20 * 60)        # 刚好20分钟：迟到
        self.admin.set_joined(aid, 'one:2', True, now=start + 50 * 60)        # 重复点“已进队”不改时间
        rows = {r['key']: r for r in self.admin.activity(aid)['rows']}
        self.assertEqual([rows[k]['late'] for k in ('one:0', 'one:1', 'one:2', 'one:3')], [0, 0, 20, 0])
        self.assertEqual(rows['one:2']['joinedAt'], int(start + 20 * 60))
        self.admin.set_joined(aid, 'one:3', True, now=start + 41 * 60)
        self.admin.move_member(aid, 'one:3', 'one:9')                          # 挪位置：进队时间跟着人走
        self.assertEqual(next(r for r in self.admin.activity(aid)['rows'] if r['key'] == 'one:9')['late'], 41)
        self.admin.set_joined(aid, 'one:2', False)
        self.admin.set_joined(aid, 'one:2', True, now=start + 5 * 60)          # 取消后重点：按新时间
        self.assertEqual(next(r for r in self.admin.activity(aid)['rows'] if r['key'] == 'one:2')['late'], 0)
        report = self.admin.attendance_for_day('2026-11-20')[0]
        self.assertEqual((report['joined'], report['late']), (4, [{'name': 'Dan', 'minutes': 41}]))
        self.assertEqual(self.admin.overview()['activities'][0]['late'], 1)

    def test_signup_payers_for_day_counts_each_filled_session_and_skips_no_show_and_walk_in(self):
        a1 = self.admin.publish(11, 20, '20:00', 'builtin', 2, now=NOW, commander='Boss', commander_slot='1:1')['id']
        for key, name in (('one:1', 'Ann'), ('one:2', 'Bob'), ('one:3', 'Cat'), ('two:0', 'Dan'), ('two:1', 'Eve')):
            self.admin.set_member(a1, key, name)
        self.admin.set_row_tag(a1, 'one:2', 'no_show')          # Bob：填表未来
        self.admin.set_row_tag(a1, 'two:0', 'walk_in')          # Dan：不填表自己来了
        a2 = self.admin.publish(11, 20, '23:00', 'builtin', 2, now=NOW, commander='Boss', commander_slot='1:1')['id']
        self.admin.set_member(a2, 'one:1', 'Ann')               # 同一天第二场又填了
        self.admin.set_member(a2, 'one:2', 'Fay')
        self.admin.bench_member(a2, 'one:2')                    # Fay 进了备选池：没填表位置，不发
        payers = {r['name']: [a['id'] for a in r['activities']] for r in self.admin.signup_payers_for_day('2026-11-20')}
        self.assertEqual(sorted(payers), ['Ann', 'Boss', 'Cat', 'Eve'])    # Bob/Dan/Fay 不发；指挥 Boss 在表里
        self.assertEqual(payers['Ann'], [a1, a2])      # Ann 同一晚两场都填了：算两场
        self.assertEqual(payers['Cat'], [a1])
        self.assertEqual(self.admin.signup_payers_for_day('2026-11-21'), [])

    def test_bench_pool_fill_tail_and_tags(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW, commander='Boss', commander_slot='1:1')['id']
        for key, name in (('one:1', 'Ann'), ('one:2', 'Bob'), ('two:0', 'Cat')):
            self.admin.set_member(aid, key, name)
        rows = lambda: {r['key']: r for r in self.admin.activity(aid)['rows']}
        self.admin.set_joined(aid, 'one:1', True)
        self.admin.bench_member(aid, 'one:1')                                 # 报名了没来：挪进备选池，位置空出来、进队标记作废
        self.assertEqual((rows()['one:1']['member'], rows()['one:1']['joined']), ('', False))
        pool = self.admin.activity(aid)['pool']
        self.assertEqual([(x['name'], x['tag'], x['from']) for x in pool], [('Ann', 'standby', 'one:1')])
        with self.assertRaises(MassError):
            self.admin.bench_member(aid, 'one:0')                             # 指挥位置不能挪
        with self.assertRaises(MassError):
            self.admin.bench_member(aid, 'one:5')                             # 空位置
        self.admin.pool_set_tag(aid, 'Ann', 'no_show')                        # 一直没来：标“填表未来”
        self.admin.pool_add(aid, 'Walker', 'walk_in')                         # 不填表自己来的人先丢进池子
        with self.assertRaises(MassError):
            self.admin.pool_add(aid, 'Bob')                                   # 已在队伍里
        self.assertEqual(self.admin.pool_fill(aid, 'Walker', key='one:1')['key'], 'one:1')     # 补进空位，岗位自带“不填表自己来了”
        self.assertEqual((rows()['one:1']['member'], rows()['one:1']['tag']), ('Walker', 'walk_in'))
        self.assertEqual([x['name'] for x in self.admin.activity(aid)['pool']], ['Ann'])
        self.admin.pool_add(aid, 'Late1', 'standby')
        tail = self.admin.pool_fill(aid, 'Late1', tail=True)['key']           # 进尾队：最后一队的第一个空位
        self.assertEqual(tail, 'two:1')
        with self.assertRaises(MassError):
            self.admin.pool_fill(aid, 'Nobody', tail=True)
        self.admin.set_row_tag(aid, 'one:2', 'no_show')                       # 还没挪就标：填表未来
        self.admin.set_member(aid, 'one:2', 'Eve')                            # 换人：标签作废
        self.assertEqual(rows()['one:2']['tag'], '')
        self.admin.set_row_tag(aid, 'two:0', 'walk_in')
        self.admin.set_done(aid)                                              # 组队完成后：名单只读，但仍可事后标记
        with self.assertRaises(MassError):
            self.admin.bench_member(aid, 'two:0')
        self.admin.set_row_tag(aid, 'two:0', 'no_show')
        report = self.admin.attendance_for_day('2026-11-20')[0]
        self.assertEqual(sorted(report['no_show']), ['Ann', 'Cat'])
        self.assertEqual(report['walk_in'], ['Walker'])
        self.assertEqual(self.admin.pool_remove(aid, 'Ann')['ok'], True)
        self.assertEqual(self.admin.attendance_for_day('2026-11-20')[0]['no_show'], ['Cat'])
        with self.assertRaises(MassError):
            self.admin.set_row_tag(aid, 'one:2', 'bad')

    def test_member_view_lists_group_and_my_slot(self):
        first, second = self.admin.publish(11, 20, '20:30', 'builtin', None, now=NOW, second_time='22:30')['ids']
        self.admin.member_signup(second, 'two:1', 'Ann')
        listing = {a['id']: a for a in self.admin.member_view('Ann', first)['activities']}
        self.assertEqual((listing[first]['slot'], listing[second]['slot'], listing[first]['group'] == listing[second]['group']), (1, 2, True))
        self.assertEqual((listing[first]['mine'], listing[second]['mine']), ('', 'two:1'))
        self.admin.member_signup(first, 'two:1', 'Bob')
        mates = self.admin.member_view('Ann', first)['active']['mates']
        self.assertEqual([(m['slot'], m['members'], m['mine'], m['open']) for m in mates], [(1, {'two:1': 'Bob'}, '', True), (2, {'two:1': 'Ann'}, 'two:1', True)])
        self.assertEqual(self.admin.member_view('Ann', second)['active']['mates'][0]['id'], first)
        self.admin.publish(11, 24, '20:30', 'builtin', None, now=NOW)
        self.assertEqual(self.admin.member_view('Ann', self.admin.overview()['defaultActivityId'])['active']['mates'], [])

    def test_publish_rejects_past_and_bad_input(self):
        for args in [(11, 14, '11:00'), (13, 1, '10:00'), (2, 30, '10:00'), (11, 20, '25:61'), (11, 20, '')]:
            with self.assertRaises(MassError):
                self.admin.publish(*args, now=NOW)
        with self.assertRaises(MassError):
            self.admin.publish(11, 20, '21:30', 'builtin', 21, now=NOW)
        with self.assertRaises(MassError):
            self.admin.publish(11, 20, '21:30', 'nope', 2, now=NOW)

    def test_assign_clear_and_duplicate(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.set_member(aid, 'one:0', 'Alpha')
        with self.assertRaises(MassError):
            self.admin.set_member(aid, 'two:3', 'ALPHA')
        self.admin.set_member(aid, 'one:0', '')
        self.admin.set_member(aid, 'two:3', 'Alpha')
        rows = {r['key']: r['member'] for r in self.admin.activity(aid)['rows']}
        self.assertEqual(rows['two:3'], 'Alpha')
        self.assertEqual(rows['one:0'], '')
        with self.assertRaises(MassError):
            self.admin.set_member(aid, 'nope:1', 'Beta')

    def test_move_member_to_empty_slot_only(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.set_member(aid, 'one:0', 'Alpha')
        self.admin.set_member(aid, 'two:5', 'Beta')
        self.admin.move_member(aid, 'one:0', 'two:3')
        rows = {r['key']: r['member'] for r in self.admin.activity(aid)['rows']}
        self.assertEqual((rows['one:0'], rows['two:3'], rows['two:5']), ('', 'Alpha', 'Beta'))
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'two:3', 'two:5')       # 目标已有人，不能覆盖或互换
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'one:1', 'one:2')       # 原位置没人
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'two:3', 'two:3')
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'two:3', 'nope:1')
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'two:3', 'special:0')   # 新场次没有独立 Looter 位
        self.admin._mutate(lambda d: d['activities'][aid]['state'].update(sealed=True))
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'two:3', 'one:4')   # 封存后不能再调

    def test_commander_locks_slot_for_admin_and_members(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, commander='Cmdr', commander_slot='one:2', now=NOW)['id']
        info = self.admin.activity(aid)
        self.assertEqual(info['commander'], {'name': 'Cmdr', 'slot': 'one:2'})
        self.assertTrue(next(r for r in info['rows'] if r['key'] == 'one:2')['locked'])
        self.assertEqual(next(r['member'] for r in info['rows'] if r['key'] == 'one:2'), 'Cmdr')
        with self.assertRaises(MassError):
            self.admin.set_member(aid, 'one:2', '')                  # 后台不能清空锁定位置
        with self.assertRaises(MassError):
            self.admin.set_member(aid, 'one:2', 'Other')
        self.admin.set_member(aid, 'one:5', 'Alpha')
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'one:5', 'one:2')            # 不能拖进锁定位置
        self.admin.set_member(aid, 'two:0', '')
        with self.assertRaises(MassError):
            self.admin.move_member(aid, 'one:2', 'two:0')            # 指挥也不能被拖走
        with self.assertRaises(MassError):
            self.admin.set_member(aid, 'two:1', 'cmdr')              # 指挥不能再占第二个位置
        with self.assertRaises(MassError):
            self.admin.set_commander(aid, 'X', 'special:0')           # 指挥不能放 Looter 独立岗位
        # 换指挥：原指挥离开，新指挥进入并锁定
        self.admin.set_commander(aid, 'NewCmdr', 'one:3')
        rows = {r['key']: r['member'] for r in self.admin.activity(aid)['rows']}
        self.assertEqual((rows['one:2'], rows['one:3']), ('', 'NewCmdr'))
        self.assertTrue(next(r for r in self.admin.activity(aid)['rows'] if r['key'] == 'one:3')['locked'])
        self.admin.set_member(aid, 'one:2', 'Back')                 # 旧位置解锁后可正常使用
        # 取消指挥：解锁，人留在原位
        self.admin.clear_commander(aid)
        self.assertIsNone(self.admin.activity(aid)['commander'])
        self.admin.set_member(aid, 'one:3', '')
        with self.assertRaises(MassError):
            self.admin.clear_commander(aid)

    def test_commander_slot_must_be_free_or_same_person_and_not_looter(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.set_member(aid, 'one:0', 'Alpha')
        with self.assertRaises(MassError):
            self.admin.set_commander(aid, 'Cmdr', 'one:0')           # 位置有别人
        self.admin.set_commander(aid, 'Alpha', 'one:0')              # 本人已在那里：直接锁定
        self.assertEqual(self.admin.activity(aid)['commander']['name'], 'Alpha')
        default = self.admin.publish(11, 21, '21:30', 'builtin', 2, commander='Boss', now=NOW)['id']
        self.assertEqual(self.admin.activity(default)['commander']['slot'], 'one:0')   # 不指定位置默认 1 队第 1 位

    def test_resize_teams_guards_members(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.update_activity(aid, team_count=4)
        self.assertEqual(self.admin.activity(aid)['activity']['teams'], 4)
        self.admin.set_member(aid, 'team-4:0', 'Alpha')
        with self.assertRaises(MassError):
            self.admin.update_activity(aid, team_count=3)
        self.admin.set_member(aid, 'team-4:0', '')
        self.admin.update_activity(aid, team_count=3)
        self.assertEqual(self.admin.activity(aid)['activity']['teams'], 3)

    def test_update_location_start_name_default(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.update_activity(aid, location='北门', start='2026-11-21T20:00', name='周六MASS')
        info = self.admin.activity(aid)['activity']
        self.assertEqual((info['location'], info['start'], info['name']), ('北门', '2026-11-21T20:00', '周六MASS'))
        self.admin.update_activity(aid, location='')
        self.assertEqual(self.admin.activity(aid)['activity']['location'], '')
        self.admin.update_activity('demo-original', make_default=True)
        self.assertEqual(self.admin.overview()['defaultActivityId'], 'demo-original')
        with self.assertRaises(MassError):
            self.admin.update_activity(aid, start='tomorrow')

    def test_equipment_change_validates_catalog(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        weapon = next(w for w in self.admin.equipment() if 'healer' in w['roles'])
        self.admin.set_slot_equipment(aid, 'one:2', weapon['id'], 'healer')
        row = next(r for r in self.admin.activity(aid)['rows'] if r['key'] == 'one:2')
        self.assertEqual((row['equipment'], row['role']), (weapon['id'], 'healer'))
        with self.assertRaises(MassError):
            self.admin.set_slot_equipment(aid, 'one:2', 'NOT_REAL', 'healer')
        with self.assertRaises(MassError):
            self.admin.set_slot_equipment(aid, 'special:0', weapon['id'], 'healer')

    def test_battle_mount_and_weapon_categories_survive_cloud_fallback(self):
        for catalog in (self.admin, MassAdmin(self.path, catalog=Path(self.dir.name)/'missing.json')):
            equipment = catalog.equipment()
            self.assertTrue(all(w.get('family') and w.get('familyName') for w in equipment))
            mount = next(w for w in equipment if w['id'] != 'BATTLE_MOUNT' and 'battle_mount' in w['roles'])
            self.assertEqual(mount['family'], 'battle_mount')
            aid = self.admin.publish(11, 20, '21:30', now=NOW)['id']
            self.admin.set_slot_equipment(aid, 'one:1', mount['id'], 'battle_mount')
            self.assertEqual(self.admin.activity(aid)['rows'][1]['role'], 'battle_mount')

    def test_preferred_template_is_reported_and_survives_edit(self):
        cfg = self.admin.template('builtin')['config']
        tid = self.admin.save_template(None, '60人主团', cfg)['id']
        self.admin._mutate(lambda d: d['templates'][tid].update(preferred=True))
        self.assertEqual(self.admin.overview()['defaultTemplateId'], tid)
        self.admin.save_template(tid, '60人主团修改', cfg)
        self.assertEqual(self.admin.overview()['defaultTemplateId'], tid)
        self.admin.delete_template(tid)
        self.assertEqual(self.admin.overview()['defaultTemplateId'], 'builtin')

    def test_apply_template_keeps_people_and_commander_by_position(self):
        aid = self.admin.publish(11, 20, '21:30', commander='Cmdr', commander_slot='one:2', now=NOW)['id']
        self.admin.set_member(aid, 'two:4', 'Alpha')
        cfg = self.admin.template('builtin')['config']
        cfg['teams'][0]['id'] = 'different-a'
        cfg['teams'][1]['id'] = 'different-b'
        mount = next(w for w in self.admin.equipment() if 'battle_mount' in w['roles'])
        cfg['teams'][1]['slots'][4] = {'equipment': mount['id'], 'role': 'battle_mount'}
        tid = self.admin.save_template(None, '带战坐', cfg)['id']
        self.admin.update_activity(aid, template_id=tid)
        info = self.admin.activity(aid)
        self.assertEqual(info['commander']['slot'], 'one:2')
        row = next(r for r in info['rows'] if r['key'] == 'two:4')
        self.assertEqual((row['member'], row['equipment'], row['role']), ('Alpha', mount['id'], 'battle_mount'))
        self.assertTrue(next(r for r in info['rows'] if r['key'] == 'one:2')['locked'])
        self.assertEqual(info['activity']['templateId'], tid)
        self.admin.set_done(aid, True)
        with self.assertRaises(MassError):self.admin.update_activity(aid, template_id=tid)

    def test_smaller_template_rejects_occupied_removed_team_atomically(self):
        aid = self.admin.publish(11, 20, '21:30', now=NOW)['id']
        cfg = self.admin.template('builtin')['config'];cfg['teams'] = cfg['teams'][:1]
        tid = self.admin.save_template(None, '单队', cfg)['id']
        self.admin.set_member(aid, 'two:1', 'Alpha')
        before = self.admin.activity(aid)
        with self.assertRaises(MassError):self.admin.update_activity(aid, template_id=tid, name='不应写入')
        self.assertEqual(self.admin.activity(aid), before)
        self.admin.set_member(aid, 'two:1', '')
        self.admin.update_activity(aid, template_id=tid)
        self.assertEqual(self.admin.activity(aid)['activity']['teams'], 1)

    def test_templates_roundtrip_and_publish_from_template(self):
        cfg = self.admin.template('builtin')['config']
        cfg['teams'] = cfg['teams'][:1]
        saved = self.admin.save_template(None, '单队模板', cfg)['id']
        with self.assertRaises(MassError):
            self.admin.save_template(None, '单队模板', cfg)
        with self.assertRaises(MassError):
            self.admin.save_template('builtin', '改标准', cfg)
        self.assertEqual({t['id'] for t in self.admin.overview()['templates']}, {'builtin', saved})
        aid = self.admin.publish(11, 20, '21:30', saved, None, now=NOW)['id']
        self.assertEqual(self.admin.activity(aid)['activity']['teams'], 1)
        bad = copy.deepcopy(cfg)
        bad['teams'][0]['slots'][0]['equipment'] = 'FAKE'
        with self.assertRaises(MassError):
            self.admin.save_template(saved, '单队模板', bad)
        self.admin.delete_template(saved)
        self.assertEqual(len(self.admin.overview()['templates']), 1)

    def test_delete_activity_rules(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.set_member(aid, 'one:0', 'Alpha')
        with self.assertRaises(MassError):
            self.admin.delete_activity(aid)
        self.assertTrue(self.admin.activity(aid))                     # 被拦下时活动还在
        gone = self.admin.delete_activity(aid, 'KOOK:1', force=True)   # 最高管理员确认后，有人报名的也能删
        self.assertEqual((gone['filled'], gone['sealed']), (1, False))
        self.assertEqual(self.admin.overview()['defaultActivityId'], 'demo-original')
        with self.assertRaises(MassError):
            self.admin.activity(aid)
        # 已封存的：不带 force 被拦下，带 force 可以删
        sealed = self.admin.publish(11, 21, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin._mutate(lambda d: d['activities'][sealed]['state'].update(sealed=True))
        with self.assertRaises(MassError):
            self.admin.delete_activity(sealed)
        self.assertTrue(self.admin.delete_activity(sealed, force=True)['sealed'])
        # 没人报名、未封存的直接删；最后一场也能删，当前活动变为空
        plain = self.admin.publish(11, 22, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin.delete_activity(plain)
        self.admin.delete_activity('demo-original')
        overview = self.admin.overview()
        self.assertEqual((overview['activities'], overview['defaultActivityId']), ([], ''))
        # 删除前的数据可从自动备份找回，审计里有人数
        backups = self.admin._store().db.execute('SELECT COUNT(*) FROM trial_backups').fetchone()[0]
        self.assertGreater(backups, 0)
        audit = self.admin.path.with_suffix('.mass-audit.jsonl').read_text(encoding='utf-8')
        self.assertIn('"force": true', audit)
        self.assertIn('"filled": 1', audit)

    def test_concurrent_edit_retries_on_fresh_data(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        other = TrialShared(self.path)
        self.admin.set_member(aid, 'one:0', 'Alpha')
        snap = other.state()
        other.patch([{'path': ['activities', aid, 'state', 'rowEdits', 'two:0'], 'oldExists': True, 'old': '', 'value': 'Beta'}])
        other.close()
        self.admin.set_member(aid, 'one:1', 'Gamma')
        rows = {r['key']: r['member'] for r in self.admin.activity(aid)['rows']}
        self.assertEqual((rows['one:0'], rows['two:0'], rows['one:1']), ('Alpha', 'Beta', 'Gamma'))
        self.assertGreater(self.admin.overview()['revision'], snap['revision'])

    def test_sealed_activity_is_read_only(self):
        aid = self.admin.publish(11, 20, '21:30', 'builtin', 2, now=NOW)['id']
        self.admin._mutate(lambda d: d['activities'][aid]['state'].update(sealed=True))
        for call in (lambda: self.admin.set_member(aid, 'one:0', 'A'), lambda: self.admin.update_activity(aid, team_count=1),
                     lambda: self.admin.delete_activity(aid)):
            with self.assertRaises(MassError):
                call()


class DashboardRoutes(unittest.IsolatedAsyncioTestCase):
    async def test_routes_publish_assign_and_assets(self):
        import aiohttp
        from types import SimpleNamespace
        from aiohttp.test_utils import TestClient, TestServer
        from albion import Albion
        from dashboard import Dashboard

        async def deny(msg):
            return False

        async def no_send(req):
            raise AssertionError('禁止真实发送')

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'trial.sqlite3'
            seed = TrialShared(path)
            seed.bootstrap('c', 'desktop', base_data())
            seed.close()
            engine = Albion(None, deny, ':memory:', send=no_send)
            engine.accounts.import_members([{'Id': 'a', 'Name': 'Alpha'}, {'Id': 'b', 'Name': 'Beta'}])
            dashboard = Dashboard(SimpleNamespace(albion=engine))
            dashboard.mass = MassAdmin(path)
            client = TestClient(TestServer(dashboard.application()), cookie_jar=aiohttp.CookieJar(unsafe=True))
            await client.start_server()
            dashboard.port = client.port
            origin = {'Origin': f'http://127.0.0.1:{client.port}'}
            try:
                await client.get('/?key=' + dashboard.token)
                for name in ('mass.js', 'mass.css'):
                    self.assertEqual((await client.get('/' + name)).status, 200)
                overview = await (await client.get('/api/mass')).json()
                self.assertTrue(overview['initialized'])
                catalog = await (await client.get('/api/mass/catalog')).json()
                self.assertEqual({m['name'] for m in catalog['members']}, {'Alpha', 'Beta'})
                self.assertTrue(any(w['id'] == 'BATTLE_MOUNT' for w in catalog['equipment']))
                body = {'month': 12, 'day': 31, 'time': '23:00', 'template': 'builtin', 'teams': 2, 'location': '北门'}
                self.assertEqual((await client.post('/api/mass/publish', json=body)).status, 403)  # 无 Origin 被拒
                published = await client.post('/api/mass/publish', json=body, headers=origin)
                self.assertEqual(published.status, 200)
                aid = (await published.json())['id']
                assigned = await client.post('/api/mass/member', json={'id': aid, 'key': 'one:0', 'member': 'Alpha'}, headers=origin)
                self.assertEqual(assigned.status, 200)
                dup = await client.post('/api/mass/member', json={'id': aid, 'key': 'two:0', 'member': 'alpha'}, headers=origin)
                self.assertEqual(dup.status, 400)
                detail = await (await client.get('/api/mass/activity?id=' + aid)).json()
                self.assertEqual(next(r['member'] for r in detail['rows'] if r['key'] == 'one:0'), 'Alpha')
                bad = await client.post('/api/mass/publish', json={**body, 'month': 1, 'day': 2}, headers=origin)
                self.assertEqual(bad.status, 400)
                audit = path.with_suffix('.mass-audit.jsonl').read_text(encoding='utf-8')
                self.assertIn('"action": "publish"', audit)
            finally:
                await client.close()
                await engine.close()
                dashboard.mass.close()


class CloudMassStore(unittest.TestCase):
    def test_empty_cloud_store_and_bundled_catalog_are_ready_without_demo_records(self):
        with tempfile.TemporaryDirectory() as directory:
            admin=MassAdmin(Path(directory)/'mass.sqlite3',catalog=Path(directory)/'missing.json',initialize=True)
            try:
                overview=admin.overview()
                self.assertTrue(overview['initialized']);self.assertEqual(overview['activities'],[])
                equipment=admin.equipment();self.assertGreaterEqual(len(equipment),171)
                self.assertEqual(sum(1 for w in equipment if 'battle_mount' in w['roles'] and w['id']!='BATTLE_MOUNT'),35)
                result=admin.publish(11,20,'21:30',operator='owner',now=NOW)
                aid=result['id'];activity=admin.activity(aid)
                self.assertEqual(activity['activity']['teams'],3);self.assertEqual(len(activity['rows']),60)
                self.assertTrue(all(not r['member'] for r in activity['rows']))
                config=admin.template('builtin')['config'];saved=admin.save_template(None,'Cloud template',config,'owner')
                self.assertEqual(admin.template(saved['id'])['name'],'Cloud template')
            finally:admin.close()
            admin=MassAdmin(Path(directory)/'mass.sqlite3',initialize=True)
            try:self.assertEqual(len(admin.overview()['activities']),1)
            finally:admin.close()


if __name__ == '__main__':
    unittest.main()
