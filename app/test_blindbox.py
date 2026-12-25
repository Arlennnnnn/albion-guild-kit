"""盲盒：每人每期限购 1 个、整期洗牌卖完恰好开完、一次一条流水、冻结的 coin 不能买、没卖完不公开谁开出什么、奖品进待发放。"""
import base64
import sqlite3
import unittest

from admin_store import AdminStore
from auction import Auction, M
from blindbox import BlindBox
from raffle import Raffle

PNG = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'0' * 20).decode()


def prizes():
    return [dict(name='8.3 大剑', rarity='S', count=1, value=14 * M, note='大奖', images=[PNG]),
            dict(name='6.3 头盔', rarity='R', count=3, value=1 * M),
            dict(name='虹吸 5 点', rarity='N', count=6, value=50000)]


class BlindBoxTests(unittest.TestCase):
    def setUp(self):
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.members = [(chr(97 + i), 'M%d' % i) for i in range(12)]
        self.store.import_members([{'Id': i, 'Name': n} for i, n in self.members])
        self.db = self.store.db
        self.raffle = Raffle(self.store)
        self.box = BlindBox(self.store, self.raffle)
        self.auction = Auction(self.store)
        for m, _ in self.members:
            self.store.entry(m, 'coin', 100 * M, '测试入账', '管理员', 'seed-%s' % m)

    def balance(self, member):
        return next(m for m in self.store.roster() if m['id'] == member)['balances']['coin']

    def series(self, **over):
        data = dict(name='第1期', price=1 * M, cards=prizes())
        data.update(over)
        sid = self.box.save_series(data, '管理员')
        self.box.action(sid, 'open')
        return sid

    def test_bad_series_refused(self):
        for over in (dict(name=''), dict(price=0), dict(cards=[]), dict(cards=[dict(name='x', rarity='N', count=1)]),
                     dict(cards=[dict(name='x', rarity='X', count=1), dict(name='y', rarity='N', count=1)]),
                     dict(cards=[dict(name='x', rarity='N', count=1), dict(name='x', rarity='N', count=1)]),
                     dict(cards=[dict(name='x', rarity='N', count=1, images=['bad']), dict(name='y', rarity='N', count=1)])):
            with self.assertRaises(ValueError, msg=str(over)):
                self.box.save_series({**dict(name='期', price=1, cards=prizes()), **over}, '管理员')

    def test_one_per_member_and_sells_out_exactly(self):
        sid = self.series()
        got = []
        for m, _ in self.members[:10]:
            got.append(self.box.buy(m, sid, numbers=[len(got) + 1])['result']['name'])
        self.assertEqual(sorted(got), sorted(['8.3 大剑'] + ['6.3 头盔'] * 3 + ['虹吸 5 点'] * 6))
        self.assertEqual(self.box.admin_state()['series'][0]['status'], 'ended')
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM journal WHERE request_id LIKE 'blindbox-%'").fetchone()[0], 10)
        self.assertEqual(self.balance('a'), 99 * M)
        with self.assertRaises(ValueError):
            self.box.buy('k', sid)      # 卖完了

    def test_cannot_buy_twice_or_many(self):
        sid = self.series()
        self.box.buy('a', sid, numbers=[1])
        for kwargs in (dict(numbers=[2]), dict()):
            with self.assertRaises(ValueError):
                self.box.buy('a', sid, **kwargs)
        for bad in ([2, 3], [], ['x'], [1.5]):
            with self.assertRaises(ValueError, msg=str(bad)):
                self.box.buy('b', sid, numbers=bad)
        with self.assertRaises(ValueError):
            self.box.buy('b', sid, count=2)
        with self.assertRaises(ValueError):
            self.box.buy('b', sid, numbers=[1])      # 1 号已经被买走
        self.assertEqual(self.balance('a'), 99 * M)

    def test_coin_and_auction_hold(self):
        sid = self.series(name='贵', price=90 * M)
        self.auction.create(dict(name='拍品', start_price=95 * M, step=M, minutes=60), '管理员')
        a = self.auction.admin_state()['live'][0]['id']
        self.auction.bid('b', a, 95 * M)
        with self.assertRaises(ValueError):
            self.box.buy('b', sid, numbers=[1])      # 100m 里 95m 被拍卖冻结
        self.box.buy('c', sid, numbers=[1])

    def test_prize_goes_to_delivery_queue(self):
        sid = self.series()
        out = self.box.buy('a', sid, numbers=[5])['result']
        queue = self.box.admin_state()['exchanges']
        self.assertEqual([q['prize'] for q in queue], [out['name']])
        self.box.deliver(queue[0]['id'], True, '管理员')
        self.assertTrue(self.box.admin_state()['exchanges'][0]['delivered'])
        mine = self.box.member_state('a')['series'][0]['my_prize']
        self.assertEqual((mine['name'], mine['delivered']), (out['name'], True))
        self.assertEqual(self.box.member_state('a')['exchanges'][0]['name'], out['name'])

    def test_nothing_revealed_until_sold_out(self):
        sid = self.series()
        self.box.buy('a', sid, numbers=[3])
        view = self.box.member_state('b')['series'][0]
        wall = {w['no']: w for w in view['wall']}
        self.assertTrue(wall[3]['sold'] and not wall[3]['mine'])
        for hidden in ('who', 'name', 'rarity'):
            self.assertNotIn(hidden, wall[3])
        self.assertEqual((view['feed'], view['reveal'], view['my_prize']), ([], None, None))
        self.assertEqual(len(view['showcase']), 3)      # 奖品清单公开，数量不公开
        self.assertTrue(all('count' not in p for p in view['showcase']))
        for m, _ in self.members[1:10]:
            no = next(w['no'] for w in self.box.member_state(m)['series'][0]['wall'] if not w['sold'])
            self.box.buy(m, sid, numbers=[no])
        end = self.box.member_state('k')['series'][0]
        self.assertEqual(len(end['reveal']), 10)
        self.assertEqual(end['reveal'][0]['rarity'], 'S')
        self.assertIn('who', end['wall'][2])
        self.assertTrue(end['feed'])

    def test_images_and_margin(self):
        self.series()
        state = self.box.admin_state()['series'][0]
        big = next(p for p in state['prizes'] if p['rarity'] == 'S')
        self.assertEqual(len(big['images']), 1)
        self.assertEqual(self.box.image(big['images'][0])['data'], PNG)
        self.assertEqual((state['size'], state['full_revenue'], state['full_cost']), (10, 10 * M, 14 * M + 3 * M + 300000))

    def test_test_only_limit_switch(self):
        sid = self.series()
        self.box.buy('a', sid, numbers=[1])
        with self.assertRaises(ValueError):
            self.box.buy('a', sid, numbers=[2])      # 默认永远只能买 1 个
        self.db.execute("INSERT INTO bb_settings VALUES('test_per_limit','3')")
        self.box.buy('a', sid, numbers=[2])
        self.box.buy('a', sid, numbers=[3])
        with self.assertRaises(ValueError):
            self.box.buy('a', sid, numbers=[4])      # 放开到 3 个为止
        view = self.box.member_state('a')['series'][0]
        self.assertEqual((view['mine'], view['per_limit']), (3, 3))
        self.db.execute("UPDATE bb_settings SET value='abc'")
        self.assertEqual(self.box.member_state('a')['series'][0]['per_limit'], 1)      # 值不对就退回 1

    def test_collection_features_are_off(self):
        sid = self.series()
        with self.assertRaises(ValueError):
            self.box.exchange('a', 'x')
        with self.assertRaises(ValueError):
            self.box.decompose('a', sid, 'a', 1)


if __name__ == '__main__':
    unittest.main()
