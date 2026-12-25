import brand
from brand import T as _T
import asyncio
from datetime import datetime
import tempfile
from pathlib import Path
import unittest
import time
import json
from types import SimpleNamespace
from giveaway import BEIJING, Giveaways, Store, eligible_users, parse_spec, giveaway_card, result_card


class Rules(unittest.TestCase):
    def test_schedule(self):
        now = datetime(2026, 11, 12, 12, 0, tzinfo=BEIJING)
        self.assertEqual(parse_spec('奶茶 | 2 | 5分钟', now)[2], now.timestamp() + 300)
        self.assertEqual(parse_spec('礼包 | 1 | 2026-11-13 20:00', now)[2], datetime(2026, 11, 13, 20, tzinfo=BEIJING).timestamp())
        for spec in ('奶茶|0|5分钟', '奶茶|51|5分钟', '奶茶|1|0秒', '奶茶|1|2026-11-11 20:00'):
            with self.assertRaises(ValueError):
                parse_spec(spec, now)

    def test_eligibility(self):
        users = [{'id': '1', 'reaction_time': 999}, {'id': '1', 'reaction_time': 999},
                 {'id': '2', 'reaction_time': 1001}, {'id': '3', 'reaction_time': 900, 'bot': True}]
        self.assertEqual(eligible_users(users, 1), ['1'])
        with self.assertRaises(ValueError):
            eligible_users([{'id': '1'}], 1)


class Flow(unittest.IsolatedAsyncioTestCase):
    async def test_card_refresh_preserves_reaction_message_and_finishes(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            async def request(req):
                calls.append(req)
                if req.route == 'asset/create':
                    self.fail('原生卡片不应上传图片')
                if req.route == 'message/view':
                    return {'reactions': []}
                if req.route == 'message/create':
                    self.assertEqual(req.params['json']['type'], 10)
                    json.loads(req.params['json']['content'])
                    return {'msg_id': 'result'}
                return {}
            engine = Giveaways(None, Path(directory) / 'test.sqlite3', request)
            item = {'id': 'card', 'state': 'open', 'deadline': time.time() + 120, 'message': 'original',
                    'channel': '11', 'prize': '奖品 (met)all(met)', 'count': 2, 'reaction_mode': 'any', 'format': 'card-v5',
                    'banner_url': 'https://img.kookapp.cn/old-banner.png'}
            engine.store.put(item)
            await engine.tick()
            self.assertEqual([r.route for r in calls], ['message/update'])
            self.assertEqual(calls[0].params['json']['msg_id'], 'original')
            cards = json.loads(calls[0].params['json']['content'])
            self.assertEqual(len(cards), 1)
            self.assertEqual(cards[0]['color'], '#E5484D')
            self.assertEqual(cards[0]['modules'][1]['text']['cols'], 3)
            self.assertEqual(len(cards[0]['modules'][1]['text']['fields']), 3)
            self.assertNotIn('old-banner', json.dumps(cards))
            self.assertFalse(any(m['type'] in ('container', 'image-group') for m in cards[0]['modules']))
            timer = next(m for c in cards for m in c['modules'] if m['type'] == 'countdown')
            self.assertEqual(timer['endTime'], int(item['deadline'] * 1000))
            self.assertEqual(timer['mode'], 'hour')
            self.assertEqual(engine.store.all()[0]['format'], 'card-v6')
            self.assertNotIn('banner_url', engine.store.all()[0])
            # 多次扫描都不再更新消息；读秒由 KOOK 本地完成。
            await engine.tick()
            self.assertEqual(len(calls), 1)
            item = engine.store.all()[0]
            item['deadline'] = 1
            engine.store.put(item)
            await engine.tick()
            self.assertEqual(engine.store.all()[0]['state'], 'done')
            self.assertIn('已开奖', calls[-1].params['json']['content'])
            self.assertNotIn('countdown', calls[-1].params['json']['content'])
            engine.store.db.close()

    async def test_expired_and_cancelled_cards_have_no_live_timer(self):
        item = {'id': 'test', 'prize': '礼物', 'deadline': 100, 'count': 2}
        for state in ('open', 'done', 'cancelled'):
            cards = json.loads(giveaway_card(item, now=101, state=state))
            self.assertFalse(any(m['type'] == 'countdown' for c in cards for m in c['modules']))
        cards = json.loads(giveaway_card(item, now=50))
        self.assertTrue(any(m['type'] == 'countdown' for c in cards for m in c['modules']))

    async def test_result_card_mentions_fifty_winners(self):
        item = {'id': 'test', 'prize': '礼包', 'count': 50, 'candidates': list(map(str, range(1, 51))),
                'winners': list(map(str, range(1, 51)))}
        modules = [m for c in json.loads(result_card(item)) for m in c['modules']]
        mention_text = '\n'.join(m.get('text', {}).get('content', '') for m in modules
                                 if m.get('text', {}).get('type') == 'kmarkdown')
        for uid in item['winners']:
            self.assertIn(f'(met){uid}(met)', mention_text)
        item['winners'] = []
        item['candidates'] = []
        self.assertIn('没有有效参与者', result_card(item))

    async def test_any_emoji_reminder_dedup_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as directory:
            sent = []
            reactions = [{'emoji': {'id': '😀'}}, {'emoji': {'id': 'custom/123'}}]
            users = {'😀': [{'id': '1', 'reaction_time': 500}],
                     'custom/123': [{'id': '1', 'reaction_time': 600}, {'id': '2', 'bot': True}]}
            async def request(req):
                if req.route == 'message/view':
                    return {'reactions': reactions}
                if req.route == 'message/reaction-list':
                    return users[req.params['params']['emoji']]
                if req.route == 'message/create':
                    sent.append(req.params['json'])
                    return {'msg_id': 'notice'}
                raise AssertionError(req.route)
            engine = Giveaways(None, Path(directory) / 'test.sqlite3', request)
            item = {'id': 'test', 'state': 'open', 'deadline': time.time() + 60,
                    'message': '22', 'channel': '11', 'prize': '奶茶'}
            engine.store.put(item)
            self.assertEqual(await engine.participants(item), ['1'])
            event = SimpleNamespace(body={'msg_id': '22', 'channel_id': '11', 'user_id': '1'})
            await engine.reaction_added(event)
            await engine.reaction_added(event)
            self.assertEqual(len(sent), 1)
            self.assertEqual(sent[0]['temp_target_id'], '1')
            self.assertEqual(sent[0]['content'], _T('成功参与抽奖，看看谁会得到⟦bot⟧的奖励呢！'))
            users['😀'] = []
            self.assertEqual(await engine.participants(item), ['1'])
            users['custom/123'] = []
            self.assertEqual(await engine.participants(item), [])
            event.body['user_id'] = '3'
            await engine.reaction_added(event)
            # 报名提示不再为了核对而重读整条消息的表情名单（人多时很慢）：点击事件一到就发提示；
            # 真正的参与资格仍在开奖时按实际表情名单核对（上面 participants 的断言），所以这里即使名单里已经没有这个人，也会收到提示。
            self.assertEqual(len(sent), 2)
            # 截止后不发送成功报名提示。
            item['deadline'] = 1
            engine.store.put(item)
            users['😀'] = [{'id': '3', 'reaction_time': 500}]
            await engine.reaction_added(event)
            self.assertEqual(len(sent), 2)                      # 截止之后点的：不再发提示
            engine.store.db.close()

    async def test_one_emoji_fetch_failure_does_not_use_partial_pool(self):
        with tempfile.TemporaryDirectory() as directory:
            async def request(req):
                if req.route == 'message/view':
                    return {'reactions': [{'emoji': {'id': 'a'}}, {'emoji': {'id': 'b'}}]}
                if req.route == 'message/reaction-list' and req.params['params']['emoji'] == 'a':
                    return [{'id': '1', 'reaction_time': 500}]
                raise OSError('incomplete list')
            engine = Giveaways(None, Path(directory) / 'test.sqlite3', request)
            engine.store.put({'id': 'test', 'state': 'open', 'deadline': 1, 'message': '22'})
            await engine.tick()
            self.assertEqual(engine.store.all()[0]['state'], 'open')
            self.assertNotIn('winners', engine.store.all()[0])
            engine.store.db.close()

    async def test_restart_notification_failure_and_no_reroll(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.sqlite3'
            sent = []
            fail = True
            async def request(req):
                nonlocal fail
                if req.route == 'message/view':
                    return {'reactions': [{'emoji': {'id': '😀'}}, {'emoji': {'id': 'custom/123'}}]}
                if req.route == 'message/reaction-list':
                    return [{'id': str(i), 'reaction_time': 500} for i in range(1, 5)] + [{'id': '99', 'reaction_time': 2000}]
                if req.route == 'message/create':
                    if fail:
                        raise OSError('network unavailable')
                    sent.append(req.params['json']['content'])
                    return {'msg_id': 'result-1'}
                return {}
            engine = Giveaways(None, path, request)
            engine.store.put({'id': 'abcd', 'prize': '奶茶', 'count': 2, 'deadline': 1,
                              'state': 'open', 'channel': '11', 'message': '22', 'seeded': True})
            await engine.tick()
            saved = engine.store.all()[0]
            self.assertEqual(saved['state'], 'selected')
            self.assertEqual(len(set(saved['winners'])), 2)
            self.assertEqual(saved['candidates'], ['1', '2', '3', '4'])
            engine.store.db.close()
            engine = Giveaways(None, path, request)
            fail = False
            await engine.tick()
            await engine.tick()
            self.assertEqual(engine.store.all()[0]['winners'], saved['winners'])
            self.assertEqual(engine.store.all()[0]['state'], 'done')
            self.assertEqual(len(sent), 1)
            for uid in saved['winners']:
                self.assertIn(f'(met){uid}(met)', sent[0])
            engine.store.db.close()

    async def test_read_failure_does_not_draw(self):
        with tempfile.TemporaryDirectory() as directory:
            async def request(req):
                raise OSError('no network')
            engine = Giveaways(None, Path(directory) / 'test.sqlite3', request)
            engine.store.put({'id': 'abcd', 'state': 'open', 'deadline': 1, 'message': '22'})
            await engine.tick()
            self.assertEqual(engine.store.all()[0]['state'], 'open')
            engine.store.db.close()

    async def test_unreadable_custom_reaction_preserves_all_readable_and_does_not_draw(self):
        with tempfile.TemporaryDirectory() as directory:
            calls=[]
            class MissingEmoji(Exception):err_code=40000
            async def request(req):
                calls.append(req.route)
                if req.route=='message/view':return {'reactions':[{'emoji':{'id':'bad/custom'},'count':3},{'emoji':{'id':'😀'},'count':2}]}
                if req.route=='message/reaction-list':
                    if req.params['params']['emoji']=='bad/custom':raise MissingEmoji()
                    return [{'id':'1','reaction_time':500},{'id':'2','reaction_time':700}]
                self.fail('Cannot draw or announce with an incomplete list')
            engine=Giveaways(None,Path(directory)/'test.sqlite3',request)
            engine.store.put({'id':'blocked','state':'open','deadline':1,'message':'22','channel':'11','count':1})
            await engine.tick();saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'open');self.assertNotIn('winners',saved)
            self.assertEqual(saved['readable_candidates'],['1','2'])
            self.assertEqual(saved['blocked_reactions'][0]['count'],3)
            self.assertEqual(saved['last_error']['code'],40000)
            total=len(calls);await engine.tick();self.assertEqual(len(calls),total)
            engine.store.db.close()


class ForcedDraw(unittest.IsolatedAsyncioTestCase):
    """Administrator draw for a giveaway stuck on an unreadable custom reaction."""
    class MissingEmoji(Exception):err_code=40000

    def build(self,directory,*,blocked=True,deadline=1,coin=0,fail_read=False,fail_result=False):
        self.sent=[];self.credits=[];self.replies=[]
        outer=self
        async def request(req):
            if req.route=='guild/view':return {'master_id':'9'}
            if req.route=='message/view':
                if fail_read:raise OSError('no network')
                reactions=[{'emoji':{'id':'😀'},'count':3}]
                if blocked:reactions.append({'emoji':{'id':'bad/custom'},'count':3})
                return {'reactions':reactions}
            if req.route=='message/reaction-list':
                if req.params['params']['emoji']=='bad/custom':raise outer.MissingEmoji()
                return [{'id':str(i),'reaction_time':500} for i in range(1,4)]
            if req.route=='message/create':
                if fail_result:raise OSError('send failed')
                outer.sent.append(req.params['json']['content']);return {'msg_id':'result'}
            return {}
        engine=Giveaways(None,Path(directory)/'test.sqlite3',request)
        class Accounts:
            def credit(self_inner,key,user,amount,note):outer.credits.append((key,user,amount))
        engine.reward_accounts=Accounts()
        item={'id':'stuck','state':'open','deadline':deadline,'message':'22','channel':'11','count':2,'coin_amount':coin,'guild':'g','prize':'奖品'}
        engine.store.put(item)
        return engine

    def message(self,text,author='9'):
        async def reply(content):self.replies.append(content)
        return SimpleNamespace(content=text,target_id='11',author_id=author,extra={'guild_id':'g'},reply=reply)

    def code(self):
        return [r for r in self.replies if '/确认强制开奖 stuck ' in r][-1].split('/确认强制开奖 stuck ')[1].strip()

    async def test_preview_draws_nothing_and_confirm_draws_once_from_readable_list_only(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,coin=5000000)
            await engine.handle(self.message('/强制开奖 stuck'))
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'open');self.assertNotIn('winners',saved)
            self.assertIn('可核实的参与者 3 人',self.replies[-1]);self.assertIn('读不出',self.replies[-1])
            self.assertIn('共登记 10m',self.replies[-1]);self.assertIn('不能重抽',self.replies[-1])
            self.assertEqual(self.sent,[]);self.assertEqual(self.credits,[])
            code=self.code()
            await engine.handle(self.message(f'/确认强制开奖 stuck {code}'))
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'done')
            self.assertEqual(len(saved['winners']),2);self.assertTrue(set(saved['winners'])<=set(saved['candidates']))
            self.assertEqual(saved['candidates'],['1','2','3'])
            self.assertEqual(saved['forced']['by'],'9');self.assertEqual(saved['forced']['blocked'][0]['count'],3)
            self.assertEqual(len(self.sent),1);self.assertIn('无法读取',self.sent[0])
            self.assertEqual(sorted(c[1] for c in self.credits),sorted(saved['winners']))
            self.assertTrue(all(c[0].startswith('giveaway-stuck-') and c[2]==5000000 for c in self.credits))
            winners=list(saved['winners'])
            # 再确认一次不会重抽、不会重复入账。
            await engine.handle(self.message(f'/确认强制开奖 stuck {code}'))
            self.assertEqual(engine.store.all()[0]['winners'],winners)
            self.assertEqual(len(self.credits),2);self.assertEqual(len(self.sent),1)
            engine.store.db.close()

    async def test_confirm_needs_same_admin_right_code_and_time(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory)
            await engine.handle(self.message('/强制开奖 stuck'));code=self.code()
            await engine.handle(self.message('/确认强制开奖 stuck 0000'))
            self.assertEqual(engine.store.all()[0]['state'],'open');self.assertIn('验证码不对',self.replies[-1])
            for _ in range(2):await engine.handle(self.message('/确认强制开奖 stuck 0000'))
            self.assertNotIn('force_pending',engine.store.all()[0]);self.assertIn('已作废',self.replies[-1])
            await engine.handle(self.message(f'/确认强制开奖 stuck {code}'))
            self.assertEqual(engine.store.all()[0]['state'],'open');self.assertEqual(self.sent,[])
            # 另一位管理员不能用别人的验证码；过期验证码也无效。
            await engine.handle(self.message('/强制开奖 stuck'));code=self.code()
            await engine.handle(self.message(f'/确认强制开奖 stuck {code}',author='9'))
            self.assertEqual(engine.store.all()[0]['state'],'done')
            engine.store.db.close()
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory)
            await engine.handle(self.message('/强制开奖 stuck'));code=self.code()
            item=engine.store.all()[0];item['force_pending']['by']='8';engine.store.put(item)
            await engine.handle(self.message(f'/确认强制开奖 stuck {code}'))
            self.assertEqual(engine.store.all()[0]['state'],'open')
            await engine.handle(self.message('/强制开奖 stuck'));code=self.code()
            item=engine.store.all()[0];item['force_pending']['at']=time.time()-601;engine.store.put(item)
            await engine.handle(self.message(f'/确认强制开奖 stuck {code}'))
            self.assertEqual(engine.store.all()[0]['state'],'open');self.assertEqual(self.sent,[])
            engine.store.db.close()

    async def test_only_stuck_expired_items_and_never_on_read_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,blocked=False)
            await engine.handle(self.message('/强制开奖 stuck'))
            self.assertIn('不需要强制开奖',self.replies[-1]);self.assertNotIn('force_pending',engine.store.all()[0])
            engine.store.db.close()
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,deadline=time.time()+3600)
            await engine.handle(self.message('/强制开奖 stuck'))
            self.assertIn('还没到开奖时间',self.replies[-1]);engine.store.db.close()
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,fail_read=True)
            await engine.handle(self.message('/强制开奖 stuck'))
            self.assertEqual(engine.store.all()[0]['state'],'open');self.assertNotIn('force_pending',engine.store.all()[0])
            self.assertEqual(self.sent,[]);engine.store.db.close()

    async def test_result_is_kept_and_not_redrawn_when_announcement_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,fail_result=True,coin=1000000)
            await engine.handle(self.message('/强制开奖 stuck'));code=self.code()
            await engine.handle(self.message(f'/确认强制开奖 stuck {code}'))
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'selected');self.assertEqual(len(saved['winners']),2)
            self.assertIn('不会重新抽取',self.replies[-1]);winners=list(saved['winners'])
            await engine.tick()
            self.assertEqual(engine.store.all()[0]['winners'],winners)
            engine.store.db.close()

    async def test_non_admin_cannot_preview_or_confirm(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory)
            async def deny(req):
                if req.route=='guild/view':return {'master_id':'1'}
                if req.route=='user/view':return {'roles':[]}
                if req.route=='guild-role/list':return {'items':[],'meta':{'page_total':1}}
                raise AssertionError(req.route)
            engine.request=deny
            await engine.handle(self.message('/强制开奖 stuck',author='5'))
            await engine.handle(self.message('/确认强制开奖 stuck 1234',author='5'))
            self.assertEqual(engine.store.all()[0]['state'],'open');self.assertNotIn('force_pending',engine.store.all()[0])
            self.assertTrue(all('只有服务器服主' in r for r in self.replies))
            engine.store.db.close()


class Rescue(unittest.IsolatedAsyncioTestCase):
    """Custom reactions KOOK cannot list: recorded click events, and administrator-supplied participants."""
    class MissingEmoji(Exception):err_code=40000
    build=ForcedDraw.build
    message=ForcedDraw.message

    def code(self,command):
        return [r for r in self.replies if f'/{command} stuck ' in r][-1].split(f'/{command} stuck ')[1].strip()

    def event(self,uid,emoji='bad/custom'):
        return SimpleNamespace(body={'msg_id':'22','channel_id':'11','user_id':str(uid),'emoji':{'id':emoji}})

    def shift(self,engine,at=500,late=()):
        """Pretend the clicks happened before a deadline that has now passed."""
        item=engine.store.all()[0];item['deadline']=1000
        for emoji in item.get('event_reactions',{}).values():
            for uid in emoji:emoji[uid]=2000 if uid in late else at
        engine.store.put(item)

    async def test_recorded_clicks_complete_an_unreadable_emoji_when_the_count_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,deadline=time.time()+3600)
            for uid in (7,8,9):await engine.reaction_added(self.event(uid))
            self.assertEqual(sorted(engine.store.all()[0]['event_reactions']['bad/custom']),['7','8','9'])
            self.sent.clear();self.shift(engine)
            await engine.tick()
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'done');self.assertNotIn('forced',saved)
            self.assertEqual(saved['candidates'],['1','2','3','7','8','9']);self.assertEqual(len(saved['winners']),2)
            engine.store.db.close()

    async def test_incomplete_or_withdrawn_records_keep_the_draw_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,deadline=time.time()+3600)
            for uid in (7,8):await engine.reaction_added(self.event(uid))
            self.shift(engine);await engine.tick()
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'open');self.assertNotIn('winners',saved)
            self.assertEqual(saved['blocked_reactions'][0]['events'],2)
            engine.store.db.close()
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,deadline=time.time()+3600)
            for uid in (7,8,9):await engine.reaction_added(self.event(uid))
            await engine.reaction_removed(self.event(9))
            self.assertEqual(sorted(engine.store.all()[0]['event_reactions']['bad/custom']),['7','8'])
            self.shift(engine);await engine.tick()
            self.assertEqual(engine.store.all()[0]['state'],'open')
            engine.store.db.close()

    async def test_clicks_after_the_deadline_are_recorded_but_not_eligible(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,deadline=time.time()+3600)
            for uid in (7,8,9):await engine.reaction_added(self.event(uid))
            self.sent.clear();self.shift(engine,late=('9',))
            await engine.tick()
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'done');self.assertEqual(saved['candidates'],['1','2','3','7','8'])
            engine.store.db.close()

    async def test_administrator_supplement_preview_confirm_and_automatic_draw(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,coin=5000000)
            await engine.handle(self.message('/补充参与 stuck 7 8，9'))
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'open');self.assertNotIn('manual',saved)
            self.assertIn('准备补充 3 人：7 8 9',self.replies[-1]);self.assertIn('共登记 10m',self.replies[-1])
            await engine.handle(self.message('/确认补充 stuck 0000'))
            self.assertNotIn('manual',engine.store.all()[0]);self.assertIn('验证码不对',self.replies[-1])
            await engine.handle(self.message(f'/确认补充 stuck {self.code("确认补充")}'))
            saved=engine.store.all()[0]
            self.assertEqual(saved['manual']['ids'],['7','8','9']);self.assertEqual(saved['manual']['covered'],['bad/custom'])
            self.assertEqual(saved['manual']['log'][0]['by'],'9');self.assertEqual(saved['state'],'open')
            await engine.tick()
            saved=engine.store.all()[0]
            self.assertEqual(saved['state'],'done');self.assertNotIn('forced',saved)
            self.assertEqual(saved['candidates'],['1','2','3','7','8','9'])
            self.assertIn('管理员补充了 3 位参与者',self.sent[-1])
            self.assertEqual(len(self.credits),2)
            engine.store.db.close()

    async def test_supplement_rejects_bad_input_and_unneeded_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory)
            await engine.handle(self.message('/补充参与 stuck abc'));self.assertIn('不是有效的 KOOK 用户 ID',self.replies[-1])
            await engine.handle(self.message('/补充参与 stuck '+' '.join(str(i) for i in range(1000,1051))));self.assertIn('1～50',self.replies[-1])
            await engine.handle(self.message('/补充参与 stuck 1 2'));self.assertIn('都已经在可核实名单里',self.replies[-1])
            await engine.handle(self.message('/确认补充 stuck'));self.assertIn('用法',self.replies[-1])
            self.assertNotIn('manual_pending',engine.store.all()[0])
            engine.store.db.close()
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,blocked=False)
            await engine.handle(self.message('/补充参与 stuck 7'));self.assertIn('不需要补充',self.replies[-1])
            engine.store.db.close()
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory,deadline=time.time()+3600)
            await engine.handle(self.message('/补充参与 stuck 7'));self.assertIn('还没到开奖时间',self.replies[-1])
            self.assertNotIn('manual_pending',engine.store.all()[0]);engine.store.db.close()

    async def test_supplement_confirmation_is_personal_and_expires(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=self.build(directory)
            await engine.handle(self.message('/补充参与 stuck 7'));code=self.code('确认补充')
            item=engine.store.all()[0];item['manual_pending']['by']='8';engine.store.put(item)
            await engine.handle(self.message(f'/确认补充 stuck {code}'))
            self.assertNotIn('manual',engine.store.all()[0])
            await engine.handle(self.message('/补充参与 stuck 7'));code=self.code('确认补充')
            item=engine.store.all()[0];item['manual_pending']['at']=time.time()-601;engine.store.put(item)
            await engine.handle(self.message(f'/确认补充 stuck {code}'))
            self.assertNotIn('manual',engine.store.all()[0]);engine.store.db.close()


if __name__ == '__main__':
    unittest.main()
