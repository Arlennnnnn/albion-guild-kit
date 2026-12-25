"""Observed guild history, separate from verified tenure/award evidence."""
import brand
from brand import T as _T
from datetime import date,datetime,timedelta,timezone
from urllib.parse import quote
from pathlib import Path
from contextlib import closing
import asyncio
import sqlite3
import urllib.request,urllib.error
from html.parser import HTMLParser
import time

BJ=timezone(timedelta(hours=8))

def record_albiondb(db,member,name,observations,now=None):
    today=datetime.fromtimestamp(now if now is not None else time.time(),BJ).date()
    dates=[]
    for item in observations:
        if item.get('guild','').casefold()!=_T('⟦game⟧').casefold():continue
        day=date.fromisoformat(item['first_seen_day'])
        if not date(2017,1,1)<=day<=today:raise ValueError('Invalid observed membership date')
        dates.append(day)
    if not dates:return False
    earliest=min(dates).isoformat()
    db.execute('CREATE TABLE IF NOT EXISTS observed_guild_membership(member TEXT PRIMARY KEY,first_seen_day TEXT NOT NULL,source_url TEXT NOT NULL,checked_at REAL NOT NULL)')
    previous=db.execute('SELECT first_seen_day FROM observed_guild_membership WHERE member=?',(member,)).fetchone()
    if previous:earliest=min(earliest,previous[0])
    with db:
        db.execute('INSERT OR REPLACE INTO observed_guild_membership VALUES(?,?,?,?)',(member,earliest,brand.ALBIONDB+'/player/'+quote(name,safe=''),now if now is not None else time.time()))
    return True

FLAP=2*86400      # 官方名单偶尔漏人：离开后 2 天内又出现，当作没离开过，不记离会/回归
WEEK=7*86400

def _tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS guild_membership_tracking(member TEXT PRIMARY KEY,name TEXT NOT NULL,current_join_at REAL NOT NULL,active INTEGER NOT NULL,history_status TEXT NOT NULL,checked_at REAL NOT NULL)')
    # 机器人自己看到的入会/离会/回归，只增不改；离会又回归不再丢掉第一次入会
    db.execute('CREATE TABLE IF NOT EXISTS guild_membership_events(member TEXT NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL,at REAL NOT NULL,PRIMARY KEY(member,kind,at))')
    db.execute('CREATE TABLE IF NOT EXISTS guild_membership_meta(key TEXT PRIMARY KEY,value REAL NOT NULL)')

def observe_roster(db,members,now=None):
    if not isinstance(members,list) or not members or any(not m.get('Id') or not m.get('Name') for m in members):raise ValueError('Incomplete roster')
    now=time.time() if now is None else now
    _tables(db)
    previous={r[0]:(r[1],r[2],r[3]) for r in db.execute('SELECT member,active,current_join_at,name FROM guild_membership_tracking')}
    present={item['Id'] for item in members}
    new=[]
    with db:
        db.execute('UPDATE guild_membership_tracking SET active=0')
        for key,(active,_,name) in previous.items():
            if active and key not in present:db.execute('INSERT OR IGNORE INTO guild_membership_events VALUES(?,?,?,?)',(key,name,'leave',now))
        for item in members:
            key=item['Id'];old=previous.get(key)
            if not old:
                db.execute('INSERT OR REPLACE INTO guild_membership_tracking VALUES(?,?,?,1,?,0)',(key,item['Name'],now,'pending'));new.append(key)
                db.execute('INSERT OR IGNORE INTO guild_membership_events VALUES(?,?,?,?)',(key,item['Name'],'join',now))
            elif not old[0]:
                left=db.execute("SELECT MAX(at) FROM guild_membership_events WHERE member=? AND kind='leave'",(key,)).fetchone()[0]
                if left is not None and now-left<=FLAP:      # 短暂漏人：撤销那次离会，入会时间照旧
                    db.execute("DELETE FROM guild_membership_events WHERE member=? AND kind='leave' AND at=?",(key,left))
                    db.execute('UPDATE guild_membership_tracking SET name=?,active=1 WHERE member=?',(item['Name'],key))
                else:
                    db.execute('INSERT OR REPLACE INTO guild_membership_tracking VALUES(?,?,?,1,?,0)',(key,item['Name'],now,'pending'));new.append(key)
                    db.execute('INSERT OR IGNORE INTO guild_membership_events VALUES(?,?,?,?)',(key,item['Name'],'return',now))
            else:db.execute('UPDATE guild_membership_tracking SET name=?,active=1 WHERE member=?',(item['Name'],key))
    return new

def membership_timeline(db,member):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='guild_membership_events'").fetchone():return []
    return [dict(kind=k,at=a) for k,a in db.execute('SELECT kind,at FROM guild_membership_events WHERE member=? ORDER BY at',(member,))]

def queue_full_recheck(db,now=None):
    """每周一次（首次部署后立刻一次）：在会和曾经在会的人全部重新排队查历史。返回是否触发。"""
    now=time.time() if now is None else now
    _tables(db)
    last=db.execute("SELECT value FROM guild_membership_meta WHERE key='full_recheck'").fetchone()
    if last and now-last[0]<WEEK:return False
    with db:
        db.execute("UPDATE guild_membership_tracking SET history_status='pending'")
        db.execute("INSERT OR REPLACE INTO guild_membership_meta VALUES('full_recheck',?)",(now,))
    return True

def mark_checked(db,member,status,now=None):
    with db:db.execute('UPDATE guild_membership_tracking SET history_status=?,checked_at=? WHERE member=?',(status,time.time() if now is None else now,member))

def membership_report(db,member,now=None):
    row=None
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observed_guild_membership'").fetchone():row=db.execute('SELECT first_seen_day,source_url FROM observed_guild_membership WHERE member=?',(member,)).fetchone()
    today=datetime.fromtimestamp(now if now is not None else time.time(),BJ).date()
    source='albiondb'
    site=None
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='guild_membership_tracking'").fetchone():
        local=db.execute('SELECT current_join_at FROM guild_membership_tracking WHERE member=?',(member,)).fetchone()
        if local:
            joins=[e['at'] for e in membership_timeline(db,member) if e['kind'] in ('join','return')]
            site=datetime.fromtimestamp(min([local[0]]+joins),BJ).date().isoformat()
    # AlbionDB 对刚入会的人常晚几天才记到；机器人自己更早看到在会时，用更早的那天
    if site and (not row or site<row[0]):row=(site,None);source='site_observed'
    if not row:return None
    days=(today-date.fromisoformat(row[0])).days
    if days<0:return None
    timeline=membership_timeline(db,member);returns=[e['at'] for e in timeline if e['kind']=='return']
    return {'first_seen_day':row[0],'days':days,'source':source,'source_url':row[1],'basis':'earliest_observed_calendar_days' if source=='albiondb' else 'first_join_observed','continuous':False,
            'returned_day':datetime.fromtimestamp(returns[-1],BJ).date().isoformat() if returns else None,'leave_count':sum(1 for e in timeline if e['kind']=='leave')}

def report_from_path(path,member,now=None):
    path=Path(path)
    if not path.is_file():return None
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:return membership_report(db,member,now)

class HistoryTable(HTMLParser):
    def __init__(self):
        super().__init__();self.tables=[];self.table=None;self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='table':self.table=[]
        elif tag=='tr' and self.table is not None:self.row=[]
        elif tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:self.row.append(' '.join(''.join(self.cell).split()));self.cell=None
        elif tag=='tr' and self.row is not None:self.table.append(self.row);self.row=None
        elif tag=='table' and self.table is not None:self.tables.append(self.table);self.table=None

def parse_public_history(html):
    if 'login required to view this history' in html.lower():return 'needs_login',[]
    parser=HistoryTable();parser.feed(html)
    for rows in parser.tables:
        if not rows or 'FIRST SEEN' not in [v.upper() for v in rows[0]]:continue
        index=[v.upper() for v in rows[0]].index('FIRST SEEN');result=[]
        for row in rows[1:]:
            if len(row)<=index or row[0].casefold()!=_T('⟦game⟧').casefold():continue
            for pattern in ('%b %d, %Y','%d %b %Y','%Y-%m-%d'):
                try:day=datetime.strptime(row[index],pattern).date().isoformat();break
                except ValueError:day=None
            if not day:return 'unavailable',[]
            result.append({'guild':_T('⟦game⟧'),'first_seen_day':day})
        return ('found' if result else 'no_history'),result
    return 'unavailable',[]

def fetch_public_history(name):
    try:
        req=urllib.request.Request(brand.ALBIONDB+'/player/'+quote(name,safe=''),headers={'User-Agent':_T('⟦game⟧-MembershipHistory/1.0')})
        with urllib.request.urlopen(req,timeout=12) as response:return parse_public_history(response.read(2_000_000).decode('utf-8',errors='replace'))
    except urllib.error.HTTPError as error:return ('needs_login' if error.code in (401,403) else 'profile_missing' if error.code==404 else 'unavailable'),[]
    except (OSError,TimeoutError):return 'unavailable',[]

class MembershipTracker:
    def __init__(self,dashboard):self.d=dashboard
    async def poll(self):
        from squads import OWN_GUILD_ID
        members=await self.d.albion.source.get('/guilds/'+OWN_GUILD_ID+'/members',ttl=0)
        db=self.d.mass._store().db
        accounts=getattr(self.d.albion,'accounts',None)
        if accounts is not None and isinstance(members,list):
            left=accounts.manual_left()
            members=[m for m in members if m.get('Id') not in left]      # 管理员手动标记离会的不再记为在会
        observe_roster(db,members)
        queue_full_recheck(db)
        # Only observations are updated; account roster, bindings and ledgers are untouched.
        pending=list(db.execute("SELECT member,name FROM guild_membership_tracking WHERE history_status='pending' OR (active=1 AND checked_at<?) ORDER BY active DESC,checked_at LIMIT 5",(time.time()-86400,)))
        for member,name in pending:
            status,rows=await asyncio.to_thread(fetch_public_history,name)
            if status=='found':record_albiondb(db,member,name,rows)
            mark_checked(db,member,status)
    async def worker(self):
        while True:
            try:await self.poll()
            except asyncio.CancelledError:raise
            except Exception as error:print('成员入会历史暂缓：'+type(error).__name__,flush=True)
            await asyncio.sleep(900)
