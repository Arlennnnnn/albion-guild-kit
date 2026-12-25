import sqlite3
import unittest
from admin_store import AdminStore


class Accounts(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.store=AdminStore(self.db)
        self.store.import_members([{'Id':'a','Name':'Alpha'},{'Id':'b','Name':'Beta'}])
    def tearDown(self):
        self.db.close()
    def test_single_coin_account_and_retries_idempotent(self):
        self.store.entry('a','coin',100,'活动','管理员','coin')
        self.store.entry('a','coin',100,'活动','管理员','coin')
        balances=self.store.roster()[0]['balances']
        self.assertEqual(balances,{'coin':100})
        self.assertEqual(len(self.store.entries()),1)
        with self.assertRaises(ValueError):
            self.store.entry('a','coin',200,'活动','管理员','coin')
    def test_reversal_keeps_audit_and_cannot_repeat(self):
        entry=self.store.entry('a','coin',100,'活动','管理员','one')
        self.store.reverse(entry,'经办人')
        self.assertEqual(self.store.roster()[0]['balances']['coin'],0)
        self.assertEqual(len(self.store.entries()),2)
        with self.assertRaises(ValueError):
            self.store.reverse(entry,'经办人')
    def test_cardpack_entries_can_be_reversed_with_hint(self):
        import uuid,time
        for req in ('cardpack-abc123','cardpack-refund-x-a-1'):
            i=uuid.uuid4().hex
            with self.store.db:self.store.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(i,'a','coin',-2000000 if 'refund' not in req else 2000000,'拆卡','拆卡',time.time(),None,req))
            self.store.reverse(i,'经办人')                                          # 允许撤销，后台只弹提示
            self.assertEqual([e['request_id'] for e in self.store.entries() if e['id']==i],[req])   # 前端靠 request_id 判断要不要提示
        self.assertEqual(self.store.db.execute('SELECT COUNT(*) FROM journal WHERE reversal IS NOT NULL').fetchone()[0],2)
    def test_sync_retains_accounts_notes_and_historical_members(self):
        self.store.update('a','123','小队长')
        self.store.entry('a','coin',20,'活动','管理员','one')
        self.store.import_members([{'Id':'b','Name':'Beta'}])
        member=next(m for m in self.store.roster() if m['id']=='a')
        self.assertFalse(member['active'])
        self.assertEqual(member['kook'],'123')
        self.assertEqual(member['balances']['coin'],20)
        with self.assertRaises(ValueError):
            self.store.update('b','123','重复绑定')


class WebSecurity(unittest.IsolatedAsyncioTestCase):
    async def test_named_delegates_need_binding_and_correct_guild(self):
        from types import SimpleNamespace
        from albion import Albion
        from dashboard import Dashboard
        sent=[];replies=[]
        async def admin(msg):return False
        async def send(req):sent.append(req.params['json']);return {}
        async def reply(s):replies.append(s)
        engine=Albion(None,admin,':memory:',send=send)
        c=engine.siphon.config();c['guild']='guild';engine.siphon.configure(c)
        engine.accounts.import_members([{'Id':'a','Name':'Player004'},{'Id':'b','Name':'Other'}])
        d=Dashboard(SimpleNamespace(albion=engine));d.runner=object()
        engine.db.execute('INSERT INTO dashboard_delegates VALUES(?,?,?,?)',('guild','a','owner',0));engine.db.commit()
        msg=SimpleNamespace(content='/后台',author_id='111',target_id='channel',extra={'guild_id':'guild'},reply=reply)
        try:
            # 仅同名或已提交绑定申请，不构成后台授权。
            await d.handle(msg);self.assertFalse(sent)
            engine.bindings.request('guild','channel','binding-message','111','Player004')
            await d.handle(msg);self.assertFalse(sent)
            request=engine.bindings.requests()[0]
            engine.bindings.review(request['id'],True,'owner')
            await d.handle(msg);self.assertEqual(len(sent),1)
            self.assertEqual(sent[0]['temp_target_id'],'111')
            msg.extra['guild_id']='other';await d.handle(msg);self.assertEqual(len(sent),1)
            msg.extra['guild_id']='guild';msg.author_id='222'
            engine.accounts.update('b','222','')
            await d.handle(msg);self.assertEqual(len(sent),1)
            msg.author_id='111'
            engine.db.execute('UPDATE roster SET active=0 WHERE id=?',('a',));engine.db.commit()
            await d.handle(msg);self.assertEqual(len(sent),1)
            engine.db.execute('UPDATE roster SET active=1,kook=? WHERE id=?',('333','a'));engine.db.commit()
            await d.handle(msg);self.assertEqual(len(sent),1)
            engine.db.execute('DELETE FROM dashboard_delegates');engine.db.commit()
            msg.author_id='333';await d.handle(msg);self.assertEqual(len(sent),1)
        finally:await engine.close()

    async def test_kook_admin_link_is_private_expiring_and_single_use(self):
        import aiohttp,json,time
        from urllib.parse import urlparse,parse_qs
        from aiohttp.test_utils import TestClient,TestServer
        from types import SimpleNamespace
        from albion import Albion
        from dashboard import Dashboard
        sent=[]
        async def admin(msg):return True
        async def send(req):sent.append(req.params['json']);return {}
        async def reply(s):raise AssertionError('入口不应公开回复')
        engine=Albion(None,admin,':memory:',send=send)
        c=engine.siphon.config();c['guild']='guild';engine.siphon.configure(c)
        d=Dashboard(SimpleNamespace(albion=engine));d.runner=object()
        client=TestClient(TestServer(d.application()),cookie_jar=aiohttp.CookieJar(unsafe=True))
        await client.start_server();d.port=client.port
        msg=SimpleNamespace(content='(met)111(met) /后台',author_id='111',target_id='channel',extra={'guild_id':'guild'},reply=reply)
        try:
            await d.handle(msg)
            self.assertEqual(sent[-1]['temp_target_id'],'111')
            self.assertNotIn(d.token,sent[-1]['content'])
            url=json.loads(sent[-1]['content'])[0]['modules'][-1]['elements'][0]['value']
            ticket=parse_qs(urlparse(url).query)['key'][0]
            response=await client.get('/?key='+ticket);self.assertEqual(response.status,200)
            client.session.cookie_jar.clear()
            response=await client.get('/?key='+ticket);self.assertEqual(response.status,401)
            await d.handle(msg)
            url=json.loads(sent[-1]['content'])[0]['modules'][-1]['elements'][0]['value']
            ticket=parse_qs(urlparse(url).query)['key'][0];d.login_tickets[ticket]=time.time()-1
            self.assertEqual((await client.get('/?key='+ticket)).status,401)
        finally:await client.close();await engine.close()

    async def test_ordinary_member_and_other_guild_do_not_receive_link(self):
        from types import SimpleNamespace
        from albion import Albion
        from dashboard import Dashboard
        sent=[];replies=[];allowed=False
        async def admin(msg):return allowed
        async def send(req):sent.append(req);return {}
        async def reply(s):replies.append(s)
        engine=Albion(None,admin,':memory:',send=send)
        c=engine.siphon.config();c['guild']='guild';engine.siphon.configure(c)
        d=Dashboard(SimpleNamespace(albion=engine));d.runner=object()
        msg=SimpleNamespace(content='/后台',author_id='111',target_id='channel',extra={'guild_id':'guild'},reply=reply)
        try:
            await d.handle(msg);self.assertFalse(sent)
            allowed=True;msg.extra['guild_id']='other'
            await d.handle(msg);self.assertFalse(sent)
            self.assertFalse(d.login_tickets)
        finally:await engine.close()

    async def test_auth_origin_and_ledger_endpoint(self):
        import aiohttp
        from aiohttp.test_utils import TestClient,TestServer
        from types import SimpleNamespace
        from albion import Albion
        from dashboard import Dashboard
        from aiohttp import web
        async def deny(msg):return False
        async def send(req):raise AssertionError('不允许真实发送')
        engine=Albion(None,deny,':memory:',send=send)
        bot=SimpleNamespace(albion=engine,client=SimpleNamespace())
        dashboard=Dashboard(bot)
        app=web.Application(middlewares=[dashboard.guard])
        app.add_routes([web.get('/',dashboard.index),web.get('/{name:style\\.css|app\\.js}',dashboard.asset),web.get('/api/state',dashboard.state),web.post('/api/journal',dashboard.journal)])
        client=TestClient(TestServer(app),cookie_jar=aiohttp.CookieJar(unsafe=True))
        await client.start_server()
        dashboard.port=client.port
        try:
            response=await client.get('/api/state')
            self.assertEqual(response.status,401)
            response=await client.get('/?key='+dashboard.token)
            self.assertEqual(response.status,200)
            for asset in ('/style.css','/app.js'):
                response=await client.get(asset)
                self.assertEqual(response.status,200)
            # 首页里的脚本地址带内容指纹：指纹对才长期缓存，其他地址每次核对，没变回 304
            page=await (await client.get('/')).text();import re
            link=re.search(r'src="(app\.js\?v=[0-9a-f]{12})"',page)[1]
            response=await client.get('/'+link)
            self.assertIn('immutable',response.headers['Cache-Control']);self.assertIn('private',response.headers['Cache-Control'])
            tag=response.headers['ETag']
            response=await client.get('/app.js?v=old')
            self.assertEqual(response.headers['Cache-Control'],'private, no-cache')
            response=await client.get('/app.js',headers={'If-None-Match':'W/'+tag})
            self.assertEqual((response.status,await response.read()),(304,b''))
            self.assertEqual((await client.get('/')).headers['Cache-Control'],'no-store')
            self.assertEqual((await client.get('/api/state')).headers['Cache-Control'],'no-store')
            engine.accounts.import_members([{'Id':'a','Name':'Alpha'}])
            payload={'member':'a','kind':'coin','amount':50,'reason':'测试','operator':'测试经办','request_id':'test'}
            response=await client.post('/api/journal',json=payload)
            self.assertEqual(response.status,403)
            response=await client.post('/api/journal',json=payload,headers={'Origin':f'http://127.0.0.1:{client.port}'})
            self.assertEqual(response.status,200)
            response=await client.get('/api/state')
            state=await response.json()
            self.assertEqual(state['members'][0]['balances']['coin'],50)
            response=await client.get('/api/state',headers={'Host':'untrusted.example'})
            self.assertEqual(response.status,403)
        finally:
            await client.close()
            await engine.close()
