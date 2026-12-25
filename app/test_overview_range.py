"""首页战报统计范围：默认全部历史可切近30天；其它值拒绝。"""
import json,unittest
from types import SimpleNamespace
from aiohttp.test_utils import make_mocked_request
from dashboard import Dashboard

class OverviewRangeTests(unittest.IsolatedAsyncioTestCase):
    async def call(self,query):
        calls=[]
        history=SimpleNamespace(overview=lambda start=None:calls.append(start) or {'members':[]})
        me=SimpleNamespace(albion=SimpleNamespace(history=history,attendance=SimpleNamespace(summary=lambda:{})))
        response=await Dashboard.overview(me,make_mocked_request('GET','/api/overview'+query))
        return calls,json.loads(response.body)

    async def test_all_reads_from_beginning(self):
        calls,body=await self.call('?range=all')
        self.assertEqual(calls,[0]);self.assertEqual(body['range'],'all')

    async def test_default_stays_thirty_days(self):
        calls,body=await self.call('')
        self.assertEqual(calls,[None]);self.assertEqual(body['range'],'30')

    async def test_bad_range_rejected(self):
        with self.assertRaises(ValueError):await self.call('?range=999')

if __name__=='__main__':unittest.main()
