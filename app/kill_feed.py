"""公会公会击杀事件：定时拉官方 /events?guildId=公会，按事件编号去重存进 mass 库。

所有击杀卡（高装击杀、击杀王、名人、里程碑、战利品）都从这里取数据。
只存公会成员是官方“击杀者”的事件；助攻者存在 participants 里，只做显示。
官方接口最多往前翻约 1000 条，而且同一个地址会返回旧缓存，所以每次请求都带一个变化的参数。
"""
import brand
from brand import T as _T
import asyncio,json,time
from datetime import datetime,timedelta,timezone

BJ=timezone(timedelta(hours=8))
PAGE=51
MAX_OFFSET=1000          # offset 2000 官方返回 400；1000 可用
POLL=300                 # 五分钟一次

def _tables(db):
    db.execute('''CREATE TABLE IF NOT EXISTS guild_kill_events(
        event_id INTEGER PRIMARY KEY,at REAL NOT NULL,bj_day TEXT NOT NULL,
        killer_id TEXT NOT NULL,killer_name TEXT NOT NULL,killer_ip REAL,
        victim_id TEXT NOT NULL,victim_name TEXT NOT NULL,victim_guild TEXT,victim_alliance TEXT,victim_ip REAL,
        fame INTEGER NOT NULL,battle_id INTEGER,participants INTEGER NOT NULL,
        killer_weapon TEXT,victim_weapon TEXT,victim_mount TEXT,
        detail TEXT NOT NULL,stored_at REAL NOT NULL)''')
    db.execute('CREATE INDEX IF NOT EXISTS guild_kill_events_killer_day ON guild_kill_events(killer_id,bj_day)')
    db.execute('CREATE INDEX IF NOT EXISTS guild_kill_events_day ON guild_kill_events(bj_day)')
    db.execute('CREATE TABLE IF NOT EXISTS guild_kill_feed_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')

def _time(text):
    # 官方时间带 7 位小数，Python 只认 6 位
    head,_,frac=text.rstrip('Z').partition('.')
    return datetime.fromisoformat(head+('.'+frac[:6] if frac else '')).replace(tzinfo=timezone.utc).timestamp()

def _item(equipment,slot):
    item=(equipment or {}).get(slot) or {}
    return item.get('Type')

def _gear(person):
    equipment=person.get('Equipment') or {}
    return {slot:{'type':v.get('Type'),'quality':v.get('Quality')} for slot,v in equipment.items() if v and v.get('Type')}

def _person(p):
    return {'id':p.get('Id'),'name':p.get('Name'),'guild':p.get('GuildName') or '','alliance':p.get('AllianceName') or '',
            'ip':round(p.get('AverageItemPower') or 0,1),'gear':_gear(p)}

def compact(event):
    """一条官方击杀事件 → 卡面需要的字段（双方装备、助攻者），去掉官方原文里的大块统计。"""
    killer,victim=event['Killer'],event['Victim']
    helpers=[{'id':p.get('Id'),'name':p.get('Name'),'guild':p.get('GuildName') or '','damage':round(p.get('DamageDone') or 0),'heal':round(p.get('SupportHealingDone') or 0),
              'weapon':_item(p.get('Equipment'),'MainHand')} for p in event.get('Participants') or []]
    return {'killer':_person(killer),'victim':_person(victim),'participants':helpers,
            'victim_inventory':[{'type':i['Type'],'count':i.get('Count',1)} for i in victim.get('Inventory') or [] if i and i.get('Type')],
            'kill_area':event.get('KillArea'),'group':event.get('groupMemberCount')}

def store_events(db,events,guild_id,now=None):
    """返回新存进去的事件编号列表。公会不是击杀者的事件跳过。"""
    now=time.time() if now is None else now
    _tables(db)
    new=[]
    with db:
        for e in events:
            killer,victim=e.get('Killer') or {},e.get('Victim') or {}
            if killer.get('GuildId')!=guild_id or not e.get('EventId') or not killer.get('Id') or not victim.get('Id'):continue
            at=_time(e['TimeStamp'])
            cur=db.execute('''INSERT OR IGNORE INTO guild_kill_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(
                int(e['EventId']),at,datetime.fromtimestamp(at,BJ).date().isoformat(),
                killer['Id'],killer.get('Name') or '',killer.get('AverageItemPower'),
                victim['Id'],victim.get('Name') or '',victim.get('GuildName') or '',victim.get('AllianceName') or '',victim.get('AverageItemPower'),
                int(e.get('TotalVictimKillFame') or 0),e.get('BattleId') if e.get('BattleId')!=e.get('EventId') else None,len(e.get('Participants') or []),
                _item(killer.get('Equipment'),'MainHand'),_item(victim.get('Equipment'),'MainHand'),_item(victim.get('Equipment'),'Mount'),
                json.dumps(compact(e),ensure_ascii=False,separators=(',',':')),now))
            if cur.rowcount:new.append(int(e['EventId']))
    return new

def _meta(db,key,value=None):
    if value is None:
        row=db.execute('SELECT value FROM guild_kill_feed_meta WHERE key=?',(key,)).fetchone()
        return row[0] if row else None
    db.execute('INSERT OR REPLACE INTO guild_kill_feed_meta VALUES(?,?)',(key,str(value)))

async def fetch_new(source,db,guild_id,now=None):
    """从最新往前翻，翻到一整页都是已存过的就停；首轮回填一直翻到官方上限，中途失败下一轮接着补。"""
    now=time.time() if now is None else now
    _tables(db)
    backfill=_meta(db,'backfill_done') is None
    added=0;offset=0;reached_known=False;failed=False
    while True:
        # 同一地址官方会给旧缓存：带一个每次不同的参数
        try:rows=await source.get('/events',{'guildId':guild_id,'limit':PAGE,'offset':offset,'_':int(now*1000)+offset},ttl=0)
        except Exception as error:
            with db:_meta(db,'last_error','offset %d %s %s'%(offset,type(error).__name__,str(error)[:120]))
            if offset==0:raise
            failed=True;break                     # 后面的页下一轮再补，已拿到的先存着
        if not isinstance(rows,list) or not rows:reached_known=True;break
        new=store_events(db,rows,guild_id,now);added+=len(new)
        if not new and not backfill:reached_known=True;break
        if len(rows)<PAGE or offset>=MAX_OFFSET:reached_known=reached_known or len(rows)<PAGE;break
        offset=min(offset+PAGE,MAX_OFFSET)
    with db:
        _meta(db,'last_poll',now)
        if backfill and not failed:_meta(db,'backfill_done',now)
        # 不是回填、又翻到官方上限都没碰到已存事件：中间可能漏了（停机太久），记下来给后台提示
        if not backfill and not failed and not reached_known:_meta(db,'gap_before',now)
    return added

def kills_on_day(db,day):
    """北京时间某天每个公会成员的击杀数，击杀王用。"""
    _tables(db)
    return [dict(killer_id=k,killer_name=n,kills=c,best_ip=ip) for k,n,c,ip in db.execute(
        'SELECT killer_id,MAX(killer_name),COUNT(*),MAX(victim_ip) FROM guild_kill_events WHERE bj_day=? GROUP BY killer_id ORDER BY 3 DESC',(day,))]

def coverage(db):
    _tables(db)
    first,last,count=db.execute('SELECT MIN(at),MAX(at),COUNT(*) FROM guild_kill_events').fetchone()
    return {'events':count,'first_at':first,'last_at':last,'last_poll':_meta(db,'last_poll'),'gap_before':_meta(db,'gap_before')}

class KillFeed:
    def __init__(self,dashboard):self.d=dashboard
    async def poll(self):
        from squads import OWN_GUILD_ID
        db=self.d.mass._store().db
        added=await fetch_new(self.d.albion.source,db,OWN_GUILD_ID)
        from kill_cards import issue_cards
        issue_cards(db)
        return added
    async def worker(self):
        await asyncio.sleep(60)          # 让启动时的其它请求先走
        while True:
            try:await self.poll()
            except asyncio.CancelledError:raise
            except Exception as error:print(_T('⟦guild⟧击杀记录暂缓：')+type(error).__name__+' '+str(error)[:80],flush=True)
            await asyncio.sleep(POLL)
