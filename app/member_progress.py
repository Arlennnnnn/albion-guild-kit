"""Derived weapon progress with durable battle evidence; no financial side effects."""
import json
from datetime import datetime, timedelta, timezone

from guild_battles import GuildBattleStats, moment, weapon_id
from guild_weapon_labels import WEAPON_NAMES

TIERS = [('iron', 2), ('bronze', 5), ('silver', 20), ('gold', 50), ('diamond', 100)]


class MemberProgress:
    CHOICES=(*WEAPON_NAMES,'BATTLE_MOUNT')
    def __init__(self, store, source=None):
        self.db, self.source = store, source or store
        store.executescript('''
          CREATE TABLE IF NOT EXISTS site_weapon_evidence(member TEXT,battle TEXT,weapon TEXT,at REAL,kills INTEGER,deaths INTEGER,PRIMARY KEY(member,battle));
          CREATE TABLE IF NOT EXISTS site_weapon_preferences(member TEXT PRIMARY KEY,weapon TEXT);
          CREATE TABLE IF NOT EXISTS site_mass_weapon_evidence(member TEXT,mass TEXT,weapon TEXT,kills INTEGER,deaths INTEGER,at REAL,PRIMARY KEY(member,mass));
          CREATE TABLE IF NOT EXISTS site_progress_settings(key TEXT PRIMARY KEY,value TEXT);
          CREATE TABLE IF NOT EXISTS site_preview_unlocks(member TEXT PRIMARY KEY,tier TEXT NOT NULL);
        ''')
        if 'at' not in {c[1] for c in store.execute('PRAGMA table_info(site_mass_weapon_evidence)')}:
            store.execute('ALTER TABLE site_mass_weapon_evidence ADD COLUMN at REAL')      # 旧库补上“这场 MASS 的开始时间”，用来算段位获得时间
            store.commit()
        row=store.execute("SELECT value FROM site_progress_settings WHERE key='initial_since'").fetchone()
        if not row:
            day=datetime.now(timezone(timedelta(hours=8))).replace(hour=0,minute=0,second=0,microsecond=0)
            store.execute('INSERT OR IGNORE INTO site_progress_settings VALUES(?,?)',('initial_since',str((day-timedelta(days=30)).timestamp())))
            store.commit()

    def report(self, member, name):
        history=GuildBattleStats(self.source).report(name)
        since=float(self.db.execute("SELECT value FROM site_progress_settings WHERE key='initial_since'").fetchone()[0])
        with self.db:
            for battle in history['battles']:
                if battle['me'] and battle['at']>=since:
                    row=battle['me']
                    self.db.execute('INSERT INTO site_weapon_evidence VALUES(?,?,?,?,?,?) ON CONFLICT(member,battle) DO UPDATE SET weapon=excluded.weapon,at=excluded.at,kills=excluded.kills,deaths=excluded.deaths',(member,battle['id'],row['weapon'],battle['at'],row['kills'],row['deaths']))
            # Only confirmed, sealed arrivals count. Signup alone and simulated
            # battle counts do not create achievement evidence.
            has_shared=self.db.execute("SELECT 1 FROM sqlite_master WHERE name='trial_state'").fetchone()
            shared=self.db.execute('SELECT data FROM trial_state WHERE id=1').fetchone() if has_shared else None
            if shared:
                activities=json.loads(shared[0]).get('activities',{})
                self.db.execute('DELETE FROM site_mass_weapon_evidence WHERE member=?',(member,))
                for mass_id,activity in activities.items():
                    state=activity.get('state') or {}
                    start=moment(str(activity.get('start',''))+':00+08:00')
                    finish=moment(state.get('sealedAt') or activity.get('sealedAt'))
                    if not state.get('sealed') or not state.get('arrived') or not since<=start<=finish or finish>datetime.now(timezone.utc).timestamp():continue
                    person=next((p for p in state.get('sealedSnapshot') or [] if str(p.get('name','')).casefold()==str(name).casefold()),None)
                    if not person or not person.get('equipment') or person.get('role')=='looter':continue
                    if any(b['me'] and start<=b['at']<=finish for b in history['battles']):continue
                    weapon=weapon_id(dict(role=person.get('role'),weapon={'type':person['equipment']}))
                    self.db.execute('INSERT INTO site_mass_weapon_evidence(member,mass,weapon,kills,deaths,at) VALUES(?,?,?,?,?,?)',(member,mass_id,weapon,0,0,start))
        current={w['id']:w for w in history['weapons']}
        counts={weapon:[count,kills or 0,deaths or 0,mass_count or 0] for weapon,count,kills,deaths,mass_count in self.db.execute('''SELECT weapon,COUNT(*),SUM(kills),SUM(deaths),SUM(is_mass) FROM (
          SELECT weapon,kills,deaths,0 AS is_mass FROM site_weapon_evidence WHERE member=?
          UNION ALL SELECT weapon,kills,deaths,1 AS is_mass FROM site_mass_weapon_evidence WHERE member=?) GROUP BY weapon''',(member,member))}
        # 预览/测试专用：site_preview_unlocks 里有这个成员时，把所有武器的出勤抬到该段位门槛。

        unlock=self.db.execute('SELECT tier FROM site_preview_unlocks WHERE member=?',(member,)).fetchone()
        if unlock and unlock[0] in dict(TIERS):
            floor=dict(TIERS)[unlock[0]]
            for weapon in [*WEAPON_NAMES,'BATTLE_MOUNT']:
                entry=counts.setdefault(weapon,[0,0,0,0])
                entry[0]=max(entry[0],floor)
        # 每个段位的获得时间：把这把武器的所有出战证据（战斗开始时间、MASS 开始时间）按时间排序，第 N 次出勤的时间就是达到“N 次”门槛的时间
        events={}
        for weapon,at in self.db.execute('SELECT weapon,at FROM site_weapon_evidence WHERE member=? UNION ALL SELECT weapon,at FROM site_mass_weapon_evidence WHERE member=?',(member,member)):
            if at:events.setdefault(weapon,[]).append(float(at))
        rows=[]
        for weapon,(count,kills,deaths,mass_count) in counts.items():
            times=sorted(events.get(weapon,[]))
            tier_dates={key:times[threshold-1] for key,threshold in TIERS if len(times)>=threshold}
            tier=next((tier for tier,threshold in reversed(TIERS) if count>=threshold),None)
            next_tier=next(((tier,threshold) for tier,threshold in TIERS if count<threshold),None)
            rows.append(dict(id=weapon,name='战争坐骑' if weapon=='BATTLE_MOUNT' else WEAPON_NAMES.get(weapon,'未识别武器'),attendance=count,kills=kills,deaths=deaths,mass_attendance=mass_count,tier=tier,tier_dates=tier_dates,eligible=True,next_tier=next_tier[0] if next_tier else None,next_count=next_tier[1] if next_tier else None,remaining=max(0,next_tier[1]-count) if next_tier else 0,historical_attendance=current.get(weapon,{}).get('attendance',0)))
        rows.sort(key=lambda r:(-r['attendance'],r['id']))
        # 主武器不看出勤，任何武器都能自己设；选了还没出勤过的武器就补一行 0 次
        preference=self.db.execute('SELECT weapon FROM site_weapon_preferences WHERE member=?',(member,)).fetchone()
        if preference and preference[0] in self.CHOICES and not any(r['id']==preference[0] for r in rows):
            weapon=preference[0];first=TIERS[0]
            rows.append(dict(id=weapon,name='战争坐骑' if weapon=='BATTLE_MOUNT' else WEAPON_NAMES.get(weapon,'未识别武器'),attendance=0,kills=0,deaths=0,mass_attendance=0,tier=None,tier_dates={},eligible=True,next_tier=first[0],next_count=first[1],remaining=first[1],historical_attendance=0))
        selected=preference[0] if preference and any(r['id']==preference[0] for r in rows) else next((r['id'] for r in rows),None)
        columns={row[1] for row in self.source.execute('PRAGMA table_info(roster)')}
        roster=[dict(id=i,name=n,active=bool(active)) for i,n,active in self.source.execute('SELECT id,name,'+('active' if 'active' in columns else '1')+' FROM roster')]
        return dict(viewer=dict(id=member,name=name),choices=list(self.CHOICES),rules=dict(TIERS),display_minimum='bronze',since=since,weapons=rows,selected=selected,me=history['me'],guild=history['guild'],members=history['members'],roster=roster,latest=history['latest'],source='saved_battles',preview_unlock=bool(unlock))

    def select(self,member,name,weapon):
        if weapon not in self.CHOICES:
            raise PermissionError('没有这把武器。')
        with self.db:self.db.execute('INSERT INTO site_weapon_preferences VALUES(?,?) ON CONFLICT(member) DO UPDATE SET weapon=excluded.weapon',(member,weapon))
        return self.report(member,name)
