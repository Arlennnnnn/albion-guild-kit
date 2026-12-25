"""区服玩家、公会查询和低频公会战斗汇总推送。"""
import brand
from brand import T as _T
import asyncio
import os
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen, build_opener, ProxyHandler
from urllib.error import HTTPError, URLError
import aiohttp
from khl import api
from giveaway import safe_prize

BASE = brand.GAMEINFO + '/api/gameinfo'
BB_BASE = 'https://api.albionbb.com/' + brand.BB_REGION
DEFAULT_GUILD = _T('⟦game⟧')
DEFAULT_PLAYER = 'player001'
BJ = timezone(timedelta(hours=8))
HELP = (_T('阿尔比恩 · ⟦region⟧\n'
        '/BS帮助：⟦guild⟧专属分组战报、炸弹小队标注\n'
        '/玩家 player001：个人声望、公会等资料\n'
        '/个人战报 player001：最近击杀及死亡\n'
        '/公会 ⟦game⟧：公会资料\n'
        '/公会成员 ⟦game⟧ | 1：成员名单，第1页\n'
        '/公会战报 ⟦game⟧：最近3场战斗汇总\n'
        '/战报开启 ⟦game⟧：管理员在当前频道开启推送\n'
        '/战报关闭：管理员在当前频道关闭推送\n'
        '/战报状态：查看订阅\n'
        '省略名称时查询 ⟦game⟧ 或 player001。公开接口可能延迟，战报不等于活动签到。'))


class AlbionError(Exception):
    pass


def local_time(value):
    if not value:
        return '未提供'
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(BJ).strftime('%m-%d %H:%M')
    except (ValueError, TypeError):
        return '未提供'


def timestamp(value):
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()
    except (ValueError, AttributeError, TypeError):
        return 0


def number(value):
    return f'{int(value):,}' if isinstance(value, (int, float)) else '未提供'


def text(content):
    return {'type': 'section', 'text': {'type': 'plain-text', 'content': content}}


def fields(items):
    return {'type': 'section', 'text': {'type': 'paragraph', 'cols': 3, 'fields':
            [{'type': 'plain-text', 'content': f'{label}\n{value}'} for label, value in items]}}


def card(title, modules, color='#E5484D'):
    return json.dumps([{'type': 'card', 'theme': 'primary', 'color': color, 'size': 'lg', 'modules': [
        {'type': 'header', 'text': {'type': 'plain-text', 'content': title[:100]}}, *modules,
        {'type': 'context', 'elements': [{'type': 'plain-text', 'content':
            _T(f'⟦region⟧ · 查询于 {datetime.now(BJ):%m-%d %H:%M} 北京时间 · 数据可能延迟')}]},
    ]}], ensure_ascii=False)


def official_battle(data, expected=None):
    """Normalize official Asia statistics; unavailable equipment stays explicitly unknown."""
    if not isinstance(data,dict) or not str(data.get('id','')).isdigit() or expected and str(data['id'])!=str(expected):
        raise AlbionError('官方战报编号不匹配。')
    players=data.get('players');guilds=data.get('guilds')
    if not isinstance(players,dict) or not isinstance(guilds,dict) or not timestamp(data.get('startTime')):
        raise AlbionError('官方战报数据不完整。')
    out=[];names=set()
    for identity,p in players.items():
        if not isinstance(p,dict) or not p.get('name') or p['name'].casefold() in names:
            raise AlbionError('官方参战名单缺失或重复。')
        if any(type(p.get(k)) not in (int,float) or p[k]<0 or int(p[k])!=p[k] for k in ('kills','deaths','killFame')):
            raise AlbionError('官方参战统计缺失，暂不结算。')
        names.add(p['name'].casefold());out.append(dict(p,id=str(p.get('id') or identity),weapon=None,role=''))
    return dict(albionId=data['id'],startedAt=data['startTime'],finishedAt=data.get('endTime'),totalPlayers=len(out),
                totalKills=data.get('totalKills'),totalFame=data.get('totalFame'),players=out,
                guilds=[dict(g,albionId=g.get('id') or i) for i,g in guilds.items()],
                alliances=list((data.get('alliances') or {}).values()),data_source='official-asia',equipment_complete=False)


class AlbionAPI:

    # 改成同时最多 4 个、两次发出至少隔 0.25 秒；一旦被官方 429 限流，限流结束后 10 分钟内退回每秒 1 个。
    PARALLEL, GAP, SLOW_GAP, SLOW_SECONDS = 4, 0.25, 1.0, 600

    def __init__(self):
        self.proxy = os.environ.get('GUILDKIT_OUTBOUND_PROXY') or None
        if self.proxy and not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}',self.proxy):raise ValueError('Outbound proxy must be loopback HTTP')
        self.session = None
        self.lock = asyncio.Lock()            # 只管发请求的间隔（排得很短）；真正的网络等待在锁外，最多 PARALLEL 个同时进行
        self.slots = asyncio.Semaphore(self.PARALLEL)
        self.inflight = {}                    # 同一个地址正在查：后来的人直接等这一次的结果，不重复请求
        self.cache = {}
        self.last_request = 0
        self.blocked_until = 0
        self.slow_until = 0                   # 被官方限流过：之后一段时间退回每秒 1 个
        self.bb_standard = False

    def _standard_get(self, url, params):
        if params:url+='?'+urlencode(params,doseq=True)
        try:
            open_request=build_opener(ProxyHandler({'https':self.proxy})).open if self.proxy else urlopen
            with open_request(Request(url,headers={'User-Agent':_T('⟦bot_en⟧-KOOK/1.0'),'Accept':'application/json'}),timeout=20) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code==429:
                try:delay=max(60,min(600,float(error.headers.get('Retry-After',120))))
                except (TypeError,ValueError):delay=120
                self.blocked_until=time.monotonic()+delay;self.slow_until=self.blocked_until+self.SLOW_SECONDS
                raise AlbionError(_T('⟦region⟧接口正在限流，请稍后再试。')) from None
            raise AlbionError(_T(f'⟦region⟧数据暂不可用（HTTP {error.code}），请稍后再试。')) from None
        except (URLError,TimeoutError,OSError,ValueError):
            raise AlbionError(_T('连接⟦region⟧数据接口失败或超时，请稍后再试。')) from None

    async def get(self,path,params=None,ttl=60):
        supported=path=='/bb/battles' and (params or {}).get('search')==_T('⟦game⟧') or bool(re.fullmatch(r'/bb/battles/\d+',path))
        if not supported:return await self._get_primary(path,params,ttl)
        if time.monotonic()>=getattr(self,'official_until',0):
            try:return await self._get_primary(path,params,ttl)
            except AlbionError as error:
                # 429 retains the global rate-limit wait; never switch transports to evade it.
                if '403' not in str(error):raise
                self.official_until=time.monotonic()+300
        if path=='/bb/battles':
            page=int((params or {}).get('page',1))
            if not 1<=page<=1000:raise AlbionError('战报页码无效。')
            rows=await self._get_primary('/battles',{'guildId':'ExampleGuildId00000000','limit':50,'offset':(page-1)*50,'sort':'recent'},ttl)
            if not isinstance(rows,list):raise AlbionError('官方战报列表格式异常。')
            return [official_battle(row) for row in rows]
        bid=path.rsplit('/',1)[-1]
        return official_battle(await self._get_primary('/battles/'+bid,ttl=ttl),bid)

    async def _get_primary(self, path, params=None, ttl=60):
        key = (path, json.dumps(params or {}, sort_keys=True))
        cached = self.cache.get(key)
        if cached and time.monotonic() - cached[0] < ttl:      # 缓存命中不用排队等别人的网络请求
            return cached[1]
        running = self.inflight.get(key)
        if running is not None:
            return await asyncio.shield(running)
        future = asyncio.get_running_loop().create_future()
        future.add_done_callback(lambda f: f.cancelled() or f.exception())     # 没人等时不报“异常未读取”
        self.inflight[key] = future
        try:
            result = await self._fetch(key, path, params, ttl)
        except BaseException as error:
            if not future.done():
                future.set_exception(error)
            raise
        else:
            if not future.done():
                future.set_result(result)
            return result
        finally:
            self.inflight.pop(key, None)

    async def _fetch(self, key, path, params, ttl):
        async with self.slots:
            cached = self.cache.get(key)
            if cached and time.monotonic() - cached[0] < ttl:
                return cached[1]
            async with self.lock:
                if time.monotonic() < self.blocked_until:
                    raise AlbionError(_T('⟦region⟧接口正在限流，请稍后再试。'))
                gap = self.SLOW_GAP if time.monotonic() < self.slow_until else self.GAP
                await asyncio.sleep(max(0, gap - (time.monotonic() - self.last_request)))
                if time.monotonic() < self.blocked_until:
                    raise AlbionError(_T('⟦region⟧接口正在限流，请稍后再试。'))
                self.last_request = time.monotonic()
            if self.session is None:
                self.session = aiohttp.ClientSession(proxy=self.proxy,timeout=aiohttp.ClientTimeout(total=20),
                    headers={'User-Agent': _T('⟦bot_en⟧-KOOK/1.0'), 'Accept': 'application/json'})
            try:
                url = BB_BASE + path[3:] if path.startswith('/bb/') else BASE + path
                if path.startswith('/bb/') and self.bb_standard:
                    result=await asyncio.to_thread(self._standard_get,url,params)
                else:
                    async with self.session.get(url, params=params) as response:
                        if response.status == 403 and path.startswith('/bb/'):
                            result=await asyncio.to_thread(self._standard_get,url,params)
                            self.bb_standard=True
                        elif response.status == 429:
                            try:delay=max(60,min(600,float(response.headers.get('Retry-After',120))))
                            except ValueError:delay=120
                            self.blocked_until=time.monotonic()+delay;self.slow_until=self.blocked_until+self.SLOW_SECONDS
                            raise AlbionError(_T('⟦region⟧接口正在限流，请稍后再试。'))
                        elif response.status != 200:
                            raise AlbionError(_T(f'⟦region⟧数据暂不可用（HTTP {response.status}），请稍后再试。'))
                        else:result=await response.json(content_type=None)
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                raise AlbionError(_T('连接⟦region⟧数据接口失败或超时，请稍后再试。')) from None
            if ttl > 0:self.cache[key] = (time.monotonic(), result)      # ttl=0 的大响应(如击杀事件整页)不占内存缓存
            if len(self.cache) > 256:
                oldest = min(self.cache, key=lambda k: self.cache[k][0])
                del self.cache[oldest]
            return result

    async def resolve(self, name, kind):
        if not 1 <= len(name) <= 80:
            raise AlbionError('名称长度不正确，请输入完整游戏名称。')
        data = await self.get('/search', {'q': name}, ttl=300)
        if not isinstance(data, dict) or not isinstance(data.get(kind), list):
            raise AlbionError('搜索数据格式异常，请稍后再试。')
        found = [x for x in data[kind] if str(x.get('Name', '')).casefold() == name.casefold()]
        if len(found) != 1:
            names = '、'.join(str(x.get('Name', '')) for x in data[kind][:8])
            raise AlbionError('未找到唯一的完整名称，请核对拼写。' + (f'搜索结果：{names}' if names else ''))
        if not re.fullmatch(r'[A-Za-z0-9_-]{16,40}', str(found[0].get('Id', ''))):
            raise AlbionError('接口返回的角色或公会编号异常。')
        return found[0]

    async def battles(self, guild_id, offset=0, limit=50):
        data = await self.get('/battles', {'guildId': guild_id, 'limit': limit, 'offset': offset, 'sort': 'recent'}, ttl=45 if offset == 0 else 0)      # 翻历史的大页面不占内存缓存
        if not isinstance(data, list) or any(not isinstance(b, dict) or 'id' not in b or not isinstance(b.get('guilds'), dict) for b in data):
            raise AlbionError('战报列表格式异常，请稍后重试。')
        return data

    async def close(self):
        if self.session is not None:
            await self.session.close()


def battle_card(battle, guild_id, guild_name):
    own = battle.get('guilds', {}).get(guild_id)
    if not isinstance(own, dict):
        raise AlbionError('这场战斗不包含目标公会。')
    players = battle.get('players')
    participants = sum(1 for p in players.values() if p.get('guildId') == guild_id) if isinstance(players, dict) else None
    return card(f'{guild_name} · 战斗汇总', [
        fields([('公会击杀', number(own.get('kills'))), ('公会死亡', number(own.get('deaths'))),
                ('公会击杀声望', number(own.get('killFame')))]),
        text(f'开始 {local_time(battle.get("startTime"))} · 结束 {local_time(battle.get("endTime"))}（北京）\n'
             f'公会参战 {number(participants)} 人 · 整场击杀 {number(battle.get("totalKills"))}'),
        text(f'战斗编号 {battle["id"]} · 公开记录可能继续更新'),
    ], '#369EAD')


class Albion:
    def __init__(self, bot, admin, path=None, source=None, send=None, platform='kook'):
        self.platform = platform
        self.source = source or AlbionAPI()
        self.admin = admin
        self.send = send or bot.client.gate.exec_req
        # 两个机器人（KOOK/Discord）可能同时写同一个库：等锁最多 15 秒；设置 GUILDKIT_DB_WAL=1 可切到多进程友好的 WAL 模式（需要在部署时一并备份 -wal/-shm 文件）。
        self.db = sqlite3.connect(path or brand.data('albion.sqlite3'), timeout=15)
        if os.environ.get('GUILDKIT_DB_WAL') == '1' and str(path or '') != ':memory:':
            self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('CREATE TABLE IF NOT EXISTS subscriptions (server TEXT PRIMARY KEY, channel TEXT, guild_id TEXT, guild_name TEXT, enabled_at REAL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS delivered (server TEXT, battle TEXT, PRIMARY KEY(server,battle))')
        if 'platform' not in {r[1] for r in self.db.execute('PRAGMA table_info(subscriptions)')}:
            self.db.execute('ALTER TABLE subscriptions ADD COLUMN platform TEXT DEFAULT "kook"')      # 自动战报按平台分开推送
        self.db.commit()
        self.lock = asyncio.Lock()

        from squads import Squads
        self.squads = Squads(self)
        from admin_store import AdminStore
        self.accounts = AdminStore(self.db)
        from repair_boxes import RepairBoxes
        self.boxes = RepairBoxes(self.accounts)
        from rewards import Rewards
        self.rewards = Rewards(self.accounts)
        from raffle import Raffle
        self.raffle = Raffle(self.accounts)
        self.rewards.raffle = self.raffle      # 出勤奖励选“抽奖券”时，由 rewards 调用它发券
        from bindings import Bindings
        self.bindings = Bindings(self.accounts,self.rewards)
        from approvals import Approvals
        self.approvals = Approvals(self)
        from coin_notify import CoinNotify
        self.coin_notify = CoinNotify(self, platform)
        from siphon import Siphon
        self.siphon = Siphon(self)
        from war_history import WarHistory
        self.history = WarHistory(self)
        from battle_archive import BattleArchive
        self.archive=BattleArchive(self)
        from attendance_auto import AttendanceAuto
        self.attendance=AttendanceAuto(self)
        from duty_subsidies import DutySubsidies
        self.duties=DutySubsidies(self)
        from gear_replace import GearReplace
        self.gear=GearReplace(self)
        from auction import Auction
        self.auction = Auction(self.accounts)
        from draws import Draws
        self.draws = Draws(self.accounts)
        from blindbox import BlindBox
        self.blindbox = BlindBox(self.accounts, self.raffle)
        self.raffle.gear = self.gear      # 抽中的装备推给补装系统发放

    def home_server(self, server):
        """炸弹小队(BS)等“公会级”资料按公会存：Discord 沿用 KOOK 公会已有的数据（共用同一份），没有配置 KOOK 公会时才用 Discord 自己的服务器。"""
        if self.platform == 'discord':
            return str(self.siphon.config().get('guild') or server or '')
        return str(server or '')

    async def post(self, channel, content):
        return await asyncio.wait_for(self.send(api.Message.create(type=10, target_id=channel, content=content)), 25)

    async def handle(self, msg):
        if await self.duties.handle(msg):return True
        if await self.gear.handle(msg):return True
        if await self.attendance.handle(msg):return True
        if await self.siphon.handle(msg):return True
        if await self.coin_notify.handle(msg):
            return True
        if await self.approvals.handle(msg):
            return True
        if await self.bindings.handle(msg,self.send):
            return True
        if await self.rewards.handle(msg,self.admin,self.send):
            return True
        self.rewards.reconcile()
        if await self.squads.handle(msg):
            return True
        raw = (msg.content or '').strip()
        if raw in (_T('/⟦coin⟧'),_T('/⟦bot⟧币')):raw='/我的账本'
        command, _, argument = raw.partition(' ')
        commands = ('/阿尔比恩帮助', '/玩家', '/个人战报', '/公会', '/公会成员', '/公会战报', '/战报开启', '/战报关闭', '/战报状态', '/我的账本', '/成员账本')
        if command not in commands:
            return False
        argument = argument.strip()
        try:
            if command == '/阿尔比恩帮助':
                await msg.reply(HELP)
            elif command in ('/我的账本','/成员账本'):
                members=self.accounts.roster()
                if command=='/我的账本':
                    owner=self.accounts.member_for_user(msg.author_id)
                    matches=[m for m in members if owner and m['id']==owner]
                    if not matches:
                        raise AlbionError('尚未绑定游戏角色，请先发送 /绑定 你的游戏角色名，或联系管理员在公会后台绑定你的'+self.accounts.platform_name(msg.author_id)+'用户ID。')
                else:
                    if not await self.admin(msg):
                        raise AlbionError('仅服主或管理员可以查询他人账户。')
                    matches=[m for m in members if m['name'].casefold()==argument.casefold()]
                    if not matches:
                        raise AlbionError('未找到已同步的成员，请输入完整游戏角色名。')
                m=matches[0]
                from admin_store import KINDS
                from admin_store import money
                content=card(m['name']+_T(' · ⟦coin⟧'),[text(money(m['balances']['coin'])),text('公会账目；领装备后由管理员扣账。')])
                # 财务资料仅向查询者显示，避免在公共频道暴露成员余额。
                await self.send(api.Message.create(type=10,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=content))
            elif command in ('/战报开启', '/战报关闭', '/战报状态'):
                await self.subscription_command(msg, command, argument)
            elif command == '/玩家':
                found = await self.source.resolve(argument or DEFAULT_PLAYER, 'players')
                p = await self.source.get('/players/' + found['Id'])
                stats = p.get('LifetimeStatistics') or {}
                content = card(p.get('Name', found['Name']) + ' · 个人资料', [
                    text('公会：' + str(p.get('GuildName') or '无') + '\n联盟：' + str(p.get('AllianceName') or '未提供')),
                    fields([('击杀声望', number(p.get('KillFame'))), ('死亡声望', number(p.get('DeathFame'))), ('声望比', str(p.get('FameRatio', '未提供')))]),
                    fields([('PvE 声望', number((stats.get('PvE') or {}).get('Total'))),
                            ('采集声望', number((stats.get('Gathering') or {}).get('All', {}).get('Total'))),
                            ('制造声望', number((stats.get('Crafting') or {}).get('Total')))]),
                    text('统计更新时间：' + local_time(stats.get('Timestamp')) + '（北京）'),
                ])
                await self.post(msg.target_id, content)
            elif command == '/个人战报':
                found = await self.source.resolve(argument or DEFAULT_PLAYER, 'players')
                lines = []
                for kind, label in [('kills', '最近击杀'), ('deaths', '最近死亡')]:
                    events = await self.source.get(f'/players/{found["Id"]}/{kind}')
                    if not isinstance(events, list):
                        raise AlbionError('个人战报返回异常，请稍后再试。')
                    lines.append(label)
                    for e in events[:3]:
                        lines.append(f'{local_time(e.get("TimeStamp"))}  {e.get("Killer", {}).get("Name", "未知")} → {e.get("Victim", {}).get("Name", "未知")}\n声望 {number(e.get("TotalVictimKillFame"))} · 编号 {e.get("EventId", "未知")}')
                    if not events:
                        lines.append('暂无记录')
                await self.post(msg.target_id, card(found['Name'] + ' · 个人战报', [text('\n'.join(lines))]))
            elif command == '/公会':
                found = await self.source.resolve(argument or DEFAULT_GUILD, 'guilds')
                g = await self.source.get('/guilds/' + found['Id'])
                await self.post(msg.target_id, card(found['Name'] + ' · 公会资料', [
                    fields([('成员数', number(g.get('MemberCount'))), ('击杀声望', number(g.get('killFame', g.get('KillFame')))), ('死亡声望', number(g.get('DeathFame')))]),
                    text(f'创始人：{g.get("FounderName") or "未提供"}\n成立：{local_time(g.get("Founded"))}（北京）\n联盟：{g.get("AllianceName") or g.get("AllianceTag") or "未提供"}'),
                    text('成员数与成员列表可能因接口缓存而不同。'),
                ]))
            elif command == '/公会成员':
                parts = argument.split('|')
                name = parts[0].strip() or DEFAULT_GUILD
                page_text = parts[1].strip() if len(parts) == 2 else '1'
                if len(parts) > 2 or not page_text.isdecimal() or not 1 <= int(page_text) <= 100:
                    raise AlbionError(_T('用法：/公会成员 ⟦game⟧ | 1'))
                found = await self.source.resolve(name, 'guilds')
                members = await self.source.get('/guilds/' + found['Id'] + '/members', ttl=300)
                if not isinstance(members, list):
                    raise AlbionError('成员列表暂不可用。')
                members = sorted(members, key=lambda p: p.get('Name', '').casefold())
                page = int(page_text)
                pages = max(1, (len(members) + 19) // 20)
                if page > pages:
                    raise AlbionError(f'只有 {pages} 页成员。')
                names = [str(p.get('Name', '未知')) for p in members[(page-1)*20:page*20]]
                await self.post(msg.target_id, card(found['Name'] + ' · 成员名单', [
                    text('、'.join(names) or '暂无成员'), text(f'接口返回 {len(members)} 人 · 第 {page}/{pages} 页')]))
            elif command == '/公会战报':
                found = await self.source.resolve(argument or DEFAULT_GUILD, 'guilds')
                battles = await self.source.battles(found['Id'], limit=10)
                valid = [b for b in battles if found['Id'] in b['guilds']]
                if not valid:
                    await msg.reply('暂无可查询的公会战斗记录。')
                for b in valid[:3]:
                    await self.post(msg.target_id, battle_card(b, found['Id'], found['Name']))
        except AlbionError as error:
            await msg.reply(str(error))
        except Exception as error:
            print(f'阿尔比恩命令 {command} 失败：{type(error).__name__}', flush=True)
            await msg.reply(_T('查询暂未完成，请稍后重试；也请确认⟦bot⟧在该频道有发送消息权限。'))
        return True

    async def subscription_command(self, msg, command, name):
        server = str(msg.extra.get('guild_id') or '')
        if not server:
            raise AlbionError('请在服务器的文字频道内设置。')
        if command == '/战报状态':
            row = self.db.execute('SELECT channel,guild_name FROM subscriptions WHERE server=?', (server,)).fetchone()
            await msg.reply(_T(f'⟦region⟧ {row[1]} · 推送频道编号 {row[0]} · 约每分钟检查') if row else '尚未开启自动战报。')
            return
        if not await self.admin(msg):
            raise AlbionError('仅服主或拥有管理员权限的成员可以设置战报。')
        async with self.lock:
            if command == '/战报关闭':
                with self.db:
                    self.db.execute('DELETE FROM subscriptions WHERE server=? AND channel=?', (server, str(msg.target_id)))
                await msg.reply('当前频道的自动战报已关闭。')
                return
            found = await self.source.resolve(name or DEFAULT_GUILD, 'guilds')
            baseline = await self.source.battles(found['Id'])
            with self.db:
                self.db.execute('DELETE FROM delivered WHERE server=?', (server,))
                self.db.executemany('INSERT OR IGNORE INTO delivered VALUES (?,?)', [(server, str(b['id'])) for b in baseline])
                self.db.execute('INSERT OR REPLACE INTO subscriptions(server,channel,guild_id,guild_name,enabled_at,platform) VALUES (?,?,?,?,?,?)',
                    (server, str(msg.target_id), found['Id'], found['Name'], time.time(), self.platform))
            await msg.reply(_T(f'已在本频道开启⟦region⟧ {found["Name"]} 战斗汇总。约每分钟检查，不补发开启前的旧战报；数据可能延迟。'))

    async def poll(self):
        async with self.lock:
            for server, channel, gid, name, enabled_at in self.db.execute('SELECT server,channel,guild_id,guild_name,enabled_at FROM subscriptions WHERE platform=?', (self.platform,)).fetchall():
                try:
                    unseen = {}
                    reached = False
                    for page in range(5):
                        batch = await self.source.battles(gid, offset=page*50)
                        for battle in batch:
                            if timestamp(battle.get('startTime')) < enabled_at:
                                reached = True
                                continue
                            if gid not in battle['guilds']:
                                continue
                            if self.db.execute('SELECT 1 FROM delivered WHERE server=? AND battle=?', (server, str(battle['id']))).fetchone():
                                continue
                            unseen[str(battle['id'])] = battle
                        if reached or len(batch) < 50:
                            break
                    # 只推送已结束至少2分钟的战斗，减少仍在变动的汇总；失败保留下次重试。
                    ready = [b for b in unseen.values() if 0 < timestamp(b.get('endTime')) < time.time() - 120]
                    for battle in sorted(ready, key=lambda b: timestamp(b.get('startTime')))[:10]:
                        await self.post(channel, battle_card(battle, gid, name))
                        with self.db:
                            self.db.execute('INSERT OR IGNORE INTO delivered VALUES (?,?)', (server, str(battle['id'])))
                except Exception as error:
                    print(f'公会战报暂缓，将稍后重试：{type(error).__name__}', flush=True)

    async def worker(self):
        while True:
            try:await self.poll()
            except asyncio.CancelledError:raise
            except Exception as error:print('公会战报推送暂缓：'+type(error).__name__+'，稍后重试。',flush=True)
            if self.platform=='kook' and getattr(self,'gear',None):      # 只在 KOOK 主程序跑一份；MASS 后提前查报名者的死亡记录，补装页直接出结果
                try:self.gear.prefetch_tick()
                except Exception as error:print('补装死亡记录预取暂缓：'+type(error).__name__,flush=True)
            if self.platform=='kook' and getattr(self,'gear',None):      # 补装视频到期前私信提醒
                try:await self.gear.video_reminders()
                except asyncio.CancelledError:raise
                except Exception as error:print('补装视频提醒暂缓：'+type(error).__name__,flush=True)
            await asyncio.sleep(60)

    async def close(self):
        await self.history.close()
        if getattr(self,'gear',None):await self.gear.close()
        await self.source.close()
        self.db.close()
