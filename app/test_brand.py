import json
from pathlib import Path
import tempfile
import unittest

from aiohttp.test_utils import TestClient, TestServer

import brand
from member_site import create_app


class BrandTests(unittest.IsolatedAsyncioTestCase):
    def test_marks_follow_the_config_and_other_text_is_untouched(self):
        self.assertEqual(brand.T('⟦guild⟧ {x} ⟦unknown⟧'), brand.VALUES['guild'] + ' {x} ⟦unknown⟧')

    def test_no_marks_left_in_shipped_pages(self):
        root = Path(brand.__file__).resolve().parent.parent
        for path in list((root / 'web').rglob('*.js')) + list((root / 'app' / 'admin').glob('*')):
            self.assertNotIn('⟦', brand.T(path.read_text('utf-8')), path.name)

    async def test_local_site_renders_pages_and_sends_icons_to_the_official_server(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'index.html').write_text('<b>⟦guild⟧</b>', 'utf-8')
            app = create_app(folder, {'index.html'}, 'http://127.0.0.1:18799')
            async with TestClient(TestServer(app)) as client:
                headers = {'Host': '127.0.0.1:18799'}
                first = await client.get('/', headers=headers)
                self.assertEqual(await first.text(), '<b>%s</b>' % brand.VALUES['guild'])
                again = await client.get('/', headers={**headers, 'If-None-Match': first.headers['ETag']})
                self.assertEqual(again.status, 304)
                icon = await client.get('/icons/T8_MAIN_MACE@4.png', headers=headers, allow_redirects=False)
                self.assertTrue(icon.headers['Location'].startswith('https://render.albiononline.com/v1/item/T8_MAIN_MACE@4.png'))
                self.assertEqual((await client.get('/', headers={'Host': 'evil.example'})).status, 403)
                self.assertEqual((await client.get('/../config.toml', headers=headers)).status, 404)

    async def test_island_is_served_with_the_configured_guild_name(self):
        web = Path(brand.__file__).resolve().parent.parent / 'web'
        assets = set(json.loads((web / 'assets.json').read_text('utf-8')))
        self.assertFalse([n for n in assets if n.startswith('island/island6/ic/')])      # 游戏图标不随项目分发
        async with TestClient(TestServer(create_app(web, assets, 'http://127.0.0.1:18799'))) as client:
            headers = {'Host': '127.0.0.1:18799'}
            page = await client.get('/island/', headers=headers)
            self.assertIn('<title>%s公会岛' % brand.VALUES['guild'], await page.text())
            for name in ('island6/main.js', 'island6/panels.js', 'surf/isle.js', 'surf/surfer.bin', 'three.module.min.js', 'island6/cloud0.webp'):
                self.assertEqual((await client.get('/island/' + name, headers=headers)).status, 200, name)

    def test_plain_http_is_only_for_this_computer(self):
        for url in ('http://example.com', 'http://127.0.0.1.evil.com:80', 'https://a.com/'):
            with self.assertRaises(ValueError):
                create_app('.', set(), url)
