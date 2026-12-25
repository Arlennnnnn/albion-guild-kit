"""分页战报库及近30天100人战斗参战记录；完整度与统计分别呈现。"""
import brand
from brand import T as _T
import asyncio
import json
import time
from albion import timestamp, AlbionError
from squads import own_players, OWN_GUILD_ID


def belongs(data):
    guilds=data.get('guilds') or []
    return any(str(g.get('albionId',''))==OWN_GUILD_ID or str(g.get('name','')).casefold()==_T('⟦game⟧').casefold() for g in guilds)


class WarHistory:
    def __init__(self,parent):
        self.parent=parent
        self.db=parent.db
        self.source=parent.source
        self.db.execute('CREATE TABLE IF NOT EXISTS battle_index (id TEXT PRIMARY KEY,started REAL,players INTEGER,data TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS history_meta (key TEXT PRIMARY KEY,data TEXT)')
        self.db.commit()
        self.task=None
        self.status={'running':False,'pages':0,'loaded':0,'errors':0,'complete':False,'last_sync':None}
        row=self.db.execute('SELECT data FROM history_meta WHERE key="sync30"').fetchone()
        if row:
            self.status.update(json.loads(row[0]))
            self.status['running']=False

    def save_status(self):
        with self.db:self.db.execute('INSERT OR REPLACE INTO history_meta VALUES(?,?)',('sync30',json.dumps(self.status)))

    def ensure_sync(self,force=False,days=30):
        if self.task and not self.task.done():return
        if not force and self.status.get('last_sync') and time.time()-self.status['last_sync']<3600:return
        self.status['running']=True
        self.status['message']='开始读取30天历史记录'
        self.task=asyncio.create_task(self.sync30(days))

    def ensure_latest(self):
        if self.task and not self.task.done():return
        self.task=asyncio.create_task(self.sync_latest())

    async def sync_latest(self):
        """按持久化游标增量发现，仅刷新24小时补全窗口内的详情。"""
        row=self.db.execute('SELECT data FROM history_meta WHERE key=?',('latest-cursor',)).fetchone()
        cursor=float(json.loads(row[0])) if row else self.db.execute('SELECT COALESCE(MAX(started),?) FROM battle_index',(time.time()-86400,)).fetchone()[0]
        cutoff=max(0,cursor-86400);newest=cursor;complete=False
        self.status.update(running=True,mode='latest',pages=0,loaded=0,errors=0,complete=False,message='检查新增战报')
        self.save_status()
        try:
            seen=set();targets=set()
            for page in range(1,101):
                batch=await self.source.get('/bb/battles',{'search':_T('⟦game⟧'),'minPlayers':99,'page':page},ttl=60)
                if not isinstance(batch,list):raise AlbionError('最新战报列表格式异常。')
                signature=tuple(str(b.get('albionId')) for b in batch)
                if signature and signature in seen:raise AlbionError('最新战报列表重复返回，稍后重试。')
                seen.add(signature);reached=False
                for battle in batch:
                    started=timestamp(battle.get('startedAt'))
                    if not started:raise AlbionError('最新战报缺少时间。')
                    if started<cutoff:reached=True;continue
                    if not belongs(battle):continue
                    newest=max(newest,started);self.index(battle)
                    if battle.get('totalPlayers',0)>=100:targets.add(str(battle['albionId']))
                self.status['pages']=page
                if reached or len(batch)<20:complete=True;break
            # 首次补齐缺失详情；已保存且归档的详情不重复请求。
            targets.update(bid for bid, in self.db.execute('SELECT i.id FROM battle_index i LEFT JOIN squad_snapshots s ON s.battle=i.id WHERE s.battle IS NULL AND i.players>=100 ORDER BY i.started DESC LIMIT 20'))
            archive=getattr(self.parent,'archive',None)
            if archive:
                targets.update(bid for bid, in self.db.execute('SELECT battle FROM battle_archives WHERE frozen=0'))
                targets={bid for bid in targets if not archive.frozen(bid)}
            self.status['total']=len(targets)
            self.status['message']='保存新增战报及补全近期记录'
            for bid in sorted(targets):
                try:
                    await self.parent.squads.snapshot(bid,refresh=True)
                    self.status['loaded']+=1
                except asyncio.CancelledError:raise
                except Exception:self.status['errors']+=1
                self.save_status()
            if complete:
                with self.db:self.db.execute('INSERT OR REPLACE INTO history_meta VALUES(?,?)',('latest-cursor',json.dumps(newest)))
            self.status['complete']=complete and not self.status['errors']
            self.status['message']='新增战报已保存，历史归档从本机读取' if self.status['complete'] else '部分新增记录待补齐，下轮继续'
        except asyncio.CancelledError:raise
        except Exception as error:
            self.status['message']=str(error) if isinstance(error,AlbionError) else '增量检查暂缓，已保存历史仍可查看'
        finally:
            self.status['running']=False;self.status['last_sync']=time.time();self.save_status()
        archive=getattr(self.parent,'archive',None)
        if archive and hasattr(archive,'fill_pending'):      # 战报先保存可看，装备随后慢慢补
            try:await archive.fill_pending()
            except asyncio.CancelledError:raise
            except Exception as error:print(f'战报装备补充未完成：{type(error).__name__}',flush=True)

    def decorate(self,battle):
        result=json.loads(json.dumps(battle))
        row=self.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(str(battle['albionId']),)).fetchone()
        if row:
            details=json.loads(row[0])
            byname={g.get('name','').casefold():g for g in details.get('guilds',[])}
            result['guilds']=[dict(g,**byname.get(g.get('name','').casefold(),{})) for g in result.get('guilds',[])]
        return result

    def index(self,battle):
        bid=str(battle.get('albionId',''))
        archive=getattr(self.parent,'archive',None)
        if archive and archive.frozen(bid) and self.db.execute('SELECT 1 FROM battle_index WHERE id=?',(bid,)).fetchone():return
        started=timestamp(battle.get('startedAt'))
        players=battle.get('totalPlayers')
        if not bid.isdecimal() or not started or type(players) is not int:
            raise AlbionError('战报索引缺少编号、时间或参战人数。')
        brief={key:value for key,value in battle.items() if key!='players'}
        with self.db:self.db.execute('INSERT OR REPLACE INTO battle_index VALUES(?,?,?,?)',(bid,started,players,json.dumps(brief,ensure_ascii=False)))

    async def list_page(self,page=1,minimum=0,search=''):
        if not 1<=page<=1000 or not 0<=minimum<=5000:
            raise ValueError('页码或人数筛选无效。')
        data=await self.source.get('/bb/battles',{'search':_T('⟦game⟧'),'minPlayers':max(0,minimum-1),'page':page},ttl=60)
        if not isinstance(data,list):raise AlbionError('战报列表格式异常。')
        items=[]
        for battle in data:
            if belongs(battle):
                self.index(battle)
                if battle.get('totalPlayers',0)>=minimum:items.append(self.decorate(battle))
        return {'items':items,'page':page,'has_more':len(data)>=20,'returned':len(data)}

    async def sync30(self,days=30):
        if type(days) is not int or not 1<=days<=3650:raise ValueError('同步范围需为1～3650天。')
        cutoff=time.time()-days*86400
        self.status={'running':True,'mode':'history','pages':0,'loaded':0,'errors':0,'complete':False,'last_sync':None,'window_start':cutoff,'message':'手动补齐历史战报列表'}
        self.save_status()
        try:
            try:
                roster=await self.source.get('/guilds/'+OWN_GUILD_ID+'/members',ttl=300)
                if not roster:raise ValueError('当前成员名单为空')
                self.parent.accounts.import_members(roster)
                self.status['roster_synced']=True
            except Exception:
                self.status['roster_error']=True
            seen_pages=set()
            targets=set()
            for page in range(1,101):
                batch=await self.source.get('/bb/battles',{'search':_T('⟦game⟧'),'minPlayers':99,'page':page},ttl=60)
                if not isinstance(batch,list):raise AlbionError('历史列表格式异常。')
                signature=tuple(str(b.get('albionId')) for b in batch)
                if signature and signature in seen_pages:raise AlbionError('接口重复返回同一页，尚未确认完整历史。')
                seen_pages.add(signature)
                reached=False
                for battle in batch:
                    started=timestamp(battle.get('startedAt'))
                    if not started:raise AlbionError('历史记录缺少时间。')
                    if started<cutoff:reached=True
                    if belongs(battle):
                        self.index(battle)
                        if started>=cutoff and battle.get('totalPlayers',0)>=100:targets.add(str(battle['albionId']))
                self.status['pages']=page
                self.status['total']=len(targets)
                self.save_status()
                if reached or len(batch)<20:
                    self.status['complete']=True
                    break
                await asyncio.sleep(.15)
            self.status['message']='补齐成员战报详情'
            for bid in sorted(targets):
                try:
                    await self.parent.squads.snapshot(bid)
                    self.status['loaded']+=1
                except Exception:
                    self.status['errors']+=1
                self.save_status()
                await asyncio.sleep(.05)
            if self.status['errors']:
                self.status['complete']=False
                self.status['message']='部分详情暂未取到，可重试补齐'
            elif self.status['complete']:
                self.status['message']='30天历史同步完成（以数据源可返回记录为准）'
            else:self.status['message']='已达到分页上限，历史覆盖不完整'
        except asyncio.CancelledError:
            self.status['message']='同步已中断，下次可继续补齐'
            raise
        except Exception as error:
            self.status['complete']=False
            self.status['message']=str(error) if isinstance(error,AlbionError) else '数据源暂不可用，请稍后重试'
        finally:
            self.status['running']=False
            self.status['last_sync']=time.time()
            self.save_status()

    def overview(self,start=None,end=None,minimum=100):
        cutoff=time.time()-30*86400 if start is None else start
        end=time.time() if end is None else end
        indexed=self.db.execute('SELECT id,data FROM battle_index WHERE started>=? AND started<=? AND players>=? ORDER BY started DESC',(cutoff,end,minimum)).fetchall()
        members={m['name'].casefold():dict(name=m['name'],id=m['id'],active=m['active'],team=m.get('team',''),attendance=0,kills=0,deaths=0,fame=0,last=None) for m in self.parent.accounts.roster()}
        included=0
        excluded=0;missing=0;valid_battles=[]
        trend={}
        bombs={};history_teams={}
        for bid,index_json in indexed:
            row=self.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(bid,)).fetchone()
            if not row:missing+=1;continue
            try:
                data=json.loads(row[0])
                from zvz_policy import evaluate
                own,valid,reason=evaluate(data,minimum)
                if not valid:excluded+=1;continue
            except (ValueError,AlbionError):missing+=1;continue
            included+=1
            brief=json.loads(index_json);brief.pop('players',None);valid_battles.append(brief)
            moment=timestamp(data.get('startedAt'))
            from datetime import datetime,timezone,timedelta
            day=datetime.fromtimestamp(moment,timezone(timedelta(hours=8))).strftime('%Y-%m-%d')
            line=trend.setdefault(day,{'day':day,'battles':0,'kills':0,'deaths':0})
            line['battles']+=1
            archive=getattr(self.parent,'archive',None)
            saved_groups=archive.groups(bid) if archive else {}
            for key,p in own.items():
                r=members.setdefault(key,dict(name=p['name'],id='',active=False,team='',attendance=0,kills=0,deaths=0,fame=0,last=None))
                r['attendance']+=1;r['kills']+=p['kills'];r['deaths']+=p['deaths'];r['fame']+=p['killFame']
                r['last']=max(r['last'] or 0,moment)
                line['kills']+=p['kills'];line['deaths']+=p['deaths']
                team=saved_groups.get(key)
                history_teams.setdefault(key,set()).add(team['name'] if team else '主团')
                if team:
                    b=bombs.setdefault(team['id'],dict(id=team['id'],name=team['name'],kills=0,deaths=0,attendance=0,people=set()))
                    b['kills']+=p['kills'];b['deaths']+=p['deaths'];b['attendance']+=1;b['people'].add(key)
        rows=sorted(members.values(),key=lambda r:(-r['attendance'],-r['kills'],r['name'].casefold()))
        for r in rows:
            r['rate']=round(r['attendance']/included*100,1) if included else None
            r['history_teams']=sorted(history_teams.get(r['name'].casefold(),set()))
        for b in bombs.values():b['people']=len(b['people'])
        return {'members':rows,'qualifying':len(indexed),'included':included,'excluded':excluded,'missing':missing,'trend':sorted(trend.values(),key=lambda r:r['day']),
            'battles':valid_battles,'bomb_teams':list(bombs.values()),'status':self.status,'window_start':cutoff,'minimum':minimum,'guildkit_minimum':20,'kills':sum(r['kills'] for r in rows),'deaths':sum(r['deaths'] for r in rows)}

    async def close(self):
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
