"""个人击杀卡：从 guild_kill_events 自动算出谁该得哪张卡，存进 kill_cards。

四种卡（策划已定）：
- 高装击杀 high_ip：被杀者装等 1700 / 1800 / 1900 起，稀有 / 史诗 / 隐藏，每个击杀事件一张。
- 击杀王 king：北京时间同一天本人击杀 10 / 15 / 20 / 30 / 50，10·15 稀有、20·30 史诗、50 隐藏；
  一天只发达到的最高一档，而且只在那一天过完以后才发（当天还在涨，不发半截）。
- 里程碑 milestone：从机器人开始记录起累计最后一击 100 / 200 / 300 / 500 / 700 / 1000，100 稀有、200·300 史诗、500·700·1000 隐藏（卡面是本人签名卡）。
- 名人击杀 notable：被杀者在后台“名人名单”里，隐藏；和高装卡可以同时拿。
击杀按官方记录的击杀者算，助攻不触发卡。同一张卡（同一个编号）只会发一次，重复运行不会多发。
"""
import json,time
from datetime import datetime
from kill_feed import BJ,_tables as _feed_tables

IP_TIERS=((1900,'secret'),(1800,'epic'),(1700,'rare'))
KING_TIERS=((50,'secret'),(30,'epic'),(20,'epic'),(15,'rare'),(10,'rare'))
MILESTONES=((1000,'secret'),(700,'secret'),(500,'secret'),(300,'epic'),(200,'epic'),(100,'rare'))   # 六档签名卡
RARITY_NAME={'rare':'稀有','epic':'史诗','secret':'隐藏'}
KIND_NAME={'high_ip':'高装击杀','king':'击杀王','milestone':'击杀里程碑','notable':'名人击杀'}

def _tables(db):
    _feed_tables(db)
    db.execute('''CREATE TABLE IF NOT EXISTS kill_cards(
        id TEXT PRIMARY KEY,kind TEXT NOT NULL,rarity TEXT NOT NULL,tier INTEGER NOT NULL,
        player_id TEXT NOT NULL,player_name TEXT NOT NULL,event_id INTEGER,day TEXT NOT NULL,
        title TEXT NOT NULL,created_at REAL NOT NULL)''')
    db.execute('CREATE INDEX IF NOT EXISTS kill_cards_player ON kill_cards(player_id,created_at)')
    db.execute('''CREATE TABLE IF NOT EXISTS notable_players(
        player_id TEXT PRIMARY KEY,name TEXT NOT NULL,guild TEXT NOT NULL DEFAULT '',note TEXT NOT NULL,
        added_by TEXT NOT NULL,added_at REAL NOT NULL)''')

def _tier(value,tiers):
    for need,rarity in tiers:
        if value>=need:return need,rarity
    return None

def issue_cards(db,now=None):
    """按当前已存的击杀算卡，返回这次新发的卡编号。"""
    now=time.time() if now is None else now
    today=datetime.fromtimestamp(now,BJ).date().isoformat()
    _tables(db)
    rows=[]
    # 高装击杀
    for eid,pid,name,day,ip,victim,guild in db.execute('SELECT event_id,killer_id,killer_name,bj_day,victim_ip,victim_name,victim_guild FROM guild_kill_events WHERE victim_ip>=1700'):
        need,rarity=_tier(ip,IP_TIERS)
        rows.append(('ip:%d'%eid,'high_ip',rarity,need,pid,name,eid,day,'击杀 %s%s · 装等 %d'%(victim,' ['+guild+']' if guild else '',int(ip))))
    # 击杀王：只发已经过完的日子；当天的最佳一杀 = 被杀者装等最高的那一条
    for pid,day,count in db.execute('SELECT killer_id,bj_day,COUNT(*) FROM guild_kill_events WHERE bj_day<? GROUP BY killer_id,bj_day HAVING COUNT(*)>=10',(today,)).fetchall():
        need,rarity=_tier(count,KING_TIERS)
        eid,name=db.execute('SELECT event_id,killer_name FROM guild_kill_events WHERE killer_id=? AND bj_day=? ORDER BY victim_ip DESC,at LIMIT 1',(pid,day)).fetchone()
        rows.append(('king:%s:%s'%(pid,day),'king',rarity,need,pid,name,eid,day,'%s 单日 %d 杀'%(day,count)))
    # 里程碑：按时间数到第 N 杀，那一杀就是达成的一杀
    for (pid,) in db.execute('SELECT killer_id FROM guild_kill_events GROUP BY killer_id HAVING COUNT(*)>=?',(MILESTONES[-1][0],)).fetchall():
        events=db.execute('SELECT event_id,killer_name,bj_day FROM guild_kill_events WHERE killer_id=? ORDER BY at,event_id',(pid,)).fetchall()
        for need,rarity in MILESTONES:
            if len(events)>=need:
                eid,name,day=events[need-1]
                rows.append(('ms:%s:%d'%(pid,need),'milestone',rarity,need,pid,name,eid,day,'累计第 %d 杀'%need))
    # 名人击杀
    for eid,pid,name,day,victim,note in db.execute('SELECT e.event_id,e.killer_id,e.killer_name,e.bj_day,e.victim_name,n.note FROM guild_kill_events e JOIN notable_players n ON n.player_id=e.victim_id'):
        rows.append(('notable:%d'%eid,'notable','secret',0,pid,name,eid,day,'击杀名人 %s · %s'%(victim,note) if note else '击杀名人 %s'%victim))
    new=[]
    with db:
        for row in rows:
            if db.execute('INSERT OR IGNORE INTO kill_cards VALUES(?,?,?,?,?,?,?,?,?,?)',row+(now,)).rowcount:new.append(row[0])
    return new

def player_cards(db,player_id):
    _tables(db)
    cols=('id','kind','rarity','tier','player_id','player_name','event_id','day','title','created_at')
    return [dict(zip(cols,r)) for r in db.execute('SELECT * FROM kill_cards WHERE player_id=? ORDER BY day DESC,created_at DESC',(player_id,))]

def card_detail(db,card_id):
    """卡面用：卡本身 + 那一杀的完整详情（双方装备、助攻者）。"""
    _tables(db)
    row=db.execute('SELECT c.*,e.detail,e.at,e.fame,e.victim_mount FROM kill_cards c LEFT JOIN guild_kill_events e ON e.event_id=c.event_id WHERE c.id=?',(card_id,)).fetchone()
    if not row:return None
    cols=('id','kind','rarity','tier','player_id','player_name','event_id','day','title','created_at')
    out=dict(zip(cols,row[:10]))
    out.update(event=json.loads(row[10]) if row[10] else None,at=row[11],fame=row[12],victim_mount=row[13])
    return out

def summary(db):
    _tables(db)
    by_kind={k:dict(db.execute('SELECT rarity,COUNT(*) FROM kill_cards WHERE kind=? GROUP BY rarity',(k,)).fetchall()) for k in KIND_NAME}
    recent=[dict(zip(('id','kind','rarity','player_name','day','title'),r)) for r in db.execute('SELECT id,kind,rarity,player_name,day,title FROM kill_cards ORDER BY created_at DESC,day DESC LIMIT 30')]
    return {'by_kind':by_kind,'recent':recent}

# ---- 名人名单：后台手动维护；机器人只推荐候选，不自动认定 ----
class NotableError(ValueError):pass

def notable_list(db):
    _tables(db)
    return [dict(zip(('player_id','name','guild','note','added_by','added_at'),r)) for r in db.execute('SELECT * FROM notable_players ORDER BY added_at DESC')]

def notable_add(db,player_id,name,guild,note,operator,now=None):
    player_id=str(player_id or '').strip();name=str(name or '').strip();note=str(note or '').strip()
    if not player_id or not name:raise NotableError('请先搜索并选中一名玩家。')
    if len(note)>60:raise NotableError('备注最多 60 字。')      # 备注选填（大家都知道是谁可以不写）
    _tables(db)
    with db:db.execute('INSERT OR REPLACE INTO notable_players VALUES(?,?,?,?,?,?)',(player_id,name,str(guild or ''),note,str(operator or ''),time.time() if now is None else now))
    return {'ok':True}

def notable_remove(db,player_id):
    """移出名单。已经发出去的名人卡保留，不收回。"""
    _tables(db)
    with db:db.execute('DELETE FROM notable_players WHERE player_id=?',(str(player_id or ''),))
    return {'ok':True}

def notable_candidates(db,limit=20):
    """候选：被公会杀过、被杀时装等最高、被杀次数多的人（还没在名单里）。
    官方击杀事件里不带对方的终身击杀声望，要看声望用后台的玩家搜索。"""
    _tables(db)
    rows=db.execute('''SELECT victim_id,MAX(victim_name),MAX(victim_guild),COUNT(*),MAX(victim_ip) ip
        FROM guild_kill_events WHERE victim_id NOT IN (SELECT player_id FROM notable_players)
        GROUP BY victim_id ORDER BY ip DESC,COUNT(*) DESC LIMIT ?''',(limit,)).fetchall()
    return [dict(player_id=a,name=b,guild=c,killed=d,best_ip=round(e or 0)) for a,b,c,d,e in rows]
