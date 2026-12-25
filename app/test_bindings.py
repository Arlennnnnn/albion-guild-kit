import sqlite3
import unittest
from types import SimpleNamespace
from admin_store import AdminStore
from rewards import Rewards
from bindings import Bindings


class BindingStoreTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.accounts=AdminStore(self.db)
        self.accounts.import_members([{'Id':'p','Name':'player002'},{'Id':'q','Name':'player005'}])
        self.rewards=Rewards(self.accounts)
        self.bindings=Bindings(self.accounts,self.rewards)
    def tearDown(self):self.db.close()
    def submit(self,user='111',name='player002',message='msg'):
        return self.bindings.request('g','c',message,user,name,'KOOK昵称')
    def test_self_request_does_not_bind_until_approved_and_credits_once(self):
        result=self.submit()
        self.assertEqual(self.accounts.roster()[0]['kook'],'')
        with self.assertRaises(ValueError):self.rewards.bound('111')
        self.rewards.credit('draw','111',2000000,'中奖')
        self.bindings.review(result['id'],True,'管理员')
        self.bindings.review(result['id'],True,'管理员')
        self.assertEqual(self.rewards.bound('111')[0],'p')
        self.assertEqual(self.accounts.roster()[0]['balances']['coin'],2000000)
        self.assertEqual(len(self.accounts.entries()),1)
        self.assertEqual(self.bindings.requests('111')[0]['status'],'approved')
    def test_duplicate_pending_is_reused_and_rejected_request_can_reapply(self):
        first=self.submit()
        self.assertEqual(first,self.submit(message='next'))
        with self.assertRaises(ValueError):self.submit(name='player005',message='third')
        self.bindings.review(first['id'],False,'管理员','角色不匹配')
        new=self.submit(message='new')
        self.assertNotEqual(new['id'],first['id'])
        self.assertEqual(self.bindings.requests()[-1]['note'],'角色不匹配')
    def test_existing_bindings_and_new_conflicts_cannot_be_overwritten(self):
        first=self.submit()
        with self.assertRaises(ValueError):self.submit(user='222',message='second')
        self.accounts.update('p','222','')
        with self.assertRaises(ValueError):self.bindings.review(first['id'],True,'管理员')
        self.assertEqual(self.bindings.requests()[0]['status'],'pending')
        self.assertEqual(self.accounts.roster()[0]['kook'],'222')
    def test_unknown_historical_and_other_bound_role_rejected(self):
        with self.assertRaises(ValueError):self.submit(name='missing')
        self.accounts.import_members([{'Id':'q','Name':'player005'}])
        with self.assertRaises(ValueError):self.submit()
        self.accounts.update('q','111','')
        with self.assertRaises(ValueError):self.submit(name='player002')


class BindingCommands(unittest.IsolatedAsyncioTestCase):
    async def test_member_command_auto_identifies_sender_and_status_is_private(self):
        t=BindingStoreTests();t.setUp()
        try:
            replies=[];sent=[]
            async def reply(s):replies.append(s)
            async def call(req):sent.append(req.params['json']);return {}
            msg=SimpleNamespace(content='(met)111(met) /绑定 player002',id='m',target_id='c',author_id='111',extra={'guild_id':'g','author':{'username':'KOOK本人'}},reply=reply)
            self.assertTrue(await t.bindings.handle(msg,call))
            self.assertIn('等待管理员审批',replies[-1])
            req=t.bindings.requests()[0]
            self.assertEqual(req['user'],'111')
            self.assertEqual(req['kook_name'],'KOOK本人')
            t.bindings.review(req['id'],True,'管理员')
            msg.content='/绑定状态'
            await t.bindings.handle(msg,call)
            self.assertEqual(sent[-1]['temp_target_id'],'111')
            self.assertIn('已绑定游戏角色：player002',sent[-1]['content'])
        finally:t.tearDown()

    async def test_backend_approval_and_origin_guard(self):
        import aiohttp
        from aiohttp.test_utils import TestClient,TestServer
        from albion import Albion
        from dashboard import Dashboard
        async def deny(msg):return False
        async def no_send(req):raise AssertionError('禁止真实发送')
        engine=Albion(None,deny,':memory:',send=no_send)
        engine.accounts.import_members([{'Id':'p','Name':'player002'}])
        identifier=engine.bindings.request('g','c','m','111','player002')['id']
        dashboard=Dashboard(SimpleNamespace(albion=engine))
        client=TestClient(TestServer(dashboard.application()),cookie_jar=aiohttp.CookieJar(unsafe=True))
        await client.start_server();dashboard.port=client.port
        try:
            await client.get('/?key='+dashboard.token)
            self.assertEqual((await client.get('/merge.js')).status,200)
            payload={'id':identifier,'approve':True,'operator':'admin'}
            response=await client.post('/api/binding-review',json=payload)
            self.assertEqual(response.status,403)
            response=await client.post('/api/binding-review',json=payload,headers={'Origin':f'http://127.0.0.1:{client.port}'})
            self.assertEqual(response.status,200)
            state=await (await client.get('/api/state')).json()
            self.assertEqual(state['binding_requests'][0]['status'],'approved')
            self.assertEqual(state['members'][0]['kook'],'111')
        finally:await client.close();await engine.close()
