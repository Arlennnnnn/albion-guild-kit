"""拍卖：英式加价、出价冻结、延时、结算销毁、流拍、取消。"""
import sqlite3
import unittest

from admin_store import AdminStore
from auction import Auction, M, held_coin


class AuctionTests(unittest.TestCase):
    def setUp(self):
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.store.import_members([{'Id': i, 'Name': n} for i, n in (('a', 'Alice'), ('b', 'Bob'), ('c', 'Cara'))])
        self.db = self.store.db
        self.auction = Auction(self.store)
        self.t = 1_000_000.0
        for member in 'abc':
            self.coin(member, 10 * M)

    def coin(self, member, amount):
        self.store.entry(member, 'coin', amount, '测试入账', '管理员', 'seed-%s-%d' % (member, amount))

    def balance(self, member):
        return next(m for m in self.store.roster() if m['id'] == member)['balances']['coin']

    def make(self, **over):
        data = dict(name='8.3 大剑', start_price=1 * M, step=100000, minutes=60, extend=5)
        data.update(over)
        return self.auction.create(data, '管理员', self.t)

    def test_bad_input_refused(self):
        for over in (dict(name=''), dict(start_price=0), dict(step=0), dict(minutes=0), dict(img='../x')):
            with self.assertRaises(ValueError, msg=str(over)):
                self.make(**over)

    def test_bid_rules_and_hold(self):
        a = self.make()
        with self.assertRaises(ValueError):
            self.auction.bid('a', a, 500000, self.t + 1)      # 低于起拍价
        self.auction.bid('a', a, 1 * M, self.t + 1)
        self.assertEqual(held_coin(self.db, 'a'), 1 * M)
        with self.assertRaises(ValueError):
            self.auction.bid('b', a, 1 * M + 50000, self.t + 2)      # 没到加价幅度
        self.auction.bid('b', a, 1 * M + 100000, self.t + 3)
        self.assertEqual(held_coin(self.db, 'a'), 0)      # 被超过自动解冻
        self.assertEqual(held_coin(self.db, 'b'), 1100000)
        with self.assertRaises(ValueError):
            self.auction.bid('b', a, 3 * M, self.t + 4)      # 已经是最高者

    def test_cannot_bid_more_than_available(self):
        a, b = self.make(), self.make(name='坐骑')
        self.auction.bid('a', a, 8 * M, self.t + 1)
        with self.assertRaises(ValueError):
            self.auction.bid('a', b, 3 * M, self.t + 2)      # 10m 里 8m 已冻结，只剩 2m
        self.auction.bid('a', b, 2 * M, self.t + 3)

    def test_last_minutes_extend(self):
        a = self.make()
        end = self.t + 3600
        out = self.auction.bid('a', a, 1 * M, end - 100)
        self.assertTrue(out['extended'])
        self.assertEqual(out['ends'], end - 100 + 300)
        early = self.auction.bid('b', a, 2 * M, self.t + 10)
        self.assertFalse(early['extended'])

    def test_settle_burns_coin_once(self):
        a = self.make()
        self.auction.bid('a', a, 2 * M, self.t + 1)
        self.assertEqual(self.auction.settle_due(self.t + 100), 0)
        self.assertEqual(self.auction.settle_due(self.t + 4000), 1)
        self.assertEqual(self.auction.settle_due(self.t + 5000), 0)
        self.assertEqual(self.balance('a'), 8 * M)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM journal WHERE request_id LIKE 'auction-%'").fetchone()[0], 1)
        state = self.auction.admin_state(self.t + 5000)
        self.assertEqual((state['sold'], state['burned']), (1, 2 * M))
        with self.assertRaises(ValueError):
            self.auction.bid('b', a, 3 * M, self.t + 5000)
        self.auction.deliver(a, True, '管理员')
        self.assertEqual(self.auction.admin_state(self.t + 5000)['done'][0]['delivered'], 1)

    def test_unsold_and_cancel_and_failed(self):
        a, b, c = self.make(), self.make(name='x'), self.make(name='y')
        self.auction.bid('a', b, 1 * M, self.t + 1)
        self.auction.cancel(b)
        self.assertEqual(held_coin(self.db, 'a'), 0)
        self.auction.bid('b', c, 5 * M, self.t + 2)
        self.store.entry('b', 'coin', -9 * M, '管理员扣减', '管理员', 'minus-b-9')      # 中途被扣，余额不够
        self.auction.settle_due(self.t + 4000)
        status = {r['name']: r['status'] for r in self.auction.admin_state(self.t + 4000)['done']}
        self.assertEqual(status, {'8.3 大剑': 'unsold', 'x': 'cancelled', 'y': 'failed'})

    def test_every_bid_is_recorded_with_name(self):
        a = self.make()
        self.auction.bid('a', a, 1 * M, self.t + 1)
        self.auction.bid('b', a, 2 * M, self.t + 2)
        self.db.execute("UPDATE roster SET name='Bobby' WHERE id='b'")      # 之后改名，记录里仍是出价当时的名字
        rows = self.auction.history(a)
        self.assertEqual([(r['who'], r['amount'], r['member']) for r in rows], [('Bob', 2 * M, 'b'), ('Alice', 1 * M, 'a')])
        self.auction.cancel(a)
        self.assertEqual(len(self.auction.admin_state(self.t + 5)['done'][0]['history']), 2)
        shown = self.auction.member_state('a', self.t + 5)
        self.assertEqual(len(shown['recent']) + len(shown['auctions']), 0)

    def test_images_upload_validated_and_served(self):
        import base64
        png = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'0' * 20).decode()
        a = self.make(images=[png])
        ids = self.auction.admin_state(self.t)['live'][0]['images']
        self.assertEqual(len(ids), 1)
        self.assertEqual(self.auction.image(ids[0])['data'], png)
        self.assertEqual(self.auction.member_state('a', self.t)['auctions'][0]['images'], ids)
        for bad in ('data:image/svg+xml;base64,AAAA', 'data:image/png;base64,' + base64.b64encode(b'not png').decode(), 'hello'):
            with self.assertRaises(ValueError, msg=bad[:30]):
                self.make(images=[bad])
        with self.assertRaises(ValueError):
            self.auction.add_images(a, [png] * 6)
        self.auction.add_images(a, [png])
        self.assertEqual(len(self.auction.admin_state(self.t)['live'][0]['images']), 2)

    def test_member_view(self):
        a = self.make()
        self.auction.bid('a', a, 1 * M, self.t + 1)
        mine = self.auction.member_state('a', self.t + 2)
        self.assertTrue(mine['auctions'][0]['mine'])
        self.assertEqual((mine['held'], mine['available']), (1 * M, 9 * M))
        other = self.auction.member_state('b', self.t + 2)
        self.assertFalse(other['auctions'][0]['mine'])
        self.assertNotIn('top_member', other['auctions'][0])


if __name__ == '__main__':
    unittest.main()
