import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from aiohttp import web
from aiohttp.test_utils import TestClient,TestServer
from albion import Albion
from dashboard import Dashboard


class PublicAccess(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def admin(msg):return False
        async def send(req):raise AssertionError('不允许真实消息发送')
        self.engine=Albion(None,admin,':memory:',send=send)
        c=self.engine.siphon.config();c['guild']='guild';self.engine.siphon.configure(c)
        self.engine.accounts.import_members([{'Id':'member','Name':'Delegate'}])
        self.engine.accounts.update('member','111','')
        with patch.dict(os.environ,{'GUILDKIT_PUBLIC_URL':'https://admin.guild.example'}):
            self.d=Dashboard(SimpleNamespace(albion=self.engine))
        self.engine.db.execute('INSERT INTO dashboard_delegates VALUES(?,?,?,?)',('guild','member','owner',0));self.engine.db.commit()
        self.client=TestClient(TestServer(self.d.application()))
        await self.client.start_server();self.d.port=self.client.port
        self.headers={'Host':'admin.guild.example','X-Forwarded-Proto':'https'}

    async def asyncTearDown(self):
        await self.client.close();await self.engine.close()

    async def login(self,user='111'):
        ticket=self.d.access.issue(user,'guild',False)
        response=await self.client.get('/?key='+ticket,headers=self.headers,allow_redirects=False)
        self.assertEqual(response.status,302)
        cookie=response.cookies['guildkit_session']
        self.assertTrue(cookie['secure']);self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'],'Strict')
        self.assertEqual(response.headers['Referrer-Policy'],'no-referrer')
        headers={**self.headers,'Cookie':'guildkit_session='+cookie.value}
        return ticket,cookie.value,headers

    async def test_remote_ticket_single_use_and_independent_sessions(self):
        ticket,sid,headers=await self.login()
        self.assertNotEqual(sid,self.d.token)
        self.assertEqual((await self.client.get('/api/state',headers=headers)).status,200)
        self.assertEqual((await self.client.get('/?key='+ticket,headers=self.headers,allow_redirects=False)).status,401)
        _,other,_=await self.login();self.assertNotEqual(sid,other)

    async def test_session_survives_restart_and_logout_removes_it(self):

        _,sid,headers=await self.login()
        from web_access import DashboardAccess
        with patch.dict(os.environ,{'GUILDKIT_PUBLIC_URL':'https://admin.guild.example'}):
            self.d.access=DashboardAccess(self.d)
        self.assertEqual(self.d.access.sessions.live,{})
        self.assertEqual((await self.client.get('/api/state',headers=headers)).status,200)
        stored=self.engine.db.execute('SELECT sid FROM dashboard_sessions').fetchall()
        self.assertTrue(stored and all(r[0]!=sid for r in stored))          # 库里只存哈希，不存会话号本身
        self.d.access.sessions.pop(sid)
        self.assertEqual((await self.client.get('/api/state',headers=headers)).status,401)

    async def test_local_master_token_cannot_log_in_remotely(self):
        r=await self.client.get('/?key='+self.d.token,headers=self.headers,allow_redirects=False)
        self.assertEqual(r.status,401)
        headers={**self.headers,'Cookie':'guildkit_session='+self.d.token}
        self.assertEqual((await self.client.get('/api/state',headers=headers)).status,401)

    async def test_tls_origin_session_expiry_and_revoked_delegate(self):
        _,sid,headers=await self.login()
        insecure={**headers,'X-Forwarded-Proto':'http'}
        self.assertEqual((await self.client.get('/api/state',headers=insecure)).status,403)
        payload={'member':'member','kind':'coin','amount':1,'reason':'测试','operator':'伪造身份','request_id':'one'}
        self.assertEqual((await self.client.post('/api/journal',json=payload,headers={**headers,'Origin':'https://attacker.example'})).status,403)
        valid={**headers,'Origin':'https://admin.guild.example'}
        self.assertEqual((await self.client.post('/api/journal',json=payload,headers=valid)).status,200)
        self.assertEqual(self.engine.accounts.entries()[0]['operator'],'KOOK:111')
        self.d.access.sessions[sid]['expires']=0
        self.assertEqual((await self.client.get('/api/state',headers=headers)).status,401)
        _,_,headers=await self.login()
        self.engine.db.execute('DELETE FROM dashboard_delegates');self.engine.db.commit()
        self.assertEqual((await self.client.get('/api/state',headers=headers)).status,401)

    async def test_admin_identity_is_verified_and_mismatched_guild_denied(self):
        async def admin(msg):return msg.author_id=='222' and msg.extra['guild_id']=='guild'
        self.engine.admin=admin
        ticket=self.d.access.issue('222','guild',True)
        r=await self.client.get('/?key='+ticket,headers=self.headers,allow_redirects=False)
        self.assertEqual(r.status,302)
        forged=self.d.access.issue('333','guild',True)
        self.assertEqual((await self.client.get('/?key='+forged,headers=self.headers,allow_redirects=False)).status,401)
        other=self.d.access.issue('222','other',True)
        self.assertEqual((await self.client.get('/?key='+other,headers=self.headers,allow_redirects=False)).status,401)

    async def test_bad_public_addresses_are_rejected(self):
        for url in ('http://admin.guild.example','https://127.0.0.1','https://a.example/path','https://user:pass@a.example','https://a.example:8765'):
            with patch.dict(os.environ,{'GUILDKIT_PUBLIC_URL':url}):
                with self.assertRaises(ValueError):Dashboard(SimpleNamespace(albion=self.engine))
