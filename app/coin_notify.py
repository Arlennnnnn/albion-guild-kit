"""公会币 余额变动通知：在 #机器人通知 频道里给本人弹“只有本人可见”的卡片（KOOK 临时消息）。

- 余额没有单一写入口（后台手工、奖励审核、出勤/值守补贴、抽奖、装备清账、冲正都直接写 journal），
  所以用数据库触发器：journal 里每新增一条 coin 流水，就在 coin_notices 里排一条待发通知。
  这样不管哪条路径入账，都不会漏，也不需要改每个入账函数。
- 只通知已经绑定的成员：KOOK 机器人通知绑了 KOOK 的人，Discord 机器人通知绑了 Discord 的人（两边各发各的，互不重复）；没绑定的跳过。
- 临时消息只推送给“此刻在线且能看到该频道”的人，KOOK 不保存；超过 EXPIRE 秒还没发出去的通知直接作废，避免机器人停机后补发一大堆。
- 管理员在要用作通知的频道里发 /通知频道 设置，发 /通知频道 关闭 停用。
"""
import brand
from brand import T as _T
import asyncio
import json
import re
import time
from khl import api
from admin_store import money

EXPIRE = 6 * 3600     # 超过 6 小时没发出的通知作废
MAX_TRIES = 3


class CoinNotify:
    def __init__(self, engine, platform='kook'):
        self.engine = engine
        self.platform = platform           # 'kook' 或 'discord'：本进程负责哪个平台的通知
        self.db = engine.db
        self.lock = asyncio.Lock()
        self.db.execute('CREATE TABLE IF NOT EXISTS notice_channels (platform TEXT NOT NULL,guild TEXT NOT NULL,channel TEXT NOT NULL,PRIMARY KEY(platform,guild))')
        self.db.execute('CREATE TABLE IF NOT EXISTS coin_notices (id INTEGER PRIMARY KEY AUTOINCREMENT,journal TEXT UNIQUE,member TEXT NOT NULL,amount INTEGER NOT NULL,'
                        'reason TEXT NOT NULL,balance INTEGER NOT NULL,created REAL NOT NULL,'
                        'kook_status TEXT NOT NULL DEFAULT "pending",kook_tries INTEGER NOT NULL DEFAULT 0,discord_status TEXT NOT NULL DEFAULT "pending",discord_tries INTEGER NOT NULL DEFAULT 0)')
        self.db.execute('DROP TRIGGER IF EXISTS coin_notice_after_insert')
        self.db.execute("CREATE TRIGGER coin_notice_after_insert AFTER INSERT ON journal WHEN NEW.kind='coin' AND NEW.amount<>0 BEGIN "
                        "INSERT OR IGNORE INTO coin_notices(journal,member,amount,reason,balance,created) VALUES("
                        "NEW.id,NEW.member,NEW.amount,NEW.reason,(SELECT COALESCE(SUM(amount),0) FROM journal WHERE kind='coin' AND member=NEW.member),NEW.created); END")
        self.db.execute('CREATE INDEX IF NOT EXISTS coin_notices_kook ON coin_notices(kook_status,id)')
        self.db.execute('CREATE INDEX IF NOT EXISTS coin_notices_discord ON coin_notices(discord_status,id)')
        self.db.execute('CREATE INDEX IF NOT EXISTS coin_notices_created ON coin_notices(created)')
        self.db.commit()

    # ---- 频道设置 ----
    def channel(self):
        scope = str(getattr(self.engine, 'guild_scope', '') or '')
        row = self.db.execute('SELECT channel FROM notice_channels WHERE platform=? AND guild=?', (self.platform, scope)).fetchone() if scope else None
        if not scope:      # 指定了服务器范围（测试版/Discord）就只认这个服务器的频道，不回退到别的服务器
            row = self.db.execute('SELECT channel FROM notice_channels WHERE platform=? LIMIT 1', (self.platform,)).fetchone()
        return str(row[0]) if row else ''

    # ---- 卡片 ----
    def card(self, amount, reason, balance, created):
        gain = amount > 0
        sign = '+' if gain else '-'
        when = time.strftime('%m-%d %H:%M', time.localtime(created))
        modules = [
            {'type': 'header', 'text': {'type': 'plain-text', 'content': _T('⟦coin⟧ ') + ('到账' if gain else '扣除')}},
            {'type': 'section', 'text': {'type': 'kmarkdown', 'content': '(font)**' + sign + money(abs(amount)) + '**(font)[' + ('success' if gain else 'danger') + ']'}},
            {'type': 'section', 'text': {'type': 'plain-text', 'content': '原因：' + reason[:120] + '\n当前余额：' + money(balance)}},
            {'type': 'context', 'elements': [{'type': 'plain-text', 'content': when + (' · 私信通知；完整流水请看成员网站账目' if self.platform == 'discord' else ' · 仅你可见，在线时才会收到；完整流水请看成员网站账目')}]},
        ]
        return json.dumps([{'type': 'card', 'theme': 'success' if gain else 'danger', 'color': '#2E9E6F' if gain else '#C75465', 'size': 'lg', 'modules': modules}], ensure_ascii=False)

    # ---- 发送 ----
    def _mark(self, nid, status, tries=None):
        p = self.platform      # 列名来自固定的两个值，不是用户输入
        with self.db:
            if tries is None:
                self.db.execute('UPDATE coin_notices SET %s_status=? WHERE id=?' % p, (status, nid))
            else:
                self.db.execute('UPDATE coin_notices SET %s_status=?,%s_tries=? WHERE id=?' % (p, p), (status, tries, nid))

    async def tick(self, now=None):
        async with self.lock:
            now = time.time() if now is None else now
            channel = self.channel()
            p = self.platform
            rows = self.db.execute("SELECT id,member,amount,reason,balance,created,%s_tries FROM coin_notices WHERE %s_status='pending' ORDER BY id LIMIT 30" % (p, p)).fetchall()
            for nid, member, amount, reason, balance, created, tries in rows:
                if now - created > EXPIRE:
                    self._mark(nid, 'expired')
                    continue
                ids = dict(self.engine.accounts.user_ids(member))
                kook = ('dc:' + ids['discord']) if p == 'discord' and ids.get('discord') else ids.get('kook') if p == 'kook' else ''
                if not kook:
                    self._mark(nid, 'unbound')
                    continue
                content = self.card(amount, reason, balance, created)
                if channel:
                    request = api.Message.create(type=10, target_id=channel, temp_target_id=str(kook), content=content)
                elif p == 'discord':        # Discord 是私信通知，不一定要设置频道（频道只用来在私信被关闭时 @ 本人兜底）
                    request = api.DirectMessage.create(type=10, target_id=str(kook), content=content)
                else:
                    continue        # KOOK 还没设置通知频道：先留着，设置后补发（超时作废）
                try:
                    await asyncio.wait_for(self.engine.send(request), 25)
                    self._mark(nid, 'sent')
                except Exception:
                    self._mark(nid, 'failed' if tries + 1 >= MAX_TRIES else 'pending', tries + 1)
                await asyncio.sleep(0.2)
            with self.db:
                self.db.execute("DELETE FROM coin_notices WHERE created<? AND ((kook_status<>'pending' AND discord_status<>'pending') OR created<?)", (now - 30 * 86400, now - 60 * 86400))      # 超过 60 天的无论状态一律清掉（只跑一个平台时另一个平台永远 pending）

    async def worker(self):
        while True:
            try:
                await self.tick()
            except Exception:
                print(_T('⟦coin⟧通知暂未发送，将稍后重试。'), flush=True)
            await asyncio.sleep(5)

    # ---- 命令 ----
    async def handle(self, msg):
        raw = re.sub(r'^(?:\(met\)[\w:]+\(met\)\s*)+(?=/)', '', (msg.content or '').strip())
        parts = raw.split(maxsplit=1)
        if not parts or parts[0] != '/通知频道':
            return False
        try:
            guild = str(msg.extra.get('guild_id') or '')
            if not guild or not await self.engine.admin(msg):
                raise ValueError('仅服务器服主或管理员可设置通知频道。')
            if len(parts) > 1 and parts[1].strip() in ('关闭', '停用'):
                with self.db:
                    self.db.execute('DELETE FROM notice_channels WHERE platform=? AND guild=?', (self.platform, guild))
                await msg.reply(_T('⟦coin⟧通知已关闭。'))
            else:
                with self.db:
                    self.db.execute('INSERT OR REPLACE INTO notice_channels VALUES(?,?,?)', (self.platform, guild, str(msg.target_id)))
                await msg.reply(_T('此频道已设为⟦coin⟧通知频道。已绑定 KOOK 的成员余额变动时，会在这里收到只有自己可见的卡片（在线时才会收到）。') if self.platform == 'kook' else _T('已设置⟦coin⟧通知。已绑定 Discord 的成员余额变动时，⟦bot⟧会私信通知本人；私信被关闭时，会在此频道 @ 本人并在 30 秒后自动删除。'))
        except ValueError as error:
            await msg.reply(str(error))
        except Exception:
            await msg.reply('通知频道设置暂未完成，请稍后重试。')
        return True
