"""启动入口。

  python main.py demo      不需要任何令牌：用虚构公会打开后台和成员站，先看看长什么样
  python main.py check     检查 config.toml 和令牌文件填得对不对（不连任何平台）
  python main.py run       正式运行：KOOK 机器人 + 后台 + 成员站
  python main.py discord   Discord 机器人（和 run 同时运行，各开一个窗口或服务）
"""
import asyncio
import os
from pathlib import Path
import re
import secrets
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'app'))
if sys.version_info < (3, 11):
    raise SystemExit('需要 Python 3.11 或更新的版本。')
os.umask(0o077)      # 数据库、日志只让运行它的用户读
DEMO = sys.argv[1:2] == ['demo']
if DEMO:
    os.environ['GUILDKIT_CONFIG'] = str(ROOT / 'config.example.toml')
    os.environ['GUILDKIT_DATA'] = str(ROOT / 'data' / 'demo')
import brand  # noqa: E402


def setting(section, key, default=''):
    return brand.SETTINGS.get(section, {}).get(key, default)


def token(section):
    """令牌只从单独的文件读，不写在 config.toml 里，也不打印。"""
    name = str(setting(section, 'token_file')).strip()
    if not name:
        raise SystemExit('config.toml 的 [%s] 里还没有填 token_file。' % section)
    path = (ROOT / name).resolve()
    if not path.is_file():
        raise SystemExit('找不到令牌文件：%s' % path)
    if os.name == 'posix' and path.stat().st_mode & 0o077:
        raise SystemExit('令牌文件只能让自己读：请运行 chmod 600 %s' % path)
    value = path.read_text('utf-8').strip()
    if not value or any(c.isspace() for c in value):
        raise SystemExit('令牌文件是空的，或者中间有空格换行：%s' % path)
    return value


def ports():
    return int(setting('site', 'admin_port', 8765)), int(setting('site', 'member_port', 8788))


def check():
    problems = []
    if not brand.CONFIG.is_file():
        problems.append('没有 config.toml：请复制 config.example.toml 改名后填写。')
    if not re.fullmatch(r'[A-Za-z0-9_-]{22}', brand.GUILD_ID) or brand.GUILD_ID.startswith('ExampleGuild'):
        problems.append('[guild] id 还没填：运行 python tools/find_guild.py 公会名 可以查到。')
    for key in ('admin_url', 'member_url'):
        url = str(setting('site', key))
        if url and not re.fullmatch(r'https://[a-z0-9.-]+', url):
            problems.append('[site] %s 要写成 https://域名，结尾不带斜杠；本机试用就留空。' % key)
    if setting('kook', 'token_file') and not re.fullmatch(r'\d{5,30}', str(setting('kook', 'server_id'))):
        problems.append('[kook] server_id 还没填：机器人只听这一个服务器的命令，不填会让别的服务器的人冒充管理员。')
    admin, member = ports()
    if admin == member:
        problems.append('[site] admin_port 和 member_port 不能相同。')
    return problems


def environment():
    admin, member = ports()
    os.environ['GUILDKIT_DB_WAL'] = '1'
    os.environ['GUILDKIT_KOOK_GUILD'] = '' if DEMO else str(setting('kook', 'server_id'))
    os.environ['GUILDKIT_PUBLIC_URL'] = str(setting('site', 'admin_url'))
    os.environ['GUILDKIT_MEMBER_SITE_URL'] = str(setting('site', 'member_url'))
    if setting('network', 'proxy'):
        os.environ['GUILDKIT_OUTBOUND_PROXY'] = str(setting('network', 'proxy'))


async def member_site():
    import json
    from aiohttp import web
    from member_site import create_app
    admin, port = ports()
    url = str(setting('site', 'member_url')) or 'http://127.0.0.1:%d' % port
    assets = set(json.loads((ROOT / 'web' / 'assets.json').read_text('utf-8')))
    runner = web.AppRunner(create_app(ROOT / 'web', assets, url, 'http://127.0.0.1:%d' % admin, '127.0.0.1:%d' % admin), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, '127.0.0.1', port).start()
    print('成员站已启动：' + url, flush=True)
    return runner


async def run():
    from bot import run as bot
    secret = token('kook')
    site = await member_site()
    try:
        await bot(secret, None, ports()[0])
    finally:
        await site.cleanup()


async def demo():
    from aiohttp import web
    from albion import Albion
    from dashboard import Dashboard
    from demo_data import seed

    async def deny(msg):
        return False

    async def no_send(req):
        raise RuntimeError('演示模式不发送任何消息')

    engine = Albion(None, deny, str(brand.data('albion.sqlite3')), send=no_send)
    dash = Dashboard(SimpleNamespace(albion=engine))
    dash.port = ports()[0]
    dash.token = secrets.token_urlsafe(32)
    password = seed(dash)
    runner = web.AppRunner(dash.application(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, '127.0.0.1', dash.port).start()
    site = await member_site()
    print('后台：http://127.0.0.1:%d/?key=%s' % (dash.port, dash.token))
    print('成员站登录：角色名 Aria，密码 %s（虚构成员，每次启动都会换）' % password)
    print('按 Ctrl+C 结束。', flush=True)
    try:
        await asyncio.Event().wait()
    finally:
        await site.cleanup()
        await runner.cleanup()


def discord():
    os.environ['GUILDKIT_DISCORD_TOKEN'] = token('discord')
    os.environ['GUILDKIT_DISCORD_GUILD'] = str(setting('discord', 'server_id'))
    for key, name in (('private', 'PRIVATE'), ('channels', 'CHANNELS'), ('categories', 'CATEGORIES'), ('category_names', 'CATEGORY_NAMES')):
        value = setting('discord', key, None)
        if value is not None:
            os.environ['GUILDKIT_DISCORD_' + name] = ','.join(map(str, value)) if isinstance(value, list) else str(value)
    from discord_bot import main as start
    start()


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    if command not in ('demo', 'check', 'run', 'discord'):
        raise SystemExit(__doc__.strip())
    environment()
    if command == 'demo':
        work = demo
    else:
        problems = check()
        if problems:
            raise SystemExit('还有要改的地方：\n- ' + '\n- '.join(problems))
        if command == 'check':
            print('配置没有问题：公会 %s，区服 %s。' % (brand.GAME_NAME, brand.REGION_LABEL))
            for section in ('kook', 'discord'):
                if setting(section, 'token_file'):
                    token(section)
                    print('令牌文件可用：' + section)
            return
        if command == 'discord':
            return discord()
        work = run
    try:
        asyncio.run(work())
    except KeyboardInterrupt:
        print('\n已停止。')


if __name__ == '__main__':
    main()
