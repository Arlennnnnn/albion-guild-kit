"""按名单发放公会币，以及成员端“我参与过多少球”的统计。"""
import sqlite3
import time
import unittest

from admin_store import AdminStore
from rewards import Rewards

KEY = 'abcdef12-0000-4000-8000-000000000001'


class CoinBatchTests(unittest.TestCase):
    def setUp(self):
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.store.import_members([{'Id': i, 'Name': n} for i, n in (('a', 'Alice'), ('b', 'Bob'), ('c', 'Cara'))])

    def balance(self, member):
        return next(m for m in self.store.roster() if m['id'] == member)['balances']['coin']

    def grant(self, mode='split', amount=10000000, members=('a', 'b', 'c'), key=KEY, reason='周末金球'):
        return self.store.grant_batch(list(members), mode, amount, reason, '管理员', key)

    def test_split_pays_exact_total_and_each_pays_fixed_amount(self):
        result = self.grant()
        self.assertEqual((result['count'], result['total']), (3, 10000000))
        self.assertEqual([self.balance(x) for x in 'abc'], [3333334, 3333333, 3333333])
        result = self.grant('each', 500000, ('a', 'b'), KEY[:-1] + '2')
        self.assertEqual(result['total'], 1000000)
        self.assertEqual(self.balance('a'), 3833334)

    def test_repeated_request_pays_once_and_changed_content_is_refused(self):
        self.grant()
        self.grant()
        self.assertEqual(sum(self.balance(x) for x in 'abc'), 10000000)
        with self.assertRaises(ValueError):
            self.grant(amount=20000000)
        self.assertEqual(sum(self.balance(x) for x in 'abc'), 10000000)

    def test_bad_input_posts_nothing(self):
        for kwargs in (dict(members=('a', 'a')), dict(members=('a', 'zz')), dict(members=()), dict(mode='x'), dict(amount=0), dict(amount=2), dict(reason=' '), dict(key='x')):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                self.grant(**kwargs)
        self.assertEqual(self.store.entries(), [])

    def test_whole_batch_can_be_reversed_once_without_double_reversing(self):
        self.grant()
        first = next(e for e in self.store.entries() if e['member'] == 'a')
        self.store.reverse(first['id'], '管理员')
        result = self.store.reverse_batch(KEY, '管理员')
        self.assertEqual((result['count'], result['total']), (2, 6666666))
        self.assertEqual([self.balance(x) for x in 'abc'], [0, 0, 0])
        with self.assertRaises(ValueError):
            self.store.reverse_batch(KEY, '管理员')
        self.assertTrue(self.store.batches()[0]['reversed_at'])


class RewardStatsTests(unittest.TestCase):
    def setUp(self):
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.store.import_members([{'Id': i, 'Name': n} for i, n in (('a', 'Alice'), ('b', 'Bob'))])
        self.rewards = Rewards(self.store)
        self.number = 0

    def claim(self, kind, quantity, users, status=None):
        self.number += 1
        n = str(self.number)
        identifier = self.rewards.submit('g', 'c', 'msg' + n, 'ev' + n, users[0], kind, quantity, users[1:], 'https://img.kookapp.cn/%s.png' % n)
        if status is not None:
            self.rewards.review(identifier, status, '管理员')
        return identifier

    def test_counts_only_approved_claims_the_member_is_in(self):
        self.claim('紫球', 2, ['m:a', 'm:b'], True)
        self.claim('金风', 1, ['m:a'], True)
        self.claim('金球', 3, ['m:a'], False)      # 驳回不算
        self.claim('紫球', 4, ['m:a'])             # 待审核只报个数
        old = self.claim('紫球', 5, ['m:a'], True)
        with self.store.db:
            self.store.db.execute('UPDATE reward_claims SET created=? WHERE id=?', (time.time() - 86400 * 70, old))
        stats = self.rewards.web_stats('a')
        self.assertEqual((stats['total']['balls'], stats['total']['vortex'], stats['total']['claims']), (7, 1, 3))
        self.assertEqual((stats['month']['balls'], stats['month']['vortex']), (2, 1))
        self.assertEqual(stats['total']['share'], 2000000 + 20000000 + 10000000)
        self.assertEqual(stats['total']['kinds'], [{'kind': '紫球', 'quantity': 7}, {'kind': '金风', 'quantity': 1}])
        self.assertEqual(stats['pending'], 4)
        self.assertEqual(self.rewards.web_stats('b')['total']['balls'], 2)


class AdminOcrFileTests(unittest.IsolatedAsyncioTestCase):
    async def test_wasm_is_allowed_only_on_the_library_files_and_login_is_still_required(self):
        from types import SimpleNamespace
        import aiohttp
        from aiohttp.test_utils import TestClient, TestServer
        from albion import Albion
        from dashboard import Dashboard

        async def nobody(msg):
            return False

        async def no_send(request):
            raise AssertionError('不应发消息')

        engine = Albion(None, nobody, ':memory:', send=no_send)
        d = Dashboard(SimpleNamespace(albion=engine))
        d.runner = object()
        client = TestClient(TestServer(d.application()), cookie_jar=aiohttp.CookieJar(unsafe=True))
        await client.start_server()
        d.port = client.port
        try:
            self.assertIn((await client.get('/ocr/worker.min.js')).status, (401, 403))
            page = await client.get('/?key=' + d.token)
            self.assertEqual(page.status, 200)
            self.assertNotIn('wasm', page.headers['Content-Security-Policy'])
            script = await client.get('/merge.js')
            self.assertIn('GUILDKIT_ADMIN_OCR', await script.text())
            self.assertNotIn('wasm', script.headers['Content-Security-Policy'])
            library = await client.get('/ocr/worker.min.js?v=5.1.1')
            self.assertEqual(library.status, 200)
            self.assertIn("'wasm-unsafe-eval'", library.headers['Content-Security-Policy'])
            self.assertIn("connect-src 'self' data:", library.headers['Content-Security-Policy'])
            self.assertIn('max-age', library.headers['Cache-Control'])
            self.assertEqual((await client.get('/ocr/other.js')).status, 404)
        finally:
            await client.close()
            await engine.close()


if __name__ == '__main__':
    unittest.main()
