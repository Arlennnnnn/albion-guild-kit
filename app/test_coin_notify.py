import json
import time
import unittest
from types import SimpleNamespace
from albion import Albion


class CoinNotifyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sent = []
        self.fail = False

        async def admin(msg):
            return True

        async def send(req):
            if self.fail:
                raise RuntimeError('boom')
            self.sent.append(req.params.get('json', {}))
            return {'msg_id': 'x'}
        self.engine = Albion(None, admin, ':memory:', send=send)
        self.engine.accounts.import_members([{'Id': 'p', 'Name': 'player002'}, {'Id': 'q', 'Name': 'nobind'}])
        self.engine.accounts.update('p', '111', '')
        self.n = self.engine.coin_notify
        with self.engine.db:
            self.engine.db.execute('INSERT OR REPLACE INTO notice_channels VALUES(?,?,?)', ('kook', 'g', 'chan'))

    async def asyncTearDown(self):
        await self.engine.close()

    def credit(self, member, amount, reason='测试入账', rid=None):
        return self.engine.accounts.entry(member, 'coin', amount, reason, 'tester', rid or 'req-%s-%s-%s' % (member, amount, time.time()))

    async def test_manual_entry_sends_private_card_to_bound_member(self):
        self.credit('p', 1500000, '活动奖励')
        await self.n.tick()
        self.assertEqual(len(self.sent), 1)
        body = self.sent[0]
        self.assertEqual((body['target_id'], body['temp_target_id'], body['type']), ('chan', '111', 10))       # 频道内、只有本人可见的卡片
        text = body['content']
        self.assertIn('+1.5m', text)
        self.assertIn('活动奖励', text)
        self.assertIn('当前余额：1.5m', text)
        json.loads(text)

    async def test_deduction_reversal_and_balance_after_each_change(self):
        first = self.credit('p', 2000000, '先入账')
        self.credit('p', -500000, '扣款')
        self.engine.accounts.reverse(first, 'tester')
        await self.n.tick()
        contents = [s['content'] for s in self.sent]
        self.assertEqual(len(contents), 3)
        self.assertIn('-0.5m', contents[1])
        self.assertIn('当前余额：1.5m', contents[1])
        self.assertIn('-2m', contents[2])                       # 冲正也是一次余额变动
        self.assertIn('当前余额：-0.5m', contents[2])

    async def test_unbound_member_is_skipped_and_not_retried(self):
        self.credit('q', 1000000)
        await self.n.tick()
        self.assertEqual(self.sent, [])
        self.assertEqual(self.engine.db.execute('SELECT kook_status FROM coin_notices').fetchone()[0], 'unbound')

    async def test_no_channel_keeps_pending_until_set_then_expires(self):
        with self.engine.db:
            self.engine.db.execute('DELETE FROM notice_channels')
        self.credit('p', 1000000)
        await self.n.tick()
        self.assertEqual(self.sent, [])
        with self.engine.db:
            self.engine.db.execute('INSERT INTO notice_channels VALUES(?,?,?)', ('kook', 'g', 'chan'))
        await self.n.tick(now=time.time() + 7 * 3600)          # 太久之前的变动不再补发
        self.assertEqual(self.sent, [])
        self.assertEqual(self.engine.db.execute('SELECT kook_status FROM coin_notices').fetchone()[0], 'expired')

    async def test_send_failure_retries_then_gives_up(self):
        self.credit('p', 1000000)
        self.fail = True
        for _ in range(3):
            await self.n.tick()
        self.assertEqual(self.engine.db.execute('SELECT kook_status,kook_tries FROM coin_notices').fetchone(), ('failed', 3))
        self.fail = False
        await self.n.tick()
        self.assertEqual(self.sent, [])

    async def test_only_coin_journal_and_new_rows_are_notified(self):
        self.credit('p', 1000000)
        await self.n.tick()
        await self.n.tick()                                    # 不会重复发送
        self.assertEqual(len(self.sent), 1)

    async def test_channel_command_admin_only(self):
        replies = []

        async def reply(text):
            replies.append(text)
        msg = SimpleNamespace(content='/通知频道', target_id='chan2', author_id='9', extra={'guild_id': 'g'}, reply=reply)
        self.assertTrue(await self.n.handle(msg))
        self.assertEqual(self.engine.db.execute('SELECT channel FROM notice_channels WHERE platform="kook" AND guild="g"').fetchone()[0], 'chan2')
        msg.content = '/通知频道 关闭'
        self.assertTrue(await self.n.handle(msg))
        self.assertIsNone(self.engine.db.execute('SELECT channel FROM notice_channels WHERE platform="kook" AND guild="g"').fetchone())
        self.assertFalse(await self.n.handle(SimpleNamespace(content='/别的命令', target_id='c', author_id='9', extra={'guild_id': 'g'}, reply=reply)))


if __name__ == '__main__':
    unittest.main()
