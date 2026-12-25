"""月度击杀王 / 月度出勤王（限量卡，每期 20 张）。

每个月一张击杀王卡、一张出勤王卡，各发行 20 张。卡面定稿 公会成员网站Demo/_blindbox_design/月度王者卡设计.html。
- 击杀王：上个自然月（北京时间）公会战报里击杀数第一；并列比击杀声望，再并列按名字。
- 出勤王：上个月 MASS 出勤天数第一（同一天多场算 1 天，按 MASS 出勤券记录）；并列比出勤场数，再并列按名字。
- 王者本人直接得 001 号，其余 19 张进限量拆卡池（不受 limited_cards.PRESENT_FIRST 影响）。
- 不用定时任务：成员打开战卡页或拆卡时调用 settle()，到了下个月 1 日 00:10（北京时间）就结算上个月，已发过的不重发。
  那个月没有战报 / 没有 MASS 就记一笔“跳过”，以后不再算。
"""
import brand
from brand import T as _T
import json,time
from datetime import datetime,timedelta
import limited_cards as L

TOTAL=20
GRACE=10*60            # 每月 1 日 00:10 之后才结算，给最后一晚的战报留几分钟入库
KINDS={'killking':'月度击杀王','attking':'月度出勤王'}

def _tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS monthly_kings_done(month TEXT NOT NULL,kind TEXT NOT NULL,result TEXT NOT NULL,at REAL NOT NULL,PRIMARY KEY(month,kind))')

def _month_bounds(month):
    """'2026-11' → (北京时间 11-01 00:00, 12-01 00:00) 的时间戳。"""
    y,m=map(int,month.split('-'))
    a=datetime(y,m,1,tzinfo=L.BJ);b=datetime(y+(m==12),m%12+1,1,tzinfo=L.BJ)
    return a.timestamp(),b.timestamp()

def last_month(now):
    """now 时刻（过了 1 日 00:10）该结算的月份；还没到就返回 None。"""
    d=datetime.fromtimestamp(now-GRACE,L.BJ)
    first=d.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    prev=first-timedelta(days=1)
    return '%04d-%02d'%(prev.year,prev.month)

def _names(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='roster'").fetchone():return {},{}
    rows=db.execute('SELECT id,name FROM roster').fetchall()
    return {str(n).casefold():str(i) for i,n in rows},{str(i):str(n) for i,n in rows}

def _ts(started):
    try:return datetime.fromisoformat(str(started).replace('Z','+00:00')).timestamp()
    except ValueError:return None

def _main_weapon(db,member,a,b):
    """这个月用得最多的武器（成员站武器出战证据），统一成 T8 图标；没有就空。"""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='site_weapon_evidence'").fetchone():return ''
    import card_packs
    count={}
    for w, in db.execute('SELECT weapon FROM site_weapon_evidence WHERE member=? AND at>=? AND at<?',(member,a,b)):
        w=card_packs._norm_weapon(w or '')
        if not w.startswith('T8_') or 'BATTLE_MOUNT' in w or 'UNKNOWN' in w:continue
        count[w]=count.get(w,0)+1
    return max(sorted(count),key=count.get) if count else ''

def kill_ranking(db,month):
    """[(名字, 玩家编号, 击杀, 声望, 死亡, 场数)]，击杀从高到低。"""
    import card_packs
    card_packs.tables(db)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='squad_snapshots'").fetchone():card_packs._index_battles(db)
    a,b=_month_bounds(month);ids,_=_names(db);per={}
    for who,name,started,k,d,f in db.execute('SELECT who,name,started,kills,deaths,fame FROM cp_battle_rows'):
        t=_ts(started)
        if t is None or not a<=t<b:continue
        x=per.setdefault(who,dict(name=name,kills=0,fame=0,deaths=0,battles=0));x['kills']+=k;x['fame']+=f;x['deaths']+=d;x['battles']+=1
    out=[(x['name'],ids.get(w,''),x['kills'],x['fame'],x['deaths'],x['battles']) for w,x in per.items()]
    out.sort(key=lambda r:(-r[2],-r[3],r[0].casefold()))
    return out

def attendance_ranking(db,month):
    """[(名字, 玩家编号, 出勤日(几号的列表), MASS 场数)]，出勤天数从高到低。数据来自 MASS 出勤券（每场每人一张）。"""
    import card_packs
    card_packs.tables(db)
    _,names=_names(db);per={}
    for member,data in db.execute("SELECT member,data FROM cp_tickets WHERE ref LIKE 'mass-%'"):
        try:day=str(json.loads(data or '{}').get('day') or '')
        except ValueError:continue
        if day[:7]!=month or len(day)<10:continue
        x=per.setdefault(str(member),dict(days=set(),mass=0));x['days'].add(int(day[8:10]));x['mass']+=1
    out=[(names.get(m,m),m,sorted(x['days']),x['mass']) for m,x in per.items() if m in names]
    out.sort(key=lambda r:(-len(r[2]),-r[3],r[0].casefold()))
    return out

def _streak(days):
    """最长连续出勤（按日历天），返回 [起, 止]。"""
    best=None;start=prev=None
    for d in days:
        if prev is not None and d==prev+1:prev=d
        else:start=prev=d
        if best is None or prev-start>best[1]-best[0]:best=[start,prev]
    return best

def _en(name):
    """卡面只印英文：游戏 ID 本来就是英文，保险起见去掉非 ASCII。"""
    return ''.join(ch for ch in str(name) if 32<=ord(ch)<127).strip() or _T('⟦guild_en⟧')

def _grant_first(db,eid,player_id,name,now):
    with db:db.execute("UPDATE limited_cards SET holder_id=?,holder_name=?,source='present',granted_at=? WHERE edition=? AND serial=1",(player_id,name,now,eid))

def issue_kill_king(db,month,now=None):
    now=time.time() if now is None else now
    rank=kill_ranking(db,month)
    if not rank or rank[0][2]<=0:return None
    name,pid,kills,fame,deaths,battles=rank[0];a,b=_month_bounds(month)
    face=dict(month=month,name=_en(name),kills=kills,fame=fame,kd='%.1f'%(kills/max(1,deaths)),battles=battles,weapon=_main_weapon(db,pid,a,b),
              runners=[[_en(r[0]),r[2]] for r in rank[1:3]])
    y,m=month.split('-')
    r=L._issue(db,'killking',month,face,[],'击杀王 · %s年%d月'%(y,int(m)),'%s 本月 %d 杀'%(name,kills)[:60],TOTAL,'monthly',now)
    if pid:_grant_first(db,r['id'],pid,name,now)
    return r['id']

def issue_attendance_king(db,month,now=None):
    now=time.time() if now is None else now
    rank=attendance_ranking(db,month)
    if not rank:return None
    name,pid,days,mass=rank[0]
    face=dict(month=month,name=_en(name),days=days,streak=_streak(days),mass=mass,runners=[[_en(r[0]),len(r[2])] for r in rank[1:3]])
    y,m=month.split('-')
    r=L._issue(db,'attking',month,face,[],'出勤王 · %s年%d月'%(y,int(m)),'%s 本月出勤 %d 天'%(name,len(days))[:60],TOTAL,'monthly',now)
    _grant_first(db,r['id'],pid,name,now)
    return r['id']

def settle(db,now=None):
    """结算上个月（已结算过的跳过）。返回这次新发行的期号列表；出错不影响调用方（拆卡页照常打开）。"""
    now=time.time() if now is None else now
    L._tables(db);_tables(db)
    month=last_month(now);made=[]
    for kind,fn in (('killking',issue_kill_king),('attking',issue_attendance_king)):
        if db.execute('SELECT 1 FROM monthly_kings_done WHERE month=? AND kind=?',(month,kind)).fetchone():continue
        try:eid=fn(db,month,now)
        except L.LimitedError:eid=None if not db.execute('SELECT 1 FROM limited_editions WHERE id=?',('%s:%s'%(kind,month),)).fetchone() else '%s:%s'%(kind,month)
        with db:db.execute('INSERT OR IGNORE INTO monthly_kings_done VALUES(?,?,?,?)',(month,kind,eid or 'skip',now))
        if eid:made.append(eid)
    return made
