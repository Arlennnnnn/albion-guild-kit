"""仅监听本机的公会后台，与机器人共享同一数据库及发送连接。"""
import brand
from brand import T as _T
from aiohttp import web
import asyncio
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import time
from khl import api
from albion import AlbionError
from guild_watch import GuildWatch
from voice_log import VoiceLog
from squads import OWN_GUILD_ID, own_players, ROLES, kd
from admin_store import AdminStore

ROOT=Path(__file__).resolve().parent


class Dashboard:
    def __init__(self, bot):
        self.bot=bot
        self.albion=bot.albion
        self.store=self.albion.accounts
        self.token=secrets.token_urlsafe(32)
        self.runner=None
        self.voice_runner=None      # 语音统计记录器：None=有真实 KOOK 连接才自动开；预览版会设成 True
        self.port=8765
        self.login_tickets={}
        self.albion.db.execute('CREATE TABLE IF NOT EXISTS dashboard_delegates (guild TEXT NOT NULL,member TEXT NOT NULL,granted_by TEXT NOT NULL,created REAL NOT NULL,PRIMARY KEY(guild,member))')
        self.albion.db.commit()
        if len(self.albion.boxes.roster())>=30:self.albion.boxes.seed()      # 真实公会名册（不是测试数据）：第一次启动时按补装箱位图导入
        from web_access import DashboardAccess
        self.access=DashboardAccess(self)
        from member_portal import MemberPortal
        self.members=MemberPortal(self)
        from mass_admin import MassAdmin
        # Discord 进程只用成员网站入口（bot.light=True），不打开 MASS 数据库，避免两个进程同时初始化同一个文件
        self.mass=None if getattr(bot,'light',False) else MassAdmin(brand.data('mass.sqlite3'),initialize=True)
        if self.mass:      # 补装申请按“我们自己的组队配置”判断位置（和战报一致）
            self._gear_watch=None
            def gear_team():
                if self._gear_watch is None:self._gear_watch=GuildWatch(self.mass._store().db)
                return self._gear_watch.team_roles()
            self.albion.gear.team_provider=gear_team

    # ---- MASS 管理（与成员站共用 site_trial.sqlite3；不碰真实账本）----
    async def mass_overview(self,request):
        return web.json_response(self.mass.overview())

    async def mass_activity(self,request):
        return web.json_response(self.mass.activity(request.query.get('id','')))

    async def mass_template(self,request):
        return web.json_response(self.mass.template(request.query.get('id','')))

    async def mass_catalog(self,request):
        everyone=self.store.roster();names={m['id']:m['name'] for m in everyone}
        roster=[dict(id=m['id'],name=m['name']) for m in everyone if m['active']]
        active={m['id'] for m in everyone if m['active']}
        squads=[dict(id=t['id'],title=t['title'],captain=t['name'] if t['captain'] in active else '',members=[names[x] for x in t['members'] if x in active]) for t in self.store.teams()]      # 常驻炸弹队：MASS 加炸弹队时可一键带入
        return web.json_response({'equipment':self.mass.equipment(),'members':roster,'bombTeams':squads})

    def roster_name(self,name):
        """指挥必须是在会名册里的成员；返回名册里的准确写法。"""
        wanted=str(name or '').strip().casefold()
        for m in self.store.roster():
            if m['active'] and m['name'].casefold()==wanted:return m['name']
        raise ValueError('名册里没有这个在会成员，请从候选里选择。')

    async def mass_publish(self,request):
        d=await self.payload(request)
        commander=self.roster_name(d['commander']) if str(d.get('commander') or '').strip() else None
        return web.json_response(self.mass.publish(d.get('month'),d.get('day'),d.get('time'),str(d.get('template') or 'builtin'),d.get('teams'),d.get('location',''),d.get('operator',''),commander=commander,commander_slot=d.get('commanderSlot') or None,year=d.get('year'),second_time=str(d.get('secondTime') or '') or None,second_commander=(self.roster_name(d['secondCommander']) if str(d.get('secondCommander') or '').strip() else None),second_commander_slot=d.get('secondCommanderSlot') or None,second_location=str(d.get('secondLocation') or '').strip() or None,gather_minutes=(d.get('gatherMinutes') if d.get('gatherMinutes') not in (None,'') else None)))

    async def mass_commander(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.set_commander(str(d.get('id','')),self.roster_name(d.get('name')),d.get('slot') or None,d.get('operator','')))

    async def mass_bomb(self,request):
        """炸弹队：add 加队 / update 改名、换队长、改人数 / remove 删除 / roster 名单增删 / lock 锁定或解锁名单 / template 套模板 / save-template 存为模板。
        队长和名单里的人都必须是在会名册成员（返回名册里的准确写法）。"""
        d=await self.payload(request);aid=str(d.get('id',''));bid=str(d.get('bomb',''));action=str(d.get('action',''));op=d.get('operator','')
        def names(key):
            value=d.get(key) or []
            if not isinstance(value,list):raise ValueError('名单格式不对。')
            return [self.roster_name(x) for x in value]
        captain=lambda:self.roster_name(d['captain']) if str(d.get('captain') or '').strip() else ''
        if action=='add':
            return web.json_response(self.mass.bomb_add(aid,str(d.get('name') or ''),captain(),int(d.get('captainIndex') or 0),d.get('size'),str(d.get('template') or '') or None,names('roster'),bool(d.get('lock')),str(d.get('profile') or ''),op,bool(d.get('both',True))))
        if action=='update':
            return web.json_response(self.mass.bomb_update(aid,bid,d.get('name'),captain() if 'captain' in d else None,d.get('captainIndex'),d.get('size'),op))
        if action=='remove':return web.json_response(self.mass.bomb_remove(aid,bid,op,bool(d.get('force'))))
        if action=='roster':return web.json_response(self.mass.bomb_roster(aid,bid,names('add'),[str(x) for x in d.get('remove') or []],op))
        if action=='lock':return web.json_response(self.mass.bomb_lock(aid,bid,bool(d.get('locked',True)),names('roster') if d.get('roster') is not None else None,bool(d.get('keep')),op))
        if action=='template':return web.json_response(self.mass.bomb_slot_template(aid,bid,str(d.get('template') or '')))
        if action=='save-template':return web.json_response(self.mass.save_bomb_template(str(d.get('template') or '') or None,d.get('name'),d.get('slots'),op))
        raise ValueError('未知的炸弹队操作。')

    async def mass_commander_clear(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.clear_commander(str(d.get('id','')),d.get('operator',''),bool(d.get('remove'))))

    def watch(self):
        return GuildWatch(self.mass._store().db)

    # ---- 击杀卡：发卡概况、名人名单 ----
    async def killcards_state(self,request):
        import kill_cards,kill_feed
        db=self.mass._store().db
        return web.json_response({**kill_cards.summary(db),'feed':kill_feed.coverage(db),'notable':kill_cards.notable_list(db),'candidates':kill_cards.notable_candidates(db)})

    async def killcards_search(self,request):
        q=str(request.query.get('q','')).strip()
        if not 2<=len(q)<=40:raise ValueError('请输入至少 2 个字符的玩家名。')
        data=await self.albion.source.get('/search',{'q':q},ttl=300)
        found=data.get('players') if isinstance(data,dict) else None
        if not isinstance(found,list):raise ValueError('搜索数据格式异常，请稍后再试。')
        return web.json_response({'results':[dict(player_id=p.get('Id'),name=p.get('Name'),guild=p.get('GuildName') or '',kill_fame=int(p.get('KillFame') or 0)) for p in found[:10] if p.get('Id')]})

    async def killcards_notable_add(self,request):
        import kill_cards
        d=await self.payload(request);db=self.mass._store().db
        result=kill_cards.notable_add(db,d.get('player_id'),d.get('name'),d.get('guild',''),d.get('note'),d.get('operator',''))
        kill_cards.issue_cards(db)            # 已存的击杀里杀过他的，马上补发名人卡
        return web.json_response(result)

    async def killcards_notable_remove(self,request):
        import kill_cards
        d=await self.payload(request)
        return web.json_response(kill_cards.notable_remove(self.mass._store().db,d.get('player_id')))

    # ---- 公会限量卡：从战报里挑一场发行，编号限量，在场成员先得，余下进拆卡池（存账户库，和拆卡扣 coin 同一个库） ----
    async def limited_state(self,request):
        import limited_cards
        db=self.albion.db;issued=limited_cards.issued_refs(db)
        since=time.time()-30*86400;battles=[]
        for bid,payload in self.albion.db.execute('SELECT id,data FROM battle_index WHERE started>=? ORDER BY started DESC LIMIT 60',(since,)):
            b=json.loads(payload)
            if not any(str(g.get('name','')).casefold()==_T('⟦game⟧').casefold() for g in b.get('guilds') or []):continue
            snap=self.albion.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(str(bid),)).fetchone()
            face=None
            if snap:
                try:face=limited_cards.battle_face(json.loads(snap[0]))
                except (ValueError,KeyError,TypeError):face=None
            battles.append(dict(id=str(bid),start=b.get('startedAt'),total_players=b.get('totalPlayers'),total_kills=b.get('totalKills'),total_fame=b.get('totalFame'),
                guilds=[g.get('name','') for g in (b.get('guilds') or [])[:4]],face=face,issued=str(bid) in issued))
        return web.json_response({'free_loot':limited_cards.free_loot_admin(db),'season_weapons':len(limited_cards.season_weapons()),'editions':limited_cards.editions(db),'battles':battles,'voices':[dict(key=k,word=v['word'],book=v['book'],issued='voice:'+k in {e['id'] for e in limited_cards.editions(db)}) for k,v in limited_cards.VOICES.items()],'min_total':limited_cards.MIN_TOTAL,'max_total':limited_cards.MAX_TOTAL})

    async def limited_detail(self,request):
        import limited_cards
        return web.json_response(limited_cards.edition_detail(self.albion.db,request.query.get('id','')))

    async def limited_issue(self,request):
        """发行限量卡。kind：battle 经典战报 / wipe 团灭（都选战报）、commander 击杀指挥（选击杀）、xmas / cny 节日（选日期）、count 里程碑（手填）、loot 战利品（选物品 + 战报或击杀）。"""
        import limited_cards
        d=await self.payload(request);kind=str(d.get('kind') or 'battle');db=self.albion.db
        roster={str(name).casefold():pid for pid,name in db.execute('SELECT id,name FROM roster')}
        common=(d.get('title'),d.get('note',''),d.get('total'),d.get('operator',''))
        async def battle_data(bid):
            bid=str(bid or '')
            if not re.fullmatch(r'\d{1,18}',bid):raise ValueError('战斗编号无效。')
            return await self.albion.squads.snapshot(bid)          # 本地有就用本地，没有会去读一次并存下
        def kill(eid):
            eid=str(eid or '')
            if not re.fullmatch(r'\d{1,18}',eid):raise ValueError('击杀编号无效。')
            cur=self.mass._store().db.execute('SELECT * FROM guild_kill_events WHERE event_id=?',(int(eid),))
            row=cur.fetchone()
            if not row:raise ValueError(_T('⟦bot⟧没有记下这条击杀。'))
            row=dict(zip([c[0] for c in cur.description],tuple(row)));return row,json.loads(row.get('detail') or '{}')
        if kind=='battle':result=limited_cards.issue_battle(db,await battle_data(d.get('battle')),roster,*common)
        elif kind=='wipe':result=limited_cards.issue_wipe(db,await battle_data(d.get('battle')),roster,d.get('quote'),*common)
        elif kind=='commander':
            row,event=kill(d.get('event'));result=limited_cards.issue_commander(db,row,event,roster,*common)
        elif kind in ('xmas','cny'):result=limited_cards.issue_festival(db,kind,d.get('day'),roster,*common,cny_title=d.get('cny_title',''))
        elif kind=='count':result=limited_cards.issue_count(db,d,d.get('names',''),roster,*common)
        elif kind=='loot':
            if d.get('event'):
                row,event=kill(d.get('event'));members=limited_cards.kill_members(event,roster);source='kill-'+str(row['event_id'])
            else:
                data=await battle_data(d.get('battle'));members=limited_cards.present_members(data,roster);source='battle-'+str(data.get('albionId'))
            result=limited_cards.issue_loot(db,d.get('item'),d.get('victim'),d.get('guild',''),d.get('value'),d.get('day'),members,source,*common,name=d.get('name',''))
        elif kind=='voice':result=limited_cards.issue_voice(db,d.get('key'),*common)
        elif kind=='s25':result=limited_cards.issue_s25(db,*common)
        elif kind=='sweapon':result=limited_cards.issue_season_weapons(db,d.get('season'),d.get('operator',''))
        elif kind=='free_loot':result=limited_cards.issue_free_loot(db,d.get('season'),d.get('title'),d.get('note',''),d.get('operator',''))
        else:raise ValueError('没有这种限量卡。')
        return web.json_response(result)

    async def limited_kills(self,request):
        """击杀指挥 / 战利品用：按被杀者或击杀者名字搜机器人记下的公会击杀，最近的在前。"""
        q=str(request.query.get('q','')).strip()
        if not 2<=len(q)<=40:raise ValueError('请输入至少 2 个字符的名字。')
        kdb=self.mass._store().db
        like='%'+q.replace('%','').replace('_','')+'%'
        rows=kdb.execute('SELECT event_id,bj_day,at,killer_name,killer_ip,victim_name,victim_guild,victim_ip,fame,killer_weapon,victim_weapon,participants FROM guild_kill_events WHERE victim_name LIKE ? OR killer_name LIKE ? ORDER BY at DESC LIMIT 30',(like,like)).fetchall()
        keys=('event_id','day','at','killer','killer_ip','victim','victim_guild','victim_ip','fame','killer_weapon','victim_weapon','participants')
        return web.json_response({'results':[dict(zip(keys,tuple(r)),event_id=str(r[0])) for r in rows]})

    async def limited_items(self,request):
        """战利品用：按中文名或编号搜物品（服务器装备中文名表）。"""
        from gear_names import NAMES
        q=str(request.query.get('q','')).strip()
        if not 1<=len(q)<=30:raise ValueError('请输入物品名。')
        k=q.upper().replace(' ','_')
        found=[(i,n) for i,n in NAMES.items() if q in n or k in i][:30]
        return web.json_response({'results':[dict(id=i,name=n) for i,n in found]})

    async def limited_update(self,request):
        import limited_cards
        d=await self.payload(request)
        return web.json_response(limited_cards.update_text(self.albion.db,d.get('id'),d.get('title'),d.get('note','')))

    async def limited_revoke(self,request):
        import limited_cards
        d=await self.payload(request)
        return web.json_response(limited_cards.revoke(self.albion.db,d.get('id')))

    async def freeloot_state(self,request):
        import limited_cards
        return web.json_response(limited_cards.free_loot_admin(self.albion.db))

    async def freeloot_grant(self,request):
        """把一张还没发出的 Free Loot 发给一位在会成员。"""
        import limited_cards
        d=await self.payload(request)
        return web.json_response(limited_cards.grant_free_loot(self.albion.db,d.get('id'),d.get('serial'),d.get('to'),d.get('operator','')))

    async def freeloot_decide(self,request):
        """确认或驳回成员的 Free Loot 使用申请。确认后那场 MASS 他舔到的 Loot 不用上交。"""
        import limited_cards
        d=await self.payload(request)
        return web.json_response(limited_cards.decide_free_loot(self.albion.db,d.get('use'),bool(d.get('approve')),d.get('operator','')))

    async def freeloot_use(self,request):
        """管理员直接登记一张 Free Loot 用在哪场 MASS（成员不在网站申请，直接找管理员）。"""
        import limited_cards
        d=await self.payload(request)
        return web.json_response(limited_cards.mark_free_loot_used(self.albion.db,d.get('id'),d.get('serial'),d.get('activity'),d.get('operator','')))

    async def freeloot_reset(self,request):
        """把一场 MASS 标成 / 取消 Reset Day：Reset Day 不能用 Free Loot。"""
        import limited_cards
        d=await self.payload(request)
        return web.json_response(limited_cards.set_reset_day(self.albion.db,d.get('activity'),bool(d.get('on')),d.get('operator','')))

    # ---- 拆卡：设置、统计、手动发券 ----
    async def cardpacks_state(self,request):
        import card_packs
        return web.json_response(card_packs.admin_state(self.albion.db))

    def _ledger_args(self,request):
        q=request.query
        num=lambda k:float(q.get(k) or 0)
        return str(q.get('name','')),num('from'),num('to')

    async def cardpacks_ledger(self,request):
        import card_packs
        return web.json_response(card_packs.ledger(self.albion.db,*self._ledger_args(request)))

    async def cardpacks_ledger_csv(self,request):
        import card_packs
        text=card_packs.ledger_csv(self.albion.db,*self._ledger_args(request))
        return web.Response(text=text,content_type='text/csv',charset='utf-8',headers={'Content-Disposition':'attachment; filename="cardpack-ledger.csv"'})

    async def cardpacks_settings(self,request):
        import card_packs
        d=await self.payload(request)
        return web.json_response(card_packs.save_settings(self.albion.db,self._m(d.get('price_m')),d.get('limited_chance'),bool(d.get('enabled')),None if d.get('staff_only') is None else bool(d.get('staff_only')),d.get('id_chance'),d.get('silver_chance'),d.get('silver_chance_ticket')))

    async def cardpacks_release(self,request):
        """限量卡分批放出：mode=schedule 按 weeks 周重新排期（默认 12）；mode=now 全部立即放出。"""
        import card_packs
        d=await self.payload(request)
        if d.get('mode')=='now':return web.json_response(card_packs.release_now(self.albion.db))
        try:weeks=int(d.get('weeks') or card_packs.RELEASE_WEEKS)
        except (TypeError,ValueError):return web.json_response({'error':'周数要填整数。'},status=400)
        if not 1<=weeks<=52:return web.json_response({'error':'周数在 1–52 之间。'},status=400)
        return web.json_response(card_packs.schedule_release(self.albion.db,weeks))

    async def cardpacks_tickets(self,request):
        import card_packs
        d=await self.payload(request)
        try:amount=int(d.get('amount'))
        except (TypeError,ValueError):raise ValueError('券数要填整数。')
        name=str(d.get('name','')).strip().casefold()
        hit=[r for r in self.albion.db.execute('SELECT id,name FROM roster WHERE active=1') if r[1].casefold()==name]
        if not hit:raise ValueError('名册里没有这个在会成员。')
        return web.json_response({**card_packs.grant_tickets(self.albion.db,hit[0][0],amount,d.get('reason'),d.get('operator','')),'name':hit[0][1]})

    async def cardpacks_idcard(self,request):
        """捐赠档个性 ID：action=grant 发放 / revoke 收回；只认捐赠三档。"""
        import card_packs
        d=await self.payload(request);style=str(d.get('style',''))
        if style not in card_packs.DONOR_STYLES:raise ValueError('只能发放或收回捐赠档（白金/黄金/至尊/帝王）。')
        name=str(d.get('name','')).strip().casefold()
        hit=[r for r in self.albion.db.execute('SELECT id,name FROM roster WHERE active=1') if r[1].casefold()==name]
        if not hit:raise ValueError('名册里没有这个在会成员。')
        if d.get('action')=='revoke':r=card_packs.revoke_idcard(self.albion.db,hit[0][0],style)
        else:r=card_packs.grant_idcard(self.albion.db,hit[0][0],style,d.get('operator',''))
        return web.json_response({**r,'name':hit[0][1]})

    async def watch_list(self,request):
        w=self.watch()
        return web.json_response({'guilds':w.guilds(),**await w.overview(self.albion.source)})

    async def watch_search(self,request):
        return web.json_response({'results':await GuildWatch.search(self.albion.source,request.query.get('q',''))})

    async def watch_add(self,request):
        d=await self.payload(request)
        return web.json_response(self.watch().add(d.get('guild_id'),d.get('name'),d.get('alliance',''),d.get('min_players',40),d.get('operator','')))

    async def watch_min(self,request):
        d=await self.payload(request)
        return web.json_response(self.watch().set_min(d.get('guild_id'),d.get('min_players')))

    async def watch_remove(self,request):
        d=await self.payload(request)
        return web.json_response(self.watch().remove(d.get('guild_id')))

    async def watch_battle(self,request):
        return web.json_response(await self.watch().detail(self.albion.source,request.query.get('id',''),request.query.get('guild',''),request.query.get('force')=='1'))

    async def watch_roles(self,request):
        d=await self.payload(request)
        return web.json_response(self.watch().set_roles(d.get('guild_id'),d.get('main',''),d.get('deputies') or [],d.get('bombs') or [],d.get('operator','')))

    async def watch_merge(self,request):
        d=await self.payload(request)
        return web.json_response(self.watch().set_merge(d.get('guild_id'),d.get('into','')))

    # ---- 语音在线统计（KOOK 语音频道里谁在、连了多久）----
    def voice(self):
        return VoiceLog(self.mass._store().db)

    async def kook_voice_snapshot(self):
        """此刻所有语音频道里的人（包括不在名册里的访客）。读不到就 available=False，由记录器记成“数据缺口”，不当成没人。"""
        result={'available':False,'error':'','users':[],'channels':[]}
        try:
            guild=str(self.albion.siphon.config().get('guild') or getattr(self.bot,'guild_scope',None) or '')
            if not guild:raise ValueError('尚未配置公会服务器')
            gate=self.bot.client.gate
            roster=[m for m in self.store.roster() if m['active']]
            bound={str(m.get('kook') or ''):m['name'] for m in roster if m.get('kook')}
            by_name={m['name'].casefold():m['name'] for m in roster}
            cached=getattr(self,'_voice_channel_list',None)      # 频道列表很少变，缓存 5 分钟，减少对 KOOK 的请求
            if not cached or time.time()-cached[0]>300:
                cached=(time.time(),[c for c in await gate.exec_paged_req(api.Channel.list(guild_id=guild))])
                self._voice_channel_list=cached
            for channel in cached[1]:
                if channel.get('type')!=2 or channel.get('is_category'):continue
                result['channels'].append({'id':str(channel['id']),'name':str(channel.get('name',''))})
                users=await gate.exec_req(api.Channel.userList(channel['id']))
                for user in (users.get('items') if isinstance(users,dict) else users) or []:
                    uid=str(user['id']);nick=str(user.get('nickname') or user.get('username') or '')
                    member=bound.get(uid) or by_name.get(nick.casefold()) or by_name.get(str(user.get('username') or '').casefold()) or ''
                    result['users'].append({'kook_id':uid,'name':nick,'member':member,'channel':str(channel.get('name','')),'channel_id':str(channel['id'])})
            result['available']=True
        except Exception as error:
            result['error']=type(error).__name__
        return result

    async def voice_snapshot_now(self):
        """记录器与后台共用的快照（15 秒内重复用缓存，避免频繁请求 KOOK）。"""
        cached=getattr(self,'_voice_last',None)
        if cached and time.time()-cached[0]<15:return cached[1]
        snap=await (getattr(self,'voice_snapshot',None) or self.kook_voice_snapshot)()
        self._voice_last=(time.time(),snap)
        if snap.get('channels'):self._voice_channels=snap['channels']
        return snap

    async def voice_loop(self):
        while True:
            try:
                now=time.time();log=self.voice()
                masses=[a for a in (self.mass.overview().get('activities') or []) if not a.get('sealed')]
                log.ensure_sessions(now,masses)
                if log.due(now):log.tick(await self.voice_snapshot_now(),now)
            except asyncio.CancelledError:raise
            except Exception as error:print('语音统计记录失败：'+type(error).__name__,flush=True)
            await asyncio.sleep(20)

    async def _voice_start(self,app):
        enabled=self.voice_runner if self.voice_runner is not None else getattr(self.bot,'client',None) is not None
        if enabled:app['voice_task']=asyncio.create_task(self.voice_loop())

    async def _voice_stop(self,app):
        task=app.get('voice_task')
        if task:
            task.cancel()
            try:await task
            except BaseException:pass

    def voice_context(self,s):
        """这个时段对应的 MASS 报名 和 战报出勤。对得上才给，对不上就是 None（页面显示“未关联”），不乱凑。"""
        from datetime import datetime,timezone,timedelta
        out={'mass':None,'signups':None,'battle':None,'battles':0}
        try:
            candidates=[]
            for a in self.mass.overview().get('activities') or []:
                try:at=datetime.strptime(str(a['start'])[:16],'%Y-%m-%dT%H:%M').replace(tzinfo=timezone(timedelta(hours=8))).timestamp()
                except (KeyError,ValueError):continue
                if s['mass_id']==a['id'] or (not s['mass_id'] and s['start']-1800<=at<=s['end']):candidates.append(a)
            if s['mass_id']:candidates=[a for a in candidates if a['id']==s['mass_id']]
            if len(candidates)==1:
                info=self.mass.activity(candidates[0]['id'])
                out['mass']={'id':candidates[0]['id'],'name':candidates[0]['name']}
                out['signups']={r['member'].casefold():{'name':r['member'],'team':r['team'],'slot':r['index']+1} for r in info['rows'] if r['member']}
        except Exception:pass
        try:
            from guild_battles import moment
            names=set();count=0
            for raw, in self.albion.db.execute('SELECT data FROM squad_snapshots'):
                data=json.loads(raw);at=moment(data.get('startedAt'))
                if not at or not s['start']-1800<=at<=s['end']+1800:continue
                found={str(p.get('name','')).casefold() for p in data.get('players') or [] if str(p.get('guildName','')).casefold()==_T('⟦game⟧').casefold()}
                if found:names|=found;count+=1
            if count:out['battle']=names;out['battles']=count
        except Exception:pass
        return out

    async def voice_overview(self,request):
        log=self.voice();now=time.time()
        snap=await self.voice_snapshot_now()
        live=[u for u in snap.get('users') or []]
        return web.json_response({'settings':log.settings(),'sessions':log.overview(now),'history':log.member_history(now=now),'channels':getattr(self,'_voice_channels',[]),
                                  'kook':{'available':bool(snap.get('available')),'error':snap.get('error',''),'live':len(live),'live_known':sum(1 for u in live if u.get('member'))},
                                  'runner':bool(self.voice_runner if self.voice_runner is not None else getattr(self.bot,'client',None) is not None),'now':now})

    async def voice_session(self,request):
        log=self.voice();s=log.session(request.query.get('id',''));ctx=self.voice_context(s)
        detail=log.detail(s['id'],ctx['signups'],ctx['battle'])
        detail['context']={'mass':ctx['mass'],'battles':ctx['battles'],'signups':len(ctx['signups']) if ctx['signups'] is not None else None}
        return web.json_response(detail)

    async def voice_create(self,request):
        from datetime import datetime,timezone,timedelta
        d=await self.payload(request);bj=timezone(timedelta(hours=8))
        try:
            start=datetime.strptime(str(d.get('start',''))[:16],'%Y-%m-%dT%H:%M').replace(tzinfo=bj).timestamp()
            end=datetime.strptime(str(d.get('end',''))[:16],'%Y-%m-%dT%H:%M').replace(tzinfo=bj).timestamp()
        except ValueError:raise ValueError('开始/结束时间格式不对。')
        return web.json_response(self.voice().create_session(d.get('name'),start,end,'manual','',d.get('operator','')))

    async def voice_stop(self,request):
        d=await self.payload(request)
        return web.json_response(self.voice().stop(str(d.get('id',''))))

    async def voice_delete(self,request):
        d=await self.payload(request)
        return web.json_response(self.voice().delete(str(d.get('id',''))))

    async def voice_settings(self,request):
        d=await self.payload(request)
        return web.json_response(self.voice().save_settings(d))

    async def voice_export(self,request):
        text=self.voice().export_csv(request.query.get('id',''))
        return web.Response(text=text,content_type='text/csv',charset='utf-8',headers={'Content-Disposition':'attachment; filename="voice-session.csv"'})

    async def mass_done(self,request):
        d=await self.payload(request)
        aid=str(d.get('id',''));done=bool(d.get('done',True));operator=d.get('operator','')
        result=self.mass.set_done(aid,done,operator)
        if done:      # 组队完成 = 按这场的组队名单结算出勤奖励(岗位分档发、填表未来扣款)；发放出问题不影响“组队完成”本身，可重新点“组队完成”补结算(幂等)
            try:result['attendance_reward']=self.albion.rewards.settle_mass_activity(self.mass.settlement_plan(aid),operator or '组队完成')
            except Exception as error:
                print('MASS出勤结算未完成：'+type(error).__name__,flush=True)
                result['attendance_reward']={'error':'组队已完成，但出勤奖励结算没有成功，请重新开放后再点“组队完成”重试。'}
        return web.json_response(result)

    async def mass_settle_preview(self,request):
        """“组队完成”确认框的预告：按当前名单这场会发多少、扣多少（只试算，不写账）。"""
        plan=self.mass.settlement_plan(request.query.get('id',''))
        table=self.albion.rewards.mass_reward_table()
        return web.json_response(dict(self.albion.rewards.settle_mass_activity(plan,'预览',dry=True),rules=dict(role=table['roles'],weapons=table['weapons'],penalty=table['penalty'])))

    async def mass_update(self,request):
        d=await self.payload(request)
        keys={k:d[k] for k in ('location','start','name') if k in d}
        if d.get('gatherMinutes') not in (None,''):keys['gather_minutes']=d['gatherMinutes']
        if 'teams' in d:keys['team_count']=d['teams']
        if 'template' in d:keys['template_id']=str(d['template'])
        return web.json_response(self.mass.update_activity(str(d.get('id','')),operator=d.get('operator',''),make_default=bool(d.get('default')),**keys))

    async def mass_delete(self,request):
        d=await self.payload(request)
        if d.get('force') and request.get('dashboard_user'):
            guild=str(self.albion.siphon.config().get('guild') or '')
            info=await self.albion.send(api.Guild.view(guild_id=guild))
            if str(info.get('master_id'))!=request['dashboard_user']:raise web.HTTPForbidden(text='强制删除仅限公会服主。')
        return web.json_response(self.mass.delete_activity(str(d.get('id','')),d.get('operator',''),bool(d.get('force'))))

    async def mass_member(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.set_member(str(d.get('id','')),str(d.get('key','')),d.get('member',''),d.get('operator',''),expected_member=d.get('expected_member'),add_roster=bool(d.get('addRoster'))))

    async def mass_add_slot(self,request):
        d=await self.payload(request)
        same=not d.get('differentCommander')
        commander=self.roster_name(d['commander']) if (not same and str(d.get('commander') or '').strip()) else None
        return web.json_response(self.mass.add_slot(str(d.get('id','')),str(d.get('time') or ''),d.get('operator',''),commander=commander,commander_slot=d.get('commanderSlot') or None,same_commander=same))

    async def mass_late_clear(self,request):
        d=await self.payload(request)
        aid=str(d.get('id',''));operator=d.get('operator','')
        result=self.mass.clear_late(aid,str(d.get('key','')),operator)
        plan=self.mass.settlement_plan(aid)
        if plan.get('done'):      # 已经“组队完成”结算过：马上补发这个人的出勤奖励(幂等，只补差额)
            try:result['attendance_reward']=self.albion.rewards.settle_mass_activity(plan,operator or '清除迟到')
            except Exception as error:
                print('MASS清除迟到补结算未完成：'+type(error).__name__,flush=True)
                result['attendance_reward']={'error':'迟到已清除，但补发出勤奖励没有成功，请重新开放后再点“组队完成”补结算。'}
        return web.json_response(result)

    async def mass_row_tag(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.set_row_tag(str(d.get('id','')),str(d.get('key','')),str(d.get('tag') or ''),d.get('operator','')))

    async def mass_bench(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.bench_member(str(d.get('id','')),str(d.get('key','')),str(d.get('tag') or 'standby'),d.get('operator','')))

    async def mass_pool(self,request):
        d=await self.payload(request);aid=str(d.get('id',''));action=str(d.get('action',''));name=str(d.get('name') or '')
        if action=='add':return web.json_response(self.mass.pool_add(aid,name,str(d.get('tag') or 'walk_in'),d.get('operator','')))
        if action=='tag':return web.json_response(self.mass.pool_set_tag(aid,name,str(d.get('tag') or ''),d.get('operator','')))
        if action=='remove':return web.json_response(self.mass.pool_remove(aid,name,d.get('operator','')))
        if action=='fill':return web.json_response(self.mass.pool_fill(aid,name,d.get('key') or None,bool(d.get('tail')),d.get('operator',''),add_roster=bool(d.get('addRoster'))))
        raise ValueError('未知的备选池操作。')

    async def mass_joined(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.set_joined(str(d.get('id','')),str(d.get('key','')),bool(d.get('joined')),d.get('operator','')))

    PRESENCE_FRESH=30       # 秒：这段时间内直接用缓存
    PRESENCE_STALE=600      # 秒：缓存过期但没超过这个时间，先把旧结果立刻给出去，同时后台刷新（读取 KOOK 慢时点 ID 不用等）
    PRESENCE_WAIT=6         # 秒：完全没缓存时，最多等这么久；超时返回“读不到”，后台继续读，下一次点击就有结果

    async def _fetch_presence(self):
        """真正去读 KOOK：频道列表、各语音频道的人、公会成员在线状态——能并发的并发（原来是一个频道一个频道串行读）。"""
        result={'available':False,'error':'','by_name':{},'kook':False,'dc':False}
        try:
            guild=str(self.albion.siphon.config().get('guild') or getattr(self.bot,'guild_scope',None) or '')
            if not guild:raise ValueError('尚未配置公会服务器')
            gate=self.bot.client.gate
            async def voice_users(channel):
                users=await gate.exec_req(api.Channel.userList(channel['id']))
                return str(channel.get('name','')),[str(u['id']) for u in ((users.get('items') if isinstance(users,dict) else users) or [])]
            async def voice_map():
                channels=[c for c in await gate.exec_paged_req(api.Channel.list(guild_id=guild)) if c.get('type')==2 and not c.get('is_category')]
                out={}
                for name,ids in await asyncio.gather(*(voice_users(c) for c in channels)):
                    for uid in ids:out[uid]=name
                return out
            voice,members=await asyncio.gather(voice_map(),gate.exec_paged_req(api.Guild.userList(guild_id=guild,page_size=100)))
            online={};nick={}
            for user in members:
                uid=str(user['id']);online[uid]=bool(user.get('online'))
                for text in (user.get('nickname'),user.get('username')):
                    if text:nick.setdefault(str(text).casefold(),uid)
            for member in self.store.roster():
                if not member['active']:continue
                uid=str(member.get('kook') or '') or nick.get(member['name'].casefold(),'')
                if uid and (uid in voice or online.get(uid)):
                    result['by_name'][member['name']]={'voice':voice.get(uid,''),'online':bool(online.get(uid) or uid in voice),'bound':bool(member.get('kook'))}
            result['available']=result['kook']=True
        except Exception as error:
            result['error']=type(error).__name__

        try:
            import discord_voice
            dc=discord_voice.load(self.albion.db)
            if dc is not None:
                result['dc']=True;result['available']=True
                for member in self.store.roster():
                    did=str(member.get('discord') or '')
                    if not member['active'] or not did or did not in dc:continue
                    cur=result['by_name'].get(member['name']) or {'voice':'','online':False,'bound':False}
                    cur=dict(cur,dc_voice=dc[did],online=True)
                    if not cur.get('voice'):cur['voice']='DC · '+dc[did]
                    result['by_name'][member['name']]=cur
        except Exception as error:
            result['error']=result['error'] or 'DC '+type(error).__name__
        return result

    def _presence_refresh(self):
        """同一时刻只允许一个读取 KOOK 的任务；同时来的几个请求（点 ID、选人候选）共用同一次读取。"""
        task=getattr(self,'_presence_task',None)
        if task and not task.done():return task
        async def run():
            started=time.time()
            result=await self._fetch_presence()
            old=getattr(self,'_presence_cache',None)
            if not result['available'] and old and old[1]['available'] and time.time()-old[0]<self.PRESENCE_STALE:
                self._presence_cache=(old[0],old[1])      # 这次没读到：保留上一次成功的结果（不假装是新的），下次再试
            else:self._presence_cache=(time.time(),result)
            self._presence_ms=int((time.time()-started)*1000)
            return result
        self._presence_task=task=asyncio.ensure_future(run())
        task.add_done_callback(lambda t:t.cancelled() or t.exception())      # 取走异常，避免“未处理的任务异常”日志
        return task

    async def kook_presence(self,wait=True):
        """KOOK 里谁在语音频道、谁在线（读不到就 available=False，不影响选人）。
        名册成员按已绑定的 KOOK 用户ID对应；没绑定的按昵称/用户名与角色名完全一致才算（不分大小写）。
        缓存策略：30 秒内新鲜；过期后先返回旧结果并后台刷新；一次都没读到过才等（最多 6 秒）。wait=False 只看缓存不等待（预取用）。"""
        cached=getattr(self,'_presence_cache',None)
        age=time.time()-cached[0] if cached else None
        if cached and age<self.PRESENCE_FRESH:return cached[1]
        task=self._presence_refresh()
        if cached and age<self.PRESENCE_STALE and cached[1]['available']:return cached[1]
        if not wait:return cached[1] if cached else {'available':False,'error':'loading','by_name':{}}
        try:return await asyncio.wait_for(asyncio.shield(task),self.PRESENCE_WAIT)
        except asyncio.TimeoutError:return {'available':False,'error':'Timeout','by_name':{}}

    def weapon_history_cached(self):
        """战报武器出勤统计：战报没有新增就一直复用（原来每 2 分钟整库重算一次，算的时候会卡住整个后台）。"""
        from mass_suggest import weapon_history
        try:stamp=tuple(self.albion.db.execute('SELECT COUNT(*),COALESCE(MAX(rowid),0) FROM squad_snapshots').fetchone())
        except Exception:stamp=None
        cached=getattr(self,'_weapon_cache',None)
        if cached and stamp is not None and cached[2]==stamp:return cached[1]
        self._weapon_cache=cached=(time.time(),weapon_history(self.albion.db),stamp)
        return cached[1]

    async def mass_suggest(self,request):
        """选人弹窗的候选：先列 KOOK 语音频道里的成员，再是常玩这把武器的（次数多、最近的在前），其余成员在后；标注 KOOK 在线。"""
        from mass_suggest import rank,merge_presence
        info=self.mass.activity(request.query.get('id',''));key=request.query.get('key','')
        row=next((r for r in info['rows'] if r['key']==key),None)
        if not row:raise ValueError('岗位不存在。')
        history=self.weapon_history_cached()
        roster=[m['name'] for m in self.store.roster() if m['active']]
        busy=[r['member'] for r in info['rows'] if r['member'] and r['key']!=key]
        from mass_admin import free_role
        role=free_role(row['equipment'])
        favourite,rest=rank(history,roster,frozenset(self.mass.free_weapons(role)) if role else row['equipment'],busy)
        presence=await self.kook_presence()
        groups=merge_presence(favourite,rest,presence['by_name'])
        return web.json_response({'equipment':row['equipment'],'role':row['role'],**groups,'locked':row.get('locked',False),'kook':{'available':presence['available'],'error':presence['error']}})

    async def mass_member_info(self,request):
        """点已报名成员的 ID 时看的资料：KOOK 在线情况（在线/语音频道/读不到）+ 最近玩过的武器（来自已保存战报，最近的在前，带次数）。"""
        name=str(request.query.get('name','')).strip()
        if not name or len(name)>100:raise ValueError('请指定成员ID。')
        t0=time.time()
        hist=self.weapon_history_cached().get(name.casefold())
        weapons=sorted(((w,v) for w,v in (hist or {}).get('weapons',{}).items()),key=lambda x:(-x[1]['last'],-x[1]['n']))[:8]
        presence=await self.kook_presence()
        found=presence['by_name'].get(name) or next((v for k,v in presence['by_name'].items() if str(k).casefold()==name.casefold()),None) or {}
        voice=found.get('voice','')
        return web.json_response({'name':name,'total':(hist or {}).get('total',0),'online':bool(found.get('online')) or bool(voice),'voice':voice,
            'kook':{'available':presence['available'],'error':presence['error']},
            'weapons':[{'id':w,'n':v['n'],'last':v['last']} for w,v in weapons],'last':max((v['last'] for _,v in weapons),default=0),
            'pref':self.members.weapons.by_name(name),'ms':int((time.time()-t0)*1000)})      # pref：成员在网站「我的」自己填的主玩/可补位武器，没填为 None

    async def mass_presence(self,request):
        """后台 MASS 页预取：全员 KOOK 状态一次给全（约 100 人，很小）。页面打开时和每隔约 25 秒来取一次，点 ID 时前端直接用本地结果，不再现场等 KOOK。
        没缓存也不等（wait=False），顺手把战报武器统计算好，让之后点 ID 的接口都是毫秒级。"""
        self.weapon_history_cached()
        presence=await self.kook_presence(wait=request.query.get('wait')=='1')
        cached=getattr(self,'_presence_cache',None)
        return web.json_response({'available':presence['available'],'error':presence['error'],'by_name':presence['by_name'],'kook':presence.get('kook',presence['available']),'dc':presence.get('dc',False),'age':int(time.time()-cached[0]) if cached else None,'ms':getattr(self,'_presence_ms',None)})

    async def mass_move(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.move_member(str(d.get('id','')),str(d.get('from','')),str(d.get('to','')),d.get('operator',''),add_roster=bool(d.get('addRoster'))))

    async def mass_swap(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.swap_slots(str(d.get('id','')),str(d.get('a','')),str(d.get('b','')),d.get('operator',''),add_roster=bool(d.get('addRoster'))))

    async def mass_equipment(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.set_slot_equipment(str(d.get('id','')),str(d.get('key','')),str(d.get('equipment','')),str(d.get('role','')),d.get('operator',''),alts=d.get('alts') or None))

    async def mass_seals(self,request):
        history=self.albion.history
        if not history.status.get('last_sync') or time.time()-history.status['last_sync']>=60:
            history.ensure_latest()
        result=self.mass.seal_overview(self.albion.db)
        result['sync']=dict(history.status)
        return web.json_response(result)

    async def extra_battles(self,ids):
        """封存时补充的战报：先看本地战报库，没有再向官方接口取；只用于这条封存记录，不写进共享战报库（不影响出勤结算/历史排名）。"""
        from mass_seal import manual_battle,SealError
        out=[]
        for bid in ids:
            row=self.albion.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(bid,)).fetchone()
            try:data=json.loads(row[0]) if row else await self.albion.source.get('/bb/battles/'+bid,ttl=60)
            except Exception as error:raise ValueError('战报 %s 读取失败：%s'%(bid,str(error)[:80]))
            if str(data.get('albionId'))!=bid:raise ValueError('战报 %s 的编号和官方返回不一致。'%bid)
            try:out.append(manual_battle(data))
            except SealError as error:raise ValueError('战报 %s：%s'%(bid,error))
        return out

    def seal_roles(self, start, fallback=None):
        """Match battle time to the latest started MASS; never guess a caller from kills."""
        from datetime import datetime, timezone, timedelta
        from squads import OWN_GUILD_ID
        text=str(start or '')
        try:
            when=datetime.fromisoformat(text.replace('Z','+00:00'))
            if when.tzinfo is None:when=when.replace(tzinfo=timezone(timedelta(hours=8)))
            local=when.astimezone(timezone(timedelta(hours=8)))
        except ValueError:return fallback or {'main':'','deputies':[],'bombs':[]}
        roles=dict(fallback or self.watch().roles(OWN_GUILD_ID))
        candidates=[]
        for a in self.mass.overview().get('activities') or []:
            if str(a.get('start',''))[:10]!=local.date().isoformat() or not a.get('commander'):continue
            at=datetime.fromisoformat(a['start']).replace(tzinfo=local.tzinfo)
            if at<=local:candidates.append((at,a['commander']))
        if candidates:roles['main']=max(candidates)[1]
        captains=[b['captain'] for a in self.mass.overview().get('activities') or [] if str(a.get('start',''))[:10]==local.date().isoformat() for b in a.get('bombs') or [] if b.get('captain')]      # 当天 MASS 炸弹队队长
        try:roles['bombs']=list(dict.fromkeys(list(roles.get('bombs') or [])+captains+[t['name'] for t in self.store.teams()]))
        except Exception:pass
        return roles

    def seal_records_view(self):
        # Reformat a copy for old seals too; saved snapshots/attendance/ledger stay immutable.
        import copy
        raw=self.mass._seals().records()
        stamp=(len(raw),max((r.get('sealed_at') or 0 for r in raw),default=0))
        cached=getattr(self,'_seal_view_cache',None)
        if cached and cached[0]==stamp and time.time()-cached[1]<10:return cached[2]      # 10 秒内、封存记录没变：直接用上次算好的（成员打开 MASS 记录页很频繁）
        records=copy.deepcopy(raw)
        for record in records:
            for battle in record.get('squads') or []:
                roles=self.seal_roles(battle.get('start'))
                if battle.get('main_caller'):roles['main']=battle['main_caller']
                self.watch()._apply_roles(battle,'__guildkit__',roles)
        self._seal_view_cache=(stamp,time.time(),records)
        return records

    async def seal_squads(self,day,extra_ids=()):
        """封存某一天时，顺手把当天符合规则的战报里公会的各队配置存下来（最多最近 5 场）。
        指挥 = 当天 MASS 的指挥；炸弹队指挥 = 后台“BS 炸弹队”的队长。官方接口读不到的战报跳过，不影响封存本身。"""
        try:
            from mass_seal import load_battles,day_bounds
            from squads import OWN_GUILD_ID
            start,end=day_bounds(day)
            battles=[b for b in load_battles(self.albion.db) if start<=b['at']<end][-5:]
            battles+=[{'id':i} for i in extra_ids if i not in {str(b['id']) for b in battles}]
        except Exception:return None
        roles=self.seal_roles(day)
        group={'guild_id':'__guildkit__','ids':{OWN_GUILD_ID},'names':[_T('⟦game⟧')],'display':_T('⟦guild⟧')}
        watch=self.watch();out=[]
        for b in battles:
            try:
                result=await watch._build(self.albion.source,str(b['id']),group)
                result=watch._apply_roles(result,'__guildkit__',self.seal_roles(result['battle']['start'],roles))
            except Exception:continue
            keep=('name','weapon','role_key','kills','deaths','fame','ip','call')
            out.append({'id':str(b['id']),'start':result['battle']['start'],'attendance':result['attendance'],'kills':result['battle']['guild_kills'],'deaths':result['battle']['guild_deaths'],
                        'main_caller':result['main_caller'],'commander_role':result['commander_role'],'truncated':result['truncated'],
                        'squads':[{'key':s['key'],'label':s['label'],'bomb':s['bomb'],'caller':s['caller'],'size':s['size'],'kills':s['kills'],'deaths':s['deaths'],'players':[{k:p.get(k) for k in keep} for p in s['players']]} for s in result['squads']]})
        return out or None

    async def mass_seal(self,request):
        d=await self.payload(request)
        kind,key=str(d.get('kind','')),str(d.get('key',''))
        ids=[]
        for item in (d.get('extraBattles') or []) if isinstance(d.get('extraBattles'),list) else re.split(r'[\s,，;；]+',str(d.get('extraBattles') or '')):
            for found in re.findall(r'\d{5,}',str(item)):
                if found not in ids:ids.append(found)
        if len(ids)>20:raise ValueError('一次最多补充 20 场战报。')
        extra=await self.extra_battles(ids) if ids else None
        squads=await self.seal_squads(key,ids) if kind=='day' else None
        result=self.mass.seal_record(kind,key,self.albion.db,d.get('operator',''),d.get('end') or None,squads=squads,extra=extra)
        if kind=='day':      # 出勤奖励在“组队完成”时就按名单结算了；这里只给当天已完成但还没结算成功的场次补一遍(幂等，已结算的不会重发)；出问题不影响封存本身
            try:
                total=dict(enabled=False,paid=0,penalized=0,pay_total=0,penalty_total=0,adjusted=0,already=0,skipped=[],legacy=False,details=[])
                for aid in self.mass.done_activity_ids_for_day(key):
                    one=self.albion.rewards.settle_mass_activity(self.mass.settlement_plan(aid),d.get('operator') or '封存')
                    for field in ('paid','penalized','pay_total','penalty_total','adjusted','already'):total[field]+=one.get(field,0)
                    total['enabled']=total['enabled'] or bool(one.get('enabled'));total['skipped']+=one.get('skipped',[]);total['legacy']=total['legacy'] or bool(one.get('legacy'));total['details']+=one.get('details',[])
                result['attendance_reward']=total
            except Exception as error:
                print('MASS出勤奖励发放未完成：'+type(error).__name__,flush=True)
                result['attendance_reward']={'error':'发放未完成，请到奖励审核页查看后重新封存。'}
        return web.json_response(result)

    async def mass_unseal(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.unseal_record(str(d.get('id','')),d.get('operator','')))

    async def mass_template_save(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.save_template(d.get('id') or None,d.get('name',''),d.get('config'),d.get('operator','')))

    async def mass_template_delete(self,request):
        d=await self.payload(request)
        return web.json_response(self.mass.delete_template(str(d.get('id','')),d.get('operator','')))

    def delegated(self,guild,user):
        # 权限绑定真实角色ID，只接受已审核的KOOK绑定，不接受昵称或待审申请。
        return self.access.granted(guild,user) or bool(self.albion.db.execute('SELECT 1 FROM dashboard_delegates d JOIN roster r ON r.id=d.member WHERE d.guild=? AND r.kook=? AND r.kook<>? AND r.active=1',(str(guild),str(user),'')).fetchone())

    async def handle(self,msg):
        if await self.members.handle(msg):return True
        raw=re.sub(r'^(?:\(met\)\d+\(met\)\s*)+(?=/)','',(msg.content or '').strip())
        if raw not in ('/后台','/后台登录'):return False
        async def private(content):
            await self.albion.send(api.Message.create(type=10,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=content))
        try:
            guild=str(msg.extra.get('guild_id') or '')
            configured=self.albion.siphon.config().get('guild')
            if not guild or not configured or guild!=str(configured):
                await msg.reply(_T('请在⟦guild⟧公会服务器获取后台入口。'));return True
            is_admin=False if self.delegated(guild,msg.author_id) else await self.albion.admin(msg)
            if not (is_admin or self.delegated(guild,msg.author_id)):
                await msg.reply('仅本公会服主、管理员或已授权且完成角色绑定的后台管理员可以获取入口。');return True
            if self.runner is None:
                await msg.reply(_T('公会后台尚未启动，请先检查⟦bot⟧运行窗口。'));return True
            ticket=self.access.issue(msg.author_id,guild,is_admin)
            url=(self.access.public_url or f'http://127.0.0.1:{self.port}')+'/?key='+ticket
            hint=('本人入口，5分钟有效、使用一次失效。登录后12小时有效，请勿转发。' if self.access.public_url else _T('仅在运行⟦bot⟧的电脑打开。入口5分钟内有效，使用一次后失效；重启⟦bot⟧后需重新获取。'))
            modules=[{'type':'header','text':{'type':'plain-text','content':_T('⟦guild⟧ · 后台登录')}},{'type':'section','text':{'type':'plain-text','content':hint}},{'type':'action-group','elements':[{'type':'button','theme':'primary','click':'link','value':url,'text':{'type':'plain-text','content':'打开公会后台'}}]}]
            await private(json.dumps([dict(type='card',theme='primary',size='lg',color='#D54C59',modules=modules)],ensure_ascii=False))
        except Exception:
            await msg.reply('后台入口暂未发送，请稍后重试，或使用电脑上的“打开公会后台”。')
        return True

    @web.middleware
    async def guard(self, request, handler):
        if request.path.startswith('/members/'):return await self.members.guard(request,handler)
        await self.access.authorize(request)
        try:
            result=await handler(request)
        except web.HTTPException:
            raise
        except (ValueError,AlbionError,KeyError,TypeError) as error:
            return web.json_response({'error':str(error)},status=400)
        except Exception as error:
            print(f'公会后台请求失败：{request.path} {type(error).__name__}',flush=True)
            return web.json_response({'error':'操作暂未完成，请检查网络和机器人权限后重试。'},status=503)
        if not request.path.startswith('/ocr/') and not request.get('asset_cache'):result.headers['Cache-Control']='no-store'      # 识别库十来 MB、版本固定，允许浏览器缓存
        result.headers['X-Content-Type-Options']='nosniff'
        result.headers['Referrer-Policy']='no-referrer'
        result.headers.setdefault('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://img.kookapp.cn https://img.kaiheila.cn https://cdn.discordapp.com https://media.discordapp.net https://render.albiononline.com; connect-src 'self'; frame-ancestors 'none'")
        return result

    async def payload(self,request):
        data=await request.json()
        if not isinstance(data,dict):raise ValueError('请求内容无效。')
        if request.get('dashboard_user'):
            data['operator']='KOOK:'+request['dashboard_user']
        return data

    async def index(self,request):
        if request.get('dashboard_login'):return self.access.login_page()
        html=brand.T((ROOT/'admin'/'index.html').read_text('utf-8'))
        # 脚本和样式的 ?v= 换成内容指纹：内容没变浏览器就用本地的，不必每次刷新都重新下载六百多 KB
        return web.Response(text=re.sub(r'((?:src|href)=")([\w-]+\.(?:js|css))(?:\?v=[^"]*)?"',self._asset_link,html),content_type='text/html')

    ASSETS=('app.js','style.css','war.css','merge.js','mass.js','mass.css','watch.js','voice.js','theme.js','theme.css','i18n.js','i18n-en.js')

    def _asset(self,name):
        """后台静态文件的内容和指纹；文件没变就用内存里的。"""
        if name not in self.ASSETS:raise web.HTTPNotFound()
        path=ROOT/'admin'/name;stamp=None
        if path.is_file():
            stat=path.stat();stamp=(stat.st_mtime_ns,stat.st_size)
        cache=self.__dict__.setdefault('_asset_cache',{})
        if name in cache and cache[name][0]==stamp:return cache[name][1:]
        if stamp:body=brand.T(path.read_text('utf-8')).encode()
        elif name in ('mass.js','mass.css'):
            from mass_assets import MASS_JS,MASS_CSS
            body=(MASS_JS if name=='mass.js' else MASS_CSS).encode()
        elif name in ('i18n.js','i18n-en.js'):
            # 发布通道只收固定的后台静态文件，英文版两个脚本随 admin_i18n_assets.py 一起发
            from admin_i18n_assets import I18N_JS,I18N_EN_JS
            body=(I18N_JS if name=='i18n.js' else I18N_EN_JS).encode()
        else:raise web.HTTPNotFound()
        cache[name]=(stamp,body,hashlib.sha256(body).hexdigest()[:12])
        return cache[name][1:]

    def _asset_link(self,match):
        try:return f'{match[1]}{match[2]}?v={self._asset(match[2])[1]}"'
        except web.HTTPNotFound:return match[0]

    async def asset(self,request):
        name=request.match_info['name'];body,tag=self._asset(name)
        request['asset_cache']=True
        # 带对指纹的地址内容永远不变，长期缓存；其他地址每次先问一声，没变只回 304
        headers={'ETag':f'"{tag}"','Cache-Control':'private, max-age=31536000, immutable' if request.query.get('v')==tag else 'private, no-cache'}
        if f'"{tag}"' in request.headers.get('If-None-Match',''):return web.Response(status=304,headers=headers)
        return web.Response(body=body,headers=headers,content_type='application/javascript' if name.endswith('.js') else 'text/css',charset='utf-8')

    async def ocr_file(self,request):
        """截图认名单用的识别库，和成员网站共用同一份文件。"""
        from member_site import OCR_FILES
        name=request.match_info['name']
        if 'ocr/'+name not in OCR_FILES:raise web.HTTPNotFound()
        for folder in (ROOT.parent/'web'/'ocr',):
            if (folder/name).is_file():
                # 识别库要在后台线程里编译 WebAssembly：只给这几个文件放开 wasm，后台页面本身的安全策略不变
                return web.FileResponse(folder/name,headers={'Cache-Control':'private, max-age=2592000','Content-Security-Policy':"default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self' data:"})
        raise web.HTTPNotFound()

    async def servers(self):
        gate=self.bot.client.gate
        rows=await gate.exec_paged_req(api.Guild.list())
        scope=getattr(self.bot,'guild_scope',None)
        return [r for r in rows if not scope or str(r['id'])==scope]

    async def channels(self,server):
        return await self.bot.client.gate.exec_paged_req(api.Channel.list(guild_id=server))

    async def valid_server(self,server):
        if server not in {str(g['id']) for g in await self.servers()}:
            raise ValueError(_T('请选择⟦bot⟧已加入的KOOK服务器。'))

    async def state(self,request):
        self.albion.rewards.reconcile()
        members=self.store.roster()
        energy={a['key']:a for a in self.albion.siphon.accounts()}
        for row in members:
            account=energy.get(row['name'].casefold(),{})
            row['siphon']={'balance':account.get('balance',0),'exempt':bool(account.get('exempt',False))}
        member=request.query.get('member') or None
        if member and not any(str(m['id'])==member for m in members):raise ValueError('找不到这个成员。')
        subs=[dict(zip(('server','channel','guild_id','guild_name','enabled_at'),r)) for r in self.albion.db.execute('SELECT * FROM subscriptions')]
        return web.json_response({'members':members,'entries':self.store.entries(member),'coin_batches':self.store.batches(),'subscriptions':subs,
            'teams':self.store.teams(),'claims':self.albion.rewards.claims(),'duty_claims':self.albion.duties.claims(),'gear_claims':self.albion.gear.claims(14),'reward_rates':self.albion.rewards.rates(),'mass_attendance':{**self.albion.rewards.mass_attendance(),'history':self.albion.rewards.mass_attendance_history(7)},'boxes':self.albion.boxes.box_map(),'gear_channels':self.albion.gear.channel_map(self.albion.siphon.config().get('guild') or ''),'binding_requests':self.albion.bindings.requests(),'pending_credits':self.albion.db.execute('SELECT COUNT(*) FROM coin_credits WHERE member IS NULL').fetchone()[0],
            'saved_battles':self.albion.db.execute('SELECT COUNT(*) FROM squad_snapshots').fetchone()[0],
            'bot':_T('⟦bot⟧进程运行中'),'account_kinds':list(__import__('admin_store').KINDS.items())})

    async def server_list(self,request):
        return web.json_response([{'id':str(g['id']),'name':g['name']} for g in await self.servers()])

    async def channel_list(self,request):
        server=request.query['server']
        await self.valid_server(server)
        return web.json_response([{'id':str(c['id']),'name':c['name']} for c in await self.channels(server) if c.get('type')==1 and not c.get('is_category')])

    async def sync(self,request):
        data=await self.albion.source.get('/guilds/'+OWN_GUILD_ID+'/members',ttl=0)
        self.store.import_members(data)
        from guild_membership import observe_roster
        left=self.store.manual_left()
        data=[m for m in data if m.get('Id') not in left]
        observe_roster(self.mass._store().db,data)
        return web.json_response({'ok':True,'count':len(data)})

    async def member_left(self,request):
        data=await self.payload(request)
        if type(data.get('left')) is not bool:raise ValueError('操作无效。')
        name=self.store.mark_left(str(data.get('id','')),data['left'],str(data.get('operator','')))
        return web.json_response({'ok':True,'name':name})

    async def guard_delegate(self,request,data):
        """改后台委派角色绑定的平台账号＝把后台权限交给另一个人，只有服主能改(2026-12-24)。"""
        member=str(data['id'])
        row=self.albion.db.execute('SELECT kook,COALESCE(discord,\'\') FROM roster WHERE id=? AND id IN (SELECT member FROM dashboard_delegates)',(member,)).fetchone()
        if not row:return
        wanted=(str(data.get('kook','')).strip(),str(data.get('discord','')).strip() if 'discord' in data else row[1])
        if wanted!=(str(row[0] or ''),row[1]) and not await self.access.owner(request):raise ValueError('这个角色有后台权限，只有服主可以改它绑定的账号。')

    async def member(self,request):
        data=await self.payload(request)
        await self.guard_delegate(request,data)
        self.store.update(str(data['id']),str(data.get('kook','')).strip(),str(data.get('note','')),discord=(str(data.get('discord','')).strip() if 'discord' in data else None))
        return web.json_response({'ok':True})

    async def battles(self,request):
        page=int(request.query.get('page','1'))
        minimum=int(request.query.get('minimum','0'))
        if request.query.get('scope')=='archive':
            if page<1 or minimum<0:raise ValueError('筛选参数无效。')
            query=request.query.get('q','').casefold().strip()
            start=float(request.query.get('from','0') or 0)
            end=float(request.query.get('to',str(time.time())) or time.time())
            items=[]
            for payload, in self.albion.db.execute('SELECT data FROM battle_index WHERE started>=? AND started<=? AND players>=?',(start,end,minimum)):
                battle=json.loads(payload)
                haystack=json.dumps(battle,ensure_ascii=False).casefold()
                if query and query not in haystack:
                    snapshot=self.albion.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(str(battle['albionId']),)).fetchone()
                    if not snapshot or query not in snapshot[0].casefold():continue
                items.append(battle)
            key={'recent':'startedAt','players':'totalPlayers','kills':'totalKills','fame':'totalFame'}.get(request.query.get('sort','recent'),'startedAt')
            items.sort(key=lambda b:b.get(key) or ('' if key=='startedAt' else 0),reverse=True)
            if request.query.get('all_ids')=='1':return web.json_response({'ids':[str(b['albionId']) for b in items]})
            return web.json_response({'items':[self.albion.history.decorate(b) for b in items[(page-1)*20:page*20]],'page':page,'has_more':len(items)>page*20,'total':len(items),'scope':'已同步战报库'})
        return web.json_response(await self.albion.history.list_page(page,minimum))

    async def overview(self,request):
        scope=request.query.get('range','30')
        if scope not in ('30','all'):raise ValueError('请选择有效范围。')
        result=self.albion.history.overview(0 if scope=='all' else None)      # all＝库里存下的全部符合标准战报
        result['range']=scope
        result['attendance_reward']=self.albion.attendance.summary()
        return web.json_response(result)

    async def history_sync(self,request):
        data=await self.payload(request)
        days=int(data.get('days',30))
        if not 1<=days<=3650:raise ValueError('请选择有效历史范围。')
        self.albion.history.ensure_sync(force=True,days=days)
        return web.json_response({'ok':True})

    async def history(self,request):
        start=float(request.query.get('from','0') or 0)
        end=float(request.query.get('to',str(time.time())) or time.time())
        minimum=int(request.query.get('minimum','100'))
        if not 0<=start<=end or not 100<=minimum<=5000:raise ValueError('日期或人数范围无效。')
        result=self.albion.history.overview(start,end,minimum)
        result['attendance_reward']=self.albion.attendance.summary()
        return web.json_response(result)

    async def economy(self,request):
        start=float(request.query.get('from','0') or 0)
        end=float(request.query.get('to','0') or 0) or time.time()+1
        if not 0<=start<end<=time.time()+366*86400:raise ValueError('日期范围无效。')
        battles=self.albion.history.overview(start,end,100)
        snap=self.mass._store().state()
        activities=list(snap['data']['activities'].values()) if snap.get('initialized') else []
        return web.json_response(self.store.economy(start,end,battles,activities))

    async def attendance_policy(self,request):
        return web.json_response({'rule':{'total_minimum':100,'guildkit_minimum':20,'coin':100000},
            'automatic':self.albion.attendance.summary(),'historical':self.albion.attendance.historical_audit()})

    async def focus_admin(self,request):
        q=request.query
        return web.json_response(self.members.focus.admin_list(q.get('status','all'),q.get('q','')))

    async def focus_image(self,request):
        got=self.members.focus.image(request.query.get('id',''))
        if not got:return web.Response(status=404,text='截图已失效')
        return web.Response(body=got[1],content_type=got[0],headers={'Cache-Control':'private, max-age=86400'})

    async def focus_void(self,request):
        data=await self.payload(request)
        self.members.focus.void(data.get('id'),str(data.get('operator','')),str(data.get('note','')))
        return web.json_response(self.members.focus.admin_list(str(data.get('status','all')),str(data.get('q',''))))

    async def reward_review(self,request):
        data=await self.payload(request)
        status=self.albion.rewards.review(str(data['id']),data['approve'],str(data['operator']),str(data.get('note','')))
        return web.json_response({'ok':True,'status':status})

    async def duty_review(self,request):
        data=await self.payload(request)
        status=self.albion.duties.review(str(data['id']),data['approve'],str(data['operator']),str(data.get('note','')),self.albion.siphon.config().get('guild'))
        return web.json_response({'ok':True,'status':status})

    async def reward_image(self,request):
        found=self.albion.rewards.image(request.query.get('id',''),int(request.query.get('i','0') or 0))
        if not found:raise web.HTTPNotFound()
        return web.Response(body=found[1],content_type=found[0],headers={'Cache-Control':'private, max-age=3600','Content-Disposition':'inline'})

    async def gear_videos(self,request):
        return web.json_response(self.albion.gear.videos.admin_list(request.query.get('status','pending'),request.query.get('q','')))

    async def gear_video_review(self,request):
        data=await self.payload(request)
        gear=self.albion.gear;vid=str(data.get('id',''))
        row=gear.videos.review(vid,str(data.get('action','')),data.get('operator'),str(data.get('weapon') or ''),str(data.get('grade') or ''),data.get('tags') or [],data.get('comment') or '')
        row['reward']=gear.video_rewards(vid,str(data.get('operator') or '').strip()[:40])      # 送券、按评分档位另发 OC（虹吸库存）
        return web.json_response(row)

    async def gear_video_comments(self,request):
        return web.json_response(dict(rows=self.albion.gear.videos.comments(str(request.query.get('id','')).strip())))

    async def gear_video_comment_delete(self,request):
        data=await self.payload(request);v=self.albion.gear.videos
        vid=v.delete_comment(str(data.get('id','')).strip(),None,str(data.get('operator') or '').strip())
        return web.json_response(dict(rows=v.comments(vid)))

    async def gear_video_rules(self,request):
        data=await self.payload(request)
        return web.json_response(self.albion.gear.videos.save_rules(data.get('rules') or {},data.get('days'),data.get('nums') if isinstance(data.get('nums'),dict) else None,rewards=data.get('rewards') if isinstance(data.get('rewards'),dict) else None,oc_tiers=data.get('oc_tiers') if isinstance(data.get('oc_tiers'),list) else None))

    async def gear_notice(self,request):
        return web.json_response(self.albion.gear.notice.full())

    async def gear_notice_save(self,request):
        data=await self.payload(request);n=self.albion.gear.notice;act=str(data.get('action',''))
        if act=='rules':return web.json_response(n.save_rules(data.get('rules','')))
        if act=='add':return web.json_response(n.add_image(data.get('image',''),data.get('caption','')))
        if act=='edit':return web.json_response(n.edit_image(data.get('id',''),data.get('caption'),data.get('move',0),bool(data.get('delete'))))
        raise web.HTTPBadRequest(text='未知操作')

    async def gear_standard(self,request):
        return web.json_response(self.albion.gear.standard())

    async def gear_standard_save(self,request):
        data=await self.payload(request)
        result=self.albion.gear.set_standard(bool(data.get('enabled')),data.get('caps') or {},str(data.get('operator') or ''))
        return web.json_response({'ok':True,**result,**self.albion.gear.standard()})

    async def reward_summary(self,request):
        q=request.query
        try:week=int(q.get('week','0') or 0)
        except ValueError:week=0
        return web.json_response(self.albion.rewards.admin_summary(week,q.get('month')))

    async def reward_rates(self,request):
        from rewards import KINDS
        return web.json_response({'rates':self.albion.rewards.rates(),'kinds':list(KINDS)})

    async def reward_rates_save(self,request):
        from admin_store import parse_m
        data=await self.payload(request)
        prices={}
        for kind,text in (data.get('rates') or {}).items():
            text=str(text).strip().lower().removesuffix('m').strip()
            prices[str(kind)]=0 if text in ('','0') else parse_m(text)      # 0 或留空 = 关闭
        return web.json_response({'ok':True,'rates':self.albion.rewards.set_rates(prices,str(data.get('operator') or ''))})

    async def mass_attendance(self,request):
        r=self.albion.rewards
        return web.json_response({**r.mass_attendance(),'history':r.mass_attendance_history()})

    async def mass_attendance_save(self,request):
        from admin_store import parse_m
        data=await self.payload(request)
        text=str(data.get('amount','')).strip().lower().removesuffix('m').strip()
        amount=0 if text in ('','0') else parse_m(text)
        r=self.albion.rewards
        table=data.get('table')
        if isinstance(table,dict):      # 档位(单位 m)：岗位、单独点名的装备、报名未到扣款
            m=lambda v:0 if str(v).strip().lower().removesuffix('m').strip() in ('','0') else parse_m(str(v).strip().lower().removesuffix('m').strip())
            r.set_mass_reward_table({k:m(v) for k,v in (table.get('roles') or {}).items()},{str(k):m(v) for k,v in (table.get('weapons') or {}).items() if str(v).strip()!=''},m(table.get('penalty',0.5)),str(data.get('operator') or ''))
        return web.json_response({'ok':True,**r.set_mass_attendance(bool(data.get('enabled')),amount,str(data.get('operator') or '')),'history':r.mass_attendance_history()})

    # ---- 抽奖(管理员)：抽签箱、免费券、公会大奖、发放队列。金额在页面上都是 m，这里换成最小单位 ----
    @staticmethod
    def _m(value):
        from admin_store import parse_m
        text=str(value if value is not None else '').strip().lower().removesuffix('m').strip()
        return 0 if text in ('','0') else parse_m(text)

    async def raffle_state(self,request):
        return web.json_response({**self.albion.raffle.admin_state(),'attendance':self.albion.rewards.mass_attendance()})

    async def raffle_box_save(self,request):
        data=await self.payload(request);raffle=self.albion.raffle
        prizes=[]
        for p in (data.get('prizes') or []):
            if not isinstance(p,dict):continue
            row={**p,'value':self._m(p.get('value_m')),'img':p.get('img') or ''}
            if p.get('kind')=='gear':row.update(lo=self._m(p.get('lo_m')),hi=self._m(p.get('hi_m')))      # 估价档位：只填价值区间，具体装备抽到时才定
            prizes.append(row)
        box=raffle.save_box({**data,'price':self._m(data.get('price_m')),'cap':self._m(data.get('cap_m')),'prizes':prizes},str(data.get('operator') or ''))
        return web.json_response({'ok':True,'id':box})

    async def raffle_box_action(self,request):
        data=await self.payload(request);raffle=self.albion.raffle;box=str(data.get('id',''));action=str(data.get('action',''))
        if action not in ('open','close','delete'):raise ValueError('不认识的操作。')
        {'open':raffle.open_box,'close':raffle.close_box,'delete':raffle.delete_box}[action](box)
        return web.json_response({'ok':True})

    async def raffle_pool(self,request):
        data=await self.payload(request);raffle=self.albion.raffle
        prizes=[]
        for p in (data.get('prizes') or []):
            if not isinstance(p,dict):continue
            row={**p,'weight':int(round(float(p.get('weight_pct') or 0)*100)),'value':self._m(p.get('value_m')),'img':p.get('img') or ''}
            if p.get('kind')=='gear':row.update(lo=self._m(p.get('lo_m')),hi=self._m(p.get('hi_m')))
            prizes.append(row)
        pool=raffle.save_pool({**data,'price':self._m(data.get('price_m')),'week_budget':self._m(data.get('week_budget_m')),'day_budget':self._m(data.get('day_budget_m')),'prizes':prizes},str(data.get('operator') or ''))
        return web.json_response({'ok':True,'id':pool})

    async def raffle_pool_action(self,request):
        data=await self.payload(request)
        self.albion.raffle.pool_action(str(data.get('id','')),str(data.get('action','')))
        return web.json_response({'ok':True})

    async def blindbox_state(self,request):
        return web.json_response(self.albion.blindbox.admin_state())

    async def blindbox_save(self,request):
        data=await self.payload(request)
        cards=[{**c,'value':self._m(c.get('value_m'))} for c in (data.get('cards') or []) if isinstance(c,dict)]
        sid=self.albion.blindbox.save_series({**data,'price':self._m(data.get('price_m')),'cards':cards},str(data.get('operator') or ''))
        return web.json_response({'ok':True,'id':sid})

    async def blindbox_action(self,request):
        data=await self.payload(request);box=self.albion.blindbox;item=str(data.get('id',''));action=str(data.get('action',''))
        if action in ('deliver','undo'):box.deliver(item,action=='deliver',str(data.get('operator') or ''))
        else:box.action(item,action)
        return web.json_response({'ok':True})

    async def blindbox_image(self,request):
        return web.json_response(self.albion.blindbox.image(request.query.get('id','')))

    async def auction_state(self,request):
        return web.json_response(self.albion.auction.admin_state())

    async def auction_create(self,request):
        data=await self.payload(request)
        return web.json_response({'ok':True,'id':self.albion.auction.create({**data,'start_price':self._m(data.get('start_price_m')),'step':self._m(data.get('step_m'))},str(data.get('operator') or ''))})

    async def auction_action(self,request):
        data=await self.payload(request);auction=self.albion.auction;item=str(data.get('id',''));action=str(data.get('action',''))
        if action=='cancel':auction.cancel(item)
        elif action=='images':auction.add_images(item,data.get('images'))
        elif action=='remove-image':auction.remove_image(str(data.get('image','')))
        elif action in ('deliver','undo'):auction.deliver(item,action=='deliver',str(data.get('operator') or ''))
        else:raise ValueError('不认识的操作。')
        return web.json_response({'ok':True})

    async def auction_image(self,request):
        return web.json_response(self.albion.auction.image(request.query.get('id','')))

    async def draws_state(self,request):
        return web.json_response(self.albion.draws.admin_state())

    async def draws_create(self,request):
        """发起一期抽奖：金额在网页上按 m 填，这里换成整数。"""
        data=await self.payload(request);prizes=data.get('prizes')
        if not isinstance(prizes,list) or not all(isinstance(p,dict) for p in prizes):raise ValueError('奖品格式不对，请刷新页面重试。')
        prizes=[{**p,'amount':self._m(p.get('amount_m')) if p.get('kind')=='coin' else 0} for p in prizes]
        return web.json_response({'ok':True,'id':self.albion.draws.create({**data,'prizes':prizes},str(data.get('operator') or ''))})

    async def draws_action(self,request):
        data=await self.payload(request);draws=self.albion.draws;item=str(data.get('id',''));action=str(data.get('action',''));operator=str(data.get('operator') or '')
        if action=='cancel':draws.cancel(item,operator)
        elif action in ('deliver','undo'):draws.deliver(item,str(data.get('member','')),action=='deliver',operator)
        else:raise ValueError('不认识的操作。')
        return web.json_response({'ok':True})

    async def draws_image(self,request):
        return web.json_response(self.albion.draws.image(*(request.query.get('id','')+'.').split('.')[:2]))

    AUCTION_EVERY=20
    async def _auction_loop(self):
        while True:
            try:self.albion.auction.settle_due()
            except asyncio.CancelledError:raise
            except Exception as error:print(f'拍卖结算未完成：{type(error).__name__}',flush=True)
            try:self.albion.draws.settle_due()
            except asyncio.CancelledError:raise
            except Exception as error:print(f'抽奖开奖未完成：{type(error).__name__}',flush=True)
            await asyncio.sleep(self.AUCTION_EVERY)

    async def _auction_start(self,app):
        self._auction_task=asyncio.create_task(self._auction_loop())

    async def _auction_stop(self,app):
        task=getattr(self,'_auction_task',None)
        if task:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def raffle_deliver(self,request):
        data=await self.payload(request)
        self.albion.raffle.deliver(str(data.get('id','')),bool(data.get('done')),str(data.get('operator') or ''))
        return web.json_response({'ok':True})

    async def raffle_settings_save(self,request):
        data=await self.payload(request);rewards=self.albion.rewards;operator=str(data.get('operator') or '')
        if 'mode' in data:rewards.set_attendance_mode(str(data['mode']),operator)
        values={k:data[k] for k in ('potion_claim','big_on','big_name','big_days','big_count','big_ratio','big_min_tier','big_img') if k in data}
        if 'big_value_m' in data:values['big_value']=self._m(data['big_value_m'])
        if 'siphon_value_m' in data:values['siphon_value']=self._m(data['siphon_value_m'])      # 1 点虹吸能量折多少银币
        return web.json_response({'ok':True,'settings':self.albion.raffle.save_settings(values,operator) if values else self.albion.raffle.settings(),'mode':rewards.mass_attendance()['mode']})

    async def raffle_grant(self,request):
        data=await self.payload(request)
        amount=data.get('amount')
        if type(amount) is not int:raise ValueError('券数请填整数。')
        self.albion.raffle.grant(str(data.get('member','')),amount,str(data.get('reason') or ''),str(data.get('operator') or ''))
        return web.json_response({'ok':True})

    async def gear_shot(self,request):
        found=self.albion.gear.shot(request.query.get('id',''))
        if not found:raise web.HTTPNotFound()
        return web.Response(body=found[1],content_type=found[0],headers={'Cache-Control':'private, max-age=3600','Content-Disposition':'inline'})

    async def gear_review(self,request):
        data=await self.payload(request)
        status=self.albion.gear.review(str(data['id']),data['approve'],str(data['operator']),str(data.get('note','')),None)      # 后台列表本来就显示 KOOK 和 Discord 两边的申请，管理员可以处理任意一条
        if status=='approved':self.price_later(str(data['id']))      # 核验立即返回；装备估价放到后台查（要等行情接口好几秒），失败了之后统计时会补
        return web.json_response({'ok':True,'status':status})

    def price_later(self,claim_id):
        async def run():
            try:await self.albion.gear.snapshot(claim_id)
            except Exception:print('补装估价暂未存下，之后统计时会补。',flush=True)
        tasks=self.__dict__.setdefault('_price_tasks',set())
        task=asyncio.get_running_loop().create_task(run());tasks.add(task);task.add_done_callback(tasks.discard)

    async def gear_value(self,request):
        gear=self.albion.gear
        try:await gear.snapshot_missing(40)
        except Exception:pass
        start=float(request.query.get('from','0') or 0);end=request.query.get('to')
        return web.json_response({'rows':gear.value_stats(start,float(end) if end else None)})

    async def repair_boxes(self,request):
        self.albion.boxes.reconcile()
        return web.json_response(self.albion.boxes.view())

    async def repair_box_search(self,request):
        return web.json_response({'candidates':self.albion.boxes.candidates(request.query.get('q',''),8)})

    async def repair_box_text(self,request):
        data=await self.payload(request)
        return web.json_response(self.albion.boxes.set_text(str(data['room']),int(data['slot']),str(data.get('text','')),str(data.get('operator') or '管理员')[:30]))

    async def repair_box_member(self,request):
        data=await self.payload(request)
        result=self.albion.boxes.set_member(str(data['room']),int(data['slot']),str(data['member']),bool(data.get('force')),str(data.get('operator') or '管理员')[:30])
        return web.json_response({'ok':True,**result})

    async def repair_box_notes_clear(self,request):
        await self.payload(request)
        self.albion.boxes.clear_notes()
        return web.json_response({'ok':True})

    async def repair_box_clear(self,request):
        data=await self.payload(request)
        self.albion.boxes.clear(str(data['room']),int(data['slot']),str(data.get('operator') or '管理员')[:30])
        return web.json_response({'ok':True})

    async def gear_move(self,request):
        data=await self.payload(request)
        category=self.albion.gear.set_category(str(data['id']),str(data['category']),str(data['operator']),None)      # 后台列表本来就显示 KOOK 和 Discord 两边的申请，管理员可以处理任意一条
        return web.json_response({'ok':True,'category':category})

    async def gear_complete(self,request):
        data=await self.payload(request)
        only=data.get('ids') if isinstance(data.get('ids'),list) else None      # 后台按死亡日期筛选时只封存当天那几条
        ids=self.albion.gear.complete(str(data['member']),str(data['category']),str(data['operator']),None,only)      # 后台列表本来就显示 KOOK 和 Discord 两边的申请，管理员可以处理任意一条
        return web.json_response({'ok':True,'ids':ids})

    async def gear_names(self,request):
        return web.json_response({'names':self.albion.gear.names(request.query.get('q',''))})      # 搜索框输入时联想 ID

    async def gear_search(self,request):
        rows=self.albion.gear.search(request.query.get('q',''))      # 按游戏 ID 查这个人最近提交的所有补装记录（含已封存、已拒绝）
        return web.json_response({'claims':rows})

    async def gear_prices(self,request):
        rows=self.albion.gear.price_table(standard_only=True)
        return web.json_response({'total':len(rows),'priced':sum(1 for r in rows if r['market']>0),'manual':[r for r in rows if r['manual']]})

    async def gear_price_template(self,request):
        body=self.albion.gear.price_template()      # 用同一个数据库连接，不能放进别的线程
        from urllib.parse import quote
        name=_T('⟦guild⟧装备单价模板-%s.xlsx')%time.strftime('%Y%m%d-%H%M',time.gmtime(time.time()+8*3600))
        return web.Response(body=body,content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(name)})

    async def gear_price_upload(self,request):
        reader=await request.multipart();raw=None
        while True:
            part=await reader.next()
            if part is None:break
            if not part.filename:continue
            if Path(part.filename).suffix.lower()!='.xlsx':raise ValueError('请上传 .xlsx 文件（后台下载的模板）。')
            data=bytearray()
            while True:
                chunk=await part.read_chunk()
                if not chunk:break
                data.extend(chunk)
                if len(data)>10*1024*1024:raise ValueError('文件不能超过10MB。')
            raw=bytes(data);break
        if raw is None:raise ValueError('请选择文件。')
        return web.json_response(self.albion.gear.price_upload(raw))

    async def gear_price_apply(self,request):
        data=await self.payload(request)
        from admin_store import parse_m
        changes=[]
        for c in data.get('changes') or []:
            if not isinstance(c,dict):continue
            m=c.get('price_m')
            changes.append(dict(type=c.get('type'),price=None if m in (None,'',0,'0') else parse_m(m)))
        return web.json_response({'ok':True,**self.albion.gear.set_manual_prices(changes,str(data['operator']))})

    async def gear_compensate(self,request):
        data=await self.payload(request)
        from admin_store import parse_m
        picks=[dict(claim=p.get('claim'),index=p.get('index'),amount=parse_m(p.get('amount_m'))) for p in (data.get('picks') or []) if isinstance(p,dict)]
        result=self.albion.gear.compensate(str(data['member']),str(data['category']),picks,str(data['operator']))
        return web.json_response({'ok':True,**result})

    async def binding_review(self,request):
        data=await self.payload(request)
        status=self.albion.bindings.review(str(data['id']),data['approve'],str(data['operator']),str(data.get('note','')))
        return web.json_response({'ok':True,'status':status})

    async def siphon_state(self,request):return web.json_response(self.albion.siphon.state())

    async def siphon_exempt(self,request):
        data=await self.payload(request)
        async with self.albion.siphon.lock:
            result=self.albion.siphon.set_exempt(data.get('key'),data.get('exempt'),str(request.get('dashboard_user') or '后台管理员'))
        return web.json_response(result)

    async def siphon_ledger(self,request):return web.json_response(self.albion.siphon.ledger(request.query.get('key'),int(request.query.get('page','1'))))

    async def siphon_upload(self,request):
        reader=await request.multipart();files=[]
        while True:
            part=await reader.next()
            if part is None:break
            if not part.filename:continue
            if len(files)>=5:raise ValueError('一次最多5份Excel。')
            name=Path(part.filename).name
            if Path(name).suffix.lower() not in ('.xls','.xlsx'):raise ValueError('只接受.xls和.xlsx文件。')
            data=bytearray()
            while True:
                chunk=await part.read_chunk()
                if not chunk:break
                data.extend(chunk)
                if len(data)>15*1024*1024:raise ValueError('单个文件不能超过15MB。')
            files.append((name,bytes(data)))
        if not files:raise ValueError('请选择Excel文件。')
        from siphon_excel import combine
        rules=self.albion.siphon.rules()
        try:
            parsed=await asyncio.to_thread(combine,files,rules)
            result=self.albion.siphon.stage(parsed,files)
        except ValueError:raise
        except Exception:raise ValueError('Excel读取失败，请确认文件可正常打开且未加密。') from None
        return web.json_response(result)

    async def siphon_file(self,request):
        identifier=request.match_info['hash']
        if not re.fullmatch('[0-9a-f]{64}',identifier):raise web.HTTPNotFound()
        row=self.albion.db.execute('SELECT name,data FROM siphon_files WHERE hash=?',(identifier,)).fetchone()
        if not row:raise web.HTTPNotFound()
        from urllib.parse import quote
        return web.Response(body=row[1],content_type='application/octet-stream',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(row[0])})

    async def siphon_commit(self,request):
        d=await self.payload(request);return web.json_response(self.albion.siphon.commit(str(d['token']),str(d['operator']),d.get('decisions')))

    async def siphon_void(self,request):
        d=await self.payload(request);self.albion.siphon.void(str(d['id']),str(d['operator']),str(d['reason']));return web.json_response({'ok':True})

    async def siphon_adjust(self,request):
        d=await self.payload(request);identifier=self.albion.siphon.adjust(str(d['name']),d['amount'],str(d['reason']),str(d['operator']),str(d['request_id']));return web.json_response({'ok':True,'id':identifier})

    async def siphon_configure(self,request):
        d=await self.payload(request)
        if d.get('enabled'):
            await self.valid_server(str(d['guild']))
            if str(d.get('channel')) not in {str(c['id']) for c in await self.channels(str(d['guild'])) if c.get('type')==1}:raise ValueError('请选择本服务器的文字频道。')
        self.albion.siphon.configure(d);return web.json_response({'ok':True})

    async def siphon_notify(self,request):
        d=await self.payload(request);self.albion.siphon.notify(str(d['request_id']));return web.json_response({'ok':True})

    async def gear_clear(self,request):
        data=await self.payload(request)
        from admin_store import parse_m
        self.albion.rewards.clear(str(data['member']),parse_m(data['amount_m']),str(data['reason']),str(data['operator']),str(data['request_id']))
        return web.json_response({'ok':True})

    async def profiles(self,request):
        data=await self.payload(request)
        action=data.get('action')
        if action=='create':return web.json_response({'ok':True,'team':self.store.create_team(str(data['captain']),str(data.get('title') or ''))})
        elif action=='rename':self.store.rename_team(str(data.get('team','')),str(data.get('title') or ''))
        elif action=='captain':self.store.set_team_captain(str(data.get('team','')),str(data.get('captain','')))
        elif action=='assign':self.store.assign_team(data.get('members'),str(data.get('team','')))
        elif action=='delete':self.store.dissolve_team(str(data['team']))
        else:raise ValueError('小队操作无效。')
        return web.json_response({'ok':True})

    async def battle(self,request):
        bid=request.match_info['bid']
        if not re.fullmatch(r'\d{1,18}',bid):
            raise ValueError('战斗编号无效。')
        server=request.query.get('server','')
        if server:
            await self.valid_server(server)
        data=await self.albion.squads.snapshot(bid)
        players=own_players(data)
        assignments=self.albion.squads.assignments(server,bid,players)
        result=[]
        for key,p in players.items():
            captain=assignments.get(key)
            result.append({'name':p['name'],'key':key,'captain':captain,'team':self.albion.squads.captain_name(captain,players) if captain else '',
                'role':ROLES.get(p.get('role'),'未知'),'weapon':(p.get('weapon') or {}).get('name','未知'),
                'kills':p['kills'],'deaths':p['deaths'],'fame':p['killFame'],'ip':p.get('ip'),'damage':p.get('damage'),'heal':p.get('heal'),'kd':kd(p['kills'],p['deaths'])})
        from zvz_policy import evaluate
        _,qualified,reason=evaluate(data)
        return web.json_response({'id':bid,'zvz_qualified':qualified,'zvz_reason':reason,'start':data.get('startedAt'),'end':data.get('finishedAt'),'total_players':data.get('totalPlayers'),
            'total_kills':data.get('totalKills'),'total_fame':data.get('totalFame'),'guilds':data.get('guilds',[]),'alliances':data.get('alliances',[]),
            'all_players':data.get('players',[]),'members':result,'archived':self.albion.archive.frozen(bid),'source':'本地保存战报'})

    async def kills(self,request):
        bid=request.match_info['bid']
        if not re.fullmatch(r'\d{1,18}',bid):raise ValueError('战斗编号无效。')
        data=await self.albion.archive.kills(bid)
        return web.json_response(data)

    async def event(self,request):
        eid=request.match_info['eid']
        if not re.fullmatch(r'\d{1,18}',eid):raise ValueError('事件编号无效。')
        data=await self.albion.source.get('/events/'+eid,ttl=300)
        return web.json_response(data)

    async def team(self,request):
        data=await self.payload(request)
        server=str(data['server'])
        await self.valid_server(server)
        if data.get('rebuild'):
            bid=str(data['battle'])
            players=own_players(await self.albion.squads.snapshot(bid))
            self.albion.squads.assignments(server,bid,players,rebuild=True)
            self.albion.archive.capture(await self.albion.squads.snapshot(bid),force_groups=True,server=server)
            return web.json_response({'ok':True})
        if data.get('remove'):
            with self.albion.db:
                self.albion.db.execute('DELETE FROM squads WHERE server=? AND battle=? AND captain=?',(server,str(data['battle']),str(data['captain']).casefold()))
        else:
            if not isinstance(data.get('members'),list):
                raise ValueError('请选择小队成员。')
            await self.albion.squads.set_team(server,str(data['battle']),str(data['captain']),data['members'])
        bid=str(data['battle'])
        snapshot=await self.albion.squads.snapshot(bid)
        self.albion.archive.capture(snapshot,force_groups=True,server=server)
        return web.json_response({'ok':True})

    async def journal(self,request):
        data=await self.payload(request)
        if 'amount_m' in data:
            from admin_store import parse_m
            direction=int(data.get('direction',1))
            if direction not in (-1,1):raise ValueError('记账方向无效。')
            data['amount']=parse_m(data['amount_m'])*direction
            data['kind']='coin'
        identifier=self.store.entry(str(data['member']),str(data['kind']),data['amount'],str(data['reason']),str(data['operator']),str(data['request_id']))
        return web.json_response({'ok':True,'id':identifier})

    async def coin_batch(self,request):
        from admin_store import parse_m
        data=await self.payload(request)
        result=self.store.grant_batch(data.get('members'),str(data.get('mode','')),parse_m(data.get('amount_m','')),str(data.get('reason','')),str(data.get('operator','')),str(data.get('request_id','')))
        return web.json_response({'ok':True,**result})

    async def coin_batch_reverse(self,request):
        data=await self.payload(request)
        return web.json_response({'ok':True,**self.store.reverse_batch(str(data.get('id','')),str(data.get('operator','')))})

    async def reverse(self,request):
        data=await self.payload(request)
        self.store.reverse(str(data['id']),str(data['operator']))
        return web.json_response({'ok':True})

    async def push(self,request):
        data=await self.payload(request)
        server,channel=str(data['server']),str(data['channel'])
        await self.valid_server(server)
        if channel not in {str(c['id']) for c in await self.channels(server) if c.get('type')==1}:
            raise ValueError('目标频道不属于所选服务器。')
        bid=str(data['battle'])
        snapshot=await self.albion.squads.snapshot(bid)
        await self.albion.post(channel,self.albion.squads.report(server,bid,snapshot,1))
        return web.json_response({'ok':True})

    async def subscription(self,request):
        data=await self.payload(request)
        server,channel=str(data['server']),str(data.get('channel',''))
        await self.valid_server(server)
        async with self.albion.lock:
            if data.get('enabled'):
                if channel not in {str(c['id']) for c in await self.channels(server) if c.get('type')==1}:
                    raise ValueError('请选择有效文字频道。')
                baseline=await self.albion.source.battles(OWN_GUILD_ID)
                with self.albion.db:
                    self.albion.db.execute('DELETE FROM delivered WHERE server=?',(server,))
                    self.albion.db.executemany('INSERT OR IGNORE INTO delivered VALUES(?,?)',[(server,str(b['id'])) for b in baseline])
                    self.albion.db.execute('INSERT OR REPLACE INTO subscriptions VALUES(?,?,?,?,?)',(server,channel,OWN_GUILD_ID,_T('⟦game⟧'),time.time()))
            else:
                with self.albion.db:
                    self.albion.db.execute('DELETE FROM subscriptions WHERE server=?',(server,))
        return web.json_response({'ok':True})

    # 补装估价缺价的，后台定时补查(行情接口会限流，每次只查一小批)
    PRICE_EVERY=600

    async def _price_loop(self):
        await asyncio.sleep(60)
        while True:
            try:
                filled=await self.albion.gear.reprice(15)
                if filled:print(f'补装估价补查：补上 {filled} 件。',flush=True)
            except asyncio.CancelledError:raise
            except Exception as error:print(f'补装估价补查未完成：{type(error).__name__}',flush=True)
            await asyncio.sleep(self.PRICE_EVERY)

    async def _price_start(self,app):
        self._price_task=asyncio.create_task(self._price_loop())

    async def _price_stop(self,app):
        task=getattr(self,'_price_task',None)
        if task:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    # 关注公会概览提前刷好，成员打开页面不用现等官方接口
    WATCH_EVERY=300

    async def _watch_loop(self):
        await asyncio.sleep(30)
        while True:
            try:await self.watch().warm(self.albion.source)
            except asyncio.CancelledError:raise
            except Exception as error:print(f'关注公会概览预热未完成：{type(error).__name__}',flush=True)
            await asyncio.sleep(self.WATCH_EVERY)

    async def _watch_start(self,app):
        self._watch_task=asyncio.create_task(self._watch_loop())

    async def _watch_stop(self,app):
        task=getattr(self,'_watch_task',None)
        if task:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    def application(self):
        app=web.Application(middlewares=[self.guard],client_max_size=80*1024*1024)
        app.add_routes([web.post('/api/admin-login',self.access.password_login),web.post('/api/admin-activate',self.access.activate),
            web.get('/api/admin-auth',self.access.auth_status),web.post('/api/admin-manage',self.access.auth_manage),
            web.post('/api/admin-password',self.access.set_password),web.post('/api/admin-logout',self.access.logout)])
        app.on_startup.append(self._voice_start);app.on_cleanup.append(self._voice_stop);app.on_startup.append(self._price_start);app.on_startup.append(self._auction_start);app.on_cleanup.append(self._auction_stop);app.on_cleanup.append(self._price_stop);app.on_startup.append(self._watch_start);app.on_cleanup.append(self._watch_stop)
        app.add_routes(self.members.routes())
        app.add_routes([web.get('/',self.index),web.get('/assets/{name}',self.asset),web.get('/ocr/{name}',self.ocr_file),web.get('/{name:style\\.css|war\\.css|merge\\.js|app\\.js|mass\\.js|mass\\.css|watch\\.js|voice\\.js|theme\\.js|theme\\.css|i18n\\.js|i18n-en\\.js}',self.asset),web.get('/api/state',self.state),
            web.get('/api/mass',self.mass_overview),web.get('/api/mass/activity',self.mass_activity),web.get('/api/mass/template',self.mass_template),web.get('/api/mass/catalog',self.mass_catalog),web.get('/api/mass/suggest',self.mass_suggest),web.get('/api/mass/member-info',self.mass_member_info),web.get('/api/mass/presence',self.mass_presence),web.get('/api/mass/settle-preview',self.mass_settle_preview),
            web.post('/api/mass/publish',self.mass_publish),web.post('/api/mass/update',self.mass_update),web.post('/api/mass/delete',self.mass_delete),web.post('/api/mass/member',self.mass_member),web.post('/api/mass/joined',self.mass_joined),web.post('/api/mass/row-tag',self.mass_row_tag),web.post('/api/mass/late-clear',self.mass_late_clear),web.post('/api/mass/bench',self.mass_bench),web.post('/api/mass/pool',self.mass_pool),web.post('/api/mass/add-slot',self.mass_add_slot),web.post('/api/mass/move',self.mass_move),web.post('/api/mass/swap',self.mass_swap),web.post('/api/mass/commander',self.mass_commander),web.post('/api/mass/bomb',self.mass_bomb),web.post('/api/mass/commander-clear',self.mass_commander_clear),web.post('/api/mass/done',self.mass_done),web.get('/api/watch',self.watch_list),web.get('/api/killcards',self.killcards_state),web.get('/api/killcards/search',self.killcards_search),web.post('/api/killcards/notable',self.killcards_notable_add),web.post('/api/killcards/notable/remove',self.killcards_notable_remove),web.get('/api/limited',self.limited_state),web.get('/api/limited/detail',self.limited_detail),web.post('/api/limited/issue',self.limited_issue),web.get('/api/limited/kills',self.limited_kills),web.get('/api/limited/items',self.limited_items),web.post('/api/limited/update',self.limited_update),web.post('/api/limited/revoke',self.limited_revoke),web.get('/api/limited/freeloot',self.freeloot_state),web.post('/api/limited/freeloot/grant',self.freeloot_grant),web.post('/api/limited/freeloot/decide',self.freeloot_decide),web.post('/api/limited/freeloot/reset',self.freeloot_reset),web.post('/api/limited/freeloot/use',self.freeloot_use),web.get('/api/cardpacks',self.cardpacks_state),web.get('/api/cardpacks/ledger',self.cardpacks_ledger),web.get('/api/cardpacks/ledger.csv',self.cardpacks_ledger_csv),web.post('/api/cardpacks/settings',self.cardpacks_settings),web.post('/api/cardpacks/tickets',self.cardpacks_tickets),web.post('/api/cardpacks/idcard',self.cardpacks_idcard),web.post('/api/cardpacks/release',self.cardpacks_release),web.get('/api/watch/search',self.watch_search),web.post('/api/watch/add',self.watch_add),web.post('/api/watch/min',self.watch_min),web.post('/api/watch/remove',self.watch_remove),web.get('/api/watch/battle',self.watch_battle),web.post('/api/watch/roles',self.watch_roles),web.post('/api/watch/merge',self.watch_merge),web.get('/api/voice',self.voice_overview),web.get('/api/voice/session',self.voice_session),web.post('/api/voice/create',self.voice_create),web.post('/api/voice/stop',self.voice_stop),web.post('/api/voice/delete',self.voice_delete),web.post('/api/voice/settings',self.voice_settings),web.get('/api/voice/export',self.voice_export),web.post('/api/mass/equipment',self.mass_equipment),web.get('/api/mass/seals',self.mass_seals),web.post('/api/mass/seal',self.mass_seal),web.post('/api/mass/unseal',self.mass_unseal),web.post('/api/mass/template-save',self.mass_template_save),web.post('/api/mass/template-delete',self.mass_template_delete),
            web.get('/api/overview',self.overview),web.post('/api/history-sync',self.history_sync),web.post('/api/profiles',self.profiles),
            web.get('/api/draws',self.draws_state),web.get('/api/draws-image',self.draws_image),web.post('/api/draws-create',self.draws_create),web.post('/api/draws-action',self.draws_action),web.get('/api/history',self.history),web.get('/api/economy',self.economy),web.get('/api/gear-shot',self.gear_shot),web.get('/api/focus-donations',self.focus_admin),web.get('/api/reward-summary',self.reward_summary),web.get('/api/focus-image',self.focus_image),web.post('/api/focus-void',self.focus_void),web.get('/api/mass-attendance',self.mass_attendance),web.post('/api/mass-attendance',self.mass_attendance_save),web.get('/api/raffle',self.raffle_state),web.post('/api/raffle-box',self.raffle_box_save),web.post('/api/raffle-box-action',self.raffle_box_action),web.post('/api/raffle-pool',self.raffle_pool),web.get('/api/auction',self.auction_state),web.get('/api/auction-image',self.auction_image),web.post('/api/auction-create',self.auction_create),web.post('/api/auction-action',self.auction_action),web.post('/api/raffle-pool-action',self.raffle_pool_action),web.post('/api/raffle-deliver',self.raffle_deliver),web.post('/api/raffle-settings',self.raffle_settings_save),web.post('/api/raffle-grant',self.raffle_grant),web.get('/api/reward-rates',self.reward_rates),web.post('/api/reward-rates',self.reward_rates_save),web.get('/api/gear-standard',self.gear_standard),web.get('/api/gear-videos',self.gear_videos),web.post('/api/gear-video-review',self.gear_video_review),web.get('/api/gear-video-comments',self.gear_video_comments),web.post('/api/gear-video-comment-delete',self.gear_video_comment_delete),web.post('/api/gear-video-rules',self.gear_video_rules),web.get('/api/gear-notice',self.gear_notice),web.post('/api/gear-notice',self.gear_notice_save),web.post('/api/gear-standard',self.gear_standard_save),web.get('/api/reward-image',self.reward_image),web.get('/api/gear-value',self.gear_value),web.get('/api/attendance-policy',self.attendance_policy),web.post('/api/reward-review',self.reward_review),web.post('/api/duty-review',self.duty_review),web.post('/api/gear-review',self.gear_review),web.post('/api/gear-complete',self.gear_complete),web.post('/api/gear-compensate',self.gear_compensate),web.get('/api/gear-prices',self.gear_prices),web.get('/api/gear-search',self.gear_search),web.get('/api/gear-names',self.gear_names),web.get('/api/gear-price-template',self.gear_price_template),web.post('/api/gear-price-upload',self.gear_price_upload),web.post('/api/gear-price-apply',self.gear_price_apply),web.post('/api/gear-move',self.gear_move),web.get('/api/repair-boxes',self.repair_boxes),web.get('/api/repair-box-search',self.repair_box_search),web.post('/api/repair-box-text',self.repair_box_text),web.post('/api/repair-box-member',self.repair_box_member),web.post('/api/repair-box-clear',self.repair_box_clear),web.post('/api/repair-box-notes-clear',self.repair_box_notes_clear),web.post('/api/gear-clear',self.gear_clear),
            web.post('/api/binding-review',self.binding_review),
            web.get('/api/siphon-file/{hash}',self.siphon_file),
            web.get('/api/siphon',self.siphon_state),web.get('/api/siphon-ledger',self.siphon_ledger),web.post('/api/siphon-upload',self.siphon_upload),web.post('/api/siphon-commit',self.siphon_commit),web.post('/api/siphon-void',self.siphon_void),web.post('/api/siphon-adjust',self.siphon_adjust),web.post('/api/siphon-exempt',self.siphon_exempt),web.post('/api/siphon-config',self.siphon_configure),web.post('/api/siphon-notify',self.siphon_notify),
            web.get('/api/kills/{bid}',self.kills),web.get('/api/event/{eid}',self.event),
            web.get('/api/servers',self.server_list),web.get('/api/channels',self.channel_list),web.post('/api/sync',self.sync),
            web.post('/api/member',self.member),web.post('/api/member-left',self.member_left),web.get('/api/battles',self.battles),web.get('/api/battle/{bid}',self.battle),
            web.post('/api/team',self.team),web.post('/api/journal',self.journal),web.post('/api/reverse',self.reverse),web.post('/api/coin-batch',self.coin_batch),web.post('/api/coin-batch-reverse',self.coin_batch_reverse),
            web.post('/api/push',self.push),web.post('/api/subscription',self.subscription)])
        return app

    async def start(self):
        app=self.application()
        self.runner=web.AppRunner(app,access_log=None)
        await self.runner.setup()
        await web.TCPSite(self.runner,'127.0.0.1',self.port).start()
        entry=brand.data('打开公会后台.url')
        entry.write_text('[InternetShortcut]\nURL=http://127.0.0.1:'+str(self.port)+'/?key='+self.token+'\n',encoding='utf-8')
        print('公会后台已启动：双击 data 文件夹里的“打开公会后台.url”。仅本机可访问。',flush=True)

    async def close(self):
        self.mass.close()
        if self.runner:
            await self.runner.cleanup()
            self.runner=None
        self.login_tickets.clear()
        self.access.clear()
