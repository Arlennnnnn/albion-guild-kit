"""Discord 版抽奖：开奖、取消、强制开奖、补充名单、公会币 入账的流程和 KOOK 版完全一致（直接复用 giveaway.Giveaways），
只替换和平台有关的三件事：

1. 管理员判断：用 Discord 的“管理员/管理服务器”权限；
2. 参与记录：Discord 的表情名单读不到点击时间，所以参与靠机器人在线时记下的点击事件（和 KOOK 读不出名单时的补救方式相同）：
   - 名单里的人如果都有点击记录，且记录时间在截止前，就是有效参与者；
   - 有人点了表情却没有记录（例如机器人当时离线），这种表情按“名单无法完全核实”处理，
     走原有的“暂缓开奖 → 管理员 /补充参与 或 /强制开奖”流程，不会悄悄漏人、也不会悄悄多算；
3. 报名成功的提示：Discord 没有“只有本人可见”的频道消息，所以改为私信本人（私信被关闭就不提示）。

抽奖数据和 KOOK 共用同一个库(giveaways.sqlite3)，每条抽奖带 platform 字段，两个机器人各管各的。
"""
import brand
from brand import T as _T
import time
from types import SimpleNamespace
from khl import api
from giveaway import Giveaways, HELP


class DiscordGiveaways(Giveaways):
    platform = 'discord'
    platform_label = 'Discord'

    def __init__(self, guild_scope, request, admin, reward_accounts=None, path=None):
        super().__init__(SimpleNamespace(guild_scope=str(guild_scope) if guild_scope else None), path=path, request=request)
        self.admin_fn = admin
        self.reward_accounts = reward_accounts

    async def admin(self, msg):
        return bool(await self.admin_fn(msg))

    def user_token(self, token):
        cleaned = token.replace('(met)', '').strip()
        if cleaned.startswith('dc:'):
            cleaned = cleaned[3:]
        return 'dc:' + cleaned if cleaned.isdecimal() and 15 <= len(cleaned) <= 22 else None

    async def handle(self, msg):
        text = (msg.content or '').strip()
        if text in ('抽奖帮助', '/抽奖帮助', '/抽奖'):
            await msg.reply(HELP.replace('KOOK', 'Discord'))
            return True
        return await super().handle(msg)

    # ---- 参与名单：点击事件记录 + 当前表情名单交叉核对 ----
    async def read_participants(self, item):
        message = await self.call(api.Message.view(msg_id=item['message']))
        reactions = message.get('reactions')
        if not isinstance(reactions, list):
            raise ValueError('无法读取消息的表情列表，暂缓开奖。')
        recorded_all = item.get('event_reactions') or {}
        candidates, per_emoji = set(), []
        for reaction in reactions:
            key = reaction.get('emoji', {}).get('id')
            if not isinstance(key, str) or not key:
                raise ValueError('表情资料不完整，暂缓开奖。')
            recorded = recorded_all.get(key) or {}
            users = [str(u) for u in reaction.get('users', [])]
            candidates.update(u for u in users if u in recorded and recorded[u] <= item['deadline'])
            per_emoji.append((key, users, recorded))
        blocked = []
        for key, users, recorded in per_emoji:
            # 没有点击记录、也没有通过别的表情被核实的人 = 这个表情的名单无法完全核实
            unverified = [u for u in users if u not in recorded and u not in candidates]
            if unverified:
                blocked.append(dict(emoji=key, count=len(users), code='unrecorded', events=len(recorded)))
        manual = item.get('manual') or {}
        candidates.update(manual.get('ids', []))
        covered = set(manual.get('covered', []))
        return sorted(candidates), [b for b in blocked if b['emoji'] not in covered]

    # ---- 事件（来自 Discord 的 on_raw_reaction_add / remove，整理成 KOOK 同形：user_id、msg_id、channel_id、emoji.id）----
    def _find(self, body):
        return next((i for i in self.store.active() if i.get('message') == body.get('msg_id') and str(i['channel']) == str(body.get('channel_id'))), None)

    async def reaction_removed(self, event):
        body = event.body
        uid = str(body.get('user_id', ''))
        emoji = (body.get('emoji') or {}).get('id')
        if not uid.startswith('dc:') or not isinstance(emoji, str) or not emoji:
            return
        async with self.lock:
            item = self._find(body)
            if not item or item['state'] != 'open':
                return
            recorded = (item.get('event_reactions') or {}).get(emoji)
            if recorded and uid in recorded:
                del recorded[uid]
                self.store.put(item)

    async def reaction_added(self, event):
        body = event.body
        uid = str(body.get('user_id', ''))
        if not uid.startswith('dc:'):
            return
        async with self.lock:
            item = self._find(body)
            if not item or item['state'] != 'open':
                return
            emoji = (body.get('emoji') or {}).get('id')
            if isinstance(emoji, str) and emoji:
                item.setdefault('event_reactions', {}).setdefault(emoji, {})[uid] = time.time()
                self.store.put(item)
            if time.time() >= item['deadline'] or uid in item.get('notified', []):
                return
            item.setdefault('notified', []).append(uid)
            self.store.put(item)
            try:      # 私信提示；私信被关闭就算了，参与资格以点击记录为准
                await self.call(api.DirectMessage.create(type=1, target_id=uid, content=_T('成功参与抽奖 %s，看看谁会得到⟦bot⟧的奖励呢！') % item['id']))
            except Exception:
                pass
