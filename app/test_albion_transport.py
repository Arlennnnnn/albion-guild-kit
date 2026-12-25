import brand
from brand import T as _T
import time
import unittest
from unittest.mock import Mock
from albion import AlbionAPI, AlbionError


class Response:
    def __init__(self, status):
        self.status = status
        self.headers = {'Retry-After': '180'}

    async def __aenter__(self): return self
    async def __aexit__(self, *args): pass


class Transport(unittest.IsolatedAsyncioTestCase):
    async def test_bb_fallback_cached_and_reused(self):
        a = AlbionAPI()
        a.session = Mock()
        a.session.get.return_value = Response(403)
        a._standard_get = Mock(return_value=[{'albionId': 123}])
        first = await a.get('/bb/battles', {'search': _T('⟦game⟧')})
        self.assertTrue(a.bb_standard)
        self.assertEqual(first, await a.get('/bb/battles', {'search': _T('⟦game⟧')}))
        a.last_request = 0
        await a.get('/bb/battles/123')
        self.assertEqual(a.session.get.call_count, 1)
        self.assertEqual(a._standard_get.call_count, 2)

    async def test_rate_limit_never_bypassed(self):
        a = AlbionAPI()
        a.session = Mock()
        a.session.get.return_value = Response(429)
        a._standard_get = Mock()
        with self.assertRaises(AlbionError): await a.get('/bb/battles')
        a._standard_get.assert_not_called()
        self.assertGreater(a.blocked_until, time.monotonic() + 170)
        with self.assertRaises(AlbionError): await a.get('/bb/battles/1')
        self.assertEqual(a.session.get.call_count, 1)

    async def test_official_403_not_retried(self):
        a = AlbionAPI()
        a.session = Mock()
        a.session.get.return_value = Response(403)
        a._standard_get = Mock()
        with self.assertRaises(AlbionError): await a.get('/battles')
        a._standard_get.assert_not_called()

    async def test_failed_fallback_stays_retryable(self):
        a = AlbionAPI()
        a.session = Mock()
        a.session.get.return_value = Response(403)
        a._standard_get = Mock(side_effect=AlbionError('unavailable'))
        with self.assertRaises(AlbionError): await a.get('/bb/battles')
        self.assertFalse(a.bb_standard)
        self.assertEqual(a.cache, {})


class SlowJson:
    """模拟官方接口：每次响应 0.2 秒，记录同时在请求的最大个数。"""
    def __init__(self, box):
        self.box = box
        self.status = 200
        self.headers = {}

    async def __aenter__(self):
        import asyncio
        self.box['now'] += 1
        self.box['peak'] = max(self.box['peak'], self.box['now'])
        await asyncio.sleep(0.2)
        return self

    async def __aexit__(self, *args):
        self.box['now'] -= 1

    async def json(self, content_type=None):
        return {'ok': True}


class Parallel(unittest.IsolatedAsyncioTestCase):

    async def test_runs_up_to_four_at_once_and_merges_same_request(self):
        import asyncio
        a = AlbionAPI()
        a.GAP = 0.01
        box = {'now': 0, 'peak': 0}
        a.session = Mock()
        a.session.get.side_effect = lambda *x, **k: SlowJson(box)
        start = time.monotonic()
        await asyncio.gather(*[a.get('/players/p%d/deaths' % i, ttl=0) for i in range(8)])
        self.assertEqual(box['peak'], 4)
        self.assertLess(time.monotonic() - start, 1.2)            # 原来排成一队要 8 秒以上
        calls = a.session.get.call_count
        await asyncio.gather(*[a.get('/players/same/deaths', ttl=0) for _ in range(5)])
        self.assertEqual(a.session.get.call_count, calls + 1)     # 同一个人同时刷新 5 次只查 1 次

    async def test_after_rate_limit_falls_back_to_slow(self):
        a = AlbionAPI()
        a.session = Mock()
        a.session.get.return_value = Response(429)
        with self.assertRaises(AlbionError):
            await a.get('/players/x/deaths')
        self.assertGreater(a.slow_until, a.blocked_until + 500)
