import time,unittest
from types import SimpleNamespace
from albion import Albion
from offline_requests import OfflineRequests

class OfflineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.messages=[];self.sent=[]
        async def deny(m):return False
        async def send(req):
            if req.route=='message/list':return {'items':self.messages}
            if req.route=='message/view':return {'id':'image','channel_id':'c','type':2,'author':{'id':'111'},'content':'https://img.kookapp.cn/proof.png'}
            self.sent.append(req.params['json']);return {'msg_id':'reply'}
        self.e=Albion(None,deny,':memory:',send=send)
        self.e.accounts.import_members([{'Id':'p','Name':'Player'}]);self.o=OfflineRequests(self.e)
        self.o.watch('g','c');self.now=time.time()*1000
    async def asyncTearDown(self):await self.e.close()
    def message(self,id,text,**kw):return dict(id=id,type=9,content=text,author={'id':'111','bot':False},create_at=self.now+1000,**kw)
    async def test_offline_binding_recovered_once_queries_and_old_messages_ignored(self):
        self.messages=[self.message('new','/绑定 Player'),self.message('query','/虹吸'),self.message('danger','/奖励审核 x 通过'),{**self.message('old','/绑定 Player'),'create_at':self.now-60000}]
        await self.o.tick();self.assertEqual(len(self.e.bindings.requests()),1)
        self.assertEqual(self.e.bindings.requests()[0]['user'],'111')
        self.assertEqual(self.e.accounts.roster()[0]['kook'],'')
        self.o=OfflineRequests(self.e);await self.o.tick()
        self.assertEqual(len(self.e.bindings.requests()),1)
        self.assertEqual(self.e.db.execute('SELECT COUNT(*) FROM offline_inbox').fetchone()[0],1)
    async def test_reward_waits_for_binding_then_recovers_without_crediting_before_review(self):
        self.messages=[self.message('reward','/奖励提交 紫球 | 1',quote={'id':'image'})]
        await self.o.tick();self.assertFalse(self.e.rewards.claims())
        self.e.accounts.update('p','111','')
        self.e.db.execute('UPDATE offline_inbox SET next_try=0');self.e.db.commit()
        await self.o.tick();self.assertEqual(len(self.e.rewards.claims()),1)
        self.assertEqual(self.e.accounts.roster()[0]['balances']['coin'],0)
    async def test_live_and_scan_share_message_id(self):
        self.messages=[self.message('new','/绑定 Player')]
        async def reply(s):pass
        msg=SimpleNamespace(id='new',content='/绑定 Player',author_id='111',target_id='c',extra={'guild_id':'g','author':{'id':'111'}},quote=None,reply=reply)
        await self.o.handle_live(msg);await self.o.tick()
        self.assertEqual(len(self.e.bindings.requests()),1)
    async def test_failed_scan_does_not_advance_checkpoint(self):
        before=self.e.db.execute('SELECT since FROM offline_channels').fetchone()[0]
        async def fail(req):raise OSError('offline')
        self.e.send=fail
        await self.o.tick()
        self.assertEqual(self.e.db.execute('SELECT since FROM offline_channels').fetchone()[0],before)

    async def test_empty_channel_is_never_watched_or_read(self):
        asked=[]
        async def send(req):asked.append(req.params['params']['target_id'] if 'params' in req.params else '');return {'items':[]}
        self.e.send=send;self.o.watch('g','');self.o.watch('g',None)
        self.assertEqual(self.e.db.execute('SELECT channel FROM offline_channels').fetchall(),[('c',)])
        self.e.db.execute("INSERT INTO offline_channels VALUES('','g',0,NULL,'')");self.e.db.commit()      # 以前记下的空频道
        await self.o.tick();self.assertEqual(asked,['c'])
    async def failures(self,make,times):
        async def fail(req):raise make()
        self.e.send=fail;waits=[]
        for _ in range(times):
            self.o.retry_after.clear();await self.o.tick();waits.append(round((self.o.retry_after['c']-time.time())/3600))
        return waits
    async def test_refused_channel_slows_down_and_recovers(self):
        class Refused(Exception):err_code=40300;err_message='没有权限'
        self.assertEqual(await self.failures(Refused,4),[1,1,24,24])
        self.assertIn('40300 没有权限',self.e.db.execute('SELECT error FROM offline_channels').fetchone()[0])
        async def ok(req):return {'items':[]}
        self.e.send=ok;self.o.retry_after.clear();await self.o.tick()
        self.assertEqual(self.e.db.execute('SELECT error FROM offline_channels').fetchone()[0],'')
        self.assertEqual(await self.failures(Refused,1),[1])
    async def test_network_failure_keeps_hourly_retry(self):
        self.assertEqual(await self.failures(lambda:OSError('offline'),5),[1]*5)
    async def test_interrupted_pagination_resumes_without_skipping_requests(self):
        import json
        before=self.e.db.execute('SELECT since FROM offline_channels').fetchone()[0]
        first=[{**self.message(str(i),'/绑定 Player'),'create_at':self.now+1000+i} for i in range(49,-1,-1)]
        fail=True
        async def pages(req):
            cursor=req.params['params'].get('msg_id')
            if not cursor:return {'items':first}
            self.assertEqual(cursor,'0')
            if fail:raise OSError('分页中断')
            return {'items':[{**self.message('last','/绑定 Player'),'create_at':self.now+1}]}
        self.e.send=pages
        with self.assertRaises(OSError):await self.o.scan('c','g',before,None)
        checkpoint=self.e.db.execute('SELECT since,progress FROM offline_channels').fetchone()
        self.assertEqual(checkpoint[0],before)
        self.assertEqual(json.loads(checkpoint[1])['before'],'0')
        fail=False
        await self.o.scan('c','g',checkpoint[0],checkpoint[1])
        self.assertEqual(self.e.db.execute('SELECT COUNT(*) FROM offline_inbox').fetchone()[0],51)
        self.assertIsNone(self.e.db.execute('SELECT progress FROM offline_channels').fetchone()[0])
