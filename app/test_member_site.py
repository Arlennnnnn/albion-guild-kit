import tempfile
from pathlib import Path
import unittest
from aiohttp.test_utils import TestClient, TestServer
from member_site import create_app


class MemberSiteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root/'index.html').write_text('member site')
        (root/'secret.txt').write_text('must not serve')
        self.calls = []
        outer = self
        class Proxy:
            def request(self, operation, **kwargs):
                outer.calls.append((operation, kwargs))
                return 200, {'state': 'ok', 'viewer': {'id': 'test'}}, 'guildkit_member=test; Path=/members/; HttpOnly'
        self.client = TestClient(TestServer(create_app(root, {'index.html'}, 'https://guild.example', proxy=Proxy())))
        await self.client.start_server()
        self.headers = {'Host': 'guild.example', 'X-Forwarded-Proto': 'https'}

    async def asyncTearDown(self):
        await self.client.close()
        self.tmp.cleanup()

    async def test_login_cookie_and_backend_mapping(self):
        response = await self.client.post('/api/login', json={'name': 'member', 'password': '123456'}, headers={**self.headers, 'Origin': 'https://guild.example'})
        self.assertEqual(response.status, 200)
        self.assertEqual((await response.json())['viewer']['id'], 'test')
        cookie = response.headers['Set-Cookie']
        for expected in ('Secure', 'HttpOnly', 'SameSite=Strict', 'Path=/'):
            self.assertIn(expected, cookie)
        self.assertEqual(self.calls[0][0], 'login')

    async def test_gateway_uses_proxy_appended_ip_and_overrides_browser_claim(self):
        headers={**self.headers,'Origin':'https://guild.example','X-Forwarded-For':'192.0.2.99, 203.0.113.8','X-Guildkit-Client-IP':'192.0.2.111'}
        r=await self.client.post('/api/activate',json={'token':'test','password':'482913'},headers=headers)
        self.assertEqual(r.status,200)
        self.assertEqual(self.calls[0][1]['client_ip'],'203.0.113.8')

    async def test_foreign_origin_and_missing_https_are_denied(self):
        response = await self.client.post('/api/login', json={}, headers={**self.headers, 'Origin': 'https://other.example'})
        self.assertEqual(response.status, 403)
        response = await self.client.get('/', headers={'Host': 'guild.example'})
        self.assertEqual(response.status, 403)
        self.assertEqual(self.calls, [])

    async def test_only_listed_static_files_and_cloud_mode(self):
        response = await self.client.get('/', headers=self.headers)
        self.assertEqual(await response.text(), 'member site')
        response = await self.client.get('/secret.txt', headers=self.headers)
        self.assertEqual(response.status, 404)
        response = await self.client.get('/cloud-config.js', headers=self.headers)
        self.assertIn('true', await response.text())

    async def test_only_the_listed_ocr_library_files_are_served(self):
        root=Path(self.tmp.name)
        (root/'ocr').mkdir()
        for name in ('worker.min.js','eng.traineddata.gz','other.js'):(root/'ocr'/name).write_bytes(b'\x1f\x8bfixture')
        for name in ('worker.min.js','eng.traineddata.gz'):
            response=await self.client.get('/ocr/'+name+'?v=5.1.1',headers=self.headers,auto_decompress=False)
            self.assertEqual(response.status,200)
            self.assertEqual(await response.read(),b'\x1f\x8bfixture')
            self.assertIn('max-age=2592000',response.headers['Cache-Control'])
        response=await self.client.get('/ocr/other.js',headers=self.headers)
        self.assertEqual(response.status,404)

    async def test_oversized_body_is_rejected_before_proxy(self):
        response = await self.client.post('/api/login', data='{"name":"'+('x'*5000)+'"}', headers={**self.headers, 'Origin':'https://guild.example','Content-Type':'application/json'})
        self.assertEqual(response.status, 413)
        self.assertEqual(self.calls, [])

    async def test_icons_can_be_cached_but_sessions_cannot(self):
        root=Path(self.tmp.name)
        (root/'icons').mkdir()
        (root/'icons/T8_MAIN_SWORD.png').write_bytes(b'fixture')
        response=await self.client.get('/icons/T8_MAIN_SWORD.png',headers=self.headers)
        self.assertIn('max-age=2592000',response.headers['Cache-Control'])
        etag=response.headers['ETag']
        response=await self.client.get('/icons/T8_MAIN_SWORD.png',headers={**self.headers,'If-None-Match':etag})
        self.assertEqual(response.status,304)
        response=await self.client.get('/api/session',headers=self.headers)
        self.assertEqual(response.headers['Cache-Control'],'no-store')
