"""Automatic guild honors. Read-only combat source; no coin/weapon side effects.

Only unlocked definitions leave this service. Activity/membership telemetry is
server-owned; no public endpoint accepts evidence or awards.
"""
import json
import time
from functools import lru_cache
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from guild_battles import GuildBattleStats, moment

BJ=timezone(timedelta(hours=8))
# Stable artwork numbers refer to the two approved simple concept sheets.
CATALOG=[
 (1,'开张了','First blood','kills','first_kill',1),
 (2,'今天手感不错','In the zone','kills','battle_kills',11),
 (3,'这场有点忙','Busy battle','kills','battle_kills',20),
 (4,'今天不下班','Overtime','kills','day_kills',31),
 (5,'百人斩','A hundred kills','kills','total_kills',100),
 (6,'千人斩','A thousand kills','kills','total_kills',1000),
 (7,'万人斩','Ten thousand kills','kills','total_kills',10000),
 (8,'差一点就超神','Almost legendary','fun','nine_zero',1),
 (9,'有奶就是家','Healing feels like home','team','healer',10),
 (10,'你真会奶','Born to heal','team','healer',100),
 (11,'前面交给我','Hold the line','team','tank',50),
 (12,'幕后功臣','Behind the scenes','team','support',50),
 (13,'大家上车','All aboard','team','battle_mount',10),
 (14,'公会老司机','Veteran rider','team','battle_mount',50),
 (15,'哪里缺人补哪里','All-round teammate','team','flex',5),
 (16,'你真会死','Expert at dying','fun','battle_deaths',5),
 (17,'回城熟练工','Homeward expert','fun','battle_deaths',8),
 (18,'今天命很硬','Hard to kill','fun','five_zero',1),
 (19,'空手也要来','Still showed up','fun','no_battle',1),
 (20,'压哨登场','At the buzzer','fun','buzzer',1),
 (21,'来都来了','Here we are','attendance','mass',1),
 (22,'熟面孔','Familiar face','attendance','mass',10),
 (23,'公会常驻嘉宾','Guild regular','attendance','mass',50),
 (24,'百场老兵','A hundred gatherings','attendance','mass',100),
 (25,'点名不用找','Always present','attendance','attendance_streak',5),
 (26,'这周都在','Here all week','attendance','week_days',3),
 (27,'人已经在了','Already here','punctual','punctual',1),
 (28,'准点报到','On time','punctual','punctual',10),
 (29,'人形闹钟','Human alarm clock','punctual','punctual_streak',10),
 (30,'报名就来','A promise kept','punctual','fulfilled',20),
 (31,'缺人我来','Ready to fill in','punctual','walkin',5),
 (32,'初来乍到','Welcome aboard','loyalty','first_mass',1),
 (33,'三月之约','Three months together','loyalty','tenure',90),
 (34,'一周年','One year together','loyalty','tenure',365),
 (35,'两年老友','Two years together','loyalty','tenure',730),
 (36,'老朋友回来了','Welcome back','loyalty','returned',1),
 (37,'一起走过','Together','loyalty','commemorative',1),
 (38,'说来就来','On my way','fun','walkin',1),
 (39,'人呢？','Where are you?','reminder','absence',1),
 (40,'下次记得请假','Remember to cancel','reminder','absence',3),
]


@lru_cache(maxsize=256)
def role_for(weapon):
    if weapon=='BATTLE_MOUNT':return 'battle_mount'
    # Ambiguous tank/support weapons must not silently count in both roles.
    if 'HOLYSTAFF' in weapon or 'NATURESTAFF' in weapon:return 'healer'
    if 'ARCANE' in weapon or 'ENIGMATICORB' in weapon:return 'support'
    try:
        catalog=json.loads((Path(__file__).parent/'assets/weapon-catalog/catalog.json').read_text(encoding='utf-8'))
        row=next((w for w in catalog['weapons'] if w['id']==weapon),None)
        if row and len(row['roles'])==1:return row['roles'][0]
    except (OSError,ValueError,KeyError):pass
    return None


def observation(kind,identifier,at,value=1,**extra):
    return dict(kind=kind,id=str(identifier),at=float(at),value=value,**extra)


class HonorBadges:
    def __init__(self,db,source=None):
        self.db,self.source=db,source if source is not None else db
        db.executescript('''
        CREATE TABLE IF NOT EXISTS honor_awards(
          member TEXT,badge INTEGER,acquired REAL,earned REAL,reason TEXT,
          occurrences INTEGER,read_at REAL,announced_at REAL,active INTEGER DEFAULT 1,
          PRIMARY KEY(member,badge));
        CREATE TABLE IF NOT EXISTS honor_activity_evidence(
          member TEXT,mass TEXT,data TEXT,PRIMARY KEY(member,mass));
        CREATE TABLE IF NOT EXISTS honor_membership_evidence(
          member TEXT PRIMARY KEY,first_join REAL,returned REAL);
        ''')

    def activity_facts(self,member,name,now):
        facts={}
        for mid,raw in self.db.execute('SELECT mass,data FROM honor_activity_evidence WHERE member=?',(member,)):
            value=json.loads(raw)
            if value.get('complete') and 0<value.get('start',0)<=now:
                facts[mid]=dict(value,id=mid)
        # Compatibility with the existing sealed trial activity. This is not
        # reliable timestamped signup/arrival telemetry: do not invent either.
        if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='trial_state'").fetchone():
            shared=self.db.execute('SELECT data FROM trial_state WHERE id=1').fetchone()
            for mid,act in (json.loads(shared[0]).get('activities',{}) if shared else {}).items():
                state=act.get('state') or {}
                start=moment(str(act.get('start',''))+':00+08:00')
                end=moment(state.get('sealedAt') or act.get('sealedAt'))
                person=next((p for p in state.get('sealedSnapshot') or [] if str(p.get('name','')).casefold()==str(name).casefold()),None)
                if mid not in facts and state.get('sealed') and state.get('arrived') is True and person and 0<start<=end<=now:
                    facts[mid]=dict(id=mid,start=start,end=end,attended=True,role=person.get('role'),complete=True)
        return sorted(facts.values(),key=lambda f:(f['start'],f['id']))

    def evaluate(self,member,name,now=None,history=None):
        now=time.time() if now is None else now
        history=history if history is not None else GuildBattleStats(self.source).report(name)
        battles=sorted([b for b in history['battles'] if b.get('me') and 0<b['at']<=now],key=lambda b:(b['at'],b['id']))
        masses=self.activity_facts(member,name,now)
        signals=defaultdict(list)
        def add(key,event):signals[key].append(event)
        cumulative=0;days=defaultdict(int);weeks=defaultdict(set);roles=Counter()
        # A whole battle crossing midnight cannot be allocated to one day from
        # aggregated K/D. Only same-day, bounded battles enter daily achievements.
        tables={r[0] for r in self.source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finishes={}
        if 'squad_snapshots' in tables:
            for bid,raw in self.source.execute('SELECT battle,data FROM squad_snapshots'):
                try:finishes[str(bid)]=moment(json.loads(raw).get('finishedAt'))
                except (ValueError,TypeError):continue
        for b in battles:
            me=b['me'];kills=int(me['kills']);deaths=int(me['deaths'])
            event=observation('battle',b['id'],b['at'],kills,kills=kills,deaths=deaths)
            add('battle_kills',event);add('battle_deaths',dict(event,value=deaths))
            if kills:add('first_kill',event)
            if kills==9 and deaths==0:add('nine_zero',event)
            if kills>=5 and deaths==0:add('five_zero',event)
            cumulative+=kills
            add('total_kills',dict(event,value=cumulative))
            day=datetime.fromtimestamp(b['at'],BJ).strftime('%Y-%m-%d')
            finish=finishes.get(str(b['id']),b.get('end',0))
            if finish and b['at']<=finish<=now and datetime.fromtimestamp(finish,BJ).strftime('%Y-%m-%d')==day:
                days[day]+=kills
                add('day_kills',dict(event,value=days[day],day=day,day_basis='verified_same_day_battles'))
            role=role_for(me.get('weapon') or '')
            if role:
                roles[role]+=1;add(role,dict(event,value=roles[role],role=role))
        attendance_streak=punctual_streak=0;mass_count=fulfilled=walkins=absences=punctual=0
        for m in masses:
            start=m['start'];event=observation('mass',m['id'],start)
            attended=m.get('attended') is True
            # Only explicit trusted telemetry may identify signup, lateness or absence.
            registered=isinstance(m.get('registered_at'),(int,float))
            ignored=m.get('excused') or m.get('cancelled')
            if attended:
                mass_count+=1;add('mass',dict(event,value=mass_count));add('first_mass',event)
                date=datetime.fromtimestamp(start,BJ);week=date.strftime('%G-%V')
                weeks[week].add(date.date());add('week_days',dict(event,value=len(weeks[week]),week=week))
                associated=any(start<=b['at']<=m.get('end',start) for b in battles)
                if not associated and m.get('end'):add('no_battle',event)
                # One role per recorded battle; MASS is a fallback only when it
                # has no personal battle, preventing role-credit double counting.
                if not associated and m.get('role') in ('healer','tank','support','dps','battle_mount'):
                    role=m['role'];roles[role]+=1;add(role,dict(event,value=roles[role],role=role))
                if m.get('unregistered') is True:
                    walkins+=1;add('walkin',dict(event,value=walkins))
                if m.get('commemorative') is True:add('commemorative',event)
            if registered and not ignored:
                attendance_streak=attendance_streak+1 if attended else 0
                if attended:
                    fulfilled+=1;add('fulfilled',dict(event,value=fulfilled));add('attendance_streak',dict(event,value=attendance_streak))
                if m.get('absence_confirmed') is True and not attended:
                    absences+=1;add('absence',dict(event,value=absences))
                arrived=m.get('arrived_at')
                # No timestamp means unknown; it cannot count as late or on time.
                if isinstance(arrived,(int,float)) and attended:
                    punctual_streak=punctual_streak+1 if arrived<=start else 0
                    if arrived<=start:
                        punctual+=1;add('punctual',dict(event,value=punctual));add('punctual_streak',dict(event,value=punctual_streak))
                        if start-120<=arrived<=start:add('buzzer',dict(event,arrived_at=arrived))
                elif m.get('absence_confirmed') is True:punctual_streak=0
                else:punctual_streak=0
        # Rebuild role counters in chronological order across both sources.
        # A backfilled MASS must not change the unlock date on each poll.
        fifth=[]
        for role in ('tank','support','dps','healer','battle_mount'):
            events=sorted(signals[role],key=lambda e:(e['at'],e['kind'],e['id']))
            unique={(e['kind'],e['id']):e for e in events}
            events=list(unique.values());signals[role]=[dict(e,value=i+1) for i,e in enumerate(events)]
            if role!='battle_mount' and len(events)>=5:fifth.append(events[4]['at'])
        if len(fifth)==4:
            add('flex',observation('summary','roles',max(fifth),min(len(signals[r]) for r in ('tank','support','dps','healer'))))
        membership=self.db.execute('SELECT first_join,returned FROM honor_membership_evidence WHERE member=?',(member,)).fetchone()
        if membership:
            joined,returned=membership
            if isinstance(joined,(int,float)) and 0<joined<=now:
                day_count=(datetime.fromtimestamp(now,BJ).date()-datetime.fromtimestamp(joined,BJ).date()).days
                for threshold,required in ((90,10),(365,30),(730,50)):
                    if day_count>=threshold and mass_count>=required:
                        joined_day=datetime.fromtimestamp(joined,BJ).replace(hour=0,minute=0,second=0,microsecond=0)
                        qualifying=max((joined_day+timedelta(days=threshold)).timestamp(),[m['start'] for m in masses if m.get('attended') is True][required-1])
                        add('tenure_'+str(threshold),observation('membership','first_join',qualifying,threshold,first_join=joined,mass_count=required))
            if isinstance(returned,(int,float)):
                after=next((m for m in masses if m.get('attended') is True and m['start']>=returned),None)
                if after:add('returned',observation('mass',after['id'],after['start']))
        earned={}
        for number,title,en,category,condition,threshold in CATALOG:
            key='tenure_'+str(threshold) if condition=='tenure' else condition
            matches=[o for o in signals[key] if o['value']>=threshold]
            if matches:
                first=matches[0]
                # Cumulative milestones award once; repeatable battle/day badges
                # count independent sources, never repeated page visits.
                repeat=condition in ('battle_kills','battle_deaths','nine_zero','five_zero','no_battle','buzzer','commemorative')
                occurrences=len({(o['kind'],o['id']) for o in matches}) if repeat else len({o.get('day') for o in matches}) if condition=='day_kills' else 1
                earned[number]=dict(title=title,title_en=en,category=category,condition=condition,threshold=threshold,first=first,occurrences=occurrences)
        return earned,history

    def report(self,member,name,now=None,history=None):
        now=time.time() if now is None else now
        earned,history=self.evaluate(member,name,now,history)
        with self.db:
            existing={r[0] for r in self.db.execute('SELECT badge FROM honor_awards WHERE member=? AND active=1',(member,))}
            for number in existing-set(earned):
                self.db.execute('UPDATE honor_awards SET active=0 WHERE member=? AND badge=?',(member,number))
            for number,item in earned.items():
                reason=json.dumps(item,ensure_ascii=False)
                self.db.execute('''INSERT INTO honor_awards VALUES(?,?,?,?,?,?,NULL,NULL,1)
                  ON CONFLICT(member,badge) DO UPDATE SET occurrences=excluded.occurrences,active=1,
                  reason=excluded.reason,earned=excluded.earned''',(member,number,now,item['first']['at'],reason,item['occurrences']))
        rows=[]
        for number,acquired,earned_at,raw,occurrences,read_at,announced_at in self.db.execute('SELECT badge,acquired,earned,reason,occurrences,read_at,announced_at FROM honor_awards WHERE member=? AND active=1 ORDER BY acquired DESC,badge',(member,)):
            item=json.loads(raw)
            rows.append(dict(id=number,name=item['title'],name_en=item['title_en'],category=item['category'],condition=item['condition'],threshold=item['threshold'],evidence=item['first'],earned_at=earned_at,acquired_at=acquired,occurrences=occurrences,unread=read_at is None,announced=announced_at is not None,private=item['category']=='reminder'))
        return dict(viewer=dict(id=member,name=name),badges=rows,unread=sum(r['unread'] for r in rows),unannounced=[r['id'] for r in rows if not r['announced']],source='saved_battles_and_recorded_activities',rule=history.get('rule'),latest=history.get('latest'),day_basis='Beijing; cross-midnight/unknown-end battles excluded without event timestamps')

    def acknowledge(self,member,ids,kind='read'):
        if kind not in ('read','announced') or not isinstance(ids,list) or len(ids)>100 or any(type(i) is not int or not 1<=i<=40 for i in ids):
            raise ValueError('徽章记录无效。')
        column='read_at' if kind=='read' else 'announced_at'
        with self.db:
            for badge in set(ids):self.db.execute(f'UPDATE honor_awards SET {column}=COALESCE({column},?) WHERE member=? AND badge=? AND active=1',(time.time(),member,badge))
        return dict(ok=True)
