"""Discord 传输适配层：让现有（面向 KOOK 写的）业务模块不改代码就能往 Discord 发消息。

业务模块发消息的方式是 `await engine.send(api.Message.create(type=..., target_id=..., temp_target_id=..., content=...))`，
这个请求对象只是 `route + params`。`engine.send` 是可以注入的，所以 Discord 这边只要提供一个 `exec_req(req)`：
- 把 KOOK 的 kmarkdown 文字转成 Discord markdown；
- 把 KOOK 卡片（header/section/context/container/action-group）转成 Embed + 按钮；
- “只有某人可见”(temp_target_id)：Discord 只有交互回应才能 ephemeral，所以文字命令的私密回复走私信，私信发不出就在频道里发一条几十秒后自动删除的回复；
- 返回值保持和 KOOK 一致：{'msg_id': ...}（这里是 "频道ID:消息ID"，后面编辑消息时用得上）。

真正连接 Discord 的部分（discord.py）放在 Gateway 实现里，传输层本身不 import discord，方便单元测试。
"""
import contextvars
import json
import re

TEXT_LIMIT = 1900          # Discord 单条消息 2000 字，留余量
EMBED_DESC_LIMIT = 3800
EMBED_TOTAL_LIMIT = 5600
MAX_EMBEDS = 10
BUTTON_STYLES = {'primary': 1, 'secondary': 2, 'success': 3, 'danger': 4, 'info': 1, 'warning': 2, 'none': 2}


def normalize_mentions(content):
    """Discord 的 <@id>/<#id>/<@&id> 提及 -> 业务模块（按 KOOK 写的）认识的格式。"""
    text = str(content or '')
    text = re.sub(r'<@&(\d+)>', r'(rol)\1(rol)', text)
    text = re.sub(r'<@!?(\d+)>', r'(met)dc:\1(met)', text)
    return re.sub(r'<#(\d+)>', r'(chn)\1(chn)', text)


class DMBlocked(Exception):
    """对方关闭了私信 / 机器人无法私信对方。"""


class UnsupportedRoute(NotImplementedError):
    """这条 KOOK 请求还没有对应的 Discord 实现（后面的阶段再补）。"""


# ---------------------------------------------------------------- 文字
def km_to_md(text):
    """KOOK kmarkdown -> Discord markdown。"""
    text = str(text or '')
    text = re.sub(r'\(met\)all\(met\)', '@everyone', text)
    text = re.sub(r'\(met\)here\(met\)', '@here', text)
    text = re.sub(r'\(met\)dc:(\d+)\(met\)', r'<@\1>', text)          # Discord 成员
    text = re.sub(r'\(met\)(\d+)\(met\)', r'用户\1', text)             # KOOK 成员：在 Discord 里没法 @，写成普通文字
    text = re.sub(r'\(chn\)(\d+)\(chn\)', r'<#\1>', text)
    text = re.sub(r'\(rol\)(\d+)\(rol\)', r'<@&\1>', text)
    text = re.sub(r'\(font\)(.*?)\(font\)\[\w+\]', r'\1', text, flags=re.S)
    text = re.sub(r'\(ins\)(.*?)\(ins\)', r'__\1__', text, flags=re.S)
    text = re.sub(r'\(spl\)(.*?)\(spl\)', r'||\1||', text, flags=re.S)
    text = re.sub(r'\(emj\)([^()]*)\(emj\)\[[^\]]*\]', r':\1:', text)
    return text


def chunks(text, limit=TEXT_LIMIT):
    text = str(text or '')
    if len(text) <= limit:
        return [text] if text else []
    out, current = [], ''
    for line in text.split('\n'):
        while len(line) > limit:
            if current:
                out.append(current)
                current = ''
            out.append(line[:limit])
            line = line[limit:]
        if len(current) + len(line) + 1 > limit and current:
            out.append(current)
            current = ''
        current = current + '\n' + line if current else line
    if current:
        out.append(current)
    return out


# ---------------------------------------------------------------- 卡片
def _plain(node):
    if isinstance(node, dict) and node.get('type') == 'paragraph':          # KOOK 的多列文字：Discord 里按行排列
        return '\n'.join(_plain(f) for f in node.get('fields', []))
    if isinstance(node, dict):
        content = node.get('content', '')
        return km_to_md(content) if node.get('type') == 'kmarkdown' else str(content)
    return km_to_md(node)


def _color(value):
    try:
        return int(str(value).lstrip('#'), 16)
    except (TypeError, ValueError):
        return None


def card_to_payload(card_json):
    """KOOK 卡片消息(JSON 字符串或已解析的列表) -> {'embeds': [...], 'components': [[button,...],...]}。"""
    cards = json.loads(card_json) if isinstance(card_json, str) else card_json
    cards = cards if isinstance(cards, list) else [cards]
    embeds, rows = [], []
    for card in cards:
        embed = {'description': ''}
        accessory = []          # 跟在 section 后面的按钮（KOOK 的 accessory），Discord 里按顺序排成按钮行
        color = _color(card.get('color'))
        if color is not None:
            embed['color'] = color
        footer, image_urls = [], []
        lines = []
        for module in card.get('modules', []):
            kind = module.get('type')
            if kind == 'header':
                title = _plain(module.get('text'))
                if 'title' in embed:
                    lines.append('**' + title + '**')
                else:
                    embed['title'] = title[:250]
            elif kind == 'section':
                text = _plain(module.get('text'))
                lines.append(text)
                button = module.get('accessory')
                if isinstance(button, dict) and button.get('type') == 'button':
                    label = (_plain(button.get('text')) + ' · ' + text.replace('\n', ' '))[:80]      # Discord 的按钮不能紧挨着文字，所以把这一行的内容写进按钮名里
                    accessory.append({'type': 'button', 'label': label, 'custom_id': str(button.get('value', ''))[:100], 'style': BUTTON_STYLES.get(button.get('theme', 'primary'), 1)})
            elif kind == 'context':
                for element in module.get('elements', []):
                    if element.get('type') == 'image':
                        continue
                    footer.append(_plain(element))
            elif kind in ('container', 'image-group'):
                for element in module.get('elements', []):
                    if element.get('type') == 'image' and element.get('src'):
                        image_urls.append(element['src'])
            elif kind == 'divider':
                lines.append('─' * 12)
            elif kind == 'countdown':       # KOOK 的倒计时：Discord 用相对时间戳，客户端自己读秒
                end = int(module.get('endTime') or 0) // 1000
                if end:
                    lines.append('⏳ 距开奖 <t:%d:R>（<t:%d:f>）' % (end, end))
            elif kind == 'action-group':
                for i in range(0, len(accessory), 5):
                    rows.append(accessory[i:i + 5])
                accessory = []
                row = []
                for button in module.get('elements', []):
                    if button.get('type') != 'button':
                        continue
                    label = _plain(button.get('text'))[:80] or '·'
                    if button.get('click') == 'link' and button.get('value'):
                        row.append({'type': 'link', 'label': label, 'url': button['value']})
                    else:
                        row.append({'type': 'button', 'label': label, 'custom_id': str(button.get('value', ''))[:100], 'style': BUTTON_STYLES.get(button.get('theme', 'primary'), 1)})
                for i in range(0, len(row), 5):
                    rows.append(row[i:i + 5])
        for i in range(0, len(accessory), 5):
            rows.append(accessory[i:i + 5])
        embed['description'] = '\n'.join(x for x in lines if x)[:EMBED_DESC_LIMIT]
        if footer:
            embed['footer'] = {'text': ' · '.join(footer)[:2000]}
        if image_urls:
            embed['image'] = {'url': image_urls[0]}
        embeds.append(embed)
        for url in image_urls[1:]:
            embeds.append({'image': {'url': url}, **({'color': color} if color is not None else {})})
    embeds = embeds[:MAX_EMBEDS]
    total = 0
    for embed in embeds:      # Discord 对一条消息里所有 embed 的总字符数有上限
        size = len(embed.get('title', '')) + len(embed.get('description', '')) + len(embed.get('footer', {}).get('text', ''))
        if total + size > EMBED_TOTAL_LIMIT:
            allowed = max(0, EMBED_TOTAL_LIMIT - total - len(embed.get('title', '')) - len(embed.get('footer', {}).get('text', '')))
            embed['description'] = embed.get('description', '')[:allowed]
            size = len(embed.get('title', '')) + len(embed.get('description', '')) + len(embed.get('footer', {}).get('text', ''))
        total += size
    return {'embeds': embeds, 'components': rows[:5]}


# ---------------------------------------------------------------- 传输
def encode_id(channel_id, message_id):
    return '%s:%s' % (channel_id, message_id)


def decode_id(value):
    channel, _, message = str(value).partition(':')
    if not channel or not message:
        raise ValueError('消息编号格式不对。')
    return channel, message


def user_of(value):
    """业务层的用户 ID（Discord 用户是 "dc:<id>"）-> Discord 用户 ID；不是 Discord 用户就返回 None。"""
    value = str(value or '')
    return value[3:] if value.startswith('dc:') else None


class DiscordTransport:
    """gateway 需要提供（都是 async）：
       send(channel_id, text=None, embeds=None, components=None, reply_to=None) -> message_id
       send_dm(user_id, text=None, embeds=None, components=None) -> (私信频道ID, 消息ID)   （发不了抛 DMBlocked）
       edit(channel_id, message_id, text=None, embeds=None, components=None)
       delete_later(channel_id, message_id, seconds)
    """

    def __init__(self, gateway, private='dm', private_seconds=30):
        self.gateway = gateway
        self.private = private            # 'dm' 私信优先；'channel' 直接在频道里发自动删除的回复
        self.private_seconds = private_seconds
        # 处理按钮点击时设置：{'user': Discord用户ID, 'send': async(text,embeds,components)->message_id}，这时给点击者的私密回复走交互的 ephemeral（只有本人可见，最可靠）
        self.interaction = contextvars.ContextVar('discord_interaction', default=None)
        self.origin = {}                  # 私信里的消息 -> 命令最初所在的服务器频道（私信里点按钮时，业务模块要按原频道核对）

    @staticmethod
    def build(content, message_type):
        """内容 -> (文字列表, payload)。type 10 是卡片，其余是文字。"""
        if int(message_type or 1) == 10:
            payload = card_to_payload(content)
            return [], payload
        return chunks(km_to_md(content)), {'embeds': [], 'components': []}

    async def _send_all(self, deliver, texts, payload):
        last = None
        if texts:
            for i, text in enumerate(texts):
                final = i == len(texts) - 1       # 卡片内容和按钮跟在最后一段文字上
                last = await deliver(text=text, embeds=(payload['embeds'] or None) if final else None, components=(payload['components'] or None) if final else None)
        else:
            last = await deliver(text=None, embeds=payload['embeds'] or None, components=payload['components'] or None)
        return last

    async def exec_req(self, req):
        route = req.route
        params = req.params if isinstance(req.params, dict) else {}
        body = params.get('json') or params.get('params') or {}      # POST 的内容在 json 里，GET（如 message/view）的参数在 params 里
        if route == 'message/create':
            return await self._create(body)
        if route == 'direct-message/create':
            user = user_of(body.get('target_id')) or str(body.get('target_id', ''))
            texts, payload = self.build(body.get('content', ''), body.get('type', 1))
            dm_channel, message = await self._send_all(lambda **kw: self.gateway.send_dm(user, **kw), texts, payload)
            return {'msg_id': encode_id(dm_channel, message)}
        if route == 'channel/view':      # 补装用频道名称判断位置（KOOK 同形：只给 name）
            return {'name': await self.gateway.channel_name(body.get('target_id'))}
        if route == 'message/view':
            return await self._view(body)
        if route == 'message/list':
            return await self._list(body)
        if route == 'message/update':
            channel, message = decode_id(body.get('msg_id'))
            texts, payload = self.build(body.get('content', ''), body.get('type', 10 if str(body.get('content', '')).lstrip().startswith('[') else 1))
            await self.gateway.edit(channel, message, text=texts[0] if texts else None, embeds=payload['embeds'] or None, components=payload['components'] if payload['embeds'] else None)
            return {}
        raise UnsupportedRoute(route)

    async def _view(self, body):
        """返回 KOOK 消息详情同形的 dict：只有一张图 -> type 2；多张图 -> type 10 卡片；没有图 -> type 1。"""
        channel, message = decode_id(body.get('msg_id'))
        raw = await self.gateway.fetch_message(channel, message)
        images = [a['url'] for a in raw.get('attachments', []) if str(a.get('content_type') or '').startswith('image/') and a.get('url')]
        detail = {'id': encode_id(channel, message), 'channel_id': str(raw.get('channel_id', channel)), 'author': {'id': 'dc:' + str(raw.get('author_id'))}}
        if raw.get('reactions') is not None:       # 抽奖要读表情名单：{表情: [用户ID]} -> KOOK 同形的 reactions 列表
            detail['reactions'] = [{'emoji': {'id': key, 'name': key}, 'count': len(users), 'users': ['dc:' + str(u) for u in users]} for key, users in raw['reactions'].items()]
        if len(images) == 1:
            return {**detail, 'type': 2, 'content': images[0], 'attachments': {'url': images[0]}}
        if images:
            card = [{'type': 'card', 'modules': [{'type': 'container', 'elements': [{'type': 'image', 'src': u} for u in images]}]}]
            return {**detail, 'type': 10, 'content': json.dumps(card)}
        return {**detail, 'type': 1, 'content': raw.get('content', '')}

    async def _list(self, body):
        """频道历史（最新的在前，和 KOOK 的 message/list 同形）：离线补收用它找机器人离线期间发来的申请。"""
        channel = str(body.get('target_id', ''))
        before = decode_id(body['msg_id'])[1] if body.get('msg_id') and body.get('flag') == 'before' else None
        rows = await self.gateway.list_messages(channel, before=before, limit=int(body.get('page_size') or 50))
        items = []
        for raw in rows:
            item = {'id': encode_id(channel, raw['id']), 'create_at': int(raw['created_ms']), 'type': 1, 'content': normalize_mentions(raw.get('content', '')),
                    'author': {'id': 'dc:' + str(raw['author_id']), 'bot': bool(raw.get('bot')), 'username': raw.get('author_name', '')}}
            if raw.get('reference_id'):
                item['quote'] = {'id': encode_id(channel, raw['reference_id'])}
            items.append(item)
        return {'items': items}

    async def _create(self, body):
        channel = str(body.get('target_id', ''))
        texts, payload = self.build(body.get('content', ''), body.get('type', 1))
        target = body.get('temp_target_id')
        reply_to = None
        if body.get('quote'):           # KOOK 的“引用”：Discord 里是回复那条消息（同一频道才有效）
            try:
                quote_channel, quote_message = decode_id(body['quote'])
                reply_to = quote_message if quote_channel == channel else None
            except ValueError:
                reply_to = None
        if not target:
            message = await self._send_all(lambda **kw: self.gateway.send(channel, reply_to=reply_to, **kw), texts, payload)
            return {'msg_id': encode_id(channel, message)}
        user = user_of(target)
        if not user:
            raise UnsupportedRoute('temp_target_id 不是 Discord 用户：%s' % target)
        return await self._private(channel, user, texts, payload)

    def _remember(self, key, channel):
        self.origin[key] = channel
        if len(self.origin) > 2000:
            self.origin.pop(next(iter(self.origin)))

    async def _private(self, channel, user, texts, payload):
        ctx = self.interaction.get()
        if ctx and ctx.get('user') == user:
            message = await self._send_all(lambda **kw: ctx['send'](**kw), texts, payload)
            key = encode_id(ctx.get('channel') or channel, message)
            self._remember(key, channel)
            return {'msg_id': key}
        if self.private == 'dm':
            try:
                dm_channel, message = await self._send_all(lambda **kw: self.gateway.send_dm(user, **kw), texts, payload)
                key = encode_id(dm_channel, message)
                self._remember(key, channel)
                return {'msg_id': key}
            except DMBlocked:
                pass
        # 私信发不了（或选择了频道模式）：频道里发一条提到本人的回复，过一会儿自动删除
        if texts:
            texts = ['<@%s> %s' % (user, texts[0])] + texts[1:]
        else:
            texts = ['<@%s>' % user]
        message = await self._send_all(lambda **kw: self.gateway.send(channel, **kw), texts, payload)
        await self.gateway.delete_later(channel, message, self.private_seconds)
        return {'msg_id': encode_id(channel, message)}

    async def reply(self, channel_id, content, message_type=1, reply_to=None):
        texts, payload = self.build(content, message_type)
        message = await self._send_all(lambda **kw: self.gateway.send(str(channel_id), reply_to=reply_to, **kw), texts, payload)
        return {'msg_id': encode_id(channel_id, message)}
