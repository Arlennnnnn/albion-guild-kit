import unittest
from types import SimpleNamespace
from albion import Albion
from discord_router import Router


class UnbindTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sent = []

        async def admin(msg):
            return False

        async def send(req):
            self.sent.append((req.route, req.params))
            return {'msg_id': 'm'}
        self.e = Albion(None, admin, ':memory:', send=send)
        self.db = self.e.db
        self.db.execute("INSERT INTO roster(id,name,active,kook,note) VALUES('P1','Alice',1,'111','')")
        self.db.execute("INSERT INTO roster(id,name,active,kook,discord,note) VALUES('P2','Bob',1,'','222222222222222222','')")
        self.db.commit()
        self.replies = []

    async def asyncTearDown(self):
        await self.e.close()

    def msg(self, text, user):
        async def reply(content):
            self.replies.append(content)
        return SimpleNamespace(content=text, author_id=user, target_id='chan', id='1', extra={'guild_id': 'guild'}, reply=reply)

    def kook_of(self, member):
        return self.db.execute('SELECT kook,COALESCE(discord,"") FROM roster WHERE id=?', (member,)).fetchone()

    async def test_requires_confirmation_then_clears_only_this_platform(self):
        self.assertTrue(await self.e.bindings.handle(self.msg('/解绑', '111'), self.e.send))
        self.assertIn('/解绑 确认', self.replies[-1])
        self.assertIn('Alice', self.replies[-1])
        self.assertEqual(self.kook_of('P1'), ('111', ''))                    # 还没确认，不能动
        self.assertTrue(await self.e.bindings.handle(self.msg('/解绑 确认', '111'), self.e.send))
        self.assertIn('已解除', self.replies[-1])
        self.assertEqual(self.kook_of('P1'), ('', ''))
        self.assertEqual(self.db.execute('SELECT name,platform FROM unbind_log').fetchall(), [('Alice', 'kook')])
        await self.e.bindings.handle(self.msg('/解绑', '111'), self.e.send)
        self.assertIn('还没有绑定', self.replies[-1])                       # 解绑后再发：提示没有绑定

    async def test_discord_user_only_clears_discord_and_mention_prefix_is_accepted(self):
        await self.e.bindings.handle(self.msg('(met)999(met) /解绑 确认', 'dc:222222222222222222'), self.e.send)
        self.assertIn('Discord', self.replies[-1])
        self.assertEqual(self.kook_of('P2'), ('', ''))
        self.assertEqual(self.kook_of('P1'), ('111', ''))                    # 别人的绑定不受影响

    async def test_unbound_account_and_wrong_confirmation_do_nothing(self):
        await self.e.bindings.handle(self.msg('/解绑 确认', '999'), self.e.send)
        self.assertIn('还没有绑定', self.replies[-1])
        await self.e.bindings.handle(self.msg('/解绑 好的', '111'), self.e.send)
        self.assertIn('/解绑 确认', self.replies[-1])
        self.assertEqual(self.kook_of('P1'), ('111', ''))

    async def test_member_can_rebind_after_unbinding_and_ledger_is_kept(self):
        before = self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0]
        await self.e.bindings.handle(self.msg('/解绑 确认', '111'), self.e.send)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0], before)
        self.assertIsNone(self.e.accounts.member_for_user('111'))
        self.assertEqual(self.db.execute('SELECT name FROM roster WHERE id="P1"').fetchone()[0], 'Alice')
        self.e.accounts.update('P1', '333', '')                               # 管理员或重新绑定审批通过后，可以绑到新账号
        self.assertEqual(self.e.accounts.member_for_user('333'), 'P1')

    async def test_discord_router_sends_unbind_and_gear_commands_to_the_engine(self):
        calls = []

        async def handle(msg):
            calls.append(msg.content)
            return True
        router = Router(SimpleNamespace(handle=handle), scope='guild')
        for text in ('/解绑', '/补装 2', '/我的补装', '/补装频道 状态'):
            self.assertTrue(await router.on_message(self.msg(text, 'dc:1')))
        self.assertEqual(calls, ['/解绑', '/补装 2', '/我的补装', '/补装频道 状态'])


if __name__ == '__main__':
    unittest.main()
