import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from albion import Albion
from dashboard import Dashboard
from mass_admin import MassAdmin

BJ = timezone(timedelta(hours=8))


class Req:
    def __init__(self, body=None, query=None):
        self.body, self.query = body or {}, query or {}

    async def json(self):
        return self.body

    def get(self, key, default=None):
        return default


def body(response):
    return json.loads(response.text)


class VoiceDashboard(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def admin(msg):
            return False

        async def send(req):
            return {'msg_id': 'x'}

        self.dir = tempfile.TemporaryDirectory()
        self.e = Albion(None, admin, ':memory:', send=send)
        self.e.accounts.import_members([{'Id': 'one', 'Name': 'PlayerOne'}, {'Id': 'two', 'Name': 'PlayerTwo'}])
        with patch.dict('os.environ', {'GUILDKIT_PUBLIC_URL': ''}):
            self.d = Dashboard(SimpleNamespace(albion=self.e))
        self.d.mass = MassAdmin(Path(self.dir.name) / 'mass.sqlite3', initialize=True)
        day = datetime.now(BJ) + timedelta(days=3)
        self.day = day.strftime('%Y-%m-%d')
        self.activity = self.d.mass.publish(day.month, day.day, '21:30', 'builtin', 2, '北门')['id']
        self.d.mass.set_member(self.activity, 'one:0', 'PlayerOne')

        async def snapshot():
            return {'available': True, 'error': '', 'channels': [{'id': 'c1', 'name': 'CTA'}],
                    'users': [dict(kook_id='k1', name='PlayerOne', member='PlayerOne', channel='CTA', channel_id='c1'),
                              dict(kook_id='k2', name='PlayerTwo', member='PlayerTwo', channel='CTA', channel_id='c1'),
                              dict(kook_id='k3', name='路人', member='', channel='CTA', channel_id='c1')]}
        self.d.voice_snapshot = snapshot

    async def asyncTearDown(self):
        await self.e.close()
        self.d.mass.close()
        self.dir.cleanup()

    async def test_create_record_link_to_mass_export_and_delete(self):
        made = body(await self.d.voice_create(Req({'name': '周末 CTA', 'start': f'{self.day}T21:15', 'end': f'{self.day}T23:45'})))
        sid = made['id']
        start = datetime.strptime(f'{self.day}T21:15', '%Y-%m-%dT%H:%M').replace(tzinfo=BJ).timestamp()
        log = self.d.voice()
        for i in range(0, 151):                                              # 模拟 150 分钟，每分钟一次
            log.tick(await self.d.voice_snapshot_now() if i == 0 else {'available': True, 'users': (await self.d.voice_snapshot())['users']}, start + i * 60)
        overview = body(await self.d.voice_overview(Req()))
        self.assertTrue(overview['kook']['available'])
        self.assertEqual(overview['kook']['live'], 3)
        card = overview['sessions'][0]
        self.assertEqual((card['summary']['participants'], card['summary']['qualified']), (3, 3))
        detail = body(await self.d.voice_session(Req(query={'id': sid})))
        self.assertEqual(detail['context']['mass']['id'], self.activity)       # 开组前 15 分钟内的时段自动关联这场 MASS
        self.assertEqual(detail['context']['signups'], 1)
        gaps = detail['gaps']
        self.assertEqual([x['name'] for x in gaps['walk_in']], ['PlayerTwo'])  # PlayerTwo 没报名却在场
        self.assertEqual(gaps['signed_absent'], [])
        self.assertEqual(detail['guests'], ['路人'])
        csv_response = await self.d.voice_export(Req(query={'id': sid}))
        self.assertIn('PlayerOne', csv_response.text)
        self.assertIn('attachment', csv_response.headers['Content-Disposition'])
        await self.d.voice_delete(Req({'id': sid}))
        self.assertEqual(body(await self.d.voice_overview(Req()))['sessions'], [])

    async def test_settings_and_bad_input(self):
        saved = body(await self.d.voice_settings(Req({'threshold_pct': 60, 'channels': ['c1']})))
        self.assertEqual((saved['threshold_pct'], saved['channels']), (60, ['c1']))
        with self.assertRaises(ValueError):
            await self.d.voice_settings(Req({'interval': 1}))
        with self.assertRaises(ValueError):
            await self.d.voice_create(Req({'name': 'x', 'start': 'bad', 'end': 'bad'}))
        with self.assertRaises(ValueError):
            await self.d.voice_session(Req(query={'id': 'nope'}))

    async def test_runner_only_auto_starts_with_a_real_kook_connection(self):
        app = {}
        await self.d._voice_start(app)
        self.assertNotIn('voice_task', app)                                    # 测试/没有 KOOK 连接时不自动开
        self.d.voice_runner = True
        await self.d._voice_start(app)
        self.assertIn('voice_task', app)
        await self.d._voice_stop(app)


if __name__ == '__main__':
    unittest.main()
