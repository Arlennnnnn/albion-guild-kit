"""机器人：本机运行的 KOOK 入门机器人。"""
import brand
from brand import T as _T
import asyncio
import ctypes
from ctypes import wintypes
import getpass
import logging
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
SECRET = brand.data('token.secret')


class Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]


def protect(data, decrypt=False):
    """使用 Windows 当前用户凭据加密，避免明文保存密钥。"""
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    result = Blob()
    api = ctypes.windll.crypt32
    if decrypt:
        ok = api.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result))
    else:
        ok = api.CryptProtectData(ctypes.byref(source), _T('⟦bot_en⟧ KOOK'), None, None, None, 1, ctypes.byref(result))
    if not ok:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(result.data)


def read_token():
    if SECRET.exists() and '--reset-token' not in sys.argv:
        try:
            return protect(SECRET.read_bytes(), decrypt=True).decode('utf-8')
        except OSError:
            print('原密钥无法读取，请重新输入。')
    print('请从 KOOK 开发者后台复制机器人 Token。不要把密钥发到聊天里。')
    print('粘贴后按回车；输入不显示字符是正常的。')
    token = getpass.getpass('机器人 Token：').strip()
    if not token or any(c.isspace() for c in token):
        raise ValueError('密钥为空或含空格，请重新启动并完整粘贴。')
    SECRET.write_bytes(protect(token.encode('utf-8')))
    print('密钥已使用 Windows 加密保存在本机。')
    return token


def reply_for(content):
    content = re.sub(r'\(met\)\d+\(met\)', '', content).strip()
    if content in ('你好', '/你好', _T('⟦bot⟧你好'), '/hello'):
        return _T('你好，我是⟦bot⟧，我上线啦！')
    if content in ('帮助', '/帮助', '/help'):
        return _T('我是⟦bot⟧！/绑定 游戏角色名 申请账号绑定；/绑定状态 查询审批；/抽奖帮助 查看抽奖；/奖励帮助 查看截图奖励；/⟦coin⟧ 查看账户；/阿尔比恩帮助 查看⟦region⟧战报。')
    return None


def from_home(giveaways, guild):
    """只处理本公会服务器的消息；私聊(没有服务器)照旧。别人的服务器一律不理。"""
    home = giveaways.home()
    if guild and not home and not getattr(giveaways, 'home_warned', False):
        giveaways.home_warned = True
        print('还没配置本公会的 KOOK 服务器，暂不处理服务器里的消息。请先在后台“虹吸库存”的通知设置里选好服务器。', flush=True)
    return not guild or str(guild) == home


def make_bot(token, guild_scope=None, dashboard_port=8765):
    from khl import Bot, EventTypes, Message, MessageTypes
    from giveaway import Giveaways
    from albion import Albion
    bot = Bot(token=token)
    bot.guild_scope=str(guild_scope) if guild_scope else None
    if bot.guild_scope:
        from test_scope import install_scope
        install_scope(bot.client.gate,bot.guild_scope)
    bot.giveaways = Giveaways(bot)
    bot.albion = Albion(bot, bot.giveaways.admin)
    bot.albion.guild_scope=bot.guild_scope
    bot.giveaways.reward_accounts = bot.albion.rewards
    from dashboard import Dashboard
    bot.dashboard = Dashboard(bot)
    bot.dashboard.port=dashboard_port
    from offline_requests import OfflineRequests
    bot.offline = OfflineRequests(bot.albion)

    @bot.on_event(EventTypes.ADDED_REACTION)
    async def on_reaction(_bot, event):
        if bot.guild_scope:
            from test_scope import event_in_scope
            if not await event_in_scope(bot.client.gate,event,bot.guild_scope):return
        await bot.giveaways.reaction_added(event)

    @bot.on_event(EventTypes.DELETED_REACTION)
    async def on_reaction_removed(_bot, event):
        if bot.guild_scope:
            from test_scope import event_in_scope
            if not await event_in_scope(bot.client.gate,event,bot.guild_scope):return
        await bot.giveaways.reaction_removed(event)

    @bot.on_event(EventTypes.MESSAGE_BTN_CLICK)
    async def on_approval_click(_bot,event):
        if bot.guild_scope:
            from test_scope import event_in_scope
            if not await event_in_scope(bot.client.gate,event,bot.guild_scope):return
        await bot.albion.duties.click(event)
        await bot.albion.gear.click(event)
        await bot.albion.approvals.click(event)

    @bot.on_message()
    async def respond(msg: Message):
        if bot.guild_scope and str(msg.extra.get('guild_id') or '')!=bot.guild_scope:
            return
        if not from_home(bot.giveaways, msg.extra.get('guild_id')):
            return
        if msg.type not in (MessageTypes.TEXT, MessageTypes.KMD) or msg.author.bot:
            return
        if await bot.offline.handle_live(msg):
            return
        if await bot.dashboard.handle(msg):
            return
        if await bot.giveaways.handle(msg):
            return
        if await bot.albion.handle(msg):
            return
        reply = reply_for(msg.content or '')
        if reply:
            try:
                await msg.reply(('【测试版】\n' if bot.guild_scope else '')+reply)
                print(_T('⟦bot⟧已回复一条消息。'), flush=True)
            except Exception:
                print(_T('回复失败：请检查⟦bot⟧在该频道的查看频道、发送消息权限。'), flush=True)

    return bot


async def run(token, guild_scope=None, dashboard_port=8765):
    # 在运行中的事件循环内创建组件，兼容新版 Python。
    bot = make_bot(token,guild_scope,dashboard_port)
    print(_T('正在连接 KOOK。请在 KOOK 中查看⟦bot⟧是否上线。'), flush=True)
    print('上线后发送 /抽奖帮助 或 /阿尔比恩帮助 查看用法。', flush=True)
    print('运行期间请保留此窗口；关闭窗口或按 Ctrl+C 即可停止。', flush=True)
    workers = [asyncio.create_task(bot.giveaways.worker()), asyncio.create_task(bot.albion.worker()),asyncio.create_task(bot.albion.approvals.worker()),asyncio.create_task(bot.albion.coin_notify.worker()),asyncio.create_task(bot.albion.siphon.worker()),asyncio.create_task(bot.offline.worker()),asyncio.create_task(bot.albion.attendance.worker())]
    from guild_membership import MembershipTracker
    workers.append(asyncio.create_task(MembershipTracker(bot.dashboard).worker()))
    from kill_feed import KillFeed
    workers.append(asyncio.create_task(KillFeed(bot.dashboard).worker()))
    try:
        try:
            await bot.dashboard.start()
        except OSError:
            print(_T(f'公会后台未启动：本机{dashboard_port}端口可能被占用。⟦bot⟧机器人仍继续运行。'),flush=True)
            await bot.dashboard.close()
        await bot.start()
    finally:
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        await bot.dashboard.close()
        await bot.albion.close()
        bot.giveaways.store.db.close()


def main():
    logging.basicConfig(level=logging.CRITICAL)
    print(_T('=== ⟦bot⟧ KOOK 机器人 ==='))
    if '--check' in sys.argv:
        import khl
        assert reply_for('你好') == _T('你好，我是⟦bot⟧，我上线啦！')
        assert reply_for('(met)123(met) 你好') == reply_for('你好')
        assert reply_for('普通聊天') is None
        sample = b'local-check-only'
        assert protect(protect(sample), decrypt=True) == sample
        asyncio.run(check_bot())
        print('本机检查通过：组件、回复规则、密钥加密。未连接 KOOK。')
        return
    if (ROOT/'cloud-cutover.pending').exists():
        print(_T('⟦bot⟧正在迁移至云服务器，本机启动已暂停，避免两端重复运行。'))
        print(_T('如需回退，请先确认云端⟦bot⟧已停止，再处理 cloud-cutover.pending。'))
        return
    try:
        # 同一目录只允许一个进程运行，防止重复开奖。
        import msvcrt
        lock_file = brand.data('running.lock').open('a+b')
        lock_file.seek(0)
        try:
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print(_T('⟦bot⟧已经在运行，请先关闭原来的运行窗口。'))
            return
        asyncio.run(run(read_token()))
    except KeyboardInterrupt:
        print(_T('\n⟦bot⟧已停止。'))
    except Exception:
        print('启动未完成：请检查网络、WebSocket 模式和 Token。')
        print('如果需要重新填写密钥，请双击“重新填写密钥.cmd”。')


async def check_bot():
    bot = make_bot('local-check-only')
    await bot.albion.close()
    bot.giveaways.store.db.close()


if __name__ == '__main__':
    main()
