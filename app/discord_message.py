"""Discord 消息适配：做成和 khl 消息对象一样的接口（content / author_id / target_id / extra['guild_id'] / id / reply），
业务模块里 `msg.author_id`、`msg.extra.get('guild_id')`、`await msg.reply(...)` 这些用法不用改。

author_id 一律写成 "dc:<Discord用户ID>"，和 KOOK 的纯数字 ID 区分开，见 AdminStore.member_for_user。
"""
import re
from types import SimpleNamespace
from discord_transport import encode_id, normalize_mentions


class DiscordMessage:
    def __init__(self, transport, *, content, author_id, channel_id, guild_id, message_id, author_name='', attachments=(), reference_id=None, category_id=None, category_name='',
                 is_admin=False, is_owner=False, is_bot=False, mentions=None):
        self.transport = transport
        self.content = normalize_mentions(content)
        self.author_id = 'dc:' + str(author_id)
        self.target_id = str(channel_id)
        self.id = encode_id(channel_id, message_id)
        self.message_id = str(message_id)
        self.extra = {'guild_id': str(guild_id or ''), 'category_id': str(category_id or ''), 'category_name': str(category_name or ''), 'attachments': [dict(a) for a in attachments], 'author': {'nickname': author_name, 'username': author_name},
                      'quote': {'id': encode_id(channel_id, reference_id)} if reference_id else None,
                      'mention_names': {'dc:' + str(k): list(v) for k, v in (mentions or {}).items()}}
        self.author = SimpleNamespace(id=self.author_id, username=author_name, nickname=author_name, bot=is_bot)
        self.is_admin = bool(is_admin or is_owner)     # 服主或有“管理员/管理服务器”权限
        self.is_owner = bool(is_owner)
        self.platform = 'discord'

    @staticmethod
    def normalize(content):
        """Discord 的 <@id>/<#id>/<@&id> 提及 -> 业务模块（按 KOOK 写的）认识的格式，回复时再由传输层转回 Discord。"""
        text = str(content or '')
        text = re.sub(r'<@&(\d+)>', r'(rol)\1(rol)', text)
        text = re.sub(r'<@!?(\d+)>', r'(met)dc:\1(met)', text)
        return re.sub(r'<#(\d+)>', r'(chn)\1(chn)', text)

    async def reply(self, content, **kwargs):
        """kwargs 里的 type 是 KOOK 的消息类型（10=卡片），其余（use_quote 等）按 Discord 的“回复”处理。"""
        message_type = kwargs.get('type', 1)
        if hasattr(message_type, 'value'):
            message_type = message_type.value
        reply_to = self.message_id if kwargs.get('use_quote', True) else None
        return await self.transport.reply(self.target_id, content, message_type, reply_to)


def from_event(transport, raw):
    """raw：由 Gateway 的 discord.py 实现整理好的普通 dict（这样转换逻辑可以不连 Discord 就测试）。"""
    return DiscordMessage(
        transport,
        content=raw.get('content', ''), author_id=raw['author_id'], channel_id=raw['channel_id'], guild_id=raw.get('guild_id'),
        message_id=raw['message_id'], author_name=raw.get('author_name', ''), attachments=raw.get('attachments', ()),
        reference_id=raw.get('reference_id'), category_id=raw.get('category_id'), category_name=raw.get('category_name', ''), is_admin=raw.get('is_admin', False), is_owner=raw.get('is_owner', False), is_bot=raw.get('is_bot', False), mentions=raw.get('mentions'))
