"""Finite guild-wide card inventory. Origin is evidence; owner is whoever pulled/received it."""
import brand
from brand import T as _T
import hashlib,json,time,uuid
from datetime import datetime,date,timedelta,timezone
import limited_cards
BJ=timezone(timedelta(hours=8))
MILESTONES=(50,100,200,500,1000)
SIGNATURE_MIN=20

def tables(db):
    limited_cards._tables(db)
    db.execute("CREATE TABLE IF NOT EXISTS cp_pool(id TEXT PRIMARY KEY,seed TEXT NOT NULL UNIQUE,origin TEXT NOT NULL,restricted TEXT,kind TEXT NOT NULL,rarity TEXT NOT NULL,title TEXT NOT NULL,data TEXT NOT NULL,owner TEXT,owner_name TEXT,created REAL NOT NULL,drawn REAL)")
    db.execute('CREATE INDEX IF NOT EXISTS cp_pool_available ON cp_pool(owner,restricted,rarity)')
    db.execute('CREATE TABLE IF NOT EXISTS cp_pool_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS cp_pool_gifts(id TEXT PRIMARY KEY,card TEXT NOT NULL,from_id TEXT NOT NULL,from_name TEXT NOT NULL,to_id TEXT NOT NULL,to_name TEXT NOT NULL,message TEXT NOT NULL,at REAL NOT NULL,seen REAL)')
    db.execute('CREATE INDEX IF NOT EXISTS cp_pool_gifts_to ON cp_pool_gifts(to_id,seen)')

def _has(db,table):return db is not None and bool(db.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone())
def _id(seed):return 'pool:'+hashlib.sha256(seed.encode()).hexdigest()[:40]
def _join(db,kill_db,mid):
    days=[]
    for conn in (db,kill_db):
        if _has(conn,'observed_guild_membership'):
            row=conn.execute('SELECT first_seen_day FROM observed_guild_membership WHERE member=?',(mid,)).fetchone()
            if row:
                try:days.append(date.fromisoformat(row[0]).isoformat())
                except (ValueError,TypeError):pass
    return min(days) if days else None

def _profile(db,kill_db,mid,name,now):
    rows=db.execute('SELECT started,kills,deaths FROM cp_battle_rows WHERE who=? ORDER BY started,battle',(name.casefold(),)).fetchall()
    since=_join(db,kill_db,mid)
    return dict(name=name,n=len(rows),battles=len(rows),kills=sum(r[1] for r in rows),deaths=sum(r[2] for r in rows),
                masses=db.execute("SELECT COUNT(*) FROM cp_tickets WHERE member=? AND ref LIKE 'mass-%'",(mid,)).fetchone()[0],since=since,at=now),rows

def _put(db,origin,c,now,restricted=None,owner=None):
    seed=str(origin)+'|'+c['key'];ident=_id(seed);data=dict(c.get('data') or {})
    data['origin_member']=str(origin)
    db.execute('INSERT OR IGNORE INTO cp_pool VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(ident,seed,str(origin),restricted,c['kind'],c['rarity'],c['title'],json.dumps(data,ensure_ascii=False),owner,None,now,now if owner else None))
    if owner is None:
        # Evidence may settle while a card remains unclaimed. A pulled card never changes or reappears.
        db.execute('UPDATE cp_pool SET title=?,rarity=?,data=? WHERE id=? AND owner IS NULL',(c['title'],c['rarity'],json.dumps(data,ensure_ascii=False),ident))
    return ident

def _migrate(db,now):
    if db.execute("SELECT 1 FROM cp_pool_meta WHERE key='legacy-v1'").fetchone():return
    for m,k,kind,r,title,raw,count,first,last in db.execute('SELECT * FROM cp_cards').fetchall():
        name=db.execute('SELECT name FROM roster WHERE id=?',(m,)).fetchone()
        data=json.loads(raw)
        if name:data.setdefault('origin_name',name[0])
        for i in range(max(0,int(count))):
            seedkey=k if i==0 else k+'|legacy-copy:'+str(i)
            _put(db,m,dict(key=seedkey,kind=kind,rarity=r,title=title,data=data),first,owner=m)
    db.execute("INSERT INTO cp_pool_meta VALUES('legacy-v1','1')")

def refresh(db,kill_db=None,now=None,force=False):
    import card_packs as C
    now=time.time() if now is None else now;tables(db)
    row=db.execute("SELECT value FROM cp_pool_meta WHERE key='refreshed'").fetchone()
    if not force and row and 0<=now-float(row[0])<60:return

    # 现在分三段：先写迁移/战报索引，再只读计算全部候选卡（不占写锁），最后一次性写入。
    own=not db.in_transaction
    def write(fn):
        if own:
            with db:fn()
        else:fn()
    def prep():
        _migrate(db,now)
        db.execute("UPDATE cp_pool SET restricted=origin WHERE kind='veteran' AND restricted IS NULL AND owner IS NULL")   # 已在池里的老兵卡补上只给本人
        if _has(db,'squad_snapshots'):C._index_battles(db)
    write(prep)
    puts=[]      # (成员, 卡, 只给谁)
    guild_days=sorted({v for day, in db.execute('SELECT DISTINCT started FROM cp_battle_rows') if (v:=C._day(day))})
    roster=list(db.execute('SELECT id,name,active FROM roster'))
    for mid,name,active in roster:
        pool=C.candidates(db,mid,name,kill_db,guild_days=guild_days)
        for items in pool.values():
            for card in items:
                card=dict(card);card['data']=dict(card.get('data') or {},origin_name=name)
                puts.append((mid,card,None))
        if not active:continue
        profile,rows=_profile(db,kill_db,mid,name,now)
        for n in MILESTONES:
            if len(rows)<n:continue
            rarity='N' if n==50 else 'E' if n<=200 else 'X'
            d=dict(profile,need=n,reached=rows[n-1][0])
            puts.append((mid,dict(key='attendance:'+str(n),kind='attendance',rarity=rarity,title='出勤里程碑 · %d'%n,data=d),None))
        if profile['since'] and profile['since'].startswith('2024-'):
            d=dict(name=name,since=profile['since'],at=now)
            puts.append((mid,dict(key='veteran:2024',kind='veteran',rarity='X',title='2024 老兵 · '+name,data=d),mid))   # 老兵卡只给当事人抽
        if len(rows)>=SIGNATURE_MIN:
            puts.append((mid,dict(key='signature:1',kind='signature',rarity='X',title='签名 · '+name,data=profile),mid))
    # Historical kill-card rows are achievement evidence, not ownership. No auto-awards are surfaced.
    if _has(kill_db,'kill_cards'):
        for ident,kind,r,tier,mid,name,eid,day,title,created in kill_db.execute('SELECT * FROM kill_cards'):
            d=dict(C._kill_face(kill_db,eid),day=day,tier=tier,origin_name=name,event_id=eid)
            puts.append((mid,dict(key='kill-source:'+ident,kind='kill_'+kind,rarity={'rare':'N','epic':'E','secret':'X'}[r],title=title,data=d),None))
    def save():
        for mid,card,only in puts:_put(db,mid,card,now,restricted=only)
        db.execute("INSERT OR REPLACE INTO cp_pool_meta VALUES('refreshed',?)",(str(now),))
    write(save)

def _card(row):
    ident,origin,kind,r,title,raw,owner,drawn=row
    return dict(key=ident,kind=kind,rarity=r,title=title,data=json.loads(raw),count=1,first_at=drawn,origin=origin,owner=owner)
COLS='id,origin,kind,rarity,title,data,owner,drawn'
def owned(db,member):return [_card(r) for r in db.execute('SELECT '+COLS+' FROM cp_pool WHERE owner=? ORDER BY drawn DESC,id',(str(member),))]
def available(db,member):return db.execute('SELECT id,rarity,kind,data FROM cp_pool WHERE owner IS NULL AND (restricted IS NULL OR restricted=?) ORDER BY id',(str(member),)).fetchall()
def counts(db,member):
    public=db.execute('SELECT COUNT(*) FROM cp_pool WHERE owner IS NULL AND restricted IS NULL').fetchone()[0]
    private=db.execute('SELECT COUNT(*) FROM cp_pool WHERE owner IS NULL AND restricted=?',(str(member),)).fetchone()[0]
    import card_packs;limited=len(card_packs._pool(db))     # 只算已放出的限量卡
    return dict(public=public+limited,personal_signature=private,total=public+limited+private,finite=True)

NEW_STYLE=4;NEW_EDITION=3
STYLE_FULL=12;OWNED_STYLE=.25;PITY=0     # 取消保底（PITY=0 关闭；改回 10 即恢复“10 包必出红”）
def _tier_roll(C,rows,style,owned,in_pack):
    """先按 C.WEIGHTS（普通 50 / 紫 35 / 红 15）定档，但每档再乘“剩余款数 / STYLE_FULL”（封顶 1）。
    自己已有的款按 OWNED_STYLE 算；本包已出过的款不算。某档快被抽空时概率自动变小，让给其他档，补货后恢复。"""
    eff={}
    for r in rows:
        k=style(r)
        if k in in_pack:continue
        eff.setdefault(r[1],{})[k]=1 if k not in owned else OWNED_STYLE
    tiers=[t for t,_ in C.WEIGHTS];ws=[w*min(1,sum(eff.get(t,{}).values())/STYLE_FULL) for t,w in C.WEIGHTS]
    return C._rand.choices(tiers,ws)[0] if sum(ws)>0 else C._roll()
def odds(C,rows,style,owned):
    """当前各档实际概率（百分比），给拆卡页公开用。"""
    eff={}
    for r in rows:eff.setdefault(r[1],{})[style(r)]=1 if style(r) not in owned else OWNED_STYLE
    ws={t:w*min(1,sum(eff.get(t,{}).values())/STYLE_FULL) for t,w in C.WEIGHTS};n=sum(ws.values()) or 1
    return {t:round(100*w/n,1) for t,w in ws.items()}
def packs_since_red(db,member):
    """离上一次抽到红档（X）过了几包；从没抽到过就是总包数。"""
    n=0
    for batch,red in db.execute("SELECT batch,MAX(rarity='X') FROM cp_draws WHERE member=? GROUP BY batch ORDER BY MAX(at) DESC",(member,)):
        if red:break
        n+=1
    return n
def _hot(C,r,now):
    if r[2] not in ('battle','best'):return False
    d=json.loads(r[3]);return 0<=now-C._started_ts(d.get('last') or d.get('started') or '')<24*3600
def _pick_ordinary(C,rows,style,owned,now):
    """先按款挑（每款一份权重，没拥有的款 ×NEW_STYLE），再在这一款里挑一张（24 小时内的战报/最佳 ×2）。"""
    groups={}
    for r in rows:groups.setdefault(style(r),[]).append(r)
    keys=sorted(groups);ws=[NEW_STYLE if k not in owned else 1 for k in keys]
    k=C._rand.choices(keys,ws)[0];g=groups[k]
    return C._rand.choices(g,[2 if _hot(C,r,now) else 1 for r in g])[0]
def _series(edition):
    """抽卡时的“期”：赛季限定武器卡整季算一个系列（sweapon:S35:<武器> → sweapon:S35），其余一期就是一期。"""
    return edition.rsplit(':',1)[0] if edition.startswith('sweapon:') else edition
def _pick_limited(C,pool,owned_ed,in_pack):
    groups={}
    for e,n in pool:groups.setdefault(_series(e),[]).append((e,n))
    keys=sorted(k for k in groups if ('limited',k) not in in_pack) or sorted(groups)
    owned_series={_series(e) for e in owned_ed}
    # Free Loot 是特权卡，每季只有 5 张：不吃 √ 和新期加成，按张数线性算（和 100 张一期的 S25 比，5 张只占 0.5 份）
    ws=[len(groups[k])/10 if k.startswith('free_loot:') else len(groups[k])**.5*(NEW_EDITION if k not in owned_series else 1) for k in keys]
    g=groups[C._rand.choices(keys,ws)[0]]
    eds={};[eds.setdefault(e,[]).append((e,n)) for e,n in g]
    if len(eds)>1:      # 系列里先挑武器：还没有的武器 ×NEW_EDITION，再挑编号
        ek=sorted(eds);g=eds[C._rand.choices(ek,[NEW_EDITION if k not in owned_ed else 1 for k in ek])[0]]
    return C._rand.choice(g)

def draw(db,member,count,now=None,kill_db=None):
    import card_packs as C
    if count!=C.PACK:raise C.PackError('现在只有五连抽。')
    C.tables(db);cfg=C.settings(db);now=time.time() if now is None else now;member=str(member)
    if not cfg['enabled']:raise C.PackError('拆卡暂时关闭。')
    if not db.in_transaction:refresh(db,kill_db,now)      # 先在写锁外把卡池刷新好（60 秒内只刷一次）
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    with db:
        me=db.execute('SELECT name FROM roster WHERE id=? AND active=1',(member,)).fetchone()
        if not me:raise C.PackError('只有在会成员可以拆卡。')
        refresh(db,kill_db,now)      # 已在事务里调用时（测试/上层自管事务）仍在这里刷新；刚刷过会直接返回
        ordinary=available(db,member);limited=C._pool(db)
        if len(ordinary)+len(limited)<count:raise C.PackError('可抽卡片不足5张，本次不扣券、不扣币。')
        have=C.tickets(db,member);use=1 if have>=1 else 0;pay=0 if use else cfg['pack_price']
        if pay:
            from auction import held_coin
            balance=db.execute("SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind='coin'",(member,)).fetchone()[0]
            if balance-held_coin(db,member)<pay:raise C.PackError(_T('没有足够的抽卡券或⟦coin⟧。'))
        want=[C._rand.randrange(100)<cfg['limited_chance'] for _ in range(count)]
        if limited and not any(want):want[C._rand.randrange(count)]=True
        # （防“同款重复”）：普通卡先挑“款”（kind+标题相同 = 卡面一样）再挑张；同一包不出同款；自己还没有的款权重 ×NEW_STYLE。
        # 限量卡先挑期再挑编号，期的权重 = √剩余张数（大期不再淹没小期，小期也不会被一下抽空），自己没有的期 ×NEW_EDITION。
        titles={r[0]:r[1] for r in db.execute('SELECT id,title FROM cp_pool WHERE owner IS NULL')}
        style=lambda r:(r[2],titles.get(r[0],''))
        owned={(k,t) for k,t in db.execute('SELECT kind,title FROM cp_pool WHERE owner=?',(member,))}
        owned_ed={e for e, in db.execute('SELECT DISTINCT edition FROM limited_cards WHERE holder_id=?',(member,))}
        in_pack=set()
        # 保底：连续 PITY-1 包没出红档，这一包必出一张红档（池里还有红档才生效）
        pity=-1
        if PITY and packs_since_red(db,member)>=PITY-1 and any(r[1]=='X' for r in ordinary):
            slots=[i for i in range(count) if not (want[i] and limited)] or list(range(count))
            pity=C._rand.choice(slots);want[pity]=False
        batch=uuid.uuid4().hex[:12];results=[]
        # 个性 ID 卡：只在公会币 付费的五连里掉（），占一个位置，被替掉的普通卡留在池里；已有的款不再掉
        id_slot,id_style=-1,''
        if pay and C._rand.randrange(1000)<round(cfg.get('id_chance',0)*10):      # 千分位：支持 4.4% 这种一位小数
            mine={r for r, in db.execute('SELECT style FROM cp_idcards WHERE member=?',(member,))}
            left=[(s,w) for s,w in C.ID_WEIGHTS if s not in mine]
            if left:
                x=C._rand.randrange(sum(w for _,w in left))
                for s,w in left:
                    if x<w:id_style=s;break
                    x-=w
                slots=[i for i in range(count) if i!=pity and not (want[i] and limited)] or [i for i in range(count) if i!=pity]
                id_slot=C._rand.choice(slots)
        # 银币卡（）：按概率出，付费包和用券包分开设概率（用券的低）；占一个位置，抽到自动给公会币 入账
        silver_slot,silver=-1,0
        if C._rand.randrange(1000)<round(cfg.get('silver_chance' if pay else 'silver_chance_ticket',0)*10):
            x=C._rand.randrange(sum(w for _,w,_ in C.SILVER_TIERS))
            for amount,w,tier in C.SILVER_TIERS:
                if x<w:silver,silver_tier=amount,tier;break
                x-=w
            slots=[i for i in range(count) if i not in (pity,id_slot) and not (want[i] and limited)]
            if slots:silver_slot=C._rand.choice(slots)
        for i in range(count):
            hot=False
            if i==silver_slot:
                label=C.silver_label(silver)
                card=dict(key='silver:%d:%s'%(silver,batch),kind='silver',rarity=silver_tier,title='银币卡 · '+label,count=1,first_at=now,
                          data=dict(amount=silver,label=label,name=me[0],at=now))
                db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,'coin',silver,'拆卡 · 银币卡 '+label,'拆卡',now,None,'cardsilver-'+batch))
            elif i==id_slot:
                db.execute('INSERT INTO cp_idcards VALUES(?,?,?,?,?,?)',(member,id_style,me[0],now,'draw',batch))
                card=dict(key='idstyle:'+id_style,kind='idstyle',rarity=id_style,title='个性 ID · '+C.ID_NAME[id_style],count=1,first_at=now,
                          data=dict(style=id_style,name=me[0],at=now,source='draw'))
            elif (want[i] and limited) or not ordinary:
                edition,serial=_pick_limited(C,limited,owned_ed,in_pack);limited.remove((edition,serial));in_pack.add(('limited',_series(edition)))
                changed=db.execute("UPDATE limited_cards SET holder_id=?,holder_name=?,source='pool',granted_at=? WHERE edition=? AND serial=? AND source IS NULL",(member,me[0],now,edition,serial)).rowcount
                if changed!=1:raise C.PackError('卡池发生变化，请重试。')
                title,total,face=db.execute('SELECT title,total,face FROM limited_editions WHERE id=?',(edition,)).fetchone()
                face=json.loads(face)
                if face.get('type')=='free_loot':face['name']=me[0]      # Free Loot 卡面印持卡人
                card=dict(key='limited:%s:%d'%(edition,serial),kind='limited',rarity='L',title=title,data=dict(edition=edition,serial=serial,total=total,face=face),count=1,first_at=now)
            else:
                tier='X' if i==pity else _tier_roll(C,ordinary,style,owned,in_pack);eligible=[r for r in ordinary if r[1]==tier]
                if not eligible:eligible=ordinary
                fresh=[r for r in eligible if style(r) not in in_pack]
                if not fresh:fresh=[r for r in ordinary if style(r) not in in_pack] or eligible
                row=_pick_ordinary(C,fresh,style,owned,now);ordinary.remove(row);ident=row[0];in_pack.add(style(row))
                if row[2] in ('battle','best'):
                    info=json.loads(row[3])
                    hot=0<=now-C._started_ts(info.get('last') or info.get('started'))<C.HOT_HOURS*3600
                if row[2]=='signature':
                    if _has(db,'squad_snapshots'):C._index_battles(db)
                    origin=db.execute('SELECT origin FROM cp_pool WHERE id=?',(ident,)).fetchone()[0]
                    if origin!=member:raise C.PackError('签名卡只能由本人抽取。')
                    data,_=_profile(db,kill_db,origin,me[0],now)
                    if data['n']<SIGNATURE_MIN:raise C.PackError('签名卡需要20次出勤。')
                    data['origin_member']=origin;data['origin_name']=me[0];data['frozen_at']=now
                    db.execute('UPDATE cp_pool SET data=? WHERE id=? AND owner IS NULL',(json.dumps(data,ensure_ascii=False),ident))
                if db.execute('UPDATE cp_pool SET owner=?,owner_name=?,drawn=? WHERE id=? AND owner IS NULL',(member,me[0],now,ident)).rowcount!=1:raise C.PackError('这张卡已被抽走，请重试。')
                card=_card(db.execute('SELECT '+COLS+' FROM cp_pool WHERE id=?',(ident,)).fetchone())
            paid='ticket' if use else 'coin';cost=0 if use else pay//count+(pay%count if i==0 else 0)
            db.execute('INSERT INTO cp_draws VALUES(?,?,?,?,?,?,?,?,?,0)',(uuid.uuid4().hex,batch,member,now,paid,cost,card['key'],card['kind'],card['rarity']))
            results.append(dict(card,dup=False,hot=hot,paid=paid,rarity_text=('银币 '+card['data']['label']) if card['kind']=='silver' else C.RARITY_NAME.get(card['rarity'],card['rarity']),kind_text=C.KIND_NAME.get(card['kind'],card['kind'])))
        if use:db.execute('INSERT INTO cp_tickets VALUES(?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,-1,'五连抽','draw-'+batch,'拆卡',now,'{}'))
        if pay:db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,member,'coin',-pay,'拆卡 · 五连抽','拆卡',now,None,'cardpack-'+batch))
    return dict(batch=batch,cards=results,tickets_used=use,spent=pay,silver=silver,tickets=C.tickets(db,member),pool=counts(db,member))

def quota(db,member,now=None):
    now=time.time() if now is None else now;start=limited_cards._week_start(now)
    used=db.execute('SELECT COUNT(*) FROM cp_pool_gifts WHERE from_id=? AND at>=?',(str(member),start)).fetchone()[0]
    used+=db.execute('SELECT COUNT(*) FROM limited_gifts WHERE from_id=? AND at>=?',(str(member),start)).fetchone()[0]
    return dict(used=used,limit=limited_cards.GIFTS_PER_WEEK,left=max(0,limited_cards.GIFTS_PER_WEEK-used))

def detail(db,member,key):
    row=db.execute('SELECT '+COLS+' FROM cp_pool WHERE id=? AND owner=?',(str(key),str(member))).fetchone()
    if not row:raise ValueError('没有这张卡。')
    c=_card(row);c['gifts']=[dict(zip(('from_name','to_name','message','at'),r)) for r in db.execute('SELECT from_name,to_name,message,at FROM cp_pool_gifts WHERE card=? ORDER BY at',(key,))];return c

def gift(db,member,key,to_name,message='',now=None):
    now=time.time() if now is None else now;member=str(member);message=' '.join(str(message or '').split());tables(db)
    if len(message)>limited_cards.GIFT_MESSAGE:raise ValueError('留言写30字以内。')
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    with db:
        if quota(db,member,now)['left']<=0:raise ValueError('这周赠卡额度已用完。')
        if str(key).startswith('limited:'):
            edition,serial=str(key)[8:].rsplit(':',1)
            result=limited_cards.gift(db,member,edition,serial,to_name,message,now);result['quota']=quota(db,member,now);return result
        me=db.execute('SELECT name FROM roster WHERE id=? AND active=1',(member,)).fetchone()
        to=db.execute('SELECT id,name FROM roster WHERE lower(name)=lower(?) AND active=1',(str(to_name or '').strip(),)).fetchone()
        if not me or not to:raise ValueError('找不到在会成员。')
        if str(to[0])==member:raise ValueError('不能送给自己。')
        c=db.execute('SELECT title FROM cp_pool WHERE id=? AND owner=?',(str(key),member)).fetchone()
        if not c:raise ValueError('这张卡不在你手里。')
        got=db.execute('SELECT at FROM cp_pool_gifts WHERE card=? AND to_id=? ORDER BY at DESC LIMIT 1',(str(key),member)).fetchone()
        if got and now-got[0]<limited_cards.GIFT_HOLD_DAYS*86400:raise ValueError('收到的赠卡要拿满7天才能再送出。')
        if db.execute('UPDATE cp_pool SET owner=?,owner_name=? WHERE id=? AND owner=?',(to[0],to[1],str(key),member)).rowcount!=1:raise ValueError('这张卡已不在你手里。')
        db.execute('INSERT INTO cp_pool_gifts VALUES(?,?,?,?,?,?,?,?,NULL)',('sharedgift-'+uuid.uuid4().hex,str(key),member,me[0],to[0],to[1],message,now))
    return dict(ok=True,to=to[1],title=c[0],quota=quota(db,member,now))

def inbox(db,member):
    result=limited_cards.gift_inbox(db,member)
    for gid,key,from_name,message,at in db.execute('SELECT g.id,g.card,g.from_name,g.message,g.at FROM cp_pool_gifts g JOIN cp_pool p ON p.id=g.card WHERE g.to_id=? AND g.seen IS NULL AND p.owner=? ORDER BY g.at',(str(member),str(member))):
        c=detail(db,member,key);result.append(dict(id=gid,from_name=from_name,message=message,at=at,title=c['title'],card=c))
    return sorted(result,key=lambda g:g['at'])

def seen(db,member,ids,now=None):
    now=time.time() if now is None else now
    tables(db)
    with db:
        limited_cards.gift_seen(db,member,ids,now)
        for gid in list(ids or [])[:50]:db.execute('UPDATE cp_pool_gifts SET seen=? WHERE id=? AND to_id=? AND seen IS NULL',(now,str(gid),str(member)))
    return {'ok':True}
