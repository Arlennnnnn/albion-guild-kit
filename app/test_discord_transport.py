import json
import unittest
from types import SimpleNamespace
from khl import api
from albion import Albion
from discord_message import from_event
from discord_transport import DMBlocked, DiscordTransport, UnsupportedRoute, card_to_payload, chunks, km_to_md


class FakeGateway:
    def __init__(self):
        self.calls = []
        self.dm_blocked = False
        self.counter = 0

    def _id(self):
        self.counter += 1
        return str(1000 + self.counter)

    async def send(self, channel_id, text=None, embeds=None, components=None, reply_to=None):
        self.calls.append(('send', channel_id, text, embeds, components, reply_to))
        return self._id()

    async def send_dm(self, user_id, text=None, embeds=None, components=None):
        if self.dm_blocked:
            raise DMBlocked()
        self.calls.append(('dm', user_id, text, embeds, components))
        return 'dm' + user_id, self._id()

    async def edit(self, channel_id, message_id, text=None, embeds=None, components=None):
        self.calls.append(('edit', channel_id, message_id, text, embeds, components))

    async def list_messages(self, channel_id, before=None, limit=50):
        self.calls.append(('list', channel_id, before, limit))
        return list(getattr(self, 'history', {}).get(str(channel_id), []))

    async def delete_later(self, channel_id, message_id, seconds):
        self.calls.append(('delete_later', channel_id, message_id, seconds))


class Markdown(unittest.TestCase):
    def test_kmarkdown_to_discord(self):
        self.assertEqual(km_to_md('(met)dc:123456789012345678(met) 你好 (chn)42(chn)'), '<@123456789012345678> 你好 <#42>')
        self.assertEqual(km_to_md('(met)999(met)'), '用户999')
        self.assertEqual(km_to_md('(font)**+1m**(font)[success] (ins)下划线(ins)'), '**+1m** __下划线__')
        self.assertEqual(km_to_md('(met)all(met)'), '@everyone')

    def test_long_text_is_split_without_losing_anything(self):
        text = '\n'.join('第%d行 ' % i + 'x' * 100 for i in range(60))
        parts = chunks(text)
        self.assertTrue(all(len(p) <= 1900 for p in parts))
        self.assertEqual('\n'.join(parts), text)
        self.assertEqual(len(chunks('y' * 4000)), 3)


class Cards(unittest.TestCase):
    def test_card_modules_become_embed_and_buttons(self):
        card = json.dumps([{'type': 'card', 'color': '#C75465', 'modules': [
            {'type': 'header', 'text': {'type': 'plain-text', 'content': '奖励申请'}},
            {'type': 'section', 'text': {'type': 'kmarkdown', 'content': '申请人：(met)dc:5(met)'}},
            {'type': 'container', 'elements': [{'type': 'image', 'src': 'http://a/1.png'}, {'type': 'image', 'src': 'http://a/2.png'}]},
            {'type': 'action-group', 'elements': [
                {'type': 'button', 'theme': 'success', 'click': 'return-val', 'value': 'jmreview:tok:yes', 'text': {'type': 'plain-text', 'content': '通过'}},
                {'type': 'button', 'theme': 'danger', 'click': 'return-val', 'value': 'jmreview:tok:no', 'text': {'type': 'plain-text', 'content': '拒绝'}}]},
            {'type': 'context', 'elements': [{'type': 'plain-text', 'content': '仅管理员可审批'}]}]}])
        payload = card_to_payload(card)
        first = payload['embeds'][0]
        self.assertEqual((first['title'], first['color']), ('奖励申请', 0xC75465))
        self.assertIn('<@5>', first['description'])
        self.assertEqual(first['footer']['text'], '仅管理员可审批')
        self.assertEqual(first['image']['url'], 'http://a/1.png')
        self.assertEqual(payload['embeds'][1]['image']['url'], 'http://a/2.png')       # 多张图 -> 多个 embed
        self.assertEqual([(b['custom_id'], b['style']) for b in payload['components'][0]], [('jmreview:tok:yes', 3), ('jmreview:tok:no', 4)])

    def test_limits_are_respected(self):
        card = [{'type': 'card', 'modules': [{'type': 'section', 'text': {'type': 'plain-text', 'content': 'z' * 9000}}]
                 + [{'type': 'action-group', 'elements': [{'type': 'button', 'value': 'v%d' % i, 'text': {'type': 'plain-text', 'content': 'b'}} for i in range(12)]}]}]
        payload = card_to_payload(card)
        self.assertLessEqual(len(payload['embeds'][0]['description']), 3800)
        self.assertEqual([len(r) for r in payload['components']], [5, 5, 2])


class Transport(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.gw = FakeGateway()
        self.t = DiscordTransport(self.gw)

    async def test_plain_and_card_messages(self):
        result = await self.t.exec_req(api.Message.create(type=1, target_id='55', content='你好 (met)dc:7(met)'))
        self.assertEqual(result, {'msg_id': '55:1001'})
        self.assertEqual(self.gw.calls[0][:3], ('send', '55', '你好 <@7>'))
        await self.t.exec_req(api.Message.create(type=10, target_id='55', content=json.dumps([{'type': 'card', 'modules': [{'type': 'header', 'text': {'type': 'plain-text', 'content': 'T'}}]}])))
        self.assertEqual(self.gw.calls[1][3][0]['title'], 'T')

    async def test_private_reply_goes_to_dm_then_falls_back_to_channel(self):
        await self.t.exec_req(api.Message.create(type=1, target_id='55', temp_target_id='dc:777', content='只有你能看'))
        self.assertEqual(self.gw.calls[-1][:3], ('dm', '777', '只有你能看'))
        self.gw.dm_blocked = True
        result = await self.t.exec_req(api.Message.create(type=1, target_id='55', temp_target_id='dc:777', content='只有你能看'))
        send, delete = self.gw.calls[-2], self.gw.calls[-1]
        self.assertEqual(send[:3], ('send', '55', '<@777> 只有你能看'))
        self.assertEqual(delete, ('delete_later', '55', '1002', 30))         # 频道里的私密回复几十秒后自动删除
        self.assertEqual(result['msg_id'], '55:1002')
        with self.assertRaises(UnsupportedRoute):                          # KOOK 用户没法在 Discord 里收到
            await self.t.exec_req(api.Message.create(type=1, target_id='55', temp_target_id='999', content='x'))

    async def test_update_uses_channel_and_message_from_msg_id(self):
        await self.t.exec_req(api.Message.update(msg_id='55:1001', content='新的内容'))
        self.assertEqual(self.gw.calls[-1][:4], ('edit', '55', '1001', '新的内容'))

    async def test_unknown_routes_are_reported_not_ignored(self):
        with self.assertRaises(UnsupportedRoute):
            await self.t.exec_req(api.Guild.view(guild_id='1'))


class MessageAdapter(unittest.IsolatedAsyncioTestCase):
    async def test_message_has_the_khl_shape_and_replies(self):
        gw = FakeGateway()
        msg = from_event(DiscordTransport(gw), {'content': '/绑定 player002', 'author_id': 42, 'channel_id': 9, 'guild_id': 3, 'message_id': 77, 'author_name': 'Sun',
                                                'attachments': [{'url': 'http://x/p.png'}], 'reference_id': 70, 'is_admin': True})
        self.assertEqual((msg.author_id, msg.target_id, msg.extra['guild_id'], msg.id), ('dc:42', '9', '3', '9:77'))
        self.assertEqual(msg.extra['attachments'][0]['url'], 'http://x/p.png')
        self.assertEqual(msg.extra['quote']['id'], '9:70')
        await msg.reply('已收到')
        self.assertEqual(gw.calls[0], ('send', '9', '已收到', None, None, '77'))


class EndToEnd(unittest.IsolatedAsyncioTestCase):
    async def test_existing_approval_card_logic_runs_over_discord(self):
        gw = FakeGateway()
        transport = DiscordTransport(gw)

        async def admin(msg):
            return True
        engine = Albion(None, admin, ':memory:', send=transport.exec_req)
        row = {'id': 'b1', 'status': 'pending', 'user': 'dc:123456789012345678', 'name': 'player002'}
        content = engine.approvals.card('binding', row, 'tok')                       # 现有的 KOOK 审批卡片，原样交给 Discord 传输层
        await engine.send(api.Message.create(type=10, target_id='900', content=content))
        sent = [c for c in gw.calls if c[0] == 'send']
        self.assertEqual(len(sent), 1)
        embed = sent[0][3][0]
        self.assertEqual(embed['title'], '绑定申请')
        self.assertIn('<@123456789012345678>', embed['description'])           # (met)dc:...(met) 变成 Discord 提及
        ids = [b['custom_id'] for b in sent[0][4][0]]
        self.assertTrue(all(i.startswith('jmreview:') for i in ids))
        await engine.close()


class Identity(unittest.TestCase):
    def setUp(self):
        import sqlite3
        from admin_store import AdminStore
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.store.import_members([{'Id': 'p', 'Name': 'player002'}, {'Id': 'q', 'Name': 'other'}])

    def test_a_member_binds_one_platform_not_both(self):
        self.store.update('p', '111', '')
        self.assertEqual(self.store.member_for_user('111'), 'p')
        self.assertEqual(self.store.user_ids('p'), [('kook', '111')])
        with self.assertRaises(ValueError):                                           # 已绑 KOOK，不能再绑 Discord
            self.store.update('p', '111', '', discord='123456789012345678')
        self.store.update('q', '', '', discord='123456789012345678')
        self.assertEqual(self.store.member_for_user('dc:123456789012345678'), 'q')
        self.assertEqual(self.store.user_ids('q'), [('discord', '123456789012345678')])
        with self.assertRaises(ValueError):                                           # 已绑 Discord，不能再绑 KOOK
            self.store.update('q', '222', '')
        self.assertIsNone(self.store.member_for_user('dc:999999999999999999'))
        self.assertIsNone(self.store.member_for_user(''))
        self.assertEqual({r['name']: r['discord'] for r in self.store.roster()}['other'], '123456789012345678')

    def test_ids_do_not_collide_across_platforms_and_are_unique(self):
        self.store.update('p', '123456789012345678', '')                              # 同样的数字当 KOOK ID
        self.store.update('q', '', '', discord='123456789012345678')                   # 当 Discord ID
        self.assertEqual(self.store.member_for_user('123456789012345678'), 'p')
        self.assertEqual(self.store.member_for_user('dc:123456789012345678'), 'q')
        with self.assertRaises(ValueError):
            self.store.update('p', '123456789012345678', '', discord='123456789012345678')
        with self.assertRaises(ValueError):
            self.store.update('p', '123456789012345678', '', discord='abc')

    def test_update_without_discord_keeps_it_and_empty_string_unbinds_to_switch_platform(self):
        self.store.update('p', '', '', discord='123456789012345678')
        self.store.update('p', '', '备注')                                              # 只改备注：Discord 绑定保持
        self.assertEqual(self.store.member_for_user('dc:123456789012345678'), 'p')
        self.store.update('p', '', '备注', discord='')                                  # 先解除
        self.assertIsNone(self.store.member_for_user('dc:123456789012345678'))
        self.store.update('p', '222', '备注')                                           # 再换成 KOOK
        self.assertEqual(self.store.user_ids('p'), [('kook', '222')])

if __name__ == '__main__':
    unittest.main()
