import brand
from brand import T as _T
import copy
import json
import sqlite3
from types import SimpleNamespace
import unittest
from squads import Squads, own_players, ROLES, kd
from albion import AlbionError


class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = sqlite3.connect(':memory:')
        self.payload = {'albionId': 123, 'startedAt': '2026-11-12T00:00:00Z', 'players': [
            {'name': 'Captain', 'guildName': _T('⟦game⟧'), 'kills': 2, 'deaths': 0, 'killFame': 200, 'role': 'range'},
            {'name': 'Healer', 'guildName': _T('⟦game⟧'), 'kills': 0, 'deaths': 1, 'killFame': 10, 'role': 'healer'},
            {'name': 'Tank', 'guildName': _T('⟦game⟧'), 'kills': 1, 'deaths': 2, 'killFame': 50, 'role': 'tank'},
            {'name': 'Other', 'guildName': 'OtherGuild', 'kills': 99, 'deaths': 1, 'killFame': 999, 'role': 'melee'},
        ]}
        self.allowed = True
        self.replies, self.cards = [], []
        async def get(path, **kwargs):
            data = copy.deepcopy(self.payload)
            data['albionId'] = int(path.rsplit('/', 1)[1])
            return data
        async def admin(msg):
            return self.allowed
        async def post(channel, card):
            self.cards.append(card)
        async def reply(message):
            self.replies.append(message)
        self.squads = Squads(SimpleNamespace(db=self.db, source=SimpleNamespace(get=get), admin=admin, post=post))
        self.msg = SimpleNamespace(content='', extra={'guild_id': 'server'}, target_id='channel', reply=reply)

    async def asyncTearDown(self):
        self.db.close()

    async def command(self, command):
        self.msg.content = command
        await self.squads.handle(self.msg)

    async def test_separate_teams_and_team_kd(self):
        await self.command('/BS设置 123 | Captain | Healer')
        self.assertIn('共 2 人', self.replies[-1])
        await self.command(_T('/⟦guild⟧战报 123'))
        content = self.cards[-1]
        json.loads(content)
        self.assertIn('BS · Captain · 2 人', content)
        self.assertIn('KD 2.00', content)
        self.assertIn('主团 · 1 人', content)
        self.assertIn('KD 0.50', content)
        self.assertIn('治疗', content)
        self.assertNotIn('OtherGuild', content)

    async def test_admin_conflict_and_other_guild(self):
        self.allowed = False
        await self.command('/BS设置 123 | Captain | Healer')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM squads').fetchone()[0], 0)
        self.allowed = True
        await self.command('/BS设置 123 | Captain | Other')
        self.assertIn('不在本场', self.replies[-1])
        await self.command('/BS设置 123 | Captain | Healer')
        await self.command('/BS设置 123 | Tank | Healer')
        self.assertIn('另一支BS', self.replies[-1])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM squads').fetchone()[0], 2)

    async def test_battle_and_server_isolation_and_delete(self):
        await self.command('/BS设置 123 | Captain | Healer')
        await self.command(_T('/⟦guild⟧战报 124'))
        self.assertNotIn('BS · Captain', self.cards[-1])
        self.msg.extra['guild_id'] = 'other'
        await self.command(_T('/⟦guild⟧战报 123'))
        self.assertNotIn('BS · Captain', self.cards[-1])
        self.msg.extra['guild_id'] = 'server'
        await self.command('/BS删除 123 | Captain')
        await self.command(_T('/⟦guild⟧战报 123'))
        self.assertIn('主团 · 3 人', self.cards[-1])

    async def test_unknown_role_and_incomplete_statistics(self):
        self.payload['players'][0]['role'] = 'new-role'
        await self.command(_T('/⟦guild⟧战报 123'))
        self.assertIn('未知', self.cards[-1])
        self.assertIn('零死亡', kd(3, 0))
        del self.payload['players'][0]['kills']
        with self.assertRaises(AlbionError):
            own_players(self.payload)


if __name__ == '__main__':
    unittest.main()
