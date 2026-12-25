"""连接 Discord 的 Gateway 实现（需要 discord.py）。传输层/路由层都不 import discord，所以只有这个文件和 discord_bot.py 依赖它。

提供给 DiscordTransport 的接口：send / send_dm / edit / delete_later，另外给机器人入口提供：
member_is_admin、message_to_raw（把 discord.Message 整理成普通 dict，供 discord_message.from_event 使用）。
"""
import asyncio
import discord
from discord_transport import DMBlocked

MENTIONS = discord.AllowedMentions(users=True, roles=False, everyone=False, replied_user=False)
STYLES = {1: discord.ButtonStyle.primary, 2: discord.ButtonStyle.secondary, 3: discord.ButtonStyle.success, 4: discord.ButtonStyle.danger}


async def _noop(interaction):
    """按钮的点击统一在 on_interaction 里处理（这样机器人重启后，旧消息上的按钮依然有效）；View 里的回调什么都不做。"""
    return None


def build_view(components):
    if not components:
        return None
    view = discord.ui.View(timeout=None)
    for row_index, row in enumerate(components[:5]):
        for item in row[:5]:
            if item['type'] == 'link':
                view.add_item(discord.ui.Button(label=item['label'], url=item['url'], style=discord.ButtonStyle.link, row=row_index))
            else:
                button = discord.ui.Button(label=item['label'], custom_id=item['custom_id'], style=STYLES.get(item['style'], discord.ButtonStyle.primary), row=row_index)
                button.callback = _noop
                view.add_item(button)
    return view


def build_embeds(embeds):
    return [discord.Embed.from_dict(e) for e in embeds] if embeds else []


class DiscordGateway:
    def __init__(self, client):
        self.client = client
        self._tasks = set()

    async def _channel(self, channel_id):
        channel = self.client.get_channel(int(channel_id))
        return channel or await self.client.fetch_channel(int(channel_id))

    async def send(self, channel_id, text=None, embeds=None, components=None, reply_to=None):
        channel = await self._channel(channel_id)
        reference = discord.MessageReference(message_id=int(reply_to), channel_id=int(channel_id), fail_if_not_exists=False) if reply_to else None
        message = await channel.send(content=text, embeds=build_embeds(embeds), view=build_view(components), reference=reference, allowed_mentions=MENTIONS)
        return str(message.id)

    async def send_dm(self, user_id, text=None, embeds=None, components=None):
        try:
            user = self.client.get_user(int(user_id)) or await self.client.fetch_user(int(user_id))
            message = await user.send(content=text, embeds=build_embeds(embeds), view=build_view(components), allowed_mentions=MENTIONS)
            return str(message.channel.id), str(message.id)
        except (discord.Forbidden, discord.NotFound) as error:
            raise DMBlocked() from error

    async def edit(self, channel_id, message_id, text=None, embeds=None, components=None):
        channel = await self._channel(channel_id)
        message = await channel.fetch_message(int(message_id))
        await message.edit(content=text, embeds=build_embeds(embeds), view=build_view(components))

    async def delete_later(self, channel_id, message_id, seconds):
        async def run():
            try:
                await asyncio.sleep(seconds)
                channel = await self._channel(channel_id)
                message = await channel.fetch_message(int(message_id))
                await message.delete()
            except Exception:
                pass
        task = asyncio.create_task(run())
        self._tasks.add(task)      # 保存引用，避免任务被垃圾回收
        task.add_done_callback(self._tasks.discard)

    async def channel_name(self, channel_id):
        channel = await self._channel(channel_id)
        return str(getattr(channel, 'name', '') or '')

    async def fetch_message(self, channel_id, message_id):
        channel = await self._channel(channel_id)
        message = await channel.fetch_message(int(message_id))
        reactions = {}
        for reaction in message.reactions:       # 抽奖：每个表情下有哪些真人点过（机器人不算）
            reactions[str(reaction.emoji)] = [u.id async for u in reaction.users(limit=None) if not u.bot]
        return {'author_id': message.author.id, 'channel_id': message.channel.id, 'content': message.content, 'reactions': reactions,
                'attachments': [{'url': a.url, 'content_type': a.content_type} for a in message.attachments]}

    async def is_member(self, guild_id, user_id):
        guild = self.client.get_guild(int(guild_id))
        if not guild:
            return False
        try:
            return bool(guild.get_member(int(user_id)) or await guild.fetch_member(int(user_id)))
        except discord.NotFound:
            return False

    async def list_messages(self, channel_id, before=None, limit=50):
        channel = await self._channel(channel_id)
        rows = []
        async for message in channel.history(limit=limit, before=discord.Object(id=int(before)) if before else None):
            rows.append({'id': str(message.id), 'created_ms': int(message.created_at.timestamp() * 1000), 'content': message.content, 'author_id': message.author.id,
                         'author_name': getattr(message.author, 'display_name', message.author.name), 'bot': message.author.bot,
                         'reference_id': message.reference.message_id if message.reference else None})
        return rows

    async def member_is_admin(self, guild_id, user_id):
        guild = self.client.get_guild(int(guild_id))
        if not guild:
            return False
        if guild.owner_id == int(user_id):
            return True
        try:
            member = guild.get_member(int(user_id)) or await guild.fetch_member(int(user_id))
        except discord.NotFound:
            return False
        permissions = member.guild_permissions
        return bool(permissions.administrator or permissions.manage_guild)

    @staticmethod
    def message_to_raw(message):
        permissions = getattr(message.author, 'guild_permissions', None)
        guild = message.guild
        return {
            'content': message.content, 'author_id': message.author.id, 'channel_id': message.channel.id, 'guild_id': guild.id if guild else None,
            'message_id': message.id, 'author_name': getattr(message.author, 'display_name', message.author.name),
            'attachments': [{'url': a.url, 'filename': a.filename, 'content_type': a.content_type} for a in message.attachments],
            'reference_id': message.reference.message_id if message.reference else None,
            'mentions': {str(m.id): [n for n in (getattr(m, 'display_name', None), getattr(m, 'global_name', None), getattr(m, 'name', None)) if n] for m in message.mentions},
            'category_id': getattr(message.channel, 'category_id', None) or getattr(getattr(message.channel, 'parent', None), 'category_id', None),      # 子区(thread)取父频道所在的分类
            'category_name': str(getattr(getattr(message.channel, 'category', None) or getattr(getattr(message.channel, 'parent', None), 'category', None), 'name', '') or ''),
            'is_admin': bool(permissions and (permissions.administrator or permissions.manage_guild)),
            'is_owner': bool(guild and guild.owner_id == message.author.id), 'is_bot': message.author.bot}
