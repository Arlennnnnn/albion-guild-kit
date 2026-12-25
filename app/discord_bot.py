"""机器人 Discord 机器人入口：与 KOOK 机器人共用同一个数据库（albion.sqlite3），独立进程运行。

环境变量见 discord_settings.py（Token 只读环境变量或项目外的文件，不要发到聊天里，也不要写进项目文件或文档）。
启动前先运行 python discord_preflight.py 自检；联调步骤见 docs/Discord联调清单.md。
需要在 Discord 开发者后台开启 Message Content Intent，并把机器人邀请进服务器。
"""
import brand
from brand import T as _T
import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def build(client, guild_id, private='dm', db_path=None, giveaway_path=None, channels=(), categories=(), category_names=()):
    from albion import Albion
    from discord_gateway import DiscordGateway
    from discord_message import from_event
    from discord_router import Router
    from discord_transport import DiscordTransport
    gateway = DiscordGateway(client)
    transport = DiscordTransport(gateway, private=private)

    async def admin(msg):
        if getattr(msg, 'is_admin', None) is not None:
            return bool(msg.is_admin)
        return await gateway.member_is_admin(msg.extra.get('guild_id'), str(msg.author_id)[3:])    # 按钮点击者：现场查权限

    engine = Albion(None, admin, db_path or None, send=transport.exec_req, platform='discord')
    engine.guild_scope = str(guild_id)
    from discord_giveaway import DiscordGiveaways
    giveaways = DiscordGiveaways(guild_id, transport.exec_req, admin, reward_accounts=engine.rewards, path=giveaway_path or None)
    from dashboard import Dashboard
    dashboard = Dashboard(SimpleNamespace(albion=engine, light=True))       # 只用它的成员网站（激活入口）部分；网页服务由 KOOK 进程提供，不在这里启动
    from offline_requests import OfflineRequests
    offline = OfflineRequests(engine)
    router = Router(engine, guild_id, giveaways, dashboard.members, offline, channels, categories, category_names)
    engine.discord_extras = SimpleNamespace(dashboard=dashboard, offline=offline)
    return gateway, transport, engine, router, from_event, giveaways


def run(token, guild_id, private='dm', db_path=None, giveaway_path=None, channels=(), categories=(), category_names=()):
    import discord
    intents = discord.Intents.default()
    intents.message_content = True
    client = discord.Client(intents=intents,proxy=os.environ.get('GUILDKIT_OUTBOUND_PROXY') or None)
    gateway, transport, engine, router, from_event, giveaways = build(client, guild_id, private, db_path, giveaway_path, channels, categories, category_names)
    workers = []

    def save_voice():
        import discord_voice
        guild = client.get_guild(int(guild_id)) if str(guild_id).isdecimal() else None
        if guild is not None:
            try:
                discord_voice.save(engine.db, discord_voice.snapshot(guild))
            except Exception as error:
                print('记录 Discord 语音名单失败：', type(error).__name__, flush=True)

    async def voice_worker():
        while True:
            save_voice()
            await asyncio.sleep(30)

    @client.event
    async def on_voice_state_update(member, before, after):
        if member.guild and str(member.guild.id) == str(guild_id):
            save_voice()

    @client.event
    async def on_ready():
        print(_T('⟦bot⟧ Discord 已上线：'), client.user, flush=True)
        for joined in client.guilds:      # 方便核对：机器人到底在哪些服务器里（和 GUILDKIT_DISCORD_GUILD 是否对得上）
            print('已加入服务器：%s（%s）%s' % (joined.name, joined.id, '← 目标服务器' if str(joined.id) == str(guild_id) else ''), flush=True)
        if not any(str(g.id) == str(guild_id) for g in client.guilds):
            print('注意：机器人不在目标服务器里，请检查 GUILDKIT_DISCORD_GUILD 是否是邀请机器人的那个服务器。', flush=True)
        if not workers:
            workers.append(asyncio.create_task(engine.approvals.worker()))
            workers.append(asyncio.create_task(engine.coin_notify.worker()))
            workers.append(asyncio.create_task(engine.worker()))              # 自动战报推送（只推送 Discord 频道的订阅）
            workers.append(asyncio.create_task(engine.siphon.worker()))       # 虹吸补缴提醒（只发 Discord 的任务）
            workers.append(asyncio.create_task(giveaways.worker()))           # 抽奖开奖（只处理 Discord 的抽奖）
            workers.append(asyncio.create_task(engine.discord_extras.offline.worker()))     # 机器人离线期间的 /绑定、/奖励提交 补收
            workers.append(asyncio.create_task(voice_worker()))               # 语音频道名单，给后台 MASS 排位看

    @client.event
    async def on_message(message):
        if os.environ.get('GUILDKIT_DISCORD_DEBUG') == '1' and not message.author.bot:      # 联调诊断：只记录“有没有收到”，不记录消息内容
            print('收到消息：服务器=%s 频道=%s 内容长度=%d 目标服务器=%s' % (message.guild.id if message.guild else '私信', message.channel.id, len(message.content or ''), bool(message.guild and str(message.guild.id) == str(guild_id))), flush=True)
        if message.author.bot or not message.guild or str(message.guild.id) != str(guild_id):
            return
        try:
            await router.on_message(from_event(transport, gateway.message_to_raw(message)))
        except Exception as error:
            print('处理消息失败：', type(error).__name__, flush=True)

    def reaction_event(payload):
        return SimpleNamespace(body={'user_id': 'dc:%s' % payload.user_id, 'msg_id': '%s:%s' % (payload.channel_id, payload.message_id),
                                     'channel_id': str(payload.channel_id), 'emoji': {'id': str(payload.emoji)}})

    @client.event
    async def on_raw_reaction_add(payload):
        if not payload.guild_id or str(payload.guild_id) != str(guild_id) or (payload.member and payload.member.bot):
            return
        try:
            await giveaways.reaction_added(reaction_event(payload))
        except Exception as error:
            print('记录抽奖表情失败：', type(error).__name__, flush=True)

    @client.event
    async def on_raw_reaction_remove(payload):
        if not payload.guild_id or str(payload.guild_id) != str(guild_id):
            return
        try:
            await giveaways.reaction_removed(reaction_event(payload))
        except Exception as error:
            print('记录抽奖表情失败：', type(error).__name__, flush=True)

    @client.event
    async def on_interaction(interaction):
        if interaction.type != discord.InteractionType.component:
            return
        user = str(interaction.user.id)
        if interaction.guild:
            if str(interaction.guild.id) != str(guild_id):
                return
        elif not await gateway.is_member(guild_id, user):       # 私信里的按钮：必须是这个服务器的成员
            return
        msg_id = '%s:%s' % (interaction.channel_id, interaction.message.id)
        body = {'target_id': transport.origin.get(msg_id, str(interaction.channel_id)),      # 私信里点的按钮，按命令最初所在的服务器频道核对
                'msg_id': msg_id, 'user_id': 'dc:' + user, 'value': (interaction.data or {}).get('custom_id', '')}
        try:
            await interaction.response.defer(ephemeral=True)

            async def send(text=None, embeds=None, components=None):
                from discord_gateway import build_view
                message = await interaction.followup.send(content=text, embeds=[discord.Embed.from_dict(e) for e in embeds or []], view=build_view(components) or discord.utils.MISSING, ephemeral=True, wait=True)
                return message.id
            token_ = transport.interaction.set({'user': user, 'send': send, 'channel': str(interaction.channel_id)})
            try:
                await router.on_button(body)
            finally:
                transport.interaction.reset(token_)
        except Exception as error:
            print('处理按钮失败：', type(error).__name__, flush=True)

    client.run(token)


def main():
    from discord_settings import SettingsError, read_settings
    try:
        settings = read_settings(os.environ)
    except SettingsError as error:
        print(error)
        print('可以先运行 python discord_preflight.py 自检。')
        raise SystemExit(2)
    run(settings['token'], settings['guild'], settings['private'], settings['db'], settings['giveaway_db'], settings['channels'], settings['categories'], settings['category_names'])

if __name__ == '__main__':
    main()
