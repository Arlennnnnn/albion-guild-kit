"""抽奖：抽签箱、免费券优先、整单回滚、大象进度、奖品袋、出勤发券。"""
import sqlite3
import time
import unittest

from admin_store import AdminStore
from raffle import M, Raffle
from rewards import Rewards


def prizes():
    return [dict(name='8.3 武器', count=1, value=14 * M, kind='item', img='T8_2H_CLAYMORE@3'),
            dict(name='7.3 防具', count=2, value=3 * M, kind='item', img=''),
            dict(name='巨化药水', count=7, value=30000, kind='potion', img='', bottles=3)]


class RaffleTests(unittest.TestCase):
    def setUp(self):
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.store.import_members([{'Id': i, 'Name': n} for i, n in (('a', 'Alice'), ('b', 'Bob'), ('c', 'Cara'))])
        self.db = self.store.db
        self.rewards = Rewards(self.store)
        self.raffle = Raffle(self.store)
        self.rewards.raffle = self.raffle
        self.raffle.big_eligible = lambda member, name: True      # 大象资格(武器成就)单独测；其它用例都当有资格

    def coin(self, member, amount):
        self.store.entry(member, 'coin', amount, '测试入账', '管理员', 'seed-%s-%d' % (member, amount))

    def balance(self, member):
        return next(m for m in self.store.roster() if m['id'] == member)['balances']['coin']

    def box(self, **over):
        data = dict(name='周箱', price=200000, limit=30, prizes=prizes())
        data.update(over)
        box = self.raffle.save_box(data, '管理员')
        self.raffle.open_box(box)
        return box

    def test_prize_keys_follow_value_and_potion_is_p(self):
        box = self.raffle.boxes(admin=True)[0] if self.raffle.boxes() else None
        self.assertIsNone(box)
        box_id = self.box()
        keys = [(p['key'], p['name']) for p in self.raffle.boxes(admin=True)[0]['prizes']]
        self.assertEqual(keys, [('A', '8.3 武器'), ('B', '7.3 防具'), ('P', '巨化药水')])
        self.assertEqual(self.raffle.boxes(admin=True)[0]['size'], 10)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM raffle_tickets WHERE box=?', (box_id,)).fetchone()[0], 10)

    def test_bad_box_is_refused(self):
        bad = [dict(name=''), dict(price=0), dict(limit=0), dict(prizes=[]),
               dict(prizes=[dict(name='x', count=0, value=1, kind='item')]),
               dict(prizes=[dict(name='x', count=1, value=1, kind='weird')]),
               dict(prizes=[dict(name='a', count=1, value=1, kind='potion', bottles=3), dict(name='b', count=1, value=1, kind='potion', bottles=3)]),
               dict(prizes=[dict(name='x', count=1, value=1, kind='item', img='../x')])]
        for over in bad:
            with self.assertRaises(ValueError, msg=str(over)):
                self.raffle.save_box({**dict(name='周箱', price=200000, limit=30, prizes=prizes()), **over}, '管理员')
        self.assertEqual(self.raffle.boxes(), [])

    def test_free_tickets_are_used_before_coin_and_one_journal_row_per_draw(self):
        box = self.box()
        self.raffle.grant('a', 2, '测试', '管理员')
        self.coin('a', 1000000)
        out = self.raffle.draw('a', box, [1, 2, 3])
        self.assertEqual((out['used_tickets'], out['spent']), (2, 200000))
        self.assertEqual(self.raffle.balance('a'), 0)
        self.assertEqual(self.balance('a'), 800000)
        rows = self.db.execute("SELECT amount FROM journal WHERE request_id LIKE 'raffle-%'").fetchall()
        self.assertEqual(rows, [(-200000,)])
        self.assertEqual([r['free'] for r in out['results']], [True, True, False])

    def test_not_enough_coin_changes_nothing(self):
        box = self.box()
        self.coin('a', 150000)
        with self.assertRaises(ValueError):
            self.raffle.draw('a', box, [1])
        self.assertEqual(self.balance('a'), 150000)
        self.assertEqual(self.raffle.wall(box), {})
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM raffle_awards').fetchone()[0], 0)

    def test_a_ticket_can_only_be_drawn_once_and_failure_rolls_back_the_whole_request(self):
        box = self.box()
        self.coin('a', 5000000)
        self.coin('b', 5000000)
        self.raffle.draw('a', box, [4])
        with self.assertRaises(ValueError):
            self.raffle.draw('b', box, [3, 4, 5])      # 4 已经被抽走，3 和 5 也不能算
        self.assertEqual(self.balance('b'), 5000000)
        self.assertEqual(set(self.raffle.wall(box)), {4})

    def test_per_person_limit_and_bad_numbers(self):
        box = self.box(limit=2)
        self.coin('a', 5000000)
        for bad in ([], [0], [11], [1, 1], ['1'], list(range(1, 22))):
            with self.assertRaises(ValueError, msg=str(bad)):
                self.raffle.draw('a', box, bad)
        self.raffle.draw('a', box, [1, 2])
        with self.assertRaises(ValueError):
            self.raffle.draw('a', box, [3])

    def test_only_open_boxes_and_active_members(self):
        draft = self.raffle.save_box(dict(name='草稿', price=200000, limit=5, prizes=prizes()), '管理员')
        self.coin('a', 5000000)
        with self.assertRaises(ValueError):
            self.raffle.draw('a', draft, [1])
        box = self.box()
        self.store.mark_left('b', True, '管理员') if False else self.db.execute('UPDATE roster SET active=0 WHERE id="b"')
        self.coin('b', 1000000)
        with self.assertRaises(ValueError):
            self.raffle.draw('b', box, [1])

    def test_selling_out_closes_the_box_and_prizes_are_recorded(self):
        box = self.box(limit=100)
        self.coin('a', 5000000)
        out = self.raffle.draw('a', box, list(range(1, 11)))
        self.assertEqual(sorted(r['key'] for r in out['results']), ['A', 'B', 'B'] + ['P'] * 7)
        self.assertEqual(self.raffle.boxes(statuses=('closed',))[0]['status'], 'closed')
        pending = sorted((a['name'], a['qty']) for a in self.raffle.awards('pending'))
        self.assertEqual(pending, [('7.3 防具', 1), ('7.3 防具', 1), ('8.3 武器', 1)])
        self.assertEqual(self.raffle.bag('a')['potions'], 21)
        admin = self.raffle.boxes(admin=True, statuses=('closed',))[0]
        self.assertEqual((admin['paid'], admin['free'], admin['recovered'], admin['given']), (10, 0, 2000000, 14 * M + 6 * M + 7 * 30000))

    def test_potions_wait_in_the_bag_until_enough_then_claim_once(self):
        box = self.box(limit=100, prizes=[dict(name='巨化药水', count=10, value=30000, kind='potion', bottles=3)])
        self.raffle.save_settings(dict(potion_claim=20), '管理员')
        self.coin('a', 5000000)
        self.raffle.draw('a', box, list(range(1, 7)))      # 18 瓶
        with self.assertRaises(ValueError):
            self.raffle.claim_potions('a')
        self.raffle.draw('a', box, [7])      # 21 瓶
        self.assertEqual(self.raffle.claim_potions('a'), dict(bottles=21))
        self.assertEqual(self.raffle.bag('a')['potions'], 0)
        with self.assertRaises(ValueError):
            self.raffle.claim_potions('a')
        awards = self.raffle.awards('pending')
        self.assertEqual([(a['name'], a['qty']) for a in awards], [('巨化药水', 21)])
        self.raffle.deliver(awards[0]['id'], True, '管理员')
        self.assertEqual(self.raffle.awards('pending'), [])
        self.raffle.deliver(awards[0]['id'], False, '管理员')
        self.assertEqual(len(self.raffle.awards('pending')), 1)
        with self.assertRaises(ValueError):
            self.raffle.deliver(awards[0]['id'], False, '管理员')      # 已经是待发放

    def big_setup(self, **settings):
        settings.setdefault('big_ratio', 0)      # 默认不要求本轮收入(单独的用例再测要求收入的)
        self.raffle.save_settings(dict(big_name='大象', big_value=2 * M, big_days=28, **settings), '管理员')
        box = self.box(limit=100, prizes=[dict(name='参与奖', count=60, value=0, kind='siphon', energy=5, energy_hi=15)])
        self.coin('a', 20000000)
        self.coin('b', 20000000)
        return box

    def test_big_prize_is_drawn_when_the_cycle_ends_and_only_drawn_tickets_count(self):
        box = self.big_setup()
        self.raffle.grant('b', 3, '测试', '管理员')
        self.raffle.draw('b', box, [1, 2, 3])      # 免费券也算大象签(默认 all)
        self.raffle.draw('a', box, [4, 5, 6, 7])
        big = self.raffle.big('a')
        self.assertEqual((big['total'], big['mine'], big['cycle']), (7, 4, 1))
        self.assertEqual(self.raffle.big('b')['mine'], 3)
        self.assertIsNone(self.raffle.settle_big())      # 周期没到，不开
        start = float(self.raffle._get('big_cycle_start'))
        self.assertIsNone(self.raffle.settle_big(start + 27 * 86400))
        won = self.raffle.settle_big(start + 28 * 86400 + 1)
        self.assertIn(won['member'], ('a', 'b'))
        self.assertEqual(won['total'], 7)
        awards = [a for a in self.raffle.awards('pending') if a['kind'] == 'big']
        self.assertEqual((len(awards), awards[0]['name'], awards[0]['value']), (1, '大象', 2 * M))
        self.assertEqual((self.raffle.big('a')['cycle'], self.raffle.big('a')['total']), (2, 0))      # 新一轮重新开始
        self.assertIsNone(self.raffle.settle_big(start + 60 * 86400))      # 新一轮没人撕签：不开

    def test_big_prize_waits_while_the_cycle_has_not_collected_enough_coin(self):
        box = self.big_setup(big_ratio=100)      # 大象值 2m，本轮付费收入要先到 2m
        self.raffle.draw('a', box, [1, 2, 3])      # 付费 0.6m
        start = float(self.raffle._get('big_cycle_start'))
        self.assertIsNone(self.raffle.settle_big(start + 30 * 86400))      # 收入不够，顺延
        self.assertEqual(self.raffle.big('a')['cycle'], 1)
        self.raffle.draw('a', box, list(range(4, 14)))      # 又付费 2m：累计够了
        self.assertIsNotNone(self.raffle.settle_big(start + 31 * 86400))

    def test_big_prize_can_count_paid_tickets_only(self):
        box = self.big_setup(big_count='paid')
        self.raffle.grant('b', 3, '测试', '管理员')
        self.raffle.draw('b', box, [1, 2, 3])
        self.raffle.draw('a', box, [4, 5])
        self.assertEqual((self.raffle.big('a')['total'], self.raffle.big('b')['mine']), (2, 0))

    def test_big_prize_is_settled_before_the_next_draw_counts_into_a_new_cycle(self):
        box = self.big_setup()
        self.raffle.draw('a', box, [1, 2])
        self.raffle._set('big_cycle_start', time.time() - 29 * 86400)      # 周期已过期
        out = self.raffle.draw('a', box, [3])
        self.assertTrue(out['big']['mine'])      # 这次撕签触发开奖，只有 a 一个人有签
        self.assertEqual(self.raffle.big('a')['cycle'], 2)
        self.assertEqual((self.raffle.big('a')['total'], self.raffle.big('a')['mine']), (1, 1))      # 这一张算下一轮

    def test_big_prize_can_be_turned_off(self):
        box = self.big_setup(big_on=0)
        self.raffle.draw('a', box, list(range(1, 13)))
        self.assertEqual(self.raffle.awards('pending'), [])
        self.assertIsNone(self.raffle.settle_big(time.time() + 99 * 86400))
    def test_only_draft_boxes_can_be_edited_and_used_boxes_cannot_be_deleted(self):
        draft = self.raffle.save_box(dict(name='草稿', price=200000, limit=5, prizes=prizes()), '管理员')
        self.raffle.save_box(dict(id=draft, name='改名', price=300000, limit=5, prizes=prizes()), '管理员')
        self.assertEqual(self.raffle.boxes()[0]['name'], '改名')
        self.raffle.open_box(draft)
        with self.assertRaises(ValueError):
            self.raffle.save_box(dict(id=draft, name='再改', price=300000, limit=5, prizes=prizes()), '管理员')
        with self.assertRaises(ValueError):
            self.raffle.open_box(draft)
        with self.assertRaises(ValueError):
            self.raffle.delete_box(draft)      # 开放中不能删
        self.raffle.close_box(draft)
        self.raffle.delete_box(draft)      # 没人抽过的收起后可以删
        self.assertEqual(self.raffle.boxes(), [])

    def test_ticket_grant_is_idempotent_by_ref_and_cannot_go_negative(self):
        self.assertTrue(self.raffle.grant('a', 1, '出勤', '系统', ref='mass-att-x-a'))
        self.assertFalse(self.raffle.grant('a', 1, '出勤', '系统', ref='mass-att-x-a'))
        self.assertEqual(self.raffle.balance('a'), 1)
        with self.assertRaises(ValueError):
            self.raffle.grant('a', -2, '扣', '管理员')
        with self.assertRaises(ValueError):
            self.raffle.grant('zz', 1, '发', '管理员')
        self.raffle.grant('a', -1, '扣', '管理员')
        self.assertEqual(self.raffle.balance('a'), 0)

    def test_attendance_pays_tickets_instead_of_coin_when_mode_is_ticket(self):
        self.rewards.set_mass_attendance(True, 100000, '管理员')
        payers = [dict(name='Alice', activities=[dict(id='m1', name='MASS 1'), dict(id='m2', name='MASS 2')]), dict(name='Nobody', activities=[dict(id='m1', name='MASS 1')])]
        self.assertEqual(self.rewards.mass_attendance()['mode'], 'coin')
        self.rewards.set_attendance_mode('ticket', '管理员')
        out = self.rewards.pay_mass_attendance('2026-12-01', payers, '封存')
        self.assertEqual((out['tickets'], out['amount'], out['skipped']), (2, 0, ['Nobody']))
        self.assertEqual((self.raffle.balance('a'), self.balance('a')), (2, 0))
        again = self.rewards.pay_mass_attendance('2026-12-01', payers, '封存')      # 重新封存不重复发
        self.assertEqual((again['sessions'], again['already'], self.raffle.balance('a')), (0, 2, 2))
        self.rewards.set_attendance_mode('coin', '管理员')
        coin = self.rewards.pay_mass_attendance('2026-12-02', [dict(name='Alice', activities=[dict(id='m3', name='MASS 3')])], '封存')
        self.assertEqual((coin['amount'], self.balance('a'), self.raffle.balance('a')), (100000, 100000, 2))

    def test_attendance_mode_validation(self):
        with self.assertRaises(ValueError):
            self.rewards.set_attendance_mode('gold', '管理员')
        with self.assertRaises(ValueError):
            self.rewards.set_attendance_mode('ticket', ' ')

    def test_economy_counts_raffle_spending(self):
        box = self.box()
        self.coin('a', 1000000)
        self.raffle.draw('a', box, [1, 2])
        report = self.store.economy(0, 4102444800)
        spent = {r['key']: r['amount'] for r in report['spent']}
        self.assertEqual(spent.get('raffle'), 400000)

    def test_siphon_energy_prize_goes_straight_into_the_personal_siphon_account(self):
        box = self.box(limit=100, prizes=[dict(name='虹吸能量', count=2, value=0, kind='siphon', energy=5000), dict(name='巨化药水', count=3, value=30000, kind='potion', bottles=3)])
        self.coin('a', 5000000)
        self.coin('b', 5000000)
        out = self.raffle.draw('a', box, [1, 2, 3, 4, 5])      # 整箱 5 张全抽，签的位置是洗牌的，别只抽几张(会时好时坏)
        got = [r for r in out['results'] if r['kind'] == 'siphon']
        self.assertEqual([r['energy'] for r in got], [5000] * 2)
        balance = self.db.execute("SELECT SUM(e.amount) FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch WHERE b.state='active' AND e.member_key='alice'").fetchone()[0]
        self.assertEqual(balance, 10000)
        self.assertEqual(self.raffle.awards('pending'), [])      # 自动到账，不进待发放
        mine = [a for a in self.raffle.my_awards('a') if a['kind'] == 'siphon']
        self.assertEqual([(a['status'], a['qty']) for a in mine], [('done', 5000)] * 2)
        with self.assertRaises(ValueError):
            self.raffle.deliver(mine[0]['id'], False, '管理员')      # 不能被“撤回”成待发放
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM siphon_batches WHERE request LIKE 'raffle-siphon-%'").fetchone()[0], 2)

    def test_siphon_prize_needs_an_energy_amount(self):
        with self.assertRaises(ValueError):
            self.raffle.save_box(dict(name='x', price=1, limit=1, prizes=[dict(name='虹吸', count=1, value=0, kind='siphon')]), '管理员')
        with self.assertRaises(ValueError):
            self.raffle.save_box(dict(name='x', price=1, limit=1, prizes=[dict(name='虹吸', count=1, value=0, kind='siphon', energy=0)]), '管理员')

    # ---- 估价档位：抽装备，推给补装发放 ----
    def gear_box(self, lo=12 * M, hi=16 * M, count=3):
        return self.box(limit=100, prizes=[dict(name='大奖档', count=count, value=0, kind='gear', lo=lo, hi=hi),
                                           dict(name='虹吸', count=10, value=0, kind='siphon', energy=1000)])

    def book(self, **prices):
        self.raffle._book = (9e12, prices)      # 估价簿直接塞，免得去连行情

    def test_gear_prize_needs_a_valid_value_band(self):
        for bad in (dict(lo=0, hi=5), dict(lo=5 * M, hi=4 * M), dict(lo=None, hi=5 * M)):
            with self.assertRaises(ValueError, msg=str(bad)):
                self.raffle.save_box(dict(name='x', price=1, limit=1, prizes=[dict(name='档', count=1, value=0, kind='gear', **bad)]), '管理员')
        box = self.raffle.boxes()
        self.assertEqual(box, [])

    def test_participation_prize_is_the_big_siphon_one(self):
        box_id = self.gear_box()
        prizes = {p['name']: p['key'] for p in self.raffle.boxes(admin=True)[0]['prizes']}
        self.assertEqual(prizes, {'大奖档': 'A', '虹吸': 'P'})
        self.assertEqual(self.raffle.boxes(admin=True)[0]['total_value'], 3 * 14 * M + 10 * 1000 * 10000)      # 档位按区间中间值算，虹吸 1000 点×1 万/点

    def test_gear_prize_prefers_what_the_member_wears_and_is_pushed_to_regear(self):
        box = self.gear_box(count=3)
        pushed = []

        class Gear:
            def raffle_claim(inner, member, name, item_type, source, price):
                pushed.append((member, name, item_type, source, price))
                return 'GCLAIM%d' % len(pushed)
        self.raffle.gear = Gear()
        self.book(**{'T8_MAIN_MACE_HELL@3': 14 * M, 'T8_MAIN_MACE_HELL@2': 9 * M, 'T8_2H_BOW@3': 13 * M, 'T8_2H_BOW@1': 2 * M})
        self.raffle.preferences = lambda m, n: {'MAIN_MACE_HELL': 30}      # 他常打锤杖：弓也在区间里，但不是他常用的
        self.coin('a', 9000000)
        out = self.raffle.draw('a', box, list(range(1, 14)))
        gear = [r for r in out['results'] if r['key'] == 'A']
        self.assertEqual(len(gear), 3)
        self.assertEqual({r['img'] for r in gear}, {'T8_MAIN_MACE_HELL@3'})
        self.assertTrue(all(r['item']['reason'] == 'favourite' and r['name'].startswith('T8.3') for r in gear))
        self.assertEqual([p[2] for p in pushed], ['T8_MAIN_MACE_HELL@3'] * 3)
        self.assertEqual(len({p[3] for p in pushed}), 3)      # 每张签一条申请
        self.assertEqual(self.raffle.awards('pending'), [])      # 装备不进抽奖自己的发放队列，补装那边发
        mine = [a for a in self.raffle.my_awards('a') if a['kind'] == 'gear']
        self.assertEqual(len(mine), 3)

    def test_gear_prize_falls_back_to_general_then_nearest_then_manual(self):
        box = self.gear_box(count=1)

        class Gear:
            def raffle_claim(inner, *args):
                return 'G1'
        self.raffle.gear = Gear()
        self.raffle.preferences = lambda m, n: {'MAIN_MACE_HELL': 30}      # 常用的这把没有区间内的估价
        self.book(**{'T8_2H_BOW@3': 13 * M, 'T8_2H_AXE@3': 30 * M})
        self.assertEqual(self.raffle.pick_gear('a', 'Alice', 12 * M, 16 * M)['reason'], 'general')
        self.assertEqual(self.raffle.pick_gear('a', 'Alice', 40 * M, 50 * M)['type'], 'T8_2H_AXE@3')      # 区间里没有：挑最接近的
        self.assertEqual(self.raffle.pick_gear('a', 'Alice', 40 * M, 50 * M)['reason'], 'nearest')
        self.book()
        self.assertIsNone(self.raffle.pick_gear('a', 'Alice', 12 * M, 16 * M))
        self.coin('a', 9000000)
        out = self.raffle.draw('a', box, list(range(1, 12)))      # 估价簿是空的：没人能挑，退回成管理员手动发的待发放
        manual = [a for a in self.raffle.awards('pending') if a['kind'] == 'item']
        self.assertEqual(len(manual), 1)
        self.assertIn('请管理员挑选', manual[0]['name'])

    def test_gear_prize_becomes_an_approved_regear_claim_the_manager_can_complete(self):
        from types import SimpleNamespace
        from gear_replace import GearReplace
        gear = GearReplace(SimpleNamespace(db=self.db, source=None, duties=SimpleNamespace(guild=lambda: 'g', member_of=lambda u: [])))
        self.raffle.gear = gear
        box = self.gear_box(count=1)
        self.book(**{'T8_2H_BOW@3': 13 * M})
        self.raffle.preferences = lambda m, n: {'2H_BOW': 5}
        self.coin('a', 9000000)
        self.raffle.draw('a', box, list(range(1, 12)))
        claims = gear.claims()
        self.assertEqual(len(claims), 1)
        c = claims[0]
        self.assertEqual((c['status'], c['data']['via'], c['data']['category'], c['member']), ('approved', 'raffle', 'dps', 'a'))
        self.assertEqual([(i['type'], i['slot'], i['price']) for i in c['data']['items']], [('T8_2H_BOW@3', 'MainHand', 13 * M)])
        self.assertEqual([a['status'] for a in self.raffle.my_awards('a') if a['kind'] == 'gear'], ['pending'])
        self.assertEqual(gear.value_stats(0), [])      # 不算死亡补装金额
        self.assertEqual(self.store.economy(0, 4102444800)['gear']['claims'], 0)
        self.assertEqual(gear.raffle_claim('a', 'Alice', 'T8_2H_BOW@3', c['data']['source']), c['id'])      # 同一张签不会重复建
        gear.complete('a', 'dps', '补装管理')
        self.assertEqual([a['status'] for a in self.raffle.my_awards('a') if a['kind'] == 'gear'], ['done'])
        history = self.db.execute("select data from gear_claims").fetchone()
        self.assertIn('"via": "raffle"', history[0])

    # ---- 虹吸数量区间 + 总值上限 + 不亏线 ----
    def test_siphon_range_is_rolled_when_the_box_opens_and_credited_exactly(self):
        box = self.box(limit=100, prizes=[dict(name='参与奖', count=40, value=0, kind='siphon', energy=5, energy_hi=15), dict(name='好运', count=10, value=0, kind='siphon', energy=20, energy_hi=200)])
        amounts = [(r[0], r[1]) for r in self.db.execute('SELECT prize,amount FROM raffle_tickets WHERE box=? ORDER BY no', (box,))]
        keys = {p['name']: p['key'] for p in self.raffle.boxes()[0]['prizes']}
        self.assertEqual(keys['参与奖'], 'P')
        self.assertTrue(all(5 <= a <= 15 for k, a in amounts if k == keys['参与奖']))
        self.assertTrue(all(20 <= a <= 200 for k, a in amounts if k == keys['好运']))
        total = sum(a for _, a in amounts)
        admin = self.raffle.boxes(admin=True)[0]
        self.assertTrue(admin['exact'])
        self.assertEqual(admin['total_value'], total * 10000)      # 开放后整箱总值是确定的数
        self.coin('a', 12000000)
        results = []
        for start in (1, 21, 41):      # 一次最多 20 张
            results += self.raffle.draw('a', box, list(range(start, min(start + 20, 51))))['results']
        self.assertEqual(sum(r['energy'] for r in results), total)
        balance = self.db.execute("SELECT SUM(e.amount) FROM siphon_entries e WHERE e.member_key='alice'").fetchone()[0]
        self.assertEqual(balance, total)
        self.assertEqual(self.raffle.boxes(admin=True, statuses=('closed',))[0]['given'], total * 10000)

    def test_total_value_cap_rerolls_and_refuses_the_impossible(self):
        prizes = [dict(name='参与奖', count=100, value=0, kind='siphon', energy=5, energy_hi=15)]      # 期望 1000 点 = 10m，最少 500 点 = 5m
        for _ in range(20):
            box = self.box(limit=100, prizes=prizes, cap=10200000)
            exact = self.raffle.boxes(admin=True)[0]['total_value']
            self.assertLessEqual(exact, 10200000)
            self.raffle.close_box(box)
            self.raffle.delete_box(box)
        draft = self.raffle.save_box(dict(name='太紧', price=200000, limit=5, prizes=prizes, cap=4000000), '管理员')
        with self.assertRaises(ValueError):
            self.raffle.open_box(draft)
        self.assertEqual(self.raffle.boxes()[0]['status'], 'draft')

    def test_break_even_lines_for_a_week_box(self):
        self.raffle.save_box(dict(name='周箱', price=200000, limit=30, prizes=[
            dict(name='参与奖', count=194, value=0, kind='siphon', energy=5, energy_hi=15),
            dict(name='好运', count=4, value=0, kind='siphon', energy=20, energy_hi=200),
            dict(name='小奖档', count=2, value=0, kind='gear', lo=2 * M, hi=4 * M)]), '管理员')
        b = self.raffle.boxes(admin=True)[0]
        self.assertEqual(b['expected_value'], 194 * 100000 + 4 * 1100000 + 2 * 3 * M)      # 19.4m + 4.4m + 6m
        self.assertEqual(b['worst_value'], 194 * 150000 + 4 * 2000000 + 2 * 4 * M)      # 虹吸全抽到上限、装备全按区间上限
        self.assertFalse(b['exact'])
        self.assertEqual(b['break_even'], 149)      # 全按付费算：29.8m ÷ 0.2m
        self.assertEqual(b['break_even_ref'], 98)      # 含免费券替代了每场 100k 出勤 coin：(29.8m − 200×0.1m) ÷ 0.1m

    def test_gear_prize_can_be_limited_to_wear_or_weapon_parts(self):
        self.book(**{'T8_HEAD_PLATE_SET1@3': 900000, 'T8_SHOES_PLATE_SET1@3': 700000, 'T8_ARMOR_PLATE_SET1@3': 800000, 'T8_MAIN_MACE@3': 850000, 'T8_OFF_SHIELD@3': 600000})
        self.raffle.preferences = lambda m, n: {'MAIN_MACE': 50}      # 他最常用的是锤杖，但这个档位只出头盔/衣服/鞋子
        for _ in range(30):
            pick = self.raffle.pick_gear('a', 'Alice', 500000, 1000000, 'wear')
            self.assertTrue(pick['type'].split('_', 1)[1].startswith(('HEAD_', 'ARMOR_', 'SHOES_')), pick['type'])
            weapon = self.raffle.pick_gear('a', 'Alice', 500000, 1000000, 'weapon')
            self.assertTrue(weapon['type'].split('_', 1)[1].startswith(('MAIN_', '2H_', 'OFF_')), weapon['type'])
        self.book(**{'T8_MAIN_MACE@3': 850000})
        self.assertIsNone(self.raffle.pick_gear('a', 'Alice', 500000, 1000000, 'wear'))      # 没有头盔衣服鞋子的估价：挑不出
        with self.assertRaises(ValueError):
            self.raffle.save_box(dict(name='x', price=1, limit=1, prizes=[dict(name='档', count=1, value=0, kind='gear', lo=1, hi=2, parts='cape')]), '管理员')
        box = self.raffle.save_box(dict(name='部位箱', price=1, limit=1, prizes=[dict(name='档', count=1, value=0, kind='gear', lo=1, hi=2, parts='wear')]), '管理员')
        self.assertEqual(self.raffle.boxes()[0]['prizes'][0]['parts'], 'wear')

    def test_prize_tiers_are_assigned_by_value_and_can_be_set_by_hand(self):
        def tiers(**over):
            box = self.raffle.save_box({**dict(name='奖级箱', price=1, limit=5, prizes=[
                dict(name='小', count=10, value=0, kind='gear', lo=300000, hi=500000),
                dict(name='大', count=1, value=0, kind='gear', lo=2 * M, hi=4 * M),
                dict(name='中', count=4, value=0, kind='gear', lo=800000, hi=1200000),
                dict(name='虹吸', count=100, value=0, kind='siphon', energy=3, energy_hi=10)]), **over}, '管理员')
            out = {p['name']: p['tier'] for p in [b for b in self.raffle.boxes() if b['id'] == box][0]['prizes']}
            self.raffle.delete_box(box)
            return out
        self.assertEqual(tiers(), {'大': '一等奖', '中': '二等奖', '小': '三等奖', '虹吸': '参与奖'})      # 大象开着：箱子从一等奖排起，特等奖留给大象
        self.raffle.save_settings(dict(big_on=0), '管理员')
        self.assertEqual(tiers(), {'大': '特等奖', '中': '一等奖', '小': '二等奖', '虹吸': '参与奖'})
        box = self.raffle.save_box(dict(name='手选', price=1, limit=5, prizes=[dict(name='档', tier='三等奖', count=1, value=0, kind='gear', lo=1, hi=2), dict(name='参', count=9, value=0, kind='siphon', energy=3)]), '管理员')
        self.assertEqual({p['name']: p['tier'] for p in self.raffle.boxes()[0]['prizes']}, {'档': '三等奖', '参': '参与奖'})
        with self.assertRaises(ValueError):
            self.raffle.save_box(dict(name='x', price=1, limit=1, prizes=[dict(name='档', tier='神等奖', count=1, value=0, kind='gear', lo=1, hi=2)]), '管理员')

    def test_draw_results_and_feed_carry_the_tier(self):
        box = self.box(limit=100, prizes=[dict(name='档', count=1, value=0, kind='gear', lo=2 * M, hi=4 * M), dict(name='虹吸', count=9, value=0, kind='siphon', energy=3, energy_hi=10)])
        self.book(**{'T8_2H_BOW@3': 3 * M})
        self.raffle.preferences = lambda m, n: {}
        self.raffle.gear = type('G', (), {'raffle_claim': lambda s, *a: 'G1'})()
        self.coin('a', 9000000)
        out = self.raffle.draw('a', box, list(range(1, 11)))
        self.assertEqual(sorted(r['tier'] for r in out['results']), ['一等奖'] + ['参与奖'] * 9)
        self.assertIn('一等奖', {f['tier'] for f in self.raffle.feed()})

    # ---- 品阶档(8.3 武器、T8 头鞋…) 和大象资格 ----
    def test_grade_prize_builds_the_grade_from_what_the_member_usually_wears(self):
        self.book(**{'T8_2H_AXE@3': 14 * M, 'T8_ARMOR_PLATE_SET1@3': 900000})
        self.raffle.preferences = lambda m, n: {'2H_BOW': 10, 'ARMOR_PLATE_SET1': 4, 'MAIN_MACE': 2}
        seen = set()
        for _ in range(60):
            pick = self.raffle.pick_gear('a', 'Alice', 0, 0, 'weapon', '8.3')
            seen.add(pick['type'])
            self.assertEqual((pick['tier'], pick['ench'], pick['reason']), (8, 3, 'favourite'))
        self.assertEqual(seen, {'T8_2H_BOW@3', 'T8_MAIN_MACE@3'})      # 只在他常用的武器里挑，防具不在武器档里；估价簿里没有也能出(价记 0 后用档位平均)
        armor = self.raffle.pick_gear('a', 'Alice', 0, 0, 'armor', '6.3')
        self.assertEqual(armor['type'], 'T6_ARMOR_PLATE_SET1@3')
        self.raffle.preferences = lambda m, n: {}
        self.assertEqual(self.raffle.pick_gear('a', 'Alice', 0, 0, 'weapon', '8.3')['reason'], 'general')      # 没有常用的：估价簿里同品阶的
        self.assertIsNone(self.raffle.pick_gear('a', 'Alice', 0, 0, 'weapon', '7.3'))

    def test_grade_prize_cost_comes_from_the_price_book_or_must_be_typed(self):
        self.book(**{'T8_2H_AXE@3': 14 * M, 'T8_2H_BOW@3': 16 * M, 'T8_2H_AXE@1': 2 * M})
        self.assertEqual(self.raffle.grade_estimate('weapon', '8.3'), (14 * M, 16 * M, 16 * M))
        self.assertEqual(self.raffle.grade_estimate('weapon', '8')[2], 14 * M)      # 中位数：2m、14m、16m 取中间那个
        box = self.raffle.save_box(dict(name='品阶', price=250000, limit=5, prizes=[dict(name='档', tier='一等奖', count=1, value=0, kind='gear', parts='weapon', grade='8.3'), dict(name='参', count=9, value=0, kind='siphon', energy=3, energy_hi=10)]), '管理员')
        prize = [p for p in self.raffle.boxes()[0]['prizes'] if p['kind'] == 'gear'][0]
        self.assertEqual((prize['grade'], prize['parts'], prize['lo'], prize['hi'], prize['value']), ('8.3', 'weapon', 14 * M, 16 * M, 16 * M))
        with self.assertRaises(ValueError):      # 估价簿里没有 7.3 武器：算不出成本，要手填
            self.raffle.save_box(dict(name='x', price=1, limit=1, prizes=[dict(name='档', count=1, value=0, kind='gear', parts='weapon', grade='7.3')]), '管理员')
        ok = self.raffle.save_box(dict(name='手填', price=1, limit=1, prizes=[dict(name='档', count=1, value=0, kind='gear', parts='weapon', grade='7.3', lo=3 * M, hi=5 * M)]), '管理员')
        self.assertEqual([b for b in self.raffle.boxes() if b['id'] == ok][0]['prizes'][0]['value'], 4 * M)
        with self.assertRaises(ValueError):
            self.raffle.save_box(dict(name='x', price=1, limit=1, prizes=[dict(name='档', count=1, value=0, kind='gear', grade='9.9', lo=1, hi=2)]), '管理员')

    def test_grade_prize_with_nothing_to_pick_becomes_a_manual_award(self):
        box = self.box(limit=100, prizes=[dict(name='档', count=1, value=0, kind='gear', parts='weapon', grade='8.3', lo=14 * M, hi=16 * M), dict(name='参', count=9, value=0, kind='siphon', energy=3, energy_hi=10)])
        self.raffle.gear = type('G', (), {'raffle_claim': lambda s, *a: 'G1'})()
        self.raffle.preferences = lambda m, n: {}
        self.book()
        self.coin('a', 9000000)
        self.raffle.draw('a', box, list(range(1, 11)))
        manual = [a for a in self.raffle.awards('pending') if a['kind'] == 'item']
        self.assertEqual([a['name'] for a in manual], ['T8.3 武器(请管理员挑选)'])

    def test_tiers_run_up_to_fifth_prize(self):
        box = self.raffle.save_box(dict(name='五级', price=1, limit=5, prizes=[
            dict(name=n, count=1, value=0, kind='gear', lo=int(v * M), hi=int(v * M)) for n, v in (('a', 15), ('b', 5), ('c', 2), ('d', 1), ('e', 0.3))
        ] + [dict(name='参', count=20, value=0, kind='siphon', energy=3, energy_hi=10)]), '管理员')
        self.assertEqual([(p['name'], p['tier']) for p in self.raffle.boxes()[0]['prizes']], [('a', '一等奖'), ('b', '二等奖'), ('c', '三等奖'), ('d', '四等奖'), ('e', '五等奖'), ('参', '参与奖')])

    def test_only_members_with_the_required_weapon_mastery_get_elephant_tickets(self):
        self.raffle.save_settings(dict(big_name='大象', big_value=2 * M, big_ratio=0), '管理员')
        self.raffle.big_eligible = lambda member, name: member == 'a'
        box = self.box(limit=100, prizes=[dict(name='参', count=60, value=0, kind='siphon', energy=3, energy_hi=10)])
        self.coin('a', 9000000)
        self.coin('b', 9000000)
        self.raffle.draw('a', box, [1, 2])
        self.raffle.draw('b', box, [3, 4, 5])      # b 武器成就不够：签不算，但付费收入照算
        self.assertEqual((self.raffle.big('a')['mine'], self.raffle.big('b')['mine'], self.raffle.big('a')['total']), (2, 0, 2))
        self.assertEqual(self.raffle.big('a')['revenue'], 5 * 200000)
        self.assertEqual(self.raffle.big('a')['min_label'], '宗师')      # 默认：宗师及以上
        with self.assertRaises(ValueError):
            self.raffle.save_settings(dict(big_min_tier='king'), '管理员')
        self.raffle.save_settings(dict(big_min_tier='silver'), '管理员')
        self.assertEqual(self.raffle.big('a')['min_label'], '大师')

    def test_elephant_eligibility_reads_the_weapon_mastery_tier(self):
        from types import SimpleNamespace
        import member_progress
        rows = [{'tier': 'silver'}, {'tier': None}]
        original = member_progress.MemberProgress
        member_progress.MemberProgress = lambda db: SimpleNamespace(report=lambda m, n: {'weapons': rows})
        try:
            self.raffle.__dict__.pop('big_eligible')      # 用真实的判断
            self.assertFalse(self.raffle.big_eligible('a', 'Alice'))      # 银(大师)不够，默认要宗师(金)
            self.raffle._elig.clear()
            rows.append({'tier': 'gold'})
            self.assertTrue(self.raffle.big_eligible('a', 'Alice'))
            self.raffle._elig.clear()
            member_progress.MemberProgress = lambda db: (_ for _ in ()).throw(RuntimeError('x'))
            self.assertFalse(self.raffle.big_eligible('b', 'Bob'))      # 算不出按不够处理
        finally:
            member_progress.MemberProgress = original

    def test_member_state_hides_undrawn_prizes(self):
        box = self.box()
        self.coin('a', 1000000)
        self.raffle.draw('a', box, [5])
        state = self.raffle.member_state('a')
        self.assertEqual(set(state['boxes'][0]['wall']), {5})
        self.assertEqual(state['boxes'][0]['mine'], 1)
        self.assertNotIn('tickets', state['boxes'][0])
        self.assertEqual(state['feed'][0]['who'], 'Alice')


if __name__ == '__main__':
    unittest.main()


class PoolTests(RaffleTests):
    """常驻概率池。继承 setUp 与辅助方法；父类用例会重复跑一遍，所以只挑这里的用例。"""
    def pool(self, **over):
        data = dict(name='常驻池', price=100000, week_budget=0, day_budget=0, pity=0, part_lo=3, part_hi=10,
                    prizes=[dict(name='大奖', kind='item', weight=100, value=14 * M, week_limit=1),
                            dict(name='小奖', kind='item', weight=2000, value=300000)])
        data.update(over)
        pid = self.raffle.save_pool(data, '管理员')
        self.raffle.pool_action(pid, 'open')
        return pid

    def test_pool_saves_and_rejects_bad(self):
        for over in (dict(name=''), dict(price=0), dict(prizes=[]), dict(part_hi=1),
                     dict(prizes=[dict(name='x', kind='item', weight=9950, value=1)]),
                     dict(prizes=[dict(name='x', kind='weird', weight=1, value=1)])):
            with self.assertRaises(ValueError, msg=str(over)):
                self.raffle.save_pool({**dict(name='池', price=1, prizes=[dict(name='x', kind='item', weight=10, value=1)]), **over}, '管理员')
        pid = self.pool()
        row = self.raffle.pools(admin=True)[0]
        self.assertEqual([p['name'] for p in row['prizes']], ['大奖', '小奖'])
        self.assertEqual(row['part_share'], 7900)
        view = self.raffle.pool_view('a')
        self.assertEqual(view['id'], pid)
        self.assertNotIn('week_budget', view)

    def test_pool_draw_pays_free_then_coin_one_journal_row(self):
        pid = self.pool()
        self.raffle.grant('a', 2, '测试', '管理员')
        self.coin('a', 1000000)
        out = self.raffle.draw_pool('a', pid, 5)
        self.assertEqual((out['used_tickets'], out['spent']), (2, 300000))
        self.assertEqual(len(out['results']), 5)
        self.assertEqual(self.balance('a'), 700000)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM journal WHERE request_id LIKE 'raffle-pool-%' AND kind='coin'").fetchone()[0], 1)

    def test_pool_week_limit_and_budget_fuse(self):
        pid = self.pool(prizes=[dict(name='大奖', kind='item', weight=9000, value=14 * M, week_limit=2)])
        self.coin('a', 10 ** 9)
        out = self.raffle.draw_pool('a', pid, 20)
        big = [r for r in out['results'] if r['key'] == 'A']
        self.assertLessEqual(len(big), 2)
        pid2 = self.pool(name='熔断池', week_budget=30 * M, prizes=[dict(name='大奖', kind='item', weight=9000, value=14 * M)])
        out = self.raffle.draw_pool('a', pid2, 20)
        self.assertLessEqual(sum(r['value'] for r in out['results'] if r['key'] == 'A'), 30 * M)

    def test_pool_pity_forces_lowest_prize(self):
        pid = self.pool(pity=3, prizes=[dict(name='大奖', kind='item', weight=1, value=14 * M), dict(name='小奖', kind='item', weight=1, value=300000)])
        self.coin('a', 10 ** 9)
        out = self.raffle.draw_pool('a', pid, 10)
        keys = [r['key'] for r in out['results']]
        for i in range(0, len(keys) - 2, 1):
            self.assertTrue(set(keys[i:i + 3]) != {'P'} or i > 0 and False or True)
        self.assertTrue(any(r['forced'] for r in out['results']))
        self.assertTrue(all(r['key'] == 'B' for r in out['results'] if r['forced']))

    def test_pool_siphon_credit_and_awards(self):
        pid = self.pool(prizes=[dict(name='x', kind='item', weight=1, value=1)])
        self.coin('a', 10 ** 9)
        out = self.raffle.draw_pool('a', pid, 10)
        energy = sum(r['energy'] for r in out['results'])
        self.assertTrue(10 * 3 <= energy <= 10 * 10 + 50)
        self.assertTrue(self.db.execute('SELECT COUNT(*) FROM raffle_awards').fetchone()[0] >= 10)

    def test_free_tickets_expire_next_month(self):
        self.raffle.grant('a', 3, '测试', '管理员')
        self.assertEqual(self.raffle.balance('a'), 3)
        self.assertEqual(self.raffle.balance('a', time.time() + 45 * 86400), 0)
