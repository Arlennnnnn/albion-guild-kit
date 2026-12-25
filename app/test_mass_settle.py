"""MASS“组队完成”按组队名单结算出勤奖励（岗位分档发、报名未到扣款、幂等/可调整），以及后台点 ID 的 KOOK 状态缓存。"""
import asyncio
import copy
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from admin_store import AdminStore
from mass_admin import BEIJING, MassAdmin
from rewards import Rewards
from trial_shared import TrialShared

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=BEIJING)
OATH = 'T8_2H_DUALMACE_AVALON'


def role_config():
    # one:0 坦克  one:1 奶妈  one:2 辅助  one:3 输出  one:4 战坐  one:5 奶妈位置放奶锤  one:6 辅助位置(几选一，可选守誓双锤)  one:7 坦克  one:8 辅助
    kinds = [('T8_MAIN_MACE', 'tank'), ('T8_2H_HOLYSTAFF', 'healer'), ('T8_MAIN_CURSEDSTAFF_AVALON', 'support'), ('T8_2H_AXE', 'dps'),
             ('T7_MOUNT_ARMORED_SWAMPDRAGON_BATTLE', 'battle_mount'), (OATH, 'healer'), ('T8_2H_ARCANESTAFF', 'support'), ('T8_MAIN_MACE', 'tank'), ('T8_2H_ENIGMATICSTAFF', 'support')]
    slots = [{'equipment': e, 'role': r} for e, r in kinds]
    slots[6]['alts'] = [OATH]
    slots += [{'equipment': 'T8_2H_AXE', 'role': 'dps'} for _ in range(20 - len(slots))]
    return {'teams': [{'id': 'one', 'slots': slots}], 'special': [{'equipment': 'ROLE_LOOTER', 'role': 'looter'}]}


def make_mass(folder):
    """建一个只有占位活动的 MASS 库，再存一个带各种岗位的模板；返回 (MassAdmin, 模板id)。"""
    cfg = role_config()
    path = Path(folder) / 'trial.sqlite3'
    base = {'activities': {'demo-original': {'id': 'demo-original', 'name': 'base', 'start': '2026-11-14T20:30',
                                             'state': {'reg': None, 'note': '', 'sealed': False, 'massConfig': copy.deepcopy(cfg), 'rowWeaponEdits': {},
                                                       'rowEdits': {**{f'one:{i}': '' for i in range(20)}, 'special:0': ''}}}},
            'templates': {}, 'defaultActivityId': 'demo-original', 'ledger': []}
    seed = TrialShared(path)
    seed.bootstrap('c', 'desktop', base)
    seed.close()
    mass = MassAdmin(path)
    tid = mass.save_template(None, '测试岗位', {'teams': cfg['teams']})['id']
    return mass, tid


class SettleBase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.mass, self.tid = make_mass(self.dir.name)
        self.db = sqlite3.connect(':memory:')
        self.accounts = AdminStore(self.db)
        names = ['Tank', 'Heal', 'Sup', 'Dps', 'Mount', 'Hammer', 'Flex', 'Late', 'Walk', 'Absent', 'Bench', 'Nobody2']
        self.accounts.import_members([{'Id': str(i), 'Name': n} for i, n in enumerate(names, 1)])
        self.rewards = Rewards(self.accounts)
        self.rewards.set_mass_attendance(True, 100000, 'admin')
        # 下面的用例按“辅助 500k”写；默认档位(辅助 100k)单独测
        self.rewards.set_mass_reward_table({'tank': 100000, 'healer': 100000, 'support': 500000, 'battle_mount': 500000, 'dps': 0}, {OATH: 500000}, 500000, 'admin')
        self.aid = self.mass.publish(11, 20, '20:00', self.tid, 1, now=NOW)['id']
        self.id = {n: str(i) for i, n in enumerate(names, 1)}

    def tearDown(self):
        self.mass.close()
        self.db.close()
        self.dir.cleanup()

    def balance(self, name):
        return next(m for m in self.accounts.roster() if m['id'] == self.id[name])['balances']['coin']

    def fill(self):
        m = self.mass
        for key, who in (('one:0', 'Tank'), ('one:1', 'Heal'), ('one:2', 'Sup'), ('one:3', 'Dps'), ('one:4', 'Mount'), ('one:5', 'Hammer'),
                         ('one:6', 'Flex'), ('one:7', 'Late'), ('one:8', 'Walk'), ('one:9', 'Absent')):
            m.set_member(self.aid, key, who)

    def journal(self, name):
        return self.db.execute('SELECT amount,reason,request_id FROM journal WHERE member=? ORDER BY created,rowid', (self.id[name],)).fetchall()


class SettlementPlanTests(SettleBase):
    def test_plan_lists_roster_by_role_and_marks_no_show_but_not_walk_in_or_late(self):
        self.fill()
        self.mass.set_row_tag(self.aid, 'one:8', 'walk_in')           # 自来：手填进名单
        self.mass.set_row_tag(self.aid, 'one:9', 'no_show')           # 填表未来
        self.mass.set_joined(self.aid, 'one:7', True, now=self.mass._start_epoch(self.mass._store().state()['data']['activities'][self.aid]) + 3600)  # 迟到
        self.mass.pool_add(self.aid, 'Bench', 'no_show')              # 备选池里标“填表未来”
        self.mass.pool_add(self.aid, 'Nobody2', 'walk_in')            # 池里的自来：不管
        plan = self.mass.settlement_plan(self.aid)
        rows = {r['name']: (r['role'], r['kind']) for r in plan['rows']}
        self.assertEqual(rows['Tank'], ('tank', 'pay'))
        self.assertEqual(rows['Heal'], ('healer', 'pay'))
        self.assertEqual(rows['Mount'], ('battle_mount', 'pay'))
        self.assertEqual(rows['Absent'], ('dps', 'no_show'))
        self.assertEqual(rows['Bench'], ('', 'no_show'))
        for gone in ('Walk', 'Late', 'Nobody2'):
            self.assertNotIn(gone, rows)
        self.assertEqual(plan['day'], '2026-11-20')

    def test_plan_uses_the_weapon_a_member_picked_in_a_flex_slot(self):
        self.mass.set_member(self.aid, 'one:6', 'Flex')
        self.assertEqual(self.mass.settlement_plan(self.aid)['rows'][0]['weapon'], 'T8_2H_ARCANESTAFF')      # 没选就按位置主武器
        self.mass._mutate(lambda d: d['activities'][self.aid]['state'].setdefault('rowPick', {}).update({'one:6': {'name': 'Flex', 'weapon': OATH}}), 'x', 'test', {})
        self.assertEqual(self.mass.settlement_plan(self.aid)['rows'][0]['weapon'], OATH)
        self.mass._mutate(lambda d: d['activities'][self.aid]['state']['rowPick'].update({'one:6': {'name': 'Someone Else', 'weapon': OATH}}), 'x', 'test', {})
        self.assertEqual(self.mass.settlement_plan(self.aid)['rows'][0]['weapon'], 'T8_2H_ARCANESTAFF')      # 选择记在别人名下就不算


class SettlementPayTests(SettleBase):
    def settle(self, **kw):
        return self.rewards.settle_mass_activity(self.mass.settlement_plan(self.aid), 'admin', **kw)

    def test_amounts_by_role_and_weapon_and_no_show_penalty(self):
        self.fill()
        self.mass.set_row_tag(self.aid, 'one:8', 'walk_in')
        self.mass.set_row_tag(self.aid, 'one:9', 'no_show')
        out = self.settle()
        self.assertEqual((out['paid'], out['penalized'], out['pay_total'], out['penalty_total']), (7, 1, 100000 + 100000 + 500000 + 500000 + 500000 + 500000 + 100000, 500000))      # 坦/奶/辅/战坐/奶锤/几选一辅助/坦(Late没点进队，不算迟到)
        got = {n: self.balance(n) for n in ('Tank', 'Heal', 'Sup', 'Dps', 'Mount', 'Hammer', 'Flex', 'Late', 'Walk', 'Absent')}
        self.assertEqual(got, {'Tank': 100000, 'Heal': 100000, 'Sup': 500000, 'Dps': 0, 'Mount': 500000, 'Hammer': 500000,   # 奶锤放在奶妈位置也是 500k
                               'Flex': 500000, 'Late': 100000, 'Walk': 0, 'Absent': -500000})
        self.assertEqual(self.journal('Dps'), [])                       # 输出不发，也没有流水
        self.assertEqual(self.journal('Walk'), [])                      # 自来不发
        reason = self.journal('Absent')[0][1]
        self.assertIn('扣除', reason)
        self.assertIn('2026-11-20', reason)
        self.assertIn('坦克', self.journal('Tank')[0][1])

    def test_second_click_is_idempotent(self):
        self.fill()
        self.mass.set_row_tag(self.aid, 'one:9', 'no_show')
        self.settle()
        before = self.db.execute('SELECT COUNT(*),SUM(amount) FROM journal').fetchone()
        again = self.settle()
        self.assertEqual((again['paid'], again['penalized'], again['adjusted']), (0, 0, 0))
        self.assertEqual(self.db.execute('SELECT COUNT(*),SUM(amount) FROM journal').fetchone(), before)
        self.assertEqual(self.balance('Absent'), -500000)

    def test_dry_run_writes_nothing(self):
        self.fill()
        preview = self.settle(dry=True)
        self.assertEqual(preview['paid'], 8)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0], 0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM mass_attendance_pays').fetchone()[0], 0)

    def test_changing_marks_after_settlement_only_pays_the_difference(self):
        self.fill()
        self.settle()
        self.assertEqual(self.balance('Tank'), 100000)
        self.mass.set_row_tag(self.aid, 'one:0', 'no_show')           # 事后发现 Tank 其实没来：重新点完成
        out = self.settle()
        self.assertEqual((out['adjusted'], self.balance('Tank')), (1, -500000))   # 收回 100k，再扣 500k
        self.mass.set_row_tag(self.aid, 'one:0', '')                  # 又改回来
        self.settle()
        self.assertEqual(self.balance('Tank'), 100000)
        self.settle()
        self.assertEqual(self.balance('Tank'), 100000)
        ids = [r[2] for r in self.journal('Tank')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(any('调整' in r[1] for r in self.journal('Tank')))

    def test_member_removed_from_roster_after_payment_is_reversed(self):
        self.fill()
        self.settle()
        self.mass.set_member(self.aid, 'one:2', '')                   # 辅助位置清空
        self.settle()
        self.assertEqual(self.balance('Sup'), 0)
        self.settle()
        self.assertEqual(self.balance('Sup'), 0)

    def test_two_activities_same_day_settle_independently(self):
        self.fill()
        second = self.mass.publish(11, 20, '23:00', self.tid, 1, now=NOW)['id']
        self.mass.set_member(second, 'one:0', 'Tank')
        self.settle()
        self.rewards.settle_mass_activity(self.mass.settlement_plan(second), 'admin')
        self.assertEqual(self.balance('Tank'), 200000)

    def test_disabled_or_legacy_or_unmatched(self):
        self.fill()
        self.rewards.set_mass_attendance(False, 100000, 'admin')
        self.assertFalse(self.settle()['enabled'])
        self.assertEqual(self.balance('Tank'), 0)
        self.rewards.set_mass_attendance(True, 100000, 'admin')
        # 旧规则(按报名每场100k)已经结算过这一场：不重复发，也不倒扣
        self.rewards.pay_mass_attendance('2026-11-20', [{'name': 'Tank', 'activities': [{'id': self.aid, 'name': 'x'}]}], 'admin')
        self.assertEqual(self.balance('Tank'), 100000)
        out = self.settle()
        self.assertTrue(out['legacy'])
        self.assertEqual((self.balance('Tank'), self.balance('Sup')), (100000, 0))
        # 名册里没有的人只记在 skipped
        other = self.mass.publish(11, 21, '20:00', self.tid, 1, now=NOW)['id']
        self.mass.set_member(other, 'one:0', 'Stranger')
        out = self.rewards.settle_mass_activity(self.mass.settlement_plan(other), 'admin')
        self.assertEqual(out['skipped'], ['Stranger'])

    def test_ticket_mode_gives_one_ticket_per_eligible_person_and_no_penalty(self):
        from raffle import Raffle
        self.rewards.raffle = Raffle(self.accounts)
        self.rewards.set_attendance_mode('ticket', 'admin')
        self.fill()
        self.mass.set_row_tag(self.aid, 'one:9', 'no_show')
        out = self.settle()
        self.assertTrue(out['enabled'])
        self.assertEqual(self.rewards.raffle.balance(self.id['Tank']), 1)
        self.assertEqual(self.rewards.raffle.balance(self.id['Dps']), 1)         # 券模式不分岗位
        self.assertEqual(self.rewards.raffle.balance(self.id['Absent']), 0)
        self.assertEqual(self.balance('Absent'), 0)                              # 没有扣款
        self.settle()
        self.assertEqual(self.rewards.raffle.balance(self.id['Tank']), 1)

    def test_history_separates_penalties(self):
        self.fill()
        self.mass.set_row_tag(self.aid, 'one:9', 'no_show')
        self.settle()
        day = self.rewards.mass_attendance_history()[0]
        self.assertEqual((day['penalty_people'], day['penalty_total'], day['people']), (1, 500000, 8))
        self.assertNotIn('Absent', ' '.join(day['names']))
        self.assertEqual(day['total'], 100000 * 3 + 500000 * 5)


class RewardTableTests(SettleBase):
    def test_default_table_and_custom_weapon_and_penalty(self):
        fresh = Rewards(AdminStore(sqlite3.connect(':memory:')))
        table = fresh.mass_reward_table()
        self.assertEqual((table['roles']['tank'], table['roles']['healer'], table['roles']['support'], table['roles']['battle_mount'], table['roles']['dps'], table['penalty']),
                         (100000, 100000, 100000, 500000, 0, 500000))
        self.assertEqual(table['weapons'], {OATH: 500000, 'T8_2H_ENIGMATICORB_MORGANA': 500000})
        self.assertEqual(fresh.mass_reward_for('support', 'T8_2H_ARCANESTAFF'), 100000)
        self.assertEqual(fresh.mass_reward_for('healer', OATH), 500000)          # 奶锤放在奶妈位置也按奶锤
        self.rewards.set_mass_reward_table({'tank': 100000, 'healer': 100000, 'support': 0, 'battle_mount': 500000, 'dps': 0},
                                           {OATH: 500000, 'T8_2H_ARCANESTAFF': 300000}, 800000, 'admin')
        self.fill()
        self.mass.set_row_tag(self.aid, 'one:9', 'no_show')
        self.rewards.settle_mass_activity(self.mass.settlement_plan(self.aid), 'admin')
        got = {n: self.balance(n) for n in ('Sup', 'Flex', 'Hammer', 'Absent')}
        self.assertEqual(got, {'Sup': 0, 'Flex': 300000, 'Hammer': 500000, 'Absent': -800000})      # 辅助岗位 0，点名的奥术 300k，奶锤 500k，未到扣 800k

    def test_support_slot_mace_family_is_the_demon_armor_position(self):
        fresh = Rewards(AdminStore(sqlite3.connect(':memory:')))
        self.assertEqual(fresh.mass_reward_for('support', 'T8_MAIN_ROCKMACE_KEEPER'), 500000)      # 辅助位基石锤杖
        self.assertEqual(fresh.mass_reward_for('support', 'T8_MAIN_MACE_HELL'), 500000)            # 辅助位梦魇锤杖
        self.assertEqual(fresh.mass_reward_for('support', 'T8_2H_ARCANESTAFF'), 100000)            # 其他辅助
        self.assertEqual(fresh.mass_reward_for('tank', 'T8_MAIN_MACE'), 100000)                    # 坦克位的锤杖还是坦克
        self.assertEqual(fresh.mass_reward_for('healer', OATH), 500000)
        self.assertEqual(fresh.mass_reward_for('support', 'T8_2H_ENIGMATICORB_MORGANA'), 500000)      # 虚无轨迹

    def test_bad_table_is_refused(self):
        for args in (({'tank': -1}, {}, 500000), ({}, {'bad id': 1}, 500000), ({}, {}, -5), ({'tank': 1.5}, {}, 500000)):
            with self.assertRaises(ValueError, msg=str(args)):
                self.rewards.set_mass_reward_table(*args, 'admin')
        with self.assertRaises(ValueError):
            self.rewards.set_mass_reward_table({}, {}, 500000, '')


class SwapSlotTests(SettleBase):
    def test_drag_weapon_swaps_whole_rows(self):
        self.fill()
        self.mass.set_row_tag(self.aid, 'one:9', 'no_show')
        self.mass.set_joined(self.aid, 'one:0', True, now=self.mass._start_epoch(self.mass._store().state()['data']['activities'][self.aid]))
        self.mass.swap_slots(self.aid, 'one:0', 'one:9')
        st = self.mass._store().state()['data']['activities'][self.aid]['state']
        slots = st['massConfig']['teams'][0]['slots']
        self.assertEqual((slots[0]['role'], slots[9]['role']), ('dps', 'tank'))      # 武器跟着换
        self.assertEqual((st['rowEdits']['one:0'], st['rowEdits']['one:9']), ('Absent', 'Tank'))      # 人跟着武器走
        self.assertEqual(st['rowJoined'].get('one:9'), 'Tank')
        self.assertEqual(st['rowTags']['one:0'], {'tag': 'no_show', 'name': 'Absent'})
        plan = {r['name']: (r['role'], r['kind']) for r in self.mass.settlement_plan(self.aid)['rows']}
        self.assertEqual((plan['Tank'], plan['Absent']), (('tank', 'pay'), ('dps', 'no_show')))

    def test_swap_with_empty_slot_and_refusals(self):
        self.mass.set_member(self.aid, 'one:0', 'Tank')
        self.mass.swap_slots(self.aid, 'one:0', 'one:15')
        st = self.mass._store().state()['data']['activities'][self.aid]['state']
        self.assertEqual((st['rowEdits']['one:0'], st['rowEdits']['one:15']), ('', 'Tank'))
        for a, b in (('one:1', 'one:1'), ('one:1', 'special:0'), ('one:1', 'two:0'), ('one:1', 'one:20')):
            with self.assertRaises(Exception, msg=(a, b)):
                self.mass.swap_slots(self.aid, a, b)
        self.mass.set_done(self.aid, True)
        with self.assertRaises(Exception):
            self.mass.swap_slots(self.aid, 'one:1', 'one:2')


class DashboardDoneTests(unittest.IsolatedAsyncioTestCase):
    async def test_mass_done_settles_once_and_reopen_does_not_settle(self):
        from albion import Albion
        from dashboard import Dashboard

        async def deny(msg):
            return False

        async def send(req):
            return {}

        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        mass, tid = make_mass(tmp.name)
        e = Albion(None, deny, ':memory:', send=send)
        try:
            e.accounts.import_members([{'Id': 'a', 'Name': 'Tank'}, {'Id': 'b', 'Name': 'Absent'}])
            e.rewards.set_mass_attendance(True, 100000, 'admin')
            d = Dashboard(SimpleNamespace(albion=e))
            d.mass = mass
            aid = d.mass.publish(11, 20, '20:00', tid, 1, now=NOW)['id']
            d.mass.set_member(aid, 'one:0', 'Tank')
            d.mass.set_member(aid, 'one:3', 'Absent')
            d.mass.set_row_tag(aid, 'one:3', 'no_show')

            class Req(dict):
                def __init__(self, body):
                    super().__init__()
                    self.body = body

                async def json(self):
                    return self.body

            first = json.loads((await d.mass_done(Req({'id': aid, 'done': True, 'operator': 'tester'}))).text)
            self.assertEqual((first['attendance_reward']['paid'], first['attendance_reward']['penalized']), (1, 1))
            bal = lambda i: next(m for m in e.accounts.roster() if m['id'] == i)['balances']['coin']
            self.assertEqual((bal('a'), bal('b')), (100000, -500000))
            await d.mass_done(Req({'id': aid, 'done': False, 'operator': 'tester'}))     # 重新开放不结算
            self.assertEqual((bal('a'), bal('b')), (100000, -500000))
            second = json.loads((await d.mass_done(Req({'id': aid, 'done': True, 'operator': 'tester'}))).text)     # 再点完成：不重复
            self.assertEqual((second['attendance_reward']['paid'], second['attendance_reward']['penalized'], bal('a'), bal('b')), (0, 0, 100000, -500000))

            class Preview(Req):
                query = {'id': aid}

            d.mass.set_done(aid, False)
            d.mass.set_member(aid, 'one:1', '')
            pv = json.loads((await d.mass_settle_preview(Preview({}))).text)
            self.assertEqual(pv['rules']['penalty'], 500000)
            self.assertEqual(bal('a'), 100000)
        finally:
            d.mass.close()
            await e.close()
            tmp.cleanup()


    async def test_clear_late_after_done_pays_the_missing_attendance(self):
        from albion import Albion
        from dashboard import Dashboard
        from mass_admin import MassError

        async def deny(msg):
            return False

        async def send(req):
            return {}

        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        mass, tid = make_mass(tmp.name)
        e = Albion(None, deny, ':memory:', send=send)
        try:
            e.accounts.import_members([{'Id': 'a', 'Name': 'Tank'}, {'Id': 'b', 'Name': 'Heal'}])
            e.rewards.set_mass_attendance(True, 100000, 'admin')
            d = Dashboard(SimpleNamespace(albion=e))
            d.mass = mass
            aid = d.mass.publish(11, 20, '20:00', tid, 1, now=NOW)['id']
            start = d.mass._start_epoch(d.mass._store().state()['data']['activities'][aid])
            d.mass.set_member(aid, 'one:0', 'Tank')
            d.mass.set_member(aid, 'one:1', 'Heal')
            with self.assertRaises(MassError):                       # 没点已进队：没有迟到可清
                d.mass.clear_late(aid, 'one:0')
            d.mass.set_joined(aid, 'one:0', True, now=start + 45 * 60)     # 管理员晚点了 45 分钟
            d.mass.set_joined(aid, 'one:1', True, now=start + 5 * 60)
            self.assertEqual(d.mass._row_marks(d.mass._store().state()['data']['activities'][aid])['one:0']['late'], 45)

            class Req(dict):
                def __init__(self, body):
                    super().__init__()
                    self.body = body

                async def json(self):
                    return self.body

            await d.mass_done(Req({'id': aid, 'done': True, 'operator': 'tester'}))
            bal = lambda i: next(m for m in e.accounts.roster() if m['id'] == i)['balances']['coin']
            self.assertEqual((bal('a'), bal('b')), (0, 100000))                 # 迟到的 Tank 没发
            out = json.loads((await d.mass_late_clear(Req({'id': aid, 'key': 'one:0', 'operator': 'tester'}))).text)
            self.assertEqual(out['wasMinutes'], 45)
            self.assertEqual(out['attendance_reward']['paid'], 1)
            self.assertEqual((bal('a'), bal('b')), (100000, 100000))            # 清除后马上补发，Heal 不重复
            marks = d.mass._row_marks(d.mass._store().state()['data']['activities'][aid])
            self.assertEqual((marks['one:0']['late'], marks['one:0']['joined']), (0, True))
            await d.mass_done(Req({'id': aid, 'done': True, 'operator': 'tester'}))
            self.assertEqual(bal('a'), 100000)                                   # 再点完成也不重复
            with self.assertRaises(MassError):
                d.mass.clear_late(aid, 'one:0')                                  # 已经清过
        finally:
            d.mass.close()
            await e.close()
            tmp.cleanup()


class PresenceCacheTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from albion import Albion

        async def deny(msg):
            return False

        async def send(req):
            return {}

        self.engine = Albion(None, deny, ':memory:', send=send)

    async def asyncTearDown(self):
        await self.engine.close()

    async def test_discord_voice_merged_when_kook_unavailable(self):

        import discord_voice
        from dashboard import Dashboard
        d = Dashboard(SimpleNamespace(albion=self.engine))
        d.store.db.execute("INSERT INTO roster(id,name,active,kook,note) VALUES('m1','Alpha',1,'','')")
        d.store.db.execute("INSERT INTO roster(id,name,active,kook,note) VALUES('m2','Beta',1,'','')")
        d.store.db.commit()
        d.store.update('m1', '', '', '123456789012345678')
        discord_voice.save(self.engine.db, {'123456789012345678': '作战语音', '999999999999999999': '别人'})
        result = await d._fetch_presence()
        self.assertTrue(result['available']); self.assertTrue(result['dc']); self.assertFalse(result['kook'])
        self.assertEqual(result['by_name']['Alpha']['voice'], 'DC · 作战语音')
        self.assertNotIn('Beta', result['by_name'])

    def make(self):
        from dashboard import Dashboard
        d = Dashboard(SimpleNamespace(albion=self.engine))
        d.calls = 0
        d.delay = 0.0

        async def fetch():
            d.calls += 1
            await asyncio.sleep(d.delay)
            return {'available': True, 'error': '', 'by_name': {'A': {'voice': '', 'online': True, 'bound': True}}}

        d._fetch_presence = fetch
        return d

    async def test_concurrent_callers_share_one_fetch(self):
        d = self.make()
        d.delay = 0.05
        a, b, c = await asyncio.gather(d.kook_presence(), d.kook_presence(), d.kook_presence())
        self.assertEqual(d.calls, 1)
        self.assertTrue(a['available'] and b['available'] and c['available'])
        await d.kook_presence()
        self.assertEqual(d.calls, 1)            # 30 秒内用缓存

    async def test_stale_cache_returns_immediately_and_refreshes_in_background(self):
        d = self.make()
        await d.kook_presence()
        d._presence_cache = (d._presence_cache[0] - 100, d._presence_cache[1])       # 过期但没超过 10 分钟
        d.delay = 0.3
        loop = asyncio.get_running_loop()
        t = loop.time()
        result = await d.kook_presence()
        self.assertLess(loop.time() - t, 0.1)    # 不等 KOOK
        self.assertTrue(result['available'])
        await asyncio.sleep(0.45)
        self.assertEqual(d.calls, 2)
        self.assertLess(__import__('time').time() - d._presence_cache[0], 5)

    async def test_first_read_times_out_instead_of_hanging_and_failed_refresh_keeps_last_good(self):
        d = self.make()
        d.PRESENCE_WAIT = 0.05
        d.delay = 0.2
        out = await d.kook_presence()
        self.assertEqual((out['available'], out['error']), (False, 'Timeout'))
        await asyncio.sleep(0.3)
        self.assertTrue((await d.kook_presence())['available'])       # 后台读完了，下一次直接有结果
        good = d._presence_cache

        async def broken():
            return {'available': False, 'error': 'ConnectError', 'by_name': {}}

        d._fetch_presence = broken
        d._presence_cache = (good[0] - 100, good[1])
        await d.kook_presence()
        await asyncio.sleep(0.05)
        self.assertTrue((await d.kook_presence())['available'])       # 读失败不把旧的好结果丢掉
        self.assertEqual(d._presence_cache[0], good[0] - 100)         # 也不假装是新的

    async def test_weapon_history_is_recomputed_only_when_battles_change(self):
        d = self.make()
        db = d.albion.db
        db.execute('CREATE TABLE IF NOT EXISTS squad_snapshots(battle TEXT PRIMARY KEY,data TEXT)')
        import mass_suggest
        calls = []
        original = mass_suggest.weapon_history
        mass_suggest.weapon_history = lambda s: calls.append(1) or {}
        try:
            d.weapon_history_cached()
            d.weapon_history_cached()
            self.assertEqual(len(calls), 1)
            db.execute("INSERT INTO squad_snapshots VALUES('1','{}')")
            d.weapon_history_cached()
            self.assertEqual(len(calls), 2)
        finally:
            mass_suggest.weapon_history = original

    async def test_presence_endpoint_returns_everyone_and_never_blocks_without_wait(self):
        d = self.make()
        d.albion.db.execute('CREATE TABLE IF NOT EXISTS squad_snapshots(battle TEXT PRIMARY KEY,data TEXT)')
        d.delay = 0.3

        class Req:
            query = {}

        loop = asyncio.get_running_loop()
        t = loop.time()
        first = json.loads((await d.mass_presence(Req())).text)
        self.assertLess(loop.time() - t, 0.15)                           # 预取不等 KOOK
        self.assertFalse(first['available'])
        await asyncio.sleep(0.4)
        second = json.loads((await d.mass_presence(Req())).text)
        self.assertEqual(list(second['by_name']), ['A'])


if __name__ == '__main__':
    unittest.main()


class CardTicketSelfSignupTests(SettleBase):
    """拆卡券：只送给自己报名、按时进队、没标未到的人；管理员代填的、迟到的、未到的、自来的都没有。"""
    def setUp(self):
        super().setUp()
        from unittest import mock
        p = mock.patch.object(MassAdmin, '_member_visible', staticmethod(lambda activity, now=None: True))
        p.start()
        self.addCleanup(p.stop)

    def tickets(self, name):
        import card_packs
        return card_packs.tickets(self.db, self.id[name])

    def test_only_self_signed_on_time_members_get_a_ticket(self):
        m = self.mass
        for key, who in (('one:0', 'Tank'), ('one:1', 'Heal'), ('one:7', 'Late'), ('one:9', 'Absent')):
            m.member_signup(self.aid, key, who)                       # 自己报名
        m.set_member(self.aid, 'one:3', 'Dps')                         # 管理员代填
        m.set_member(self.aid, 'one:8', 'Walk')
        m.set_row_tag(self.aid, 'one:8', 'walk_in')                    # 没报名自己来了
        m.set_row_tag(self.aid, 'one:9', 'no_show')                    # 报了名没来
        start = m._start_epoch(m._store().state()['data']['activities'][self.aid])
        m.set_joined(self.aid, 'one:7', True, now=start + 3600)        # 迟到
        m.swap_slots(self.aid, 'one:1', 'one:2')                       # 管理员给自己报名的人换位置，还算自己报的名
        plan = m.settlement_plan(self.aid)
        flags = {r['name']: r['self'] for r in plan['rows']}
        self.assertTrue(flags['Tank'])
        self.assertTrue(flags['Heal'])
        self.assertFalse(flags['Dps'])
        self.assertEqual(self.rewards.grant_card_tickets(plan, 'admin'), 2)
        counted = lambda n: self.db.execute("SELECT COUNT(*) FROM cp_tickets WHERE member=? AND ref LIKE 'mass-%'", (self.id[n],)).fetchone()[0]
        self.assertEqual([counted(n) for n in ('Tank', 'Heal', 'Dps', 'Late', 'Absent', 'Walk', 'Bench')], [1, 1, 0, 0, 0, 0, 0])   # 记 1 场出勤
        self.assertEqual(self.tickets('Tank'), 0)
        self.assertEqual(self.rewards.grant_card_tickets(plan, 'admin'), 0)     # 同一场只送一次

    def test_old_activities_without_the_record_keep_the_old_rule(self):
        def legacy(data):
            data['activities'][self.aid]['state'].pop('selfSigned', None)
        self.mass._mutate(legacy, 'test', 'legacy', {})
        self.mass.set_member(self.aid, 'one:0', 'Tank')                # 旧场次分不出谁代填，按旧规则都算
        plan = self.mass.settlement_plan(self.aid)
        self.assertTrue(plan['rows'][0]['self'])
        self.assertEqual(self.rewards.grant_card_tickets(plan, 'admin'), 1)

    def test_commander_locked_by_admin_still_gets_a_ticket(self):
        self.mass.set_commander(self.aid, 'Sup', 'one:4')               # 指挥位置是管理员锁定的，也算
        self.mass.set_member(self.aid, 'one:3', 'Dps')
        plan = self.mass.settlement_plan(self.aid)
        flags = {r['name']: r['self'] for r in plan['rows']}
        self.assertTrue(flags['Sup'])
        self.assertFalse(flags['Dps'])
        self.assertEqual(self.rewards.grant_card_tickets(plan, 'admin'), 1)
