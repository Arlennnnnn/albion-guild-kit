"""持久化的表情抽奖。所有时间明确使用北京时间。"""
import brand
from brand import T as _T
import asyncio
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
from khl import api

BEIJING = timezone(timedelta(hours=8))
HELP = (_T('抽奖用法（仅服主或拥有管理员权限的成员可发起）：\n'
        '/抽奖 奖品 | 中奖人数 | 开奖时间\n'
        '例：/抽奖 奶茶一杯 | 2 | 5分钟\n'
        '⟦coin⟧：/抽奖 ⟦coin⟧2m | 2 | 5分钟（每位中奖者2m，自动入账）\n'
        '也支持：/抽奖 奶茶一杯 | 2 | 2026-11-13 20:00\n'
        '时间按北京时间。点击抽奖消息下的任意表情参加；取消全部表情退出。\n'
        '/抽奖列表：查看本频道抽奖\n/取消抽奖 编号：取消尚未开奖的抽奖。\n'
        '/补充参与 编号 用户ID…：个别表情名单 KOOK 读不出而卡住时，管理员补入这些人的 ID。先预览，再用验证码确认，结果会公开注明。\n'
        '/强制开奖 编号：补不全名单时，按可核实名单开奖。同样先预览再确认，结果会公开注明。'))


def parse_spec(text, now=None):
    now = now or datetime.now(BEIJING)
    parts = [p.strip() for p in text.split('|')]
    if len(parts) != 3:
        raise ValueError(HELP)
    prize, count, deadline = parts
    # 奖品使用纯文本展示，防止插入提及或链接语法。
    if not prize or len(prize) > 200 or any(c in prize for c in '\n\r'):
        raise ValueError('奖品请填写 1～200 字的一行文字。')
    if not count.isdecimal() or not 1 <= int(count) <= 50:
        raise ValueError('中奖人数请填写 1～50 的整数。')
    relative = re.fullmatch(r'(\d+)\s*(分钟|小时|天|秒)', deadline)
    if relative:
        seconds = int(relative[1]) * {'秒': 1, '分钟': 60, '小时': 3600, '天': 86400}[relative[2]]
        end = now + timedelta(seconds=seconds)
    else:
        try:
            end = datetime.strptime(deadline, '%Y-%m-%d %H:%M').replace(tzinfo=BEIJING)
        except ValueError:
            raise ValueError('开奖时间请填写“5分钟”或“2026-11-13 20:00”这样的格式。') from None
    if not 30 <= (end - now).total_seconds() <= 366 * 86400:
        raise ValueError('开奖时间需在 30 秒之后、366 天以内。')
    return prize, int(count), end.timestamp()


def eligible_users(users, deadline):
    if not isinstance(users, list):
        raise ValueError('参与名单格式异常，暂缓开奖。')
    ids = set()
    for user in users:
        if user.get('bot') or user.get('status', 0) not in (0, 1):
            continue
        uid = str(user.get('id', ''))
        if not uid.isdecimal():
            raise ValueError('参与者资料不完整，暂缓开奖。')
        # 缺少报名时间时不能判断是否逾期，禁止悄悄开奖。
        if not isinstance(user.get('reaction_time'), (int, float)):
            raise ValueError('KOOK 未返回报名时间，暂缓开奖。')
        if user['reaction_time'] <= deadline * 1000:
            ids.add(uid)
    return sorted(ids)


class ParticipantReadError(ValueError):
    """Keep an unreadable reaction from silently excluding its participants."""
    def __init__(self, blocked, readable):
        self.blocked=blocked;self.readable=sorted(readable)
        super().__init__('特殊表情参与名单无法读取，已保留原抽奖，需核实名单后开奖。')


def recover_verified_reactions(item, candidates, blocked):
    return blocked


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS giveaways (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
        self.db.commit()

    def put(self, item):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO giveaways VALUES (?, ?)',
                            (item['id'], json.dumps(item, ensure_ascii=False)))

    def all(self):
        return [json.loads(row[0]) for row in self.db.execute('SELECT data FROM giveaways ORDER BY rowid')]

    def active(self):
        """只取进行中（open/selected）的抽奖：开奖循环每秒都要看，不必把所有历史抽奖都解析一遍。"""
        return [json.loads(row[0]) for row in self.db.execute("SELECT data FROM giveaways WHERE json_extract(data,'$.state') IN ('open','selected') ORDER BY rowid")]


def display_time(timestamp):
    return datetime.fromtimestamp(timestamp, BEIJING).strftime('%Y-%m-%d %H:%M:%S')


def safe_prize(prize):
    # 结果用 KMarkdown 发送，因此清除所有可执行提及标记。
    return re.sub(r'([\\`*_\[\]()~>])', r'\\\1', prize)


def announcement(item):
    prize = safe_prize(item['prize'])
    return (_T(f'🎉 **⟦bot⟧抽奖｜{item["id"]}**\n奖品：{prize}\n'
            f'中奖人数：{item["count"]} 人\n开奖时间：{display_time(item["deadline"])}（北京时间）\n'
            '点击本条消息下方的任意表情参加；多个表情只计一个名额。\n'
            '取消自己在本消息下的全部表情即退出。报名成功会收到仅本人可见的提示。\n'
            '仅截止时间前点击的成员有效，机器人不参与。\n'
            '若⟦bot⟧离线，将恢复后补开奖；报名表情请保留至结果公布。'))


def result_text(item):
    mentions = '、'.join(f'(met){uid}(met)' for uid in item['winners'])
    detail = f'恭喜 {mentions}！' if mentions else '没有有效参与者，本次无人中奖。'
    extra = '\n参与人数不足，已从有效参与者中全部选出。' if 0 < len(item['candidates']) < item['count'] else ''
    return (_T(f'🎊 **⟦bot⟧抽奖结果｜{item["id"]}**\n奖品：{safe_prize(item["prize"])}\n'
            f'有效参与人数：{len(item["candidates"])}\n{detail}{extra}{forced_note(item)}{manual_note(item)}'))


def manual_note(item):
    """Public disclosure when an administrator added participants whose reactions KOOK could not list."""
    manual = item.get('manual')
    if not manual or not manual.get('ids'):
        return ''
    return f'\n管理员补充了 {len(manual["ids"])} 位参与者（对应的表情名单 KOOK 无法读取）。'


def forced_note(item):
    """Public disclosure when an administrator drew from the verifiable list only."""
    forced = item.get('forced')
    if not forced:
        return ''
    blocked = forced.get('blocked') or []
    people = sum(int(b.get('count') or 0) for b in blocked)
    return (f'\n管理员已确认强制开奖：有 {len(blocked)} 种表情的参与名单无法读取（共 {people} 人次），'
            '这些参与未计入本次抽取。')


def card_json(modules, theme='none'):
    return json.dumps([{'type': 'card', 'theme': theme, 'size': 'lg', 'modules': modules}], ensure_ascii=False)


def section(text, kind='plain-text'):
    return {'type': 'section', 'text': {'type': kind, 'content': text}}


def caption(text):
    return {'type': 'context', 'elements': [{'type': 'plain-text', 'content': text}]}


def is_card(item):
    return item.get('format', '').startswith('card-')


def panel(modules, color):
    return {'type': 'card', 'theme': 'primary', 'color': color, 'size': 'sm', 'modules': modules}


RED = '#E5484D'
BLUE = '#369EAD'
GOLD = '#D99A2B'


def giveaway_card(item, now=None, state='open'):
    now = time.time() if now is None else now
    modules = [
        caption(_T('⟦bot⟧ · 幸运抽奖')),
    ]
    modules.append({'type': 'section', 'text': {'type': 'paragraph', 'cols': 3, 'fields': [
        {'type': 'kmarkdown', 'content': f'奖品\n**{safe_prize(item["prize"])}**'},
        {'type': 'kmarkdown', 'content': f'中奖人数\n**{item["count"]} 位**'},
        {'type': 'plain-text', 'content': f'开奖时间 · 北京\n{display_time(item["deadline"])}'},
    ]}})
    if state == 'open':
        if item['deadline'] > now + 3:
            modules.append({'type': 'countdown', 'mode': 'hour',
                          'endTime': int(item['deadline'] * 1000)})
        else:
            modules.append(section('正在揭晓…'))
        modules.append(caption(f'任意表情参与 · 每人一次 · {item["id"]}'))
    else:
        modules.append(caption(f'{"已开奖" if state == "done" else "已取消"} · {item["id"]}'))
    return json.dumps([{'type': 'card', 'theme': 'primary', 'color': RED, 'size': 'lg', 'modules': modules}], ensure_ascii=False)


def result_card(item):
    modules = [
        caption(_T('⟦bot⟧ · 幸运揭晓')),
        section(f'🎁 **{safe_prize(item["prize"])}**　·　👤 **{len(item["winners"])} 位中奖**', 'kmarkdown'),
    ]
    if item['winners']:
        for offset in range(0, len(item['winners']), 10):
            modules.append(section('、'.join(f'(met){uid}(met)'
                           for uid in item['winners'][offset:offset + 10]), 'kmarkdown'))
    else:
        modules.append(section('没有有效参与者，下次再见。'))
    modules.append(caption(f'参与 {len(item["candidates"])} 人 · {item["id"]}'))
    if item.get('forced'):
        modules.append(caption(forced_note(item).strip()))
    if manual_note(item):
        modules.append(caption(manual_note(item).strip()))
    if item.get('coin_amount'):
        modules.append(caption(_T('⟦coin⟧奖励已登记；已绑定角色自动入账，未绑定者绑定后补入。')))
    return json.dumps([panel(modules, RED)], ensure_ascii=False)


class PlatformStore:
    """同一个抽奖库(giveaways.sqlite3)里 KOOK 和 Discord 的抽奖各自只看自己平台的（旧抽奖没有 platform 字段 = KOOK）。"""
    def __init__(self, store, platform):
        self._store = store
        self.platform = platform

    def all(self):
        return [i for i in self._store.all() if i.get('platform', 'kook') == self.platform]

    def active(self):
        return [i for i in self._store.active() if i.get('platform', 'kook') == self.platform]

    def put(self, item):
        item.setdefault('platform', self.platform)
        self._store.put(item)

    def __getattr__(self, name):
        return getattr(self._store, name)


class Giveaways:
    platform = 'kook'
    platform_label = 'KOOK'

    def __init__(self, bot, path=None, request=None):
        self.bot = bot
        self.store = PlatformStore(Store(path or brand.data('giveaways.sqlite3')), self.platform)
        self.request = request or bot.client.gate.exec_req
        self.lock = asyncio.Lock()

    async def call(self, req):
        try:
            return await asyncio.wait_for(self.request(req), timeout=25)
        except Exception as error:
            # 只记录接口、错误类别和错误码，不记录请求参数、消息或凭据。
            record = {'time': display_time(time.time()), 'route': req.route,
                      'error_type': type(error).__name__, 'code': getattr(error, 'err_code', None)}
            try:
                with brand.data('errors.log').open('a', encoding='utf-8') as log:
                    log.write(json.dumps(record, ensure_ascii=False) + '\n')
            except OSError:
                pass
            raise

    def home(self):
        """本公会的服务器 ID；还没配置时返回空。"""
        scope = getattr(self.bot, 'guild_scope', None)
        if scope:
            return str(scope)
        siphon = getattr(getattr(self.bot, 'albion', None), 'siphon', None)
        return str(siphon.config().get('guild') or '') if siphon else ''

    async def admin(self, msg):
        guild_id = msg.extra.get('guild_id')
        if not guild_id:
            return False
        home = self.home()
        if home and str(guild_id) != home:
            return False
        guild = await self.call(api.Guild.view(guild_id=guild_id))
        if str(guild['master_id']) == str(msg.author_id):
            return True
        user = await self.call(api.User.view(user_id=msg.author_id, guild_id=guild_id))
        roles = set(map(str, user.get('roles', [])))
        page = 1
        while True:
            data = await self.call(api.GuildRole.list(guild_id=guild_id, page=page, page_size=50))
            if any(str(role['role_id']) in roles and int(role['permissions']) & 1 for role in data['items']):
                return True
            if page >= data.get('meta', {}).get('page_total', 1):
                return False
            page += 1

    async def handle(self, msg):
        text = (msg.content or '').strip()
        if not (text in ('抽奖帮助', '/抽奖帮助', '/抽奖', '/抽奖列表') or text.startswith(('/抽奖 ', '/取消抽奖 ', '/强制开奖 ', '/确认强制开奖 ', '/补充参与 ', '/确认补充 '))):
            return False
        if text in ('抽奖帮助', '/抽奖帮助', '/抽奖'):
            await msg.reply(HELP)
            return True
        if not msg.extra.get('guild_id'):
            await msg.reply('请在服务器的文字频道内操作抽奖。')
            return True
        if text == '/抽奖列表':
            items = [i for i in self.store.all() if i['channel'] == msg.target_id and i['state'] not in ('done', 'cancelled')]
            await msg.reply('\n'.join(f'{i["id"]}｜{i["prize"]}｜{display_time(i["deadline"])} 北京时间' for i in items[-15:]) or '本频道没有进行中的抽奖。')
            return True
        stage = '检查管理员身份'
        try:
            if not await self.admin(msg):
                await msg.reply('只有服务器服主或拥有“管理员”权限的成员可以发起或取消抽奖。')
                return True
            async with self.lock:
                if text.startswith('/取消抽奖 '):
                    stage = '取消抽奖'
                    identifier = text.removeprefix('/取消抽奖 ').strip()
                    item = next((i for i in self.store.all() if i['id'] == identifier and i['channel'] == msg.target_id), None)
                    if not item or item['state'] != 'open' or time.time() >= item['deadline']:
                        await msg.reply('没有找到本频道尚未截止的抽奖，请检查编号。')
                    else:
                        item['state'] = 'cancelled'
                        self.store.put(item)
                        await msg.reply(f'抽奖 {identifier} 已取消，不会开奖。')
                        try:
                            content = giveaway_card(item, state='cancelled') if is_card(item) else f'抽奖 {identifier} 已由管理员取消。'
                            await self.call(api.Message.update(msg_id=item['message'], content=content))
                        except Exception:
                            print(f'抽奖 {identifier} 已取消，原消息更新失败。', flush=True)
                elif text.startswith('/强制开奖 '):
                    stage = '预览强制开奖'
                    await self.force_preview(msg, text.removeprefix('/强制开奖 ').strip())
                elif text.startswith('/补充参与 '):
                    stage = '预览补充名单'
                    parts = text.removeprefix('/补充参与 ').replace(',', ' ').replace('，', ' ').replace('、', ' ').split()
                    if len(parts) < 2:
                        await msg.reply('用法：/补充参与 编号 用户ID [用户ID…]，用空格分开。')
                    else:
                        await self.supplement_preview(msg, parts[0], parts[1:])
                elif text.startswith('/确认补充 '):
                    stage = '确认补充名单'
                    parts = text.removeprefix('/确认补充 ').split()
                    if len(parts) != 2:
                        await msg.reply('用法：/确认补充 编号 验证码（先发送 /补充参与 编号 用户ID… 获取验证码）。')
                    else:
                        await self.supplement_confirm(msg, parts[0], parts[1])
                elif text.startswith('/确认强制开奖 '):
                    stage = '确认强制开奖'
                    parts = text.removeprefix('/确认强制开奖 ').split()
                    if len(parts) != 2:
                        await msg.reply('用法：/确认强制开奖 编号 验证码（先发送 /强制开奖 编号 获取验证码）。')
                    else:
                        await self.force_confirm(msg, parts[0], parts[1])
                else:
                    prize, count, deadline = parse_spec(text.removeprefix('/抽奖 '))
                    prize=prize.replace(_T('⟦bot⟧币'),_T('⟦coin⟧'))
                    coin_amount=0
                    if _T('⟦coin⟧') in prize:
                        from admin_store import parse_m
                        match=re.fullmatch(_T(r'⟦coin⟧\s*(\d+(?:\.\d{1,6})?)m'),prize,re.I)
                        if not match:raise ValueError(_T('⟦coin⟧奖品请填写“⟦coin⟧2m”，表示每位中奖者获得2m。'))
                        coin_amount=parse_m(match[1])
                    item = {'id': secrets.token_hex(4), 'prize': prize, 'count': count, 'deadline': deadline, 'platform': self.platform,
                            'channel': msg.target_id, 'guild': msg.extra['guild_id'], 'state': 'open', 'reaction_mode': 'any',
                            'format': 'card-v6', 'coin_amount':coin_amount}
                    stage = '发送抽奖卡片'
                    message = await self.call(api.Message.create(type=10, target_id=item['channel'], content=giveaway_card(item)))
                    item['message'] = message['msg_id']
                    stage = '保存抽奖记录'
                    self.store.put(item)
        except ValueError as error:
            await msg.reply(str(error))
        except Exception as error:
            code = getattr(error, 'err_code', None)
            detail = f'（KOOK 错误码 {code}）' if code is not None else f'（{type(error).__name__}）'
            await msg.reply(f'{stage}失败{detail}。请发送 /抽奖列表 检查是否已创建，避免重复发起。')
        return True

    def user_token(self, token):
        """把管理员输入的用户 ID 整理成抽奖里记录的形式（KOOK：纯数字）；不合法返回 None。"""
        cleaned = token.replace('(met)', '').strip()
        return cleaned if cleaned.isdecimal() and 1 <= len(cleaned) <= 20 else None

    async def participants(self, item):
        candidates, blocked = await self.read_participants(item)
        if blocked:raise ParticipantReadError(blocked,candidates)
        return candidates

    async def read_participants(self, item):
        """Return (verifiable candidates, unreadable reactions). Only error code 40000 is tolerated per emoji."""
        message = await self.call(api.Message.view(msg_id=item['message']))
        reactions = message.get('reactions')
        if not isinstance(reactions, list):
            raise ValueError('无法读取消息的表情列表，暂缓开奖。')
        emoji_ids = set()
        for reaction in reactions:
            emoji_id = reaction.get('emoji', {}).get('id')
            if not isinstance(emoji_id, str) or not emoji_id:
                raise ValueError('表情资料不完整，暂缓开奖。')
            emoji_ids.add(emoji_id)
        candidates = set();blocked=[]
        counts={r['emoji']['id']:r.get('count') for r in reactions}
        for emoji_id in sorted(emoji_ids):
            try:
                users = await self.call(api.Message.reactionList(msg_id=item['message'], emoji=emoji_id))
            except Exception as error:
                if getattr(error,'err_code',None)!=40000:raise
                # KOOK 读不出这个表情的名单：用机器人在线时记下的点击事件补全。
                # 只有记录人数与消息上显示的人数完全一致才可信；少一个人都不用，继续暂缓。
                recorded=(item.get('event_reactions') or {}).get(emoji_id) or {}
                shown=counts[emoji_id]
                if isinstance(shown,int) and shown>0 and len(recorded)==shown:
                    candidates.update(uid for uid,at in recorded.items() if at<=item['deadline'])
                    continue
                blocked.append(dict(emoji=emoji_id,count=shown,code=40000,events=len(recorded)))
                continue
            candidates.update(eligible_users(users, item['deadline']))
        blocked=recover_verified_reactions(item,candidates,blocked)
        manual=item.get('manual') or {}
        candidates.update(manual.get('ids',[]))
        covered=set(manual.get('covered',[]))
        return sorted(candidates), [b for b in blocked if b['emoji'] not in covered]

    @staticmethod
    def m_text(amount):
        return (f'{amount / 1000000:.6f}').rstrip('0').rstrip('.') + 'm'

    async def force_preview(self, msg, identifier):
        """Step 1: explain what a forced draw would do and issue a short-lived confirmation code. Draws nothing."""
        item = next((i for i in self.store.all() if i['id'] == identifier and str(i['channel']) == str(msg.target_id)), None)
        if not item or item['state'] != 'open':
            await msg.reply('没有找到本频道仍待开奖的抽奖，请检查编号。')
            return
        if time.time() < item['deadline']:
            await msg.reply(f'抽奖 {identifier} 还没到开奖时间，到时间会自动开奖，不需要强制开奖。')
            return
        candidates, blocked = await self.read_participants(item)
        if not blocked:
            await msg.reply(f'抽奖 {identifier} 的参与名单现在可以完整读取，不需要强制开奖，系统会自动开奖。')
            return
        if not candidates:
            await msg.reply(f'抽奖 {identifier} 没有可核实的参与者，不能强制开奖。')
            return
        winners = min(item['count'], len(candidates))
        people = sum(int(b.get('count') or 0) for b in blocked)
        coin = ''
        if item.get('coin_amount'):
            coin = _T(f'\n奖品为⟦coin⟧：每位 {self.m_text(item["coin_amount"])}，共登记 {self.m_text(item["coin_amount"] * winners)}。')
        code = f'{secrets.randbelow(9000) + 1000}'
        item['force_pending'] = {'code': code, 'by': str(msg.author_id), 'at': time.time(), 'attempts': 0}
        self.store.put(item)
        await msg.reply(
            f'抽奖 {identifier} 已过截止时间，但有 {len(blocked)} 种表情的参与名单读不出（共 {people} 人次，KOOK 错误码 40000），所以没有自动开奖。\n'
            f'可核实的参与者 {len(candidates)} 人，会进入抽取；读不出名单的表情里的人不会计入。\n'
            f'将抽出 {winners} 位中奖者，开奖后不能重抽。{coin}\n'
            f'结果会公开注明有名单无法读取。确认请在 10 分钟内由你本人发送：/确认强制开奖 {identifier} {code}')

    async def force_confirm(self, msg, identifier, code):
        """Step 2: only the same administrator, within 10 minutes, with the right code. Draws once; never rerolls."""
        item = next((i for i in self.store.all() if i['id'] == identifier and str(i['channel']) == str(msg.target_id)), None)
        if not item or item['state'] != 'open':
            await msg.reply('没有找到本频道仍待开奖的抽奖，请检查编号。')
            return
        pending = item.get('force_pending')
        if not pending or pending.get('by') != str(msg.author_id) or time.time() - pending.get('at', 0) > 600:
            item.pop('force_pending', None)
            self.store.put(item)
            await msg.reply('确认已失效或不是发起人，请重新发送 /强制开奖 ' + identifier + ' 查看预览。')
            return
        if pending.get('code') != code:
            pending['attempts'] = pending.get('attempts', 0) + 1
            if pending['attempts'] >= 3:
                item.pop('force_pending', None)
                await msg.reply('验证码错误次数过多，已作废，请重新发送 /强制开奖 ' + identifier + '。')
            else:
                await msg.reply('验证码不对，请核对后重发。')
            self.store.put(item)
            return
        candidates, blocked = await self.read_participants(item)
        if not candidates:
            item.pop('force_pending', None)
            self.store.put(item)
            await msg.reply(f'抽奖 {identifier} 没有可核实的参与者，不能强制开奖。')
            return
        item.pop('force_pending', None)
        if blocked:
            # 先落盘再通知；发送失败或重启都沿用同一份结果，不重新抽取。
            item['candidates'] = candidates
            item['winners'] = secrets.SystemRandom().sample(candidates, min(item['count'], len(candidates)))
            item['forced'] = {'by': str(msg.author_id), 'at': time.time(), 'blocked': blocked, 'readable': len(candidates)}
            item['participant_retry_after'] = 0
            item['state'] = 'selected'
            self.store.put(item)
        try:
            await self.settle(item)
        except Exception as error:
            print(f'抽奖 {identifier} 强制开奖已选出结果，通知暂未完成：{type(error).__name__}；稍后自动重试，不会重抽。', flush=True)
            await msg.reply(f'抽奖 {identifier} 的结果已保存，通知暂未发出，会自动重试，不会重新抽取。')
            return
        await msg.reply(f'抽奖 {identifier} 已强制开奖，结果见本频道的开奖通知。')

    async def supplement_preview(self, msg, identifier, tokens):
        """Step 1 of an administrator adding participants KOOK could not list. Changes nothing; issues a code."""
        item = next((i for i in self.store.all() if i['id'] == identifier and str(i['channel']) == str(msg.target_id)), None)
        if not item or item['state'] != 'open':
            await msg.reply('没有找到本频道仍待开奖的抽奖，请检查编号。')
            return
        ids = []
        for token in tokens:
            cleaned = self.user_token(token)
            if not cleaned:
                await msg.reply(f'“{token}”不是有效的 {self.platform_label} 用户 ID（应为纯数字）。')
                return
            if cleaned not in ids:
                ids.append(cleaned)
        if not 1 <= len(ids) <= 50:
            await msg.reply(f'请给出 1～50 个 {self.platform_label} 用户 ID，用空格分开。')
            return
        if time.time() < item['deadline']:
            await msg.reply(f'抽奖 {identifier} 还没到开奖时间，补充名单只用于已过截止时间且名单读不出的抽奖。')
            return
        candidates, blocked = await self.read_participants(item)
        if not blocked:
            await msg.reply(f'抽奖 {identifier} 的参与名单现在可以完整读取，不需要补充。')
            return
        fresh = [i for i in ids if i not in candidates]
        if not fresh:
            await msg.reply('这些 ID 都已经在可核实名单里，不需要补充。')
            return
        winners = min(item['count'], len(candidates) + len(fresh))
        coin = ''
        if item.get('coin_amount'):
            coin = _T(f'\n奖品为⟦coin⟧：每位 {self.m_text(item["coin_amount"])}，开奖后共登记 {self.m_text(item["coin_amount"] * winners)}。')
        code = f'{secrets.randbelow(9000) + 1000}'
        item['manual_pending'] = {'ids': fresh, 'covered': [b['emoji'] for b in blocked], 'code': code,
                                  'by': str(msg.author_id), 'at': time.time(), 'attempts': 0}
        self.store.put(item)
        await msg.reply(
            f'抽奖 {identifier}：有 {len(blocked)} 种表情的参与名单读不出。准备补充 {len(fresh)} 人：{" ".join(fresh)}。\n'
            f'补充后可核实名单共 {len(candidates) + len(fresh)} 人，将抽出 {winners} 位，开奖后不能重抽。{coin}\n'
            '请确认这些人确实在截止前点过该抽奖的表情；确认后系统视为读不出的表情已核对完，会自动开奖，结果会公开注明有管理员补充。\n'
            f'确认请在 10 分钟内由你本人发送：/确认补充 {identifier} {code}')

    async def supplement_confirm(self, msg, identifier, code):
        """Step 2: same administrator, within 10 minutes, right code. Records who added whom; the normal draw then runs."""
        item = next((i for i in self.store.all() if i['id'] == identifier and str(i['channel']) == str(msg.target_id)), None)
        if not item or item['state'] != 'open':
            await msg.reply('没有找到本频道仍待开奖的抽奖，请检查编号。')
            return
        pending = item.get('manual_pending')
        if not pending or pending.get('by') != str(msg.author_id) or time.time() - pending.get('at', 0) > 600:
            item.pop('manual_pending', None)
            self.store.put(item)
            await msg.reply('确认已失效或不是发起人，请重新发送 /补充参与 ' + identifier + ' 用户ID… 查看预览。')
            return
        if pending.get('code') != code:
            pending['attempts'] = pending.get('attempts', 0) + 1
            if pending['attempts'] >= 3:
                item.pop('manual_pending', None)
                await msg.reply('验证码错误次数过多，已作废，请重新发起。')
            else:
                await msg.reply('验证码不对，请核对后重发。')
            self.store.put(item)
            return
        manual = item.setdefault('manual', {'ids': [], 'covered': [], 'log': []})
        manual['ids'] = sorted(set(manual['ids']) | set(pending['ids']))
        manual['covered'] = sorted(set(manual['covered']) | set(pending['covered']))
        manual['log'].append({'by': str(msg.author_id), 'at': time.time(), 'ids': pending['ids']})
        item.pop('manual_pending', None)
        item['participant_retry_after'] = 0
        self.store.put(item)
        await msg.reply(f'已补充 {len(pending["ids"])} 人。抽奖 {identifier} 的名单已核对，系统会自动开奖，结果见本频道的开奖通知。')

    async def reaction_removed(self, event):
        """A withdrawn reaction leaves the recorded list, so the recorded count keeps matching KOOK's count."""
        body = event.body
        uid = str(body.get('user_id', ''))
        emoji = (body.get('emoji') or {}).get('id')
        if not uid.isdecimal() or not isinstance(emoji, str) or not emoji:
            return
        async with self.lock:
            item = next((i for i in self.store.active() if i.get('message') == body.get('msg_id')
                         and str(i['channel']) == str(body.get('channel_id'))), None)
            if not item or item['state'] != 'open':
                return
            recorded = (item.get('event_reactions') or {}).get(emoji)
            if recorded and uid in recorded:
                del recorded[uid]
                self.store.put(item)

    async def reaction_added(self, event):
        body = event.body
        uid = str(body.get('user_id', ''))
        if not uid.isdecimal():
            return
        async with self.lock:
            item = next((i for i in self.store.active() if i.get('message') == body.get('msg_id')
                         and str(i['channel']) == str(body.get('channel_id'))), None)
            if not item or item['state'] != 'open':
                return
            # 记下谁在什么时候点了哪个表情，不依赖 KOOK 的名单接口（个别表情读不出名单）。
            emoji = (body.get('emoji') or {}).get('id')
            if isinstance(emoji, str) and emoji:
                item.setdefault('event_reactions', {}).setdefault(emoji, {})[uid] = time.time()
                self.store.put(item)
            if time.time() >= item['deadline']:
                return
            if uid in item.get('notified', []):
                return
            item.setdefault('notified', []).append(uid)      # 先记下，避免同一个人重复提示
            self.store.put(item)
            channel = item['channel']
        # 提示放在锁外面发：不再每次点击都重读整条消息的全部表情名单（以前人多时很慢，还会挡住开奖）。
        # 报名资格不受影响：开奖时仍然以实际表情名单为准，排除机器人、已撤回或截止后的点击。
        try:
            await self.call(api.Message.create(type=9, target_id=channel, temp_target_id=uid, content=_T('成功参与抽奖，看看谁会得到⟦bot⟧的奖励呢！')))
        except Exception:
            print(f'抽奖 {item["id"]} 报名提示暂未发送；报名资格以消息上的表情为准。', flush=True)

    async def settle(self, item):
        if item['state'] == 'open':
            item['candidates'] = await self.participants(item)
            item['winners'] = secrets.SystemRandom().sample(item['candidates'], min(item['count'], len(item['candidates'])))
            # 先落盘再通知；发送失败或重启都沿用同一份结果，不重新抽取。
            item['state'] = 'selected'
            self.store.put(item)
        if item.get('coin_amount'):
            accounts=getattr(self,'reward_accounts',None)
            if accounts is None:raise ValueError(_T('⟦coin⟧账户尚未连接，稍后自动重试。'))
            for user in item['winners']:
                accounts.credit('giveaway-'+item['id']+'-'+user,user,item['coin_amount'],'抽奖中奖 · '+item['id'])
        if not item.get('result_message'):
            result = await self.call(api.Message.create(type=10, target_id=item['channel'], content=result_card(item), quote=item['message']))
            item['result_message'] = result['msg_id']
            self.store.put(item)
        content = giveaway_card(item, state='done') if is_card(item) else announcement(item) + '\n\n**已结束，结果见本频道的开奖通知。**'
        await self.call(api.Message.update(msg_id=item['message'], content=content))
        item['state'] = 'done'
        self.store.put(item)
        print(f'抽奖 {item["id"]} 开奖完成。', flush=True)

    async def tick(self):
        async with self.lock:
            for item in self.store.active():
                scope=self.home()
                if scope and str(item.get('guild') or '')!=scope:
                    continue
                if item['state'] not in ('open', 'selected'):
                    continue
                if item.get('participant_retry_after',0)>time.time():continue
                try:
                    if item['state'] == 'selected' or time.time() >= item['deadline']:
                        await self.settle(item)
                    elif item.get('reaction_mode') != 'any':
                        # 升级已有抽奖的说明；既有表情仍可参与，不擅自删除成员的表情。
                        await self.call(api.Message.update(msg_id=item['message'], content=announcement(item)))
                        item['reaction_mode'] = 'any'
                        self.store.put(item)
                    elif item.get('format') in ('card-v1', 'card-v2', 'card-v3', 'card-v4', 'card-v5'):
                        # 同一条卡片升级一次；此后由客户端读秒，保留原报名表情。
                        await self.call(api.Message.update(msg_id=item['message'], content=giveaway_card(item)))
                        item['format'] = 'card-v6'
                        item.pop('banner_url', None)
                        self.store.put(item)
                except ParticipantReadError as error:
                    item['blocked_reactions']=error.blocked
                    item['readable_candidates']=error.readable
                    item['participant_retry_after']=time.time()+60
                    item['last_error']=dict(at=time.time(),type='ParticipantReadError',code=40000,reason=str(error))
                    self.store.put(item)
                    print(f'抽奖 {item["id"]} 暂缓开奖：{len(error.blocked)}种表情名单无法读取；可核实去重人数{len(error.readable)}，未抽取或排除任何人。',flush=True)
                except Exception as error:
                    item['last_error']=dict(at=time.time(),type=type(error).__name__,code=getattr(error,'err_code',None))
                    self.store.put(item)
                    print(f'抽奖 {item["id"]} 暂未完成：{type(error).__name__}，错误码{getattr(error,"err_code",None)}；稍后重试。',flush=True)

    async def worker(self):
        while True:
            try:await self.tick()
            except asyncio.CancelledError:raise
            except Exception as error:print('抽奖开奖循环暂缓：'+type(error).__name__+'，稍后重试。',flush=True)      # 一条坏记录不能让开奖循环停掉
            await asyncio.sleep(1)
