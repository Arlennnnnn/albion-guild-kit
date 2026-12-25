"""已保存战报归档：24小时补全窗口，历史分组与击杀明细独立持久化。"""
import asyncio
import json
import re
import time
from collections import Counter
from albion import timestamp,AlbionError
from squads import own_players

FINALIZE_AFTER=86400
# 备用的官方战报不带装备：从这场战斗的官方击杀事件里补(击杀者、死者、助攻、同队成员各自带当时的装备)
EVENT_PAGE=51
EVENT_MAX_PAGES=40
EVENT_GAP=5                    # 两页之间歇一下，别占满官方接口，也别触发限流
FILL_DAYS=14                   # 只补最近这么多天的战斗
FILL_PER_ROUND=3
EVENT_RETRY=2                  # 单页读取失败时再试几次(官方接口偶尔超时/5xx)


def weapon_info(item):
    kind=str((item or {}).get('Type') or '')
    if not kind:return None
    return dict(name=re.sub(r'^T\d+_','',kind.split('@',1)[0]),type=kind,quality=int((item or {}).get('Quality') or 0))


def carry_equipment(saved,fresh):
    """把已经从事件里补到的武器/职责/装等带到新读到的官方数据上(按角色名对应)。"""
    old={str(p.get('name','')).casefold():p for p in saved.get('players',[])}
    for p in fresh.get('players',[]):
        before=old.get(str(p.get('name','')).casefold())
        if before and before.get('weapon') and not p.get('weapon'):
            for key in ('weapon','role','ip'):
                if before.get(key):p[key]=before[key]
    for key in ('events_filled','events_tried'):
        if key in saved:fresh[key]=saved[key]
    return fresh


class BattleArchive:
    def __init__(self,engine):
        self.e=engine;self.db=engine.db
        self.db.execute('CREATE TABLE IF NOT EXISTS battle_archives (battle TEXT PRIMARY KEY,frozen INTEGER,groups_data TEXT,saved REAL,refreshed REAL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS battle_kill_cache (battle TEXT PRIMARY KEY,data TEXT,updated REAL)')
        self.db.commit()
        # 迁移已保存记录，不联网；旧战报按现有已保存分组归档。
        for bid,raw in self.db.execute('SELECT battle,data FROM squad_snapshots WHERE battle NOT IN (SELECT battle FROM battle_archives)').fetchall():
            try:
                data=json.loads(raw);self.capture(data,refreshed=0)
                if not self.db.execute('SELECT 1 FROM battle_index WHERE id=?',(str(bid),)).fetchone():self.e.history.index(data)
            except (ValueError,KeyError,AlbionError):pass

    def frozen(self,bid):
        row=self.db.execute('SELECT frozen FROM battle_archives WHERE battle=?',(str(bid),)).fetchone()
        return bool(row and row[0])

    def groups(self,bid):
        row=self.db.execute('SELECT groups_data FROM battle_archives WHERE battle=?',(str(bid),)).fetchone()
        return json.loads(row[0]) if row else {}

    def capture(self,data,refreshed=None,force_groups=False,server=None):
        bid=str(data['albionId']);players=own_players(data);now=time.time()
        old=self.db.execute('SELECT frozen,groups_data,saved FROM battle_archives WHERE battle=?',(bid,)).fetchone()
        if old and old[0] and not force_groups:return
        server=server or self.e.siphon.config().get('guild','')
        assignments=self.e.squads.assignments(server,bid,players)
        roster={name.casefold():(member,name) for member,name in self.db.execute('SELECT id,name FROM roster')}
        profiles={name.casefold():captain.casefold() for name,captain in self.db.execute('SELECT r.name,c.name FROM bomb_members m JOIN roster r ON r.id=m.member JOIN bomb_teams t ON t.id=m.team JOIN roster c ON c.id=t.captain')}
        previous=json.loads(old[1]) if old and not force_groups else {}
        groups={}
        for key in players:
            if key in previous:
                groups[key]=previous[key];continue
            captain=assignments.get(key)
            if not captain and old and key not in previous and not force_groups:captain=profiles.get(key)
            if captain:
                identity,name=roster.get(captain,('name:'+captain,self.e.squads.captain_name(captain,players)))
                groups[key]={'id':identity,'name':name}
                if server and old and key not in previous and key not in assignments and not force_groups:
                    with self.db:self.db.execute('INSERT OR IGNORE INTO squads VALUES(?,?,?,?)',(server,bid,captain,key))
            else:groups[key]=None
        finish=timestamp(data.get('finishedAt'))
        frozen=bool(old and old[0]) or bool(finish and finish<=now-FINALIZE_AFTER)
        with self.db:self.db.execute('INSERT OR REPLACE INTO battle_archives VALUES(?,?,?,?,?)',(bid,int(frozen),json.dumps(groups,ensure_ascii=False),old[2] if old else now,now if refreshed is None else refreshed))

    def weapon_roles(self):
        """{武器: 职责}，按已保存的带装备战报里最常见的职责统计(战斗坐骑看坐骑不看武器，不计入)。"""
        seen={}
        for raw, in self.db.execute('SELECT data FROM squad_snapshots'):
            data=json.loads(raw)
            if data.get('data_source'):continue
            for p in data.get('players',[]):
                weapon=p.get('weapon') if isinstance(p.get('weapon'),dict) else None
                if weapon and weapon.get('name') and p.get('role') and p['role']!='battlemount':
                    seen.setdefault(weapon['name'],Counter())[p['role']]+=1
        return {name:c.most_common(1)[0][0] for name,c in seen.items()}

    async def fill_equipment(self,bid,roles=None,gap=EVENT_GAP):
        """给一场官方来源的战报补武器。返回这场现在有武器的人数；中途读取失败时先存已拿到的，下轮再补。"""
        found={};complete=False;seen=set()
        for page in range(EVENT_MAX_PAGES):
            if page:await asyncio.sleep(gap)
            offset=page*EVENT_PAGE
            rows=failure=None
            for attempt in range(EVENT_RETRY+1):
                if attempt:await asyncio.sleep(gap)
                try:rows=await self.e.source.get('/events/battle/'+str(bid),{'offset':offset,'limit':EVENT_PAGE},ttl=0);break
                except AlbionError as error:
                    failure=error
                    if '限流' in str(error):break      # 限流时不硬重试
            if rows is None:
                complete=offset>=1000      # 官方接口翻页有上限，超过后读不到就到此为止
                if not complete:print(f'战报 {bid} 第 {page+1} 页击杀事件未读到：{failure}',flush=True)
                break
            if not isinstance(rows,list):break
            new=0
            for event in rows:
                if event.get('EventId') in seen:continue
                seen.add(event.get('EventId'));new+=1
                for who in [event.get('Killer'),event.get('Victim')]+list(event.get('Participants') or [])+list(event.get('GroupMembers') or []):
                    if not who or not who.get('Name'):continue
                    weapon=weapon_info((who.get('Equipment') or {}).get('MainHand'))
                    if not weapon:continue
                    entry=found.setdefault(str(who['Name']).casefold(),dict(weapons=Counter(),info={},ip=0))
                    entry['weapons'][weapon['type']]+=1;entry['info'][weapon['type']]=weapon
                    entry['ip']=max(entry['ip'],int(who.get('AverageItemPower') or 0))
            if len(rows)<EVENT_PAGE or not new:
                complete=True;break
        else:complete=True
        row=self.db.execute('SELECT data FROM squad_snapshots WHERE battle=?',(str(bid),)).fetchone()      # 读事件期间可能刷新过，按最新的写
        if not row:return 0
        data=json.loads(row[0])
        if not data.get('data_source'):return 0      # 期间已换成带装备的原来源数据
        roles=self.weapon_roles() if roles is None else roles
        for p in data.get('players',[]):
            entry=found.get(str(p.get('name','')).casefold())
            if not entry:continue
            weapon=entry['info'][entry['weapons'].most_common(1)[0][0]]
            p['weapon']=weapon
            if roles.get(weapon['name']):p['role']=roles[weapon['name']]
            if entry['ip']:p['ip']=entry['ip']
        if complete:data['events_filled']=data.get('totalKills')
        data['events_tried']=time.time()
        with self.db:self.db.execute('UPDATE squad_snapshots SET data=? WHERE battle=?',(json.dumps(data,ensure_ascii=False),str(bid)))
        return sum(1 for p in data.get('players',[]) if p.get('weapon'))

    async def fill_pending(self,limit=FILL_PER_ROUND,gap=EVENT_GAP):
        """补最近缺装备(或补过之后又多了击杀)的官方战报，新的先补。返回处理了几场。"""
        rows=self.db.execute('SELECT s.battle,s.data FROM squad_snapshots s JOIN battle_index i ON i.id=s.battle WHERE i.started>? ORDER BY i.started DESC',(time.time()-FILL_DAYS*86400,)).fetchall()
        due=[]
        for bid,raw in rows:
            data=json.loads(raw)
            if data.get('data_source') and ('events_filled' not in data or data['events_filled']!=data.get('totalKills')):due.append((data.get('events_tried',0),len(due),bid))
        if not due:return 0
        roles=self.weapon_roles();done=0
        for _,_,bid in sorted(due)[:limit]:      # 没试过的先补(新的在前)，失败过的排到后面，不会一直卡在同一场
            if getattr(self.e.source,'blocked_until',0)>time.monotonic():break      # 官方接口限流中，这轮不再读
            people=await self.fill_equipment(bid,roles,gap)
            print(f'战报 {bid} 从官方击杀事件补装备：{people} 人有武器。',flush=True)
            done+=1
        return done

    async def kills(self,bid):
        row=self.db.execute('SELECT data,updated FROM battle_kill_cache WHERE battle=?',(str(bid),)).fetchone()
        if row and ((self.frozen(bid) and row[1]>0) or time.time()-row[1]<600):return json.loads(row[0])
        try:
            data=await self.e.source.get('/bb/battles/kills',{'ids':str(bid)},ttl=60)
            if not isinstance(data,list):raise ValueError('击杀明细暂不可用。')
        except Exception:
            if row:return json.loads(row[0])
            raise
        with self.db:self.db.execute('INSERT OR REPLACE INTO battle_kill_cache VALUES(?,?,?)',(str(bid),json.dumps(data,ensure_ascii=False),time.time()))
        return data
