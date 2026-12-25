"""拆卡：公会战绩卡抽卡（取代 loot 盲盒）。

规则：
- 每参加一场 MASS（组队完成时名单里算出勤的人），免费送 1 张抽卡券；1 张券 = 1 次五连抽（出 5 张卡）。
- 只有五连抽（取消单抽）。券用完花公会币抽，默认 1m 一次五连（；后台可调，设置项 pack_price）。
- 每次五连只要限量卡池里还有，必出 1 张限量卡；每张卡还有小概率出限量卡（默认 5%，后台可调）。
- 公会共享有限库存，每个编号只能抽走一次，所有卡都可赠送。击杀和出勤只生成库存，不能直接增加持有量。
- 签名卡满20场后仅本人可抽，抽中时定格，赠送后不补印。

扣 coin、扣券、发卡、限量卡编号归属都在同一个库（账户库）同一个事务里完成；coin 一次抽只写一条流水。
"""
import brand
from brand import T as _T
import json,secrets,time,uuid
from datetime import datetime,timedelta,timezone

import limited_cards

BJ=timezone(timedelta(hours=8))
WEIGHTS=(('N',50),('E',35),('X',15))     # 普通 50%，其余 50%；卡面三档 普通银 / 紫 / 红镭射
RARITY_NAME={'N':'COMMON 普通','R':'RARE 稀有','E':'EPIC 史诗','X':'LEGEND 传说','L':'LIMITED 限量'}     # R 只剩旧卡；不再用紫卡/红卡的叫法，统一成卡面上的 COMMON/EPIC/LEGEND/LIMITED
DEFAULTS={'pack_price':2_000_000,'limited_chance':5,'enabled':1,'staff_only':1,'id_chance':10,'silver_chance':20,'silver_chance_ticket':5,'mass_per_ticket':2,'ticket_epoch':0}   # mass_per_ticket：每出勤 2 场送 1 张券；ticket_epoch：从这个时间起的出勤才算进度   # id_chance：付费五连掉个性 ID 卡的概率（%）     # staff_only：正式先只对后台管理员开放
PACK=5
KIND_NAME={'silver':'银币卡','elder':'武器禅师','battle':'战报','mass':'MASS 纪念','best':'单场最佳','streak':'连续出勤','season':'S35 战绩卡','limited':'限量卡',
           'hunter':'猎手','first':'首战','weapon_rank':'武器段位','weapon_kill':'武器击杀','war_mount':'战坐','signature':'个人签名','attendance':'出勤里程碑','veteran':'2024 老兵','idstyle':'个性 ID'}
# 新增：猎手卡（同一个敌人被你亲手击杀 2/4/7 次各一张，普通/紫/红镭射）、首战卡（第一场战报普通、机器人记到的第一杀紫）、
# 热卡（一场战斗开打后 24 小时内，这场的战报卡和单场最佳卡出率 ×2）、个性 ID（有紫/红镭射/限量卡，报名位名字可以变色；限量款不带编号）。
HUNTER=((2,'N'),(4,'E'),(7,'X'))
HOT_HOURS,HOT_BOOST=24,2
STYLE_ORDER=('E','bubble','glitch','X','blaze','L','d1','d5','d10','d20k','d20g','d20n','d20i','d20p','d20')        # 个性 ID，越往后越稀有（auto 取最后一个）；d1/d5/d10 是捐赠档（100M/500M/1B），只能管理员发
_rand=secrets.SystemRandom()

class PackError(ValueError):pass

def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS cp_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
    db.execute('''CREATE TABLE IF NOT EXISTS cp_tickets(id TEXT PRIMARY KEY,member TEXT NOT NULL,amount INTEGER NOT NULL,
        reason TEXT NOT NULL,ref TEXT NOT NULL UNIQUE,operator TEXT NOT NULL,at REAL NOT NULL,data TEXT NOT NULL DEFAULT '{}')''')
    db.execute('CREATE INDEX IF NOT EXISTS cp_tickets_member ON cp_tickets(member)')
    db.execute('''CREATE TABLE IF NOT EXISTS cp_cards(member TEXT NOT NULL,key TEXT NOT NULL,kind TEXT NOT NULL,rarity TEXT NOT NULL,
        title TEXT NOT NULL,data TEXT NOT NULL,count INTEGER NOT NULL,first_at REAL NOT NULL,last_at REAL NOT NULL,PRIMARY KEY(member,key))''')
    db.execute('''CREATE TABLE IF NOT EXISTS cp_draws(id TEXT PRIMARY KEY,batch TEXT NOT NULL,member TEXT NOT NULL,at REAL NOT NULL,
        paid TEXT NOT NULL,cost INTEGER NOT NULL,key TEXT NOT NULL,kind TEXT NOT NULL,rarity TEXT NOT NULL,dup INTEGER NOT NULL)''')
    db.execute('CREATE INDEX IF NOT EXISTS cp_draws_member ON cp_draws(member,at)')
    # 每场战报里公会成员的个人数据，抽卡时增量建索引（不用每次翻全部战报）
    db.execute('''CREATE TABLE IF NOT EXISTS cp_battle_rows(battle TEXT NOT NULL,who TEXT NOT NULL,name TEXT NOT NULL,started TEXT NOT NULL,
        kills INTEGER NOT NULL,deaths INTEGER NOT NULL,fame INTEGER NOT NULL,PRIMARY KEY(battle,who))''')
    db.execute('CREATE INDEX IF NOT EXISTS cp_battle_who ON cp_battle_rows(who,started)')
    db.execute('CREATE TABLE IF NOT EXISTS cp_battle_done(battle TEXT PRIMARY KEY)')
    db.execute('CREATE TABLE IF NOT EXISTS cp_style(member TEXT PRIMARY KEY,style TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS cp_release(edition TEXT NOT NULL,serial INTEGER NOT NULL,at REAL NOT NULL,PRIMARY KEY(edition,serial))')   # 限量卡放出时间
    # 个性 ID 卡（）：只在公会币 付费五连里掉，抽到哪款解锁哪款；不能送人。source=draw 抽到，legacy=改规则前已解锁的保留
    db.execute('''CREATE TABLE IF NOT EXISTS cp_idcards(member TEXT NOT NULL,style TEXT NOT NULL,name TEXT NOT NULL,at REAL NOT NULL,
        source TEXT NOT NULL,batch TEXT,PRIMARY KEY(member,style))''')
    if not db.execute("SELECT 1 FROM cp_settings WHERE key='id_migrated'").fetchone():
        _legacy_styles(db);db.execute("INSERT OR REPLACE INTO cp_settings VALUES('id_migrated','1')")
    import shared_cards
    shared_cards.tables(db)

# 银币卡（）：每包按概率出 1 张，用券的包概率低一些；抽到自动给公会币 入账。面额：[金额, 权重, 稀有度档]
SILVER_TIERS=((100_000,60,'R'),(500_000,22,'E'),(1_000_000,15,'X'),(10_000_000,3,'L'))
DECIMAL_KEYS=('id_chance','silver_chance','silver_chance_ticket')
def silver_label(amount):
    amount=int(amount);return '%gM'%(amount/1e6) if amount>=1_000_000 else '%dK'%(amount//1000)

def _chance(value,name):
    try:value=round(float(value),1);value=int(value) if value==int(value) else value
    except (TypeError,ValueError,OverflowError):raise PackError(name+'要填 0–100 的数字（最多一位小数）。')
    if not 0<=value<=100 or value!=value:raise PackError(name+'在 0–100 之间（最多一位小数）。')
    return value

def settings(db):
    tables(db)
    out=dict(DEFAULTS)
    for k,v in db.execute('SELECT key,value FROM cp_settings'):
        if k in out:
            try:out[k]=int(v)
            except ValueError:
                if k in DECIMAL_KEYS:
                    try:out[k]=float(v)
                    except ValueError:pass
    out['price']=out['pack_price']     # 一次五连的价格（旧的 price 键是单张价，已不用）
    return out

def save_settings(db,price,limited_chance,enabled,staff_only=None,id_chance=None,silver_chance=None,silver_chance_ticket=None):
    try:price,limited_chance=int(price),int(limited_chance)
    except (TypeError,ValueError):raise PackError('价格和概率要填整数。')
    if not 0<=price<=1_000_000_000:raise PackError('价格不正确。')
    if not 0<=limited_chance<=100:raise PackError('限量卡概率在 0–100 之间。')
    tables(db)
    with db:
        for k,v in (('pack_price',price),('limited_chance',limited_chance),('enabled',1 if enabled else 0)):
            db.execute('INSERT OR REPLACE INTO cp_settings VALUES(?,?)',(k,str(v)))
        if staff_only is not None:db.execute('INSERT OR REPLACE INTO cp_settings VALUES(?,?)',('staff_only','1' if staff_only else '0'))
        for key,value,name in (('id_chance',id_chance,'个性 ID 卡概率'),('silver_chance',silver_chance,'付费包银币卡概率'),('silver_chance_ticket',silver_chance_ticket,'用券包银币卡概率')):
            if value is not None:db.execute('INSERT OR REPLACE INTO cp_settings VALUES(?,?)',(key,str(_chance(value,name))))
    return settings(db)

def is_staff(db,member):
    """后台管理员：设过后台密码或被授权的成员（dashboard_passwords / dashboard_delegates）。"""
    row=db.execute('SELECT kook,COALESCE(discord,\'\') FROM roster WHERE id=?',(str(member),)).fetchone()
    if not row:return False
    users=[u for u in (str(row[0] or ''),'dc:'+row[1] if row[1] else '') if u]
    has=lambda t:db.execute("SELECT 1 FROM sqlite_master WHERE name=?",(t,)).fetchone()
    if users and has('dashboard_passwords') and db.execute("SELECT 1 FROM dashboard_passwords WHERE user IN (%s) AND (granted=1 OR password<>'')"%','.join('?'*len(users)),users).fetchone():return True
    return bool(has('dashboard_delegates') and db.execute('SELECT 1 FROM dashboard_delegates WHERE member=?',(str(member),)).fetchone())

def visible_to(db,member):
    """成员站能不能看到战卡：开了“仅管理员可见”时，只有后台管理员能看到入口、能调拆卡接口。"""
    return not settings(db)['staff_only'] or is_staff(db,member)

# ---- 抽卡券 ----
def tickets(db,member):
    tables(db)
    return db.execute('SELECT COALESCE(SUM(amount),0) FROM cp_tickets WHERE member=?',(member,)).fetchone()[0]

def grant_mass_ticket(db,member,activity,day,label,operator,now=None,role='',weapon=''):
    """MASS 出勤送 1 张券。同一场同一人只送一次；不提交事务，跟着调用方的事务走。返回是否新送了。
    role/weapon：这个人在组队名单里的岗位和装备（战坐卡按 role=battle_mount 的券计数，weapon 是报的坐骑）。"""
    tables(db)
    ref='mass-%s-%s'%(activity,member)
    if db.execute('SELECT 1 FROM cp_tickets WHERE ref=?',(ref,)).fetchone():return False
    d=dict(activity=str(activity),day=str(day),label=str(label))
    if role:d.update(role=str(role),weapon=str(weapon or ''))
    now=time.time() if now is None else now
    # 每场出勤都记一行（战坐卡、MASS 纪念卡、出勤王按它计数），但只有凑满 mass_per_ticket 场的那一行才给 1 张券（amount=1，其余 amount=0）
    n=mass_progress(db,member,now)['count']+1;per=max(1,settings(db).get('mass_per_ticket',2))
    db.execute('INSERT INTO cp_tickets VALUES(?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,1 if n%per==0 else 0,'MASS 出勤 · %s %s'%(day,label),ref,str(operator or ''),
        now,json.dumps(d,ensure_ascii=False)))
    return True

def mass_progress(db,member,now=None):
    """从 ticket_epoch 起这个人出勤了几场、离下一张券还差几场。"""
    cfg=settings(db);per=max(1,cfg.get('mass_per_ticket',2))
    n=db.execute("SELECT COUNT(*) FROM cp_tickets WHERE member=? AND (ref LIKE 'mass-%' OR ref LIKE 'masscarry-%') AND at>=?",(member,cfg.get('ticket_epoch',0))).fetchone()[0]   # masscarry：清券时结转的零头场次
    return dict(count=n,per=per,need=per-n%per)

def grant_tickets(db,member,amount,reason,operator):
    """管理员手动发券/扣券。"""
    tables(db)
    if type(amount) is not int or amount==0 or abs(amount)>100:raise PackError('券数填 1–100（扣券填负数）。')
    reason=str(reason or '').strip();operator=str(operator or '').strip()
    if not reason or len(reason)>100:raise PackError('请写原因。')
    if not db.execute('SELECT 1 FROM roster WHERE id=?',(member,)).fetchone():raise PackError('找不到这个成员。')
    with db:
        if amount<0 and tickets(db,member)+amount<0:raise PackError('这个成员的券不够扣。')
        db.execute('INSERT INTO cp_tickets VALUES(?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,amount,reason,'manual-'+uuid.uuid4().hex,operator,time.time(),'{}'))
    return {'ok':True,'tickets':tickets(db,member)}

# ---- 可以出的战绩卡 ----
def _index_battles(db):
    for bid,raw in db.execute('SELECT battle,data FROM squad_snapshots WHERE battle NOT IN (SELECT battle FROM cp_battle_done)').fetchall():
        try:data=json.loads(raw)
        except ValueError:data={}
        started=str(data.get('startedAt') or '')
        rows={}
        for p in data.get('players') or []:
            if str(p.get('guildName','')).casefold()!=_T('⟦game⟧').casefold() or not p.get('name'):continue
            rows[p['name'].casefold()]=(str(bid),p['name'].casefold(),p['name'],started,int(p.get('kills') or 0),int(p.get('deaths') or 0),int(p.get('killFame') or 0))
        db.execute('INSERT OR IGNORE INTO cp_battle_done VALUES(?)',(str(bid),))
        db.executemany('INSERT OR REPLACE INTO cp_battle_rows VALUES(?,?,?,?,?,?,?)',list(rows.values()))

def _day(started):
    try:return datetime.fromisoformat(started.replace('Z','+00:00')).astimezone(BJ).date()
    except ValueError:return None

def _kill_rows(kill_db,member):
    if kill_db is None:return []
    try:return kill_db.execute('SELECT event_id,at,victim_id,victim_name,victim_guild,victim_ip,killer_weapon,victim_weapon,fame FROM guild_kill_events WHERE killer_id=? ORDER BY at',(str(member),)).fetchall()
    except Exception:return []      # 没有击杀记录表（新库/测试）就不出猎手和首杀

def _kill_cards(kill_rows,out):
    if not kill_rows:return
    e=kill_rows[0]
    out['E'].append(dict(key='first:kill',kind='first',rarity='E',title='首杀 · %s'%e[3],
        data=dict(what='kill',event_id=e[0],at=e[1],victim=e[3],victim_guild=e[4] or '',victim_ip=e[5],killer_weapon=e[6] or '',victim_weapon=e[7] or '',fame=e[8])))
    by={}
    for r in kill_rows:by.setdefault(r[2],[]).append(r)
    for vid,rs in by.items():
        weapons={}
        for r in rs:weapons[r[6] or '']=weapons.get(r[6] or '',0)+1
        for need,rarity in HUNTER:
            if len(rs)<need:break
            out[rarity].append(dict(key='hunter:%s:%d'%(vid,need),kind='hunter',rarity=rarity,title='猎手 · %s ×%d'%(rs[-1][3],need),
                data=dict(victim=rs[-1][3],guild=rs[-1][4] or '',need=need,times=len(rs),first=rs[0][1],last=rs[need-1][1],
                          days=[r[1] for r in rs][:12],weapon=max(weapons,key=weapons.get),victim_weapon=rs[need-1][7] or '',fame=sum(r[8] or 0 for r in rs[:need]))))

def candidates(db,member,name,kill_db=None,*,guild_days=None):
    """这个成员为公会池提供的战绩卡：{稀有度: [卡]}。kill_db 给了才有猎手卡和首杀卡（击杀记录存在 MASS 库）。"""
    if guild_days is None and db.execute("SELECT 1 FROM sqlite_master WHERE name='squad_snapshots'").fetchone():_index_battles(db)
    out={'N':[],'E':[],'X':[]}
    rows=db.execute('SELECT battle,started,kills,deaths,fame FROM cp_battle_rows WHERE who=? ORDER BY started',(name.casefold(),)).fetchall()
    # 战报卡按天：这个人当天打的所有战斗加在一起算一张（击杀、死亡、声望合计），当天 10 杀紫、20 杀红镭射
    byday={}
    for bid,started,k,d,f in rows:
        day=_day(started)
        if not day:continue
        x=byday.setdefault(day,dict(day=day.isoformat(),started=started,last=started,battles=0,ids=[],kills=0,deaths=0,fame=0))
        x['battles']+=1;x['ids'].append(bid);x['kills']+=k;x['deaths']+=d;x['fame']+=f;x['last']=max(x['last'],started)
    for day,x in sorted(byday.items()):
        r=_tier(x['kills'],10,20);x['ids']=x['ids'][-12:]
        out[r].append(dict(key='day:'+x['day'],kind='battle',rarity=r,title='%s 战报 · %d 场 %d 杀 %d 死'%(day.strftime('%m.%d'),x['battles'],x['kills'],x['deaths']),data=x))
    if rows:
        bid,started,k,d,f=rows[0]
        out['N'].append(dict(key='first:battle',kind='first',rarity='N',title='首战 · %s'%(_day(started).strftime('%Y.%m.%d') if _day(started) else ''),
            data=dict(what='battle',battle=bid,started=started,kills=k,deaths=d,fame=f)))
    krows=_kill_rows(kill_db,member);_kill_cards(krows,out)
    if rows:
        bid,started,k,d,f=max(rows,key=lambda r:(r[4],r[2]))
        if f>0:
            bday=_day(started);night=[r[4] for r in rows if _day(r[1])==bday]          # 当晚每场的击杀声望（卡面柱状图）
            out[_tier(f,3_000_000,10_000_000)].append(dict(key='best:'+bid,kind='best',rarity=_tier(f,3_000_000,10_000_000),title='单场最佳 · 击杀声望 %s'%_m(f),
                data=dict(battle=bid,started=started,kills=k,deaths=d,fame=f,night=night[-8:])))
        # 连续出勤按“公会有打的日子”算：全公会都没打的日子（集体休息）跳过，不算断开
        if guild_days is None:guild_days=sorted({x for x in (_day(r[0]) for r in db.execute('SELECT DISTINCT started FROM cp_battle_rows')) if x})
        pos={d:i for i,d in enumerate(guild_days)}
        days=sorted({x for x in (_day(r[1]) for r in rows) if x in pos})
        best=run=1;best_end=days[0] if days else None
        for a,b in zip(days,days[1:]):
            run=run+1 if pos[b]-pos[a]==1 else 1
            if run>best:best,best_end=run,b
        if best>=3:
            on=days[days.index(best_end)-best+1:days.index(best_end)+1]           # 卡面日历：出勤的日子和中间的集体休息日
            rest=[(on[0]+timedelta(days=i)) for i in range((best_end-on[0]).days+1)]
            rest=[x.isoformat() for x in rest if x not in pos]
            out[_tier(best,7,14)].append(dict(key='streak:%d'%best,kind='streak',rarity=_tier(best,7,14),title='连续 %d 天出现在战场'%best,
                data=dict(days=best,until=best_end.isoformat(),on=[x.isoformat() for x in on],rest=rest)))
    masses=0
    for ref,data,at in db.execute("SELECT ref,data,at FROM cp_tickets WHERE member=? AND ref LIKE 'mass-%' ORDER BY at",(member,)):
        d=json.loads(data or '{}');masses+=1;d['n']=masses
        r='X' if masses%50==0 else 'E' if masses%10==0 else 'N'          # 第 10、20… 次 MASS 紫，第 50、100… 次红镭射
        out[r].append(dict(key='mass:'+d.get('activity',ref),kind='mass',rarity=r,title='MASS 纪念 · %s %s'%(d.get('day',''),d.get('label','')),data=d))
    for c in elder_cards(db,member,name):out['X'].append(c)
    for c in weapon_cards(db,member,name,krows):out[c['rarity']].append(c)
    for c in mount_cards(db,member,name):out[c['rarity']].append(c)
    battles=len({r[0] for r in rows})
    for need,rarity in SEASON_TIERS:                 # 赛季卡按本赛季出勤场次分档：到线就多一张高档赛季卡可抽
        if battles>=need:
            out[rarity].append(dict(key='season:s35:%d'%need,kind='season',rarity=rarity,title='S35 赛季卡 · 出勤 %d 场'%need,
                data=dict(battles=battles,masses=masses,need=need)))
    return out

ELDER=100            # 武器禅师：这把武器出勤满 100 次（和成员站武器段位一致：老手2/专家5/大师20/宗师50/禅师100）

def elder_cards(db,member,name=''):
    """到禅师的每把武器一张禅师卡（红镭射档）。只读武器出勤证据，不写库；战争坐骑没有武器图标，不出。
    测试库 site_preview_unlocks 设成 diamond 的成员：自己用过的武器都当作已到禅师（只为预览，正式库没有这张表的数据）。"""
    have={n for n, in db.execute("SELECT name FROM sqlite_master WHERE name IN ('site_weapon_evidence','site_mass_weapon_evidence','site_preview_unlocks')")}
    if not {'site_weapon_evidence','site_mass_weapon_evidence'}<=have:return []
    events={}
    for weapon,at in db.execute('SELECT weapon,at FROM site_weapon_evidence WHERE member=? UNION ALL SELECT weapon,at FROM site_mass_weapon_evidence WHERE member=?',(member,member)):
        events.setdefault(weapon,[]).append(float(at or 0))
    preview='site_preview_unlocks' in have and db.execute("SELECT 1 FROM site_preview_unlocks WHERE member=? AND tier='diamond'",(member,)).fetchone()
    out=[]
    for weapon,times in sorted(events.items()):
        if weapon in ('BATTLE_MOUNT','UNKNOWN') or not weapon.startswith('T8_'):continue
        times.sort()
        if len(times)>=ELDER:at=times[ELDER-1]
        elif preview:at=times[-1]
        else:continue
        out.append(dict(key='elder:'+weapon,kind='elder',rarity='X',title='武器禅师 · '+_weapon_name(weapon),data=dict(weapon=weapon,at=at,n=len(times),name=name)))
    return out

WEAPON_RANK=((10,'N','EXPERT'),(30,'E','MASTER'),(70,'X','GRANDMASTER'))   # 武器段位卡（）：专家10 普通 / 大师30 紫 / 宗师70 红镭射；禅师100 是上面的武器禅师卡
WEAPON_KILL=((10,'N'),(25,'E'),(50,'X'),(100,'X'),(200,'X'),(300,'X'),(500,'X'),(1000,'X'))   # 武器击杀卡：同一把武器累计击杀 10 普通 / 25 紫 / 50 起红镭射，50、100、200、300、500、1000 各一张（用户 12-14 定）

def _norm_weapon(w):
    w=(w or '').split('@')[0]
    return 'T8_'+w[3:] if len(w)>3 and w[0]=='T' and w[1].isdigit() and w[2]=='_' else w

def weapon_cards(db,member,name='',kill_rows=()):
    """武器段位卡和武器击杀卡：每把武器每到一档一张。只读武器出勤证据（战报 + MASS），坐骑和未知武器不出。
    击杀卡卡面的最高装等、声望取公会击杀记录里用这把武器的击杀；没有记录就不印这两项。"""
    have={n for n, in db.execute("SELECT name FROM sqlite_master WHERE name IN ('site_weapon_evidence','site_mass_weapon_evidence')")}
    if have!={'site_weapon_evidence','site_mass_weapon_evidence'}:return []
    events={}
    for weapon,at,kills in db.execute('SELECT weapon,at,kills FROM site_weapon_evidence WHERE member=? UNION ALL SELECT weapon,at,kills FROM site_mass_weapon_evidence WHERE member=?',(member,member)):
        events.setdefault(weapon,[]).append((float(at or 0),max(0,int(kills or 0))))
    feed={}
    for r in kill_rows or ():feed.setdefault(_norm_weapon(r[6]),[]).append(r)
    out=[]
    for weapon,rows in sorted(events.items()):
        if weapon in ('BATTLE_MOUNT','UNKNOWN') or not weapon.startswith('T8_'):continue
        rows.sort();label=_weapon_name(weapon);total=sum(k for _,k in rows)
        first_kill=next((at for at,k in rows if k>0),None)
        for need,rarity,rank in WEAPON_RANK:
            if len(rows)<need:break
            out.append(dict(key='wrank:%s:%d'%(weapon,need),kind='weapon_rank',rarity=rarity,title='武器段位 · %s %d 场'%(label,need),
                data=dict(weapon=weapon,need=need,rank=rank,at=rows[need-1][0],battles=len(rows),kills=total,first=rows[0][0],name=name)))
        fk=feed.get(weapon,[])
        run=0
        for at,k in rows:
            before=run;run+=k
            for need,rarity in WEAPON_KILL:
                if before<need<=run:
                    out.append(dict(key='wkill:%s:%d'%(weapon,need),kind='weapon_kill',rarity=rarity,title='武器击杀 · %s %d 杀'%(label,need),
                        data=dict(weapon=weapon,need=need,at=at,kills=total,battles=len(rows),first=first_kill,name=name,
                                  top_ip=max((r[5] or 0 for r in fk),default=0) or None,fame=sum(r[8] or 0 for r in fk) or None)))
    return out

WAR_MOUNT=((5,'N'),(20,'E'),(50,'X'),(100,'X'))   # 战坐卡（）：确认到场的战争坐骑场次 5 普通 / 20 紫 / 50、100 红镭射；100 档是“号令猛犸”
MAMMOTH='T8_MOUNT_MAMMOTH_BATTLE'
_ACT_CACHE={}

def _signup_mounts(db,name):
    """封存报名名单里这个人报的具体战争坐骑：[(开始, 封存, 坐骑ID)]。报的是通用“战争坐骑”的不记。"""
    raw=limited_cards.mass_raw(db)      # 正式在 mass.sqlite3（按文件修改时间缓存）
    if not raw:return []
    from guild_battles import moment
    if _ACT_CACHE.get('parsed')!=raw:
        _ACT_CACHE.update(parsed=raw,acts=list((json.loads(raw).get('activities') or {}).values()))
    out=[]
    for activity in _ACT_CACHE['acts']:
        state=activity.get('state') or {}
        if not state.get('sealed') or not state.get('arrived'):continue
        p=next((p for p in state.get('sealedSnapshot') or [] if str(p.get('name','')).casefold()==str(name).casefold()),None)
        eq=str((p or {}).get('equipment') or '')
        if not p or p.get('role') not in ('battle_mount','battlemount') or 'MOUNT' not in eq or eq=='BATTLE_MOUNT':continue
        start=moment(str(activity.get('start',''))+':00+08:00');finish=moment(state.get('sealedAt') or activity.get('sealedAt'))
        if start and finish:out.append((start,finish,eq))
    return out

def _mount_name(mount):
    try:
        from mass_assets import EQUIPMENT
        return next((w['name'].rstrip('。') for w in EQUIPMENT if w['id']==mount),'战争坐骑')
    except ImportError:return '战争坐骑'

def _mass_mount_sessions(db,member):
    """组队名单里坐战坐岗位、并且领到出勤券（自己报名·按时·到场）的 MASS：[(那天中午的时间戳, 日期, 坐骑ID或空)]。"""
    out=[]
    for data, in db.execute("SELECT data FROM cp_tickets WHERE member=? AND ref LIKE 'mass-%'",(member,)):
        try:d=json.loads(data or '{}')
        except ValueError:continue
        if d.get('role') not in ('battle_mount','battlemount'):continue
        try:at=datetime.fromisoformat(str(d.get('day'))[:10]+'T12:00:00+08:00').timestamp()
        except ValueError:continue
        w=str(d.get('weapon') or '')
        out.append((at,str(d.get('day'))[:10],w if 'MOUNT' in w and w!='BATTLE_MOUNT' else ''))
    return sorted(out)

def mount_cards(db,member,name=''):
    """战坐卡（按组队名单计）：战坐场次 = 组队名单里坐战坐岗位并领到出勤券的 MASS + 战报里骑战争坐骑的场次（同一天已有 MASS 的战报不重复算）。
    卡上的坐骑取达档那一场报的坐骑；那场没写具体坐骑就用这个人最常报的；一次都没报过就用号令猛犸。100 档固定号令猛犸。"""
    mass=_mass_mount_sessions(db,member)
    days={d for _,d,_ in mass}
    ev=[]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='site_weapon_evidence'").fetchone():
        for at, in db.execute("SELECT at FROM site_weapon_evidence WHERE member=? AND weapon='BATTLE_MOUNT'",(member,)):
            at=float(at or 0);d=datetime.fromtimestamp(at,BJ).date().isoformat()
            if d not in days:ev.append((at,d,''))
    sessions=sorted(mass+ev)
    if len(sessions)<WAR_MOUNT[0][0]:return []
    count={}
    for _,_,m in mass:
        if m:count[m]=count.get(m,0)+1
    for _,_,m in _signup_mounts(db,name):count[m]=count.get(m,0)+1
    usual=max(sorted(count),key=lambda m:count[m]) if count else MAMMOTH
    out=[]
    for need,rarity in WAR_MOUNT:
        if len(sessions)<need:break
        at,_,m=sessions[need-1]
        mount=MAMMOTH if need==100 else (m or usual)
        out.append(dict(key='wmount:%d'%need,kind='war_mount',rarity=rarity,title='战坐 · %d 场%s'%(need,' · 号令猛犸' if need==100 else ''),
            data=dict(need=need,at=at,battles=len(sessions),first=sessions[0][0],mount=mount,mount_name=_mount_name(mount),name=name)))
    return out

def _weapon_name(weapon):
    try:
        from guild_weapon_labels import WEAPON_NAMES
        return WEAPON_NAMES.get(weapon,weapon)
    except ImportError:return weapon

def _tier(v,purple,red):return 'X' if v>=red else 'E' if v>=purple else 'N'

def _m(n):return '%.1fM'%(n/1e6) if n>=1e6 else '%dK'%round(n/1e3)

SEASON_TIERS=((20,'E'),(50,'X'))                # 本赛季参战 20 场起紫，50 场起红镭射；不到 20 场只有兜底的普通赛季卡
SEASON=dict(key='season:s35',kind='season',rarity='N',title=_T('S35 ⟦guild⟧战绩卡'),data={})

# ---- 抽卡 ----
def _choice(cards,hot):
    return _rand.choices(cards,weights=[HOT_BOOST if c['key'] in hot else 1 for c in cards])[0]

def _pick(cands,owned,rarity,hot=()):
    order=['N','E','X'];i=order.index(rarity)
    for r in order[i::-1]:                          # 抽到哪档就出哪档：先出这一档没有的卡，这档都有了出这档的重复卡；
        fresh=[c for c in cands[r] if c['key'] not in owned]     # 这一档根本没有卡时才往下一档找（不再把稀有降成普通新卡）
        if fresh:return _choice(fresh,hot),False
        if cands[r]:return _choice(cands[r],hot),True
    return SEASON,SEASON['key'] in owned

def _started_ts(started):
    try:return datetime.fromisoformat(str(started).replace('Z','+00:00')).timestamp()
    except ValueError:return 0

def hot_keys(cands,now):
    """热卡：开打 24 小时内的战斗，它所在那天的战报卡、它的单场最佳卡。"""
    return {c['key'] for r in cands for c in cands[r] if c['kind'] in ('battle','best') and 0<=now-_started_ts(c['data'].get('last') or c['data'].get('started'))<HOT_HOURS*3600}

def hot_info(db,member,name,now=None):
    """战卡页顶上的热卡提示：公会最近一场 24 小时内的战斗。"""
    now=time.time() if now is None else now
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='squad_snapshots'").fetchone():_index_battles(db)
    row=db.execute('SELECT battle,started FROM cp_battle_rows ORDER BY started DESC LIMIT 1').fetchone()
    if not row or not 0<=now-_started_ts(row[1])<HOT_HOURS*3600:return None
    mine=db.execute('SELECT 1 FROM cp_battle_rows WHERE battle=? AND who=?',(row[0],str(name).casefold())).fetchone()
    return dict(battle=row[0],started=row[1],until=_started_ts(row[1])+HOT_HOURS*3600,boost=HOT_BOOST,mine=bool(mine))

# ---- 个性 ID ----
ID_WEIGHTS=(('E',40),('bubble',20),('glitch',20),('X',10),('blaze',5),('L',5))      # 付费包掉 ID 卡时各款的权重；已有的款不再掉（新款进池，捐赠档不进）
ID_NAME={'E':'史诗款','X':'传说款','L':'限量款','bubble':'泡泡款','glitch':'故障款','blaze':'炎魂款','d1':'白金款','d5':'黄金款','d10':'至尊款','d20':'帝王款','d20k':'帝王款 · 黑金','d20g':'帝王款 · 祖母绿','d20n':'帝王款 · 午夜蓝','d20i':'帝王款 · 象牙白','d20p':'帝王款 · 紫金'}
DONOR_STYLES=('d1','d5','d10','d20')      # d20 帝王 = 累计捐款 2B 以上（B2 酒红金名牌）
D20_COLORS=('d20k','d20g','d20n','d20i','d20p')      # 帝王款一次解锁的其他配色，可在个性 ID 里切换；默认酒红金（d20 排在最后，auto 取它）
def _expand(have):
    have=set(have)
    if 'd20' in have:have|=set(D20_COLORS)
    return have

def grant_idcard(db,member,style,operator=''):
    """管理员直接发个性 ID 卡（捐赠档、补偿）。已有的款不重复发。"""
    tables(db)
    if style not in STYLE_ORDER or style in D20_COLORS:raise PackError('没有这种样式。')
    row=db.execute('SELECT name FROM roster WHERE id=?',(str(member),)).fetchone()
    if not row:raise PackError('名册里没有这个成员。')
    with db:n=db.execute('INSERT OR IGNORE INTO cp_idcards VALUES(?,?,?,?,?,?)',(str(member),style,row[0],time.time(),'grant',str(operator or '')[:40] or None)).rowcount
    return dict(member=str(member),name=row[0],style=style,granted=bool(n))
def revoke_idcard(db,member,style):
    """收回管理员发放的个性 ID 卡（只收 source='grant' 的；抽到的不动）。选着这款的人自动回到最稀有的已有款。"""
    tables(db)
    if style not in STYLE_ORDER:raise PackError('没有这种样式。')
    with db:n=db.execute("DELETE FROM cp_idcards WHERE member=? AND style=? AND source='grant'",(str(member),style)).rowcount
    if not n:raise PackError('这个成员没有管理员发放的这一款。')
    return dict(member=str(member),style=style,revoked=True)
def donor_list(db):
    """捐赠档名单：每人一行，列出已发的捐赠款和最高档。"""
    tables(db);rank={s:i for i,s in enumerate(DONOR_STYLES)};out={}
    for m,st,nm,at,op in db.execute('SELECT i.member,i.style,COALESCE(r.name,i.name),i.at,i.batch FROM cp_idcards i LEFT JOIN roster r ON r.id=i.member WHERE i.style IN (%s) ORDER BY i.at'%','.join('?'*len(DONOR_STYLES)),DONOR_STYLES):
        o=out.setdefault(m,dict(member=m,name=nm,styles=[],top='',at=at,by=op or ''))
        o['styles'].append(st);o['at']=max(o['at'],at)
        if not o['top'] or rank[st]>rank[o['top']]:o['top']=st;o['by']=op or o['by']
    return sorted(out.values(),key=lambda o:(-rank[o['top']],o['name'].casefold()))
def _legacy_styles(db):
    """改规则前按“手里有 EPIC/LEGEND/限量卡”已解锁的款，一次性记成 legacy ID 卡（用户定：已解锁的保留）。"""
    have={}
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='cp_pool'").fetchone():
        for m,n,r in db.execute("SELECT DISTINCT owner,owner_name,rarity FROM cp_pool WHERE owner IS NOT NULL AND rarity IN ('E','X')"):have.setdefault(m,[n,set()])[1].add(r)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='limited_cards'").fetchone():
        for m,n in db.execute('SELECT DISTINCT holder_id,holder_name FROM limited_cards WHERE holder_id IS NOT NULL'):have.setdefault(m,[n,set()])[1].add('L')
    now=time.time()
    for m,(n,ss) in have.items():
        for st in ss:db.execute('INSERT OR IGNORE INTO cp_idcards VALUES(?,?,?,?,?,?)',(str(m),st,n or '',now,'legacy',None))

def style_unlocked(db,member):
    have=_expand(r for r, in db.execute('SELECT style FROM cp_idcards WHERE member=?',(str(member),)))
    return [s for s in STYLE_ORDER if s in have]

def id_cards(db,member):
    """卡册里的个性 ID 卡。"""
    out=[]
    for st,name,at,src in db.execute('SELECT style,name,at,source FROM cp_idcards WHERE member=? ORDER BY at',(str(member),)):
        out.append(dict(key='idstyle:'+st,kind='idstyle',rarity=st,title='个性 ID · '+ID_NAME.get(st,st),count=1,first_at=at,
                        data=dict(style=st,name=name,at=at,source=src)))
    return out

def style_of(db,member):
    tables(db);unlocked=style_unlocked(db,member)
    row=db.execute('SELECT style FROM cp_style WHERE member=?',(member,)).fetchone();choice=row[0] if row else 'auto'
    s='' if choice=='none' else (choice if choice in unlocked else (unlocked[-1] if unlocked else ''))
    return dict(choice=choice,style=s,unlocked=unlocked)      # 限量款不带编号

def set_style(db,member,style):
    tables(db);style=str(style or '')
    if style not in ('auto','none',*STYLE_ORDER):raise PackError('没有这种样式。')
    if style in STYLE_ORDER and style not in style_unlocked(db,member):raise PackError('还没有解锁这种样式：付费五连有机会掉落个性 ID 卡。')
    with db:db.execute('INSERT OR REPLACE INTO cp_style VALUES(?,?)',(member,style))
    return style_of(db,member)

def name_styles(db):
    """所有在会成员的名字样式 {名字小写: {s, b}}，报名位/名单给名字上色用。只返回有样式的人。"""
    tables(db)
    best={}
    for m,r in db.execute('SELECT member,style FROM cp_idcards'):best.setdefault(m,set()).add(r)
    pick=dict(db.execute('SELECT member,style FROM cp_style'))
    out={}
    for mid,name in db.execute('SELECT id,name FROM roster WHERE active=1'):
        own=_expand(best.get(mid,()));have=[s for s in STYLE_ORDER if s in own];c=pick.get(mid,'auto')
        s='' if c=='none' else (c if c in have else (have[-1] if have else ''))
        if s:out[str(name).casefold()]=dict(s=s)
    return out

def _roll():
    n=_rand.randrange(sum(w for _,w in WEIGHTS))
    for r,w in WEIGHTS:
        if n<w:return r
        n-=w
    return 'N'

def _pool(db,now=None):
    """可抽的限量卡：没人持有、并且已经放出（cp_release 里没排期，或排期时间已到）。"""
    now=time.time() if now is None else now
    return db.execute('SELECT c.edition,c.serial FROM limited_cards c LEFT JOIN cp_release r ON r.edition=c.edition AND r.serial=c.serial '
                      'WHERE c.source IS NULL AND (r.at IS NULL OR r.at<=?) ORDER BY c.edition,c.serial',(now,)).fetchall()

# ---- 限量卡分批放出（分 12 周放完）----
RELEASE_WEEKS=12
def _monday(ts):
    """ts 所在周的北京时间周一 0 点。"""
    import datetime as _dt
    bj=_dt.timezone(_dt.timedelta(hours=8));d=_dt.datetime.fromtimestamp(ts,bj).replace(hour=0,minute=0,second=0,microsecond=0)
    return (d-_dt.timedelta(days=d.weekday())).timestamp()

def schedule_release(db,weeks=RELEASE_WEEKS,now=None):
    """把现在没人持有的限量卡按期分到 weeks 周：第 0 周马上放，之后每周一北京时间 0 点放下一批。
    每期按编号均匀打散到各周（张数少于周数的期隔几周放一张），所以每周各期都按比例有。重新排会覆盖旧排期。"""
    tables(db);now=time.time() if now is None else now;weeks=max(1,int(weeks))
    start=_monday(now);free={}
    for e,s in db.execute('SELECT edition,serial FROM limited_cards WHERE source IS NULL ORDER BY edition,serial'):free.setdefault(e,[]).append(s)
    with db:
        db.execute('DELETE FROM cp_release')
        for k,(e,ss) in enumerate(sorted(free.items())):
            n=len(ss)
            for i,s in enumerate(ss):
                w=(i*weeks//n+k)%weeks if n<weeks*2 else i*weeks//n     # 张数少的期按期错开起始周，避免所有 10 张一期的都空同两周
                db.execute('INSERT INTO cp_release VALUES(?,?,?)',(e,s,now if w==0 else start+w*7*86400))
    return release_status(db,now)

def release_now(db):
    """取消分批：所有排期立即放出。"""
    tables(db)
    with db:db.execute('DELETE FROM cp_release')
    return release_status(db)

def release_status(db,now=None):
    tables(db);now=time.time() if now is None else now
    out=[]
    for at,n in db.execute('SELECT r.at,COUNT(*) FROM cp_release r JOIN limited_cards c ON c.edition=r.edition AND c.serial=r.serial WHERE c.source IS NULL AND r.at>? GROUP BY r.at ORDER BY r.at',(now,)):
        out.append(dict(at=at,count=n))
    return dict(released=len(_pool(db,now)),pending=sum(x['count'] for x in out),batches=out,next=out[0] if out else None)

# ---- 成员卡册 ----
def _kill_face(kill_db,event_id):
    """击杀卡卡面要的几项：被杀者、双方装等和武器、声望、助攻人数。"""
    r=kill_db.execute('SELECT at,killer_name,killer_ip,killer_weapon,victim_name,victim_guild,victim_ip,victim_weapon,fame,participants FROM guild_kill_events WHERE event_id=?',(event_id,)).fetchone()
    if not r:return {}
    return dict(zip(('at','killer','killer_ip','killer_weapon','victim','victim_guild','victim_ip','victim_weapon','fame','assists'),r))

def _album(db,member):
    tables(db);cfg=settings(db)
    from auction import held_coin
    coin=db.execute("SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind='coin'",(member,)).fetchone()[0]
    limited=[dict(key='limited:%s:%d'%(c['edition'],c['serial']),kind='limited',rarity='L',rarity_text='限量',kind_text=limited_cards.KINDS.get(c['kind'],'限量卡'),title=c['title'],
                  data=dict(edition=c['edition'],serial=c['serial'],total=c['total'],note=c['note'],face=c['face'],source=c['source']),count=1,first_at=c['granted_at'])
             for c in limited_cards.member_cards(db,member)]
    pool=len(_pool(db));me=db.execute('SELECT name FROM roster WHERE id=?',(member,)).fetchone()
    recent=[dict(who=n,title=t,serial=s_,total=tt,at=a,face=json.loads(fc or '{}')) for n,t,s_,tt,a,fc in db.execute("SELECT COALESCE((SELECT g.from_name FROM limited_gifts g WHERE g.edition=c.edition AND g.serial=c.serial ORDER BY g.at LIMIT 1),c.holder_name),e.title,c.serial,e.total,c.granted_at,e.face FROM limited_cards c JOIN limited_editions e ON e.id=c.edition WHERE c.source='pool' ORDER BY c.granted_at DESC LIMIT 8")]     # face 给网页按语言拼卡名
    return dict(enabled=bool(cfg['enabled']),price=cfg['price'],limited_chance=cfg['limited_chance'],id_chance=cfg.get('id_chance',0),silver_chance=cfg.get('silver_chance',0),silver_chance_ticket=cfg.get('silver_chance_ticket',0),silver_tiers=[dict(label=silver_label(a),weight=w) for a,w,_ in SILVER_TIERS],tickets=tickets(db,member),mass_progress=mass_progress(db,member),
                coin=coin,available=max(0,coin-held_coin(db,member)),cards=limited,limited_pool=pool,
                odds=[dict(rarity=r,text=RARITY_NAME[r],weight=w) for r,w in WEIGHTS],kinds=KIND_NAME,recent_limited=recent,next_release=release_status(db)['next'],
                hot=hot_info(db,member,me[0] if me else ''),style=style_of(db,member),
                gift_rules=dict(per_week=limited_cards.GIFTS_PER_WEEK,hold_days=limited_cards.GIFT_HOLD_DAYS,message=limited_cards.GIFT_MESSAGE),
                members=[n for n, in db.execute('SELECT name FROM roster WHERE active=1 AND id<>? ORDER BY lower(name)',(member,))])

def _journal_cols(db):
    """journal 的时间 / 撤销 / 请求编号三列名（按位置取，测试库列名不同）。没有流水表返回 None。"""
    cols=[r[1] for r in db.execute('PRAGMA table_info(journal)')]
    return cols[6:9] if len(cols)>=9 else None

def coin_flow(db):
    """抽卡相关公会币，与经济看板“战卡抽卡”同口径：按流水算净额（扣款 − 回收退款 − 撤销）。"""
    out=dict(charged=0,refunded=0,reversed=0,net=0);j=_journal_cols(db)
    if not j:return out
    _,rv,rq=j
    for req,amount in db.execute(f"SELECT {rq},amount FROM journal WHERE kind='coin' AND {rq} LIKE 'cardpack-%'"):
        if str(req).startswith('cardpack-refund-'):out['refunded']+=amount
        else:out['charged']-=amount
    out['reversed']=db.execute(f"SELECT COALESCE(SUM(r.amount),0) FROM journal r JOIN journal o ON o.id=r.{rv} WHERE r.kind='coin' AND o.{rq} LIKE 'cardpack-%'").fetchone()[0]
    out['net']=out['charged']-out['refunded']-out['reversed']
    return out

LEDGER_TYPE={'pack':'开包','recovered':'开包（卡已回收）','refund':'回收退款','reversal':'撤销扣款'}
PAID_NAME={'coin':_T('⟦coin⟧'),'ticket':'抽卡券','free':'免费'}

def ledger(db,name='',start=0,end=0,limit=500):
    """后台消费明细：每次开包一行（花了多少公会币、抽到什么），加上回收退款和撤销；金额全部取自流水，合计与经济看板一致。
    name 为空 = 所有人；start/end 是时间戳（含头不含尾，0 = 不限）。"""
    tables(db);j=_journal_cols(db)
    roster={i:n for i,n in db.execute('SELECT id,name FROM roster')}
    who=None
    if str(name or '').strip():
        key=str(name).strip().casefold();who={i for i,n in roster.items() if str(n).casefold()==key}
        if not who:raise PackError('找不到这个成员。')
    keep=lambda m,at:(who is None or m in who) and (not start or at>=start) and (not end or at<end)
    charge,rows={},[]
    if j:
        t,rv,rq=j
        for m,amount,at,req in db.execute(f"SELECT member,amount,{t},{rq} FROM journal WHERE kind='coin' AND {rq} LIKE 'cardpack-%'"):
            if str(req).startswith('cardpack-refund-'):rows.append(dict(type='refund',member=m,at=at,paid='',coin=-amount,cards=[]))
            else:charge[str(req)[9:]]=(m,-amount,at)
        for m,amount,at in db.execute(f"SELECT r.member,r.amount,r.{t} FROM journal r JOIN journal o ON o.id=r.{rv} WHERE r.kind='coin' AND o.{rq} LIKE 'cardpack-%'"):
            rows.append(dict(type='reversal',member=m,at=at,paid='',coin=-amount,cards=[]))
    packs={}
    for batch,m,at,paid,rarity,title,kind,key in db.execute("SELECT d.batch,d.member,d.at,d.paid,d.rarity,COALESCE(p.title,c.title,d.key),d.kind,d.key FROM cp_draws d LEFT JOIN cp_pool p ON p.id=d.key LEFT JOIN cp_cards c ON c.member=d.member AND c.key=d.key ORDER BY d.at,d.rowid"):
        row=packs.get(batch)
        if not row:row=packs[batch]=dict(type='pack',member=m,at=at,paid=paid,coin=charge.pop(batch,(0,0,0))[1],silver=0,cards=[])
        if kind=='silver':
            amount=int(str(key).split(':')[1]);row['silver']+=amount
            row['cards'].append(dict(rarity=rarity,title='银币卡 · '+silver_label(amount),silver=amount))
        else:row['cards'].append(dict(rarity=rarity,title=title))
    rows+=list(packs.values())
    rows+=[dict(type='recovered',member=m,at=at,paid='coin',coin=c,cards=[]) for m,c,at in charge.values()]
    rows=[r for r in rows if keep(r['member'],r['at'])];rows.sort(key=lambda r:r['at'],reverse=True)
    people,total={},dict(packs=0,coin_packs=0,ticket_packs=0,free_packs=0,charged=0,refunded=0,net=0,hidden=0,silver=0)
    for r in rows:
        r['name']=roster.get(r['member'],r['member'])
        if r['type'] in ('refund','recovered'):                               # 回收（内测退款）的记录不逐条列出，只计入合计
            total['hidden']+=1;total['net']+=r['coin']
            if r['type']=='refund':total['refunded']-=r['coin']
            else:total['charged']+=r['coin']
            continue
        p=people.setdefault(r['member'],dict(member=r['member'],name=r['name'],packs=0,coin_packs=0,ticket_packs=0,free_packs=0,charged=0,refunded=0,net=0,silver=0,last=0))
        p['last']=max(p['last'],r['at'])
        for d in (p,total):
            if r['type'] in ('pack','recovered'):
                d['packs']+=1;d[{'coin':'coin_packs','ticket':'ticket_packs'}.get(r['paid'],'free_packs')]+=1;d['charged']+=r['coin'];d['silver']+=r.get('silver',0)
            else:d['refunded']-=r['coin']
            d['net']+=r['coin']
    members=sorted(people.values(),key=lambda p:(-p['net'],-p['packs'],str(p['name']).casefold()))
    rows=[r for r in rows if r['type'] not in ('refund','recovered')]
    return dict(rows=rows[:limit] if limit else rows,total_rows=len(rows),members=members,totals=total)

def ledger_csv(db,name='',start=0,end=0):
    import csv,io
    data=ledger(db,name,start,end,limit=0);buf=io.StringIO();w=csv.writer(buf)
    w.writerow(['时间（北京时间）','成员','类型','支付',_T('⟦coin⟧ 花费（退款为负）'),'抽到的卡'])
    for r in data['rows']:
        at=time.strftime('%Y-%m-%d %H:%M:%S',time.gmtime(r['at']+8*3600))
        w.writerow([at,r['name'],LEDGER_TYPE[r['type']],PAID_NAME.get(r['paid'],''),r['coin'],'、'.join('%s %s'%(RARITY_NAME.get(c['rarity'],c['rarity']),c['title']) for c in r['cards'])])
    return '\ufeff'+buf.getvalue()

def admin_state(db):
    tables(db);cfg=settings(db)
    stats=db.execute("SELECT COUNT(*),COALESCE(SUM(paid='coin'),0),COALESCE(SUM(cost),0),COALESCE(SUM(kind='limited'),0) FROM cp_draws").fetchone()
    tix=db.execute('SELECT COALESCE(SUM(CASE WHEN amount>0 THEN amount END),0),COALESCE(SUM(amount),0) FROM cp_tickets').fetchone()
    recent=[dict(name=n,at=a,title=t,rarity=r,paid=p) for n,a,t,r,p in db.execute(
        "SELECT COALESCE(r.name,d.member),d.at,COALESCE(p.title,c.title,d.key),d.rarity,d.paid FROM cp_draws d LEFT JOIN cp_pool p ON p.id=d.key LEFT JOIN roster r ON r.id=d.member LEFT JOIN cp_cards c ON c.member=d.member AND c.key=d.key ORDER BY d.at DESC LIMIT 30")]
    donors=donor_list(db);names=[r[0] for r in db.execute('SELECT name FROM roster WHERE active=1 ORDER BY name COLLATE NOCASE')]
    flow=coin_flow(db);j=_journal_cols(db)
    flow['silver_count'],flow['silver']=db.execute(f"SELECT COUNT(*),COALESCE(SUM(amount),0) FROM journal WHERE kind='coin' AND {j[2]} LIKE 'cardsilver-%'").fetchone() if j else (0,0)
    return dict(donors=donors,member_names=names,settings=cfg,draws=stats[0],coin_draws=stats[1],coin_spent=flow['net'],coin_flow=flow,limited_drawn=stats[3],tickets_granted=tix[0],tickets_left=tix[1],
                limited_pool=len(_pool(db)),release=release_status(db),silver_tiers=[dict(amount=a,label=silver_label(a),weight=w,rarity=r) for a,w,r in SILVER_TIERS],recent=recent,odds=[dict(rarity=r,text=RARITY_NAME[r],weight=w) for r,w in WEIGHTS])


# Finite shared-pool entry points. Legacy rows remain for audit/migration, never auto-granted into the album.
def _settle_kings(db,now=None):
    """月度击杀王 / 出勤王：到了下个月就把上个月的发行出来（monthly_kings.py）。出错只记日志，不挡拆卡。"""
    try:
        import monthly_kings
        monthly_kings.settle(db,now)
    except Exception:
        import logging;logging.getLogger(__name__).exception('月度王者卡结算失败')

def draw(db,member,count,now=None,kill_db=None):
    import shared_cards
    _settle_kings(db,now)
    return shared_cards.draw(db,member,count,now,kill_db)

def member_state(db,member,kill_db=None):
    import shared_cards as S
    tables(db);_settle_kings(db)
    with db:S.refresh(db,kill_db)
    result=_album(db,member)
    result['cards']+=[dict(c,rarity_text=RARITY_NAME.get(c['rarity'],c['rarity']),kind_text=KIND_NAME.get(c['kind'],c['kind'])) for c in S.owned(db,member)+id_cards(db,member)]
    result.update(pool=S.counts(db,member),gifts=S.inbox(db,member),gift_quota=S.quota(db,member),auto_awards=False,
                  signature_rules=dict(attendance=S.SIGNATURE_MIN,self_only=True,freeze='draw',giftable=True))
    return result

def card_detail(db,member,key,kill_db=None):
    tables(db)
    if str(key).startswith('pool:'):
        import shared_cards
        card=shared_cards.detail(db,member,key)
        if card['kind'].startswith('kill_') and kill_db is not None:
            row=kill_db.execute('SELECT detail,at FROM guild_kill_events WHERE event_id=?',(card['data'].get('event_id'),)).fetchone()
            card.update(event=json.loads(row[0]) if row and row[0] else None,at=row[1] if row else None)
        return card
    if str(key).startswith('idstyle:'):
        st=str(key)[8:];row=db.execute('SELECT name,at,source FROM cp_idcards WHERE member=? AND style=?',(str(member),st)).fetchone()
        if not row:raise PackError('没有这张卡。')
        return dict(kind='idstyle',title='个性 ID · '+ID_NAME.get(st,st),style=st,name=row[0],at=row[1],source=row[2])
    if str(key).startswith('limited:'):
        edition,_,serial=str(key)[8:].rpartition(':')
        if not serial.isdigit() or not db.execute('SELECT 1 FROM limited_cards WHERE edition=? AND serial=? AND holder_id=?',(edition,int(serial),member)).fetchone():
            raise PackError('没有这张卡。')
        d=limited_cards.edition_detail(db,edition);d.pop('cards',None);d['serial']=int(serial)
        d['gifts']=limited_cards.gift_history(db,edition,int(serial))
        if d.get('kind')=='free_loot':d['free_loot']=limited_cards.free_loot_detail(db,member,edition,int(serial))
        return d
    raise PackError('没有这张卡。')
