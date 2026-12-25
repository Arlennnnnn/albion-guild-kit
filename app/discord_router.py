"""Discord 机器人的消息路由（不依赖 discord.py，可以直接测试）。

迁移是分阶段的：已经迁到 Discord 的命令才交给业务模块处理；还没迁的 KOOK 命令明确告诉用户“正在迁移”，
避免它们误走到只适合 KOOK 的代码里。每完成一个阶段，把对应命令加进 PORTED。
"""
import brand
from brand import T as _T
import re
from types import SimpleNamespace

# 第二阶段：绑定、余额、coin 通知、审批频道/待审（审批卡片按钮见 click）
PORTED = {'/绑定', '/绑定状态', '/绑定帮助', '/我的账本', _T('/⟦coin⟧'), _T('/⟦bot⟧币'), '/成员账本', '/通知频道', '/审批频道', '/待审',
          '/奖励帮助', '/奖励提交', '/奖励审核', '/奖励查询', '/装备清账',      # 第三阶段：奖励与审批
          '/战坐补贴', '/补贴规则', '/补贴试算', '/我的补贴', '/出勤规则', '/出勤核对', '/我的出勤',      # 第四阶段：出勤与补贴
          '/阿尔比恩帮助', '/玩家', '/个人战报', '/公会', '/公会成员', '/公会战报', '/战报开启', '/战报关闭', '/战报状态',      # 第五阶段：公会查询、自动战报
          _T('/⟦guild⟧战报'), '/BS设置', '/BS删除', '/BS帮助', '/虹吸', '/我的虹吸', '/虹吸库存', '/虹吸频道',      # 第五阶段：分组战报、虹吸
          '/补装', '/我的补装', '/补装频道', '/补装起算', '/解绑'}      # 补装申请、成员自行解绑
BIND_EN = {'/bind', '/bindstatus', '/bindhelp', '/unbind'}      # 英文绑定命令（不分大小写），回复也是英文
# 还在 KOOK 上的命令（来自功能盘点）：在 Discord 里提示正在迁移
GIVEAWAY = {'抽奖帮助', '/抽奖帮助', '/抽奖', '/抽奖列表', '/取消抽奖', '/强制开奖', '/确认强制开奖', '/补充参与', '/确认补充'}      # 第五阶段：抽奖（由 DiscordGiveaways 处理）
SITE = {'/网站', '/网站激活', '/网站重置密码'}      # 第六阶段：成员网站入口（由 MemberPortal 处理）
SITE_EN = {'/website', '/activate', '/resetpassword'}      # 英文网站命令（不分大小写）
KOOK_ONLY = {'/后台', '/后台登录'}      # 后台入口票据保存在 KOOK 进程的内存里，Discord 不发后台入口
PENDING = set()
HELLO = ('你好', '/你好', _T('⟦bot⟧你好'), '/hello')
HELP = ('帮助', '/帮助', '/help')


def command_of(content):
    raw = re.sub(r'^(?:(?:\(met\)[\w:]+\(met\)|<@!?\d+>)[\s​]*)+(?=/)', '', (content or '').strip())
    return raw.split(maxsplit=1)[0] if raw else ''


def help_text():
    done = '、'.join(sorted((PORTED | SITE | {'/抽奖', '/离线频道'}) - {'/绑定帮助', '/成员账本', _T('/⟦bot⟧币')}))
    return _T('我是⟦bot⟧！Discord 版和 KOOK 共用同一套账户与数据。可用命令：') + done + '。后台入口请在 KOOK 获取。\nEnglish: /bind <character name> to link your account, /bindstatus to check, /unbind to remove the link, /website to open the member site, /activate or /resetpassword to set a new site password.'


class Router:
    def __init__(self, engine, scope=None, giveaways=None, members=None, offline=None, channels=(), categories=(), category_names=()):
        self.engine = engine
        self.channels = {str(c) for c in channels}      # 非空时只响应这些频道/分类（可限制机器人的活动范围）
        self.categories = {str(c) for c in categories}
        self.category_names = {str(n).strip().casefold() for n in category_names if str(n).strip()}      # 也可以按分类名称放行（如 regear）
        self.giveaways = giveaways
        self.members = members
        self.offline = offline
        self.scope = str(scope) if scope else None

    async def on_message(self, msg):
        """返回 True 表示已处理。"""
        if self.scope and str(msg.extra.get('guild_id') or '') != self.scope:
            return False
        # 成员网站入口(/网站、/网站激活、/网站重置密码)在服务器任何频道都响应：回复是私聊卡片，不在频道里留东西，成员不用先找机器人频道
        site = command_of(msg.content) in SITE or command_of(msg.content).casefold() in SITE_EN
        if not site and (self.channels or self.categories) and str(msg.target_id) not in self.channels and str(msg.extra.get('category_id') or '') not in self.categories \
                and str(msg.extra.get('category_name') or '').strip().casefold() not in self.category_names:
            return False
        if self.offline and await self.offline.handle_live(msg):        # /离线频道，以及 /绑定、/奖励提交 的离线补收登记
            return True
        command = command_of(msg.content)
        if site and self.members:
            return bool(await self.members.handle(msg))
        if command in KOOK_ONLY:
            await msg.reply('后台入口请在 KOOK 里发送 /后台 获取。')
            return True
        if command in PORTED or command.casefold() in BIND_EN:
            return bool(await self.engine.handle(msg))
        if command in GIVEAWAY and self.giveaways:
            return bool(await self.giveaways.handle(msg))
        if command in PENDING:
            await msg.reply('这个功能正在迁移到 Discord，暂时请在 KOOK 使用。')
            return True
        text = re.sub(r'<@!?\d+>', '', msg.content or '').strip()
        if text in HELLO:
            await msg.reply(_T('你好，我是⟦bot⟧，我上线啦！'))
            return True
        if text in HELP:
            await msg.reply(help_text())
            return True
        return False

    async def on_button(self, body):
        """按钮点击：body 与 KOOK 的按钮事件同形（target_id、msg_id、user_id、value）。"""
        event = SimpleNamespace(body=body)
        await self.engine.duties.click(event)          # 战坐补贴选择战斗的按钮
        await self.engine.gear.click(event)            # 补装选择死亡记录的按钮
        await self.engine.approvals.click(event)       # 审批卡片的按钮（两个处理器各自只认自己的按钮）
