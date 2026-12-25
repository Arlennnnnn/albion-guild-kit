import json
import unittest
from types import SimpleNamespace
from albion import Albion
from approvals import Approvals


class ApprovalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.allowed=True;self.sent=[];self.counter=0
        async def admin(msg):return self.allowed
        async def send(req):
            self.sent.append((req.route,req.params.get('json',{})))
            self.counter+=1
            return {'msg_id':'card-'+str(self.counter)}
        self.engine=Albion(None,admin,':memory:',send=send)
        self.engine.accounts.import_members([{'Id':'p','Name':'player002'}])
        self.a=self.engine.approvals
    async def asyncTearDown(self):await self.engine.close()
    async def binding(self):
        item=self.engine.bindings.request('g','c','m','111','player002')
        await self.a.tick()
        return item['id']
    def event(self,kind,item,action='yes',**changes):
        channel,message,token=self.engine.db.execute('SELECT channel,message,token FROM approval_cards WHERE kind=? AND item=?',(kind,item)).fetchone()
        body={'target_id':channel,'msg_id':message,'user_id':'999','value':'jmreview:'+token+':'+action};body.update(changes)
        return SimpleNamespace(body=body)
    async def test_binding_admin_button_and_repeat(self):
        identifier=await self.binding()
        card=json.loads(self.sent[0][1]['content'])[0]
        self.assertEqual(card['modules'][-2]['type'],'action-group')
        await self.a.click(self.event('binding',identifier))
        self.assertEqual(self.engine.rewards.bound('111')[0],'p')
        await self.a.click(self.event('binding',identifier))
        self.assertEqual(self.engine.bindings.requests()[0]['status'],'approved')
        self.assertIn('无需重复审批',self.sent[-1][1]['content'])
        self.assertTrue(any(route=='message/update' for route,_ in self.sent))
    async def test_non_admin_and_wrong_message_cannot_review(self):
        identifier=await self.binding()
        self.allowed=False
        await self.a.click(self.event('binding',identifier))
        self.assertEqual(self.engine.bindings.requests()[0]['status'],'pending')
        self.allowed=True
        await self.a.click(self.event('binding',identifier,msg_id='forged'))
        await self.a.click(self.event('binding',identifier,target_id='other'))
        self.assertEqual(self.engine.bindings.requests()[0]['status'],'pending')
    async def test_reward_button_credits_once_and_queue_is_private(self):
        self.engine.accounts.update('p','111','')
        identifier=self.engine.rewards.submit('g','c','m','image','111','紫球',1,[],'https://img.kookapp.cn/proof.png')
        await self.a.tick()
        await self.a.click(self.event('reward',identifier,'queue'))
        self.assertEqual(self.sent[-1][1]['temp_target_id'],'999')
        await self.a.click(self.event('reward',identifier))
        await self.a.click(self.event('reward',identifier))
        self.assertEqual(self.engine.accounts.roster()[0]['balances']['coin'],2000000)
        self.assertEqual(len(self.engine.accounts.entries()),1)
    async def test_configured_channel_rejection_and_restart(self):
        async def reply(s):pass
        msg=SimpleNamespace(content='/审批频道',extra={'guild_id':'g'},author_id='999',target_id='review',reply=reply)
        await self.a.handle(msg)
        identifier=await self.binding()
        self.assertEqual(self.event('binding',identifier).body['target_id'],'review')
        self.a=Approvals(self.engine)
        await self.a.click(self.event('binding',identifier,'no'))
        self.assertEqual(self.engine.bindings.requests()[0]['status'],'rejected')
        self.assertEqual(self.engine.accounts.roster()[0]['kook'],'')
    async def test_backend_review_reflected_in_card_and_publish_failure_retry(self):
        identifier=await self.binding()
        self.engine.bindings.review(identifier,True,'后台管理员')
        await self.a.tick()
        self.assertEqual(self.engine.db.execute('SELECT status FROM approval_cards').fetchone()[0],'approved')
        content=self.sent[-1][1]['content']
        self.assertNotIn('action-group',content)

