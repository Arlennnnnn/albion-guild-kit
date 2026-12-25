import brand
from brand import T as _T
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from albion import Albion, AlbionAPI, AlbionError, battle_card

GID = 'ExampleGuildId00000000'
PID = 'icCNWZNBR_O8E9teKfJcAg'


class Source:
    def __init__(self):
        self.rows = []
        self.fail = False
    async def resolve(self, name, kind):
        return {'Id': GID if kind == 'guilds' else PID, 'Name': name}
    async def get(self, path, params=None, ttl=60):
        if '/members' in path:
            return [{'Name': 'member' + str(i)} for i in range(25)]
        if path.endswith(('/kills', '/deaths')):
            return []
        if path.startswith('/players'):
            return {'Name': 'player001', 'GuildName': _T('⟦game⟧'), 'KillFame': 123, 'DeathFame': 100,
                    'LifetimeStatistics': {'PvE': {'Total': 99}, 'Gathering': {'All': {'Total': 5}}}}
        return {'MemberCount': 96, 'killFame': 100, 'DeathFame': 50}
    async def battles(self, guild_id, offset=0, limit=50):
        if self.fail:
            raise AlbionError('temporary failure')
        return self.rows[offset:offset+limit]
    async def close(self):
        pass


def battle(identifier, start=None):
    start = start or time.time() - 600
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
    return {'id': identifier, 'startTime': iso(start), 'endTime': iso(time.time()-180),
            'totalKills': 3, 'guilds': {GID: {'kills': 2, 'deaths': 1, 'killFame': 100}},
            'players': {'x': {'guildId': GID}, 'y': {'guildId': 'other'}}}


class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_accounts_are_private_and_require_binding(self):
        self.msg.author_id='123'
        self.msg.content='/我的账本'
        await self.engine.handle(self.msg)
        self.assertEqual(self.messages,[])
        self.engine.accounts.import_members([{'Id':PID,'Name':'player001'}])
        self.engine.accounts.update(PID,'123','')
        self.engine.accounts.entry(PID,'coin',120000000,'测试','管理员','one')
        await self.engine.handle(self.msg)
        self.assertEqual(self.messages[-1]['temp_target_id'],'123')
        self.assertIn('120',self.messages[-1]['content'])
        self.allowed=False
        self.msg.content='/成员账本 player001'
        before=len(self.messages)
        await self.engine.handle(self.msg)
        self.assertEqual(len(self.messages),before)

    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.source = Source()
        self.messages = []
        self.replies = []
        self.allowed = True
        self.fail_send = False
        async def admin(msg):
            return self.allowed
        async def send(req):
            if self.fail_send:
                raise OSError('network')
            self.messages.append(req.params['json'])
            return {'msg_id': 'sent'}
        self.engine = Albion(None, admin, Path(self.temp.name)/'test.sqlite3', self.source, send)
        async def reply(content):
            self.replies.append(content)
        self.msg = SimpleNamespace(content='', target_id='channel', extra={'guild_id': 'server'}, reply=reply)

    async def asyncTearDown(self):
        await self.engine.close()
        self.temp.cleanup()

    async def test_queries_and_member_pagination(self):
        for command in ['/玩家 player001', _T('/公会 ⟦game⟧'), '/个人战报 player001', _T('/公会成员 ⟦game⟧ | 2')]:
            self.msg.content = command
            self.assertTrue(await self.engine.handle(self.msg))
        self.assertEqual(len(self.messages), 4)
        for message in self.messages:
            self.assertEqual(message['type'], 10)
            json.loads(message['content'])
        self.assertIn('第 2/2 页', self.messages[-1]['content'])

    async def test_admin_required_and_no_historical_spam(self):
        self.msg.content = _T('/战报开启 ⟦game⟧')
        self.allowed = False
        await self.engine.handle(self.msg)
        self.assertEqual(self.engine.db.execute('SELECT COUNT(*) FROM subscriptions').fetchone()[0], 0)
        self.allowed = True
        self.source.rows = [battle(1)]
        await self.engine.handle(self.msg)
        await self.engine.poll()
        self.assertEqual(self.messages, [])
        self.assertEqual(self.engine.db.execute('SELECT COUNT(*) FROM delivered').fetchone()[0], 1)

    async def test_send_retry_restart_dedup_and_disable(self):
        self.msg.content = _T('/战报开启 ⟦game⟧')
        await self.engine.handle(self.msg)
        self.engine.db.execute('UPDATE subscriptions SET enabled_at=?', (time.time()-1000,))
        self.engine.db.commit()
        self.source.rows = [battle(5)]
        self.fail_send = True
        await self.engine.poll()
        self.assertEqual(self.engine.db.execute('SELECT COUNT(*) FROM delivered').fetchone()[0], 0)
        self.fail_send = False
        await self.engine.poll()
        await self.engine.poll()
        self.assertEqual(len(self.messages), 1)
        # 重新打开同一数据库，保留去重记录和订阅。
        path = Path(self.temp.name)/'test.sqlite3'
        await self.engine.close()
        self.engine = Albion(None, self.engine.admin, path, self.source,
                             lambda req: self._send_again(req))
        await self.engine.poll()
        self.assertEqual(len(self.messages), 1)
        self.msg.content = '/战报关闭'
        await self.engine.handle(self.msg)
        self.assertEqual(self.engine.db.execute('SELECT COUNT(*) FROM subscriptions').fetchone()[0], 0)

    async def _send_again(self, req):
        self.messages.append(req.params['json'])
        return {'msg_id': 'sent-again'}

    async def test_incomplete_battle_waits_and_wrong_guild_ignored(self):
        self.msg.content = _T('/战报开启 ⟦game⟧')
        await self.engine.handle(self.msg)
        self.engine.db.execute('UPDATE subscriptions SET enabled_at=?', (time.time()-1000,))
        self.engine.db.commit()
        row = battle(8)
        row['endTime'] = None
        other = battle(9)
        other['guilds'] = {'unrelated': {}}
        self.source.rows = [row, other]
        await self.engine.poll()
        self.assertEqual(self.messages, [])

    async def test_exact_search_does_not_pick_first_partial_match(self):
        source = AlbionAPI()
        async def get(path, params=None, ttl=60):
            return {'players': [{'Id': PID, 'Name': 'diaoyu123'}, {'Id': PID, 'Name': 'player001'}]}
        source.get = get
        self.assertEqual((await source.resolve('Player001', 'players'))['Name'], 'player001')
        with self.assertRaises(AlbionError):
            await source.resolve('diaoyu', 'players')


if __name__ == '__main__':
    unittest.main()
