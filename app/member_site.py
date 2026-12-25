"""Production member frontend gateway. Only authenticated backend APIs are exposed."""
import brand
from brand import T as _T
import asyncio
import functools
import hashlib
from concurrent.futures import ThreadPoolExecutor
import ipaddress
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import re
import time
from aiohttp import web
from cloud_member_proxy import CloudMemberProxy


PROXY_POOL = ThreadPoolExecutor(max_workers=32, thread_name_prefix='member-proxy')
# 奖励页截图识别用的库文件(tesseract.js 5.1.1)，只放行这几个
OCR_FILES = frozenset('ocr/' + name for name in ('tesseract.min.js', 'worker.min.js', 'tesseract-core-simd-lstm.wasm.js', 'tesseract-core-lstm.wasm.js', 'eng.traineddata.gz'))
# 成员专属开屏(录屏+字幕字体)，只放行这几个；按登录名决定谁播，见 login-ui.js PERSONAL_SPLASH
CARD_FILES = frozenset(['cards/' + name for name in ('cards.css', 'tiers.css', 'pack.css', 'holo.js', 'art.js', 'faces.js', 'member-faces.js', 'member-faces.css', 'new-faces.js', 'new-faces.css', 'pack.js', 'kaushan.ttf', 'fredoka.ttf', 'sign.ttf', 'sig.woff2', 'mrdafoe.ttf', 'showcase.js', 'showcase.css')])      # 拆卡页的卡面和拆包动效；voice/ 是语录卡原声

ISLAND_FILES = frozenset()
ISLAND_ICON = re.compile(r'island/island6/ic/[A-Z0-9_]+(?:@[1-4])?\.webp')      # 公会岛武器小图标
SPLASH_FILES = frozenset()
def create_app(root, assets, public_url, backend='http://127.0.0.1:8765', backend_host='127.0.0.1:8765', proxy=None):
    root = Path(root).resolve()
    local = bool(re.fullmatch(r'http://(127\.0\.0\.1|localhost):\d{2,5}', public_url))      # 本机试用可以不走 HTTPS
    if not (local or public_url.startswith('https://')) or public_url.rstrip('/') != public_url:
        raise ValueError('An HTTPS origin without a trailing slash is required')
    host = public_url.split('://', 1)[1]
    if not local and not re.fullmatch(r'[a-z0-9.-]+', host):
        raise ValueError('Invalid public host')
    proxy = proxy or CloudMemberProxy(backend, backend_host)

    @web.middleware
    async def guard(request, handler):
        if request.host != host:
            raise web.HTTPForbidden()
        if not local and request.headers.get('X-Forwarded-Proto') != 'https':
            raise web.HTTPForbidden()
        if request.method not in ('GET', 'HEAD'):
            if request.headers.get('Origin') != public_url:
                raise web.HTTPForbidden()
            if request.content_type != 'application/json':
                raise web.HTTPUnsupportedMediaType()
        started = time.monotonic()
        response = await handler(request)
        took = time.monotonic() - started
        if took >= 1.5:      # 慢请求记进日志，之后能分清是服务器慢还是用户线路慢
            print('网关慢请求 %.1fs %s %s' % (took, request.method, request.path), flush=True)
        response.headers.update({'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer'})
        response.headers.setdefault('Cache-Control', 'no-store')
        return response

    async def api(request):
        data = None
        if request.method == 'POST':
            limit = 1300 * 1024 if request.match_info['operation'] in ('regear-shot', 'reward-shot', 'focus-shot') else 4096      # 只有截图上传允许大请求
            if (request.content_length or 0) > limit:
                raise web.HTTPRequestEntityTooLarge(max_size=limit, actual_size=request.content_length)
            try:
                raw = await request.read()
                if len(raw) > limit:
                    raise web.HTTPRequestEntityTooLarge(max_size=limit, actual_size=len(raw))
                data = json.loads(raw)
            except (ValueError, UnicodeError):
                raise web.HTTPBadRequest()
            if not isinstance(data, dict):
                raise web.HTTPBadRequest()
        client_ip=request.remote or ''
        if client_ip in ('127.0.0.1','::1'):
            # nginx appends its actual peer; never use a client-supplied first XFF value.
            forwarded=request.headers.get('X-Forwarded-For','').split(',')[-1].strip()
            try:client_ip=str(ipaddress.ip_address(forwarded))
            except ValueError:pass
        # 转发给后端用单独的线程池：默认线程池只有 6 个线程，晚高峰后端一慢全占满，连静态文件(同一个线程池)都出不来
        status, value, cookie = await asyncio.get_running_loop().run_in_executor(PROXY_POOL, functools.partial(proxy.request, request.match_info['operation'], method=request.method, data=data, cookie=request.headers.get('Cookie', ''), query=request.query_string, client_ip=client_ip))
        response = web.json_response(value, status=status)
        if cookie:
            jar = SimpleCookie(); jar.load(cookie)
            if 'guildkit_member' in jar:
                jar['guildkit_member']['secure'] = not local
                jar['guildkit_member']['httponly'] = True
                jar['guildkit_member']['samesite'] = 'Strict'
                jar['guildkit_member']['path'] = '/'
                response.headers['Set-Cookie'] = jar['guildkit_member'].OutputString()
        return response

    rendered = {}

    def page(request, path, name):
        """网页和脚本：把公会名等标记换成 config.toml 里的内容；没变就回 304。"""
        stamp = path.stat().st_mtime_ns
        if rendered.get(name, (0,))[0] != stamp:
            text = brand.T(path.read_text('utf-8')).replace('<!--FOOTER-->', brand.footer())
            body = text.encode()
            rendered[name] = (stamp, body, '"%s"' % hashlib.sha256(body).hexdigest()[:16])
        _, body, tag = rendered[name]
        headers = {'ETag': tag, 'Cache-Control': 'no-cache'}
        if tag in request.headers.get('If-None-Match', ''):
            return web.Response(status=304, headers=headers)
        kind = {'.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css'}[path.suffix]
        return web.Response(body=body, headers=headers, content_type=kind, charset='utf-8')

    async def static(request):
        name = request.match_info['path'] or 'index.html'
        if name == 'island':
            raise web.HTTPFound('/island/')
        if name == 'island/':
            name = 'island/index.html'
        if name == 'cloud-config.js':
            return web.Response(text='window.GUILDKIT_CLOUD_MODE=true;', content_type='application/javascript')
        permitted = name in assets or re.fullmatch(r'icons/(?:elder(?:_clean)?/T8_)?[A-Z0-9_]+(?:@4)?\.(?:png|svg)', name) or name == 'fonts/BarlowCondensed-ExtraBoldItalic.ttf' or name in OCR_FILES or name in SPLASH_FILES or name in CARD_FILES or name in ISLAND_FILES or ISLAND_ICON.fullmatch(name)
        path = (root/name).resolve()
        icon = re.fullmatch(r'icons/(?:elder(?:_clean)?/)?((?:T[1-8]|UNIQUE)_[A-Z0-9_]+?(?:@[1-4])?)\.png', name)
        if icon and not path.is_file():      # 游戏图标不随项目分发，直接用官方图标服务器的
            raise web.HTTPFound('https://render.albiononline.com/v1/item/%s.png?size=217%s' % (icon[1], '&quality=5' if '/elder' in name else ''))
        if not permitted or not path.is_relative_to(root) or not path.is_file():
            raise web.HTTPNotFound()
        if path.suffix in ('.html', '.js', '.css') and not name.startswith('ocr/'):
            return page(request, path, name)
        audio={'.m4a':'audio/mp4','.mp3':'audio/mpeg','.webp':'image/webp'}.get(path.suffix)   # 服务器的 mimetypes 不认 webp
        response=web.FileResponse(path,headers={'Content-Type':audio} if audio else None)
        if name == 'island/index.html':
            response.headers['Cache-Control']='no-cache'      # 公会岛页面：每次向服务器确认，没变就 304，不重新下载
        elif name.startswith(('icons/','fonts/','ocr/','island/sand_assets/','island/island6/ic/','island/island6/cloud')) or path.suffix in ('.png','.svg','.webm','.woff2','.ttf','.m4a','.mp3'):
            response.headers['Cache-Control']='public, max-age=2592000'
        elif path.suffix in ('.js','.css','.bin'):
            response.headers['Cache-Control']='public, max-age=86400' if request.query.get('v') else 'no-cache'
        return response

    app = web.Application(middlewares=[guard], client_max_size=1400 * 1024)
    app.router.add_get('/api/{operation}', api)
    app.router.add_post('/api/{operation}', api)
    app.router.add_get('/{path:.*}', static)
    return app


if __name__ == '__main__':
    root = Path(os.environ['GUILDKIT_SITE_ROOT'])
    assets = set(json.loads((root/'assets.json').read_text()))
    app = create_app(root, assets, os.environ['GUILDKIT_SITE_URL'], os.environ.get('GUILDKIT_SITE_BACKEND', 'http://127.0.0.1:8765'), os.environ.get('GUILDKIT_SITE_BACKEND_HOST', '127.0.0.1:8765'))
    web.run_app(app, host='127.0.0.1', port=int(os.environ.get('GUILDKIT_SITE_PORT', '8878')), access_log=None)
