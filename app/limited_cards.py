"""公会限量卡：管理员从战报里挑一场发行，有编号，发完不补、不重印。

规则（策划已定）：
- 一场战斗只能发行一次；发行量 10–500 张，编号 001/N 起。
- 这场在场的公会成员先各得一张（从发行量里扣，按击杀声望从高到低排编号），剩下的编号留在池里，
  成员拆卡时被抽走（card_packs.py，五连抽必出一张）。
- 标题、一句话可以改；发行量和已分出去的编号不能改。只有池里一张都还没被抽走时才能撤回整场发行。
事件卡（击杀指挥 / 圣诞 / 新春 / 公会里程碑 / 团灭纪念）和战利品卡一起开放，规则同上。
上线先不给在场成员发卡，所有编号都进拆卡池，成员只靠券/coin 抽（PRESENT_FIRST=False）。
卡面除新春标题外只印英文（成员站卡面会去掉中文），所以英文栏位在这里先拦下中文。
"""
import brand
from brand import T as _T
import json,time
from datetime import datetime,timezone,timedelta
BJ=timezone(timedelta(hours=8))

KINDS={'battle':'经典战报','commander':'击杀指挥','xmas':'圣诞','cny':'新春','count':'公会里程碑','wipe':'团灭纪念','loot':'战利品','voice':'语录','killking':'月度击杀王','attking':'月度出勤王','s25':'S25 纪念','free_loot':'Free Loot','sweapon':'赛季限定武器','role':'角色战卡'}
MIN_TOTAL,MAX_TOTAL=10,500
PRESENT_FIRST=False      # True = 在场的公会成员先各得一张（旧规则）；False = 全部编号进拆卡池

class LimitedError(ValueError):pass

def _tables(db):
    db.execute('''CREATE TABLE IF NOT EXISTS limited_editions(
        id TEXT PRIMARY KEY,kind TEXT NOT NULL,ref TEXT NOT NULL,title TEXT NOT NULL,note TEXT NOT NULL,
        total INTEGER NOT NULL,face TEXT NOT NULL,issued_by TEXT NOT NULL,issued_at REAL NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS limited_cards(
        edition TEXT NOT NULL,serial INTEGER NOT NULL,holder_id TEXT,holder_name TEXT,
        source TEXT,granted_at REAL,PRIMARY KEY(edition,serial))''')
    db.execute('''CREATE TABLE IF NOT EXISTS limited_gifts(id TEXT PRIMARY KEY,edition TEXT NOT NULL,serial INTEGER NOT NULL,
        from_id TEXT NOT NULL,from_name TEXT NOT NULL,to_id TEXT NOT NULL,to_name TEXT NOT NULL,message TEXT NOT NULL,at REAL NOT NULL,seen_at REAL)''')
    db.execute('CREATE INDEX IF NOT EXISTS limited_gifts_to ON limited_gifts(to_id,seen_at)')
    db.execute('CREATE INDEX IF NOT EXISTS limited_gifts_card ON limited_gifts(edition,serial,at)')
    db.execute('CREATE INDEX IF NOT EXISTS limited_cards_holder ON limited_cards(holder_id)')

def _ts(value):
    if not value:return None
    try:return datetime.fromisoformat(str(value).replace('Z','+00:00')).astimezone(timezone.utc).timestamp()
    except ValueError:return None

def battle_face(data):
    """卡面要的数：公会和人数最多的对手、全场击杀、时长。"""
    guilds=data.get('guilds') or []
    heads={}
    for p in data.get('players') or []:heads[str(p.get('guildName','')).casefold()]=heads.get(str(p.get('guildName','')).casefold(),0)+1
    def side(g):return dict(name=g.get('name',''),alliance=g.get('alliance',''),players=int(g.get('players') or heads.get(str(g.get('name','')).casefold(),0)),   # 有的战报公会条目没有人数，按明细里的人头数
                            kills=int(g.get('kills') or 0),deaths=int(g.get('deaths') or 0),fame=int(g.get('killFame') or 0))
    us=next((g for g in guilds if str(g.get('name','')).casefold()==_T('⟦game⟧').casefold()),None)
    if not us:raise LimitedError(_T('这场战报里没有⟦guild⟧。'))
    rest=sorted((g for g in guilds if g is not us),key=lambda g:-(g.get('players') or 0))
    start,end=_ts(data.get('startedAt')),_ts(data.get('finishedAt'))
    return dict(battle=str(data.get('albionId')),start=data.get('startedAt'),end=data.get('finishedAt'),
        minutes=round((end-start)/60) if start and end and end>=start else None,total_players=int(data.get('totalPlayers') or 0),
        total_kills=int(data.get('totalKills') or 0),total_fame=int(data.get('totalFame') or 0),
        us=side(us),them=side(rest[0]) if rest else None,others=[side(g) for g in rest[1:6]])

def present_members(data,roster):
    """在场的公会成员，按击杀声望从高到低。roster: {名字小写: 玩家编号}，对不上的编号留空。"""
    seen=set();out=[]
    for p in data.get('players') or []:
        if str(p.get('guildName','')).casefold()!=_T('⟦game⟧').casefold():continue
        key=str(p.get('name','')).casefold()
        if not key or key in seen:continue
        seen.add(key);out.append(dict(name=p['name'],player_id=roster.get(key,''),fame=int(p.get('killFame') or 0),kills=int(p.get('kills') or 0)))
    out.sort(key=lambda m:(-m['fame'],-m['kills'],m['name'].casefold()))
    return out

def _text(title,note,total):
    title=str(title or '').strip();note=str(note or '').strip()
    if not 1<=len(title)<=20:raise LimitedError('标题写 1–20 个字。')
    if len(note)>60:raise LimitedError('一句话写 60 字以内。')
    try:total=int(total)
    except (TypeError,ValueError):raise LimitedError('发行量要填整数。')
    if not MIN_TOTAL<=total<=MAX_TOTAL:raise LimitedError(f'发行量在 {MIN_TOTAL}–{MAX_TOTAL} 张之间。')
    return title,note,total

def _english(value,label,limit=40,required=False):
    """印在卡上的英文栏位：卡面会去掉中文，所以这里直接拦下，免得发出去是空的。"""
    value=str(value or '').strip()
    if required and not value:raise LimitedError(f'请填{label}。')
    if len(value)>limit:raise LimitedError(f'{label}最多 {limit} 个字符。')
    if any(not 32<=ord(ch)<127 for ch in value):raise LimitedError(f'{label}只能写英文、数字和符号（卡面不印中文）。')
    return value

def _issue(db,kind,ref,face,members,title,note,total,operator,now=None):
    """所有限量卡共用：编号 001 起，members 先各得一张（顺序即编号），剩下的进拆卡池。"""
    _tables(db)
    title,note,total=_text(title,note,total)
    eid=f'{kind}:{ref}'
    if db.execute('SELECT 1 FROM limited_editions WHERE id=?',(eid,)).fetchone():raise LimitedError('这件事已经发行过这种限量卡，不能重印。')
    if not PRESENT_FIRST:members=[]
    if len(members)>=total:raise LimitedError(_T(f'先得的⟦guild⟧成员 {len(members)} 人，发行量至少要比这个人数多，才有剩下的进拆卡池。'))
    now=time.time() if now is None else now
    face=dict(face,type=kind if kind!='battle' else face.get('type','victory'),present=len(members))
    with db:
        db.execute('INSERT INTO limited_editions VALUES(?,?,?,?,?,?,?,?,?)',(eid,kind,str(ref),title,note,total,json.dumps(face,ensure_ascii=False),str(operator or ''),now))
        for serial in range(1,total+1):
            m=members[serial-1] if serial<=len(members) else None
            db.execute('INSERT INTO limited_cards VALUES(?,?,?,?,?,?)',(eid,serial,m and m['player_id'],m and m['name'],m and 'present',m and now))
    return {'ok':True,'id':eid,'present':len(members),'pool':total-len(members)}

def issue_battle(db,data,roster,title,note,total,operator,now=None):
    """经典战报：公会赢下的一场。"""
    _text(title,note,total)
    face=battle_face(data);members=present_members(data,roster)
    if not members:raise LimitedError(_T('这场战报里没有⟦guild⟧成员名单，先在战报页打开一次让⟦bot⟧存下明细。'))
    return _issue(db,'battle',face['battle'],face,members,title,note,total,operator,now)

def issue_wipe(db,data,roster,quote,title,note,total,operator,now=None):
    """团灭纪念：选一场战报，配一句英文“名言”。"""
    _text(title,note,total);quote=_english(quote,'名言',60)
    b=battle_face(data);members=present_members(data,roster)
    if not members:raise LimitedError(_T('这场战报里没有⟦guild⟧成员名单，先在战报页打开一次让⟦bot⟧存下明细。'))
    day=_bj_day(b['start'])
    face=dict(battle=b['battle'],start=b['start'],day=day,quote=quote,kills=b['us']['kills'],deaths=b['us']['deaths'],minutes=b['minutes'])
    return _issue(db,'wipe',b['battle'],face,members,title,note,total,operator,now)

def _bj_day(value):
    t=_ts(value)
    return datetime.fromtimestamp(t,timezone.utc).astimezone(BJ).date().isoformat() if t else ''

def kill_members(event,roster):
    """一条击杀记录里的公会成员：最后一击的人排第一，助攻的人按伤害从高到低。
    机器人存的明细是精简格式（killer / participants，小写 name、guild、damage）；也认官方原始格式（Killer / Participants）。"""
    def norm(p):return dict(name=str(p.get('name') or p.get('Name') or ''),guild=str(p.get('guild') or p.get('GuildName') or ''),dmg=p.get('damage',p.get('DamageDone')) or 0)
    k=norm(event.get('killer') or event.get('Killer') or {})
    people=[k]+sorted((norm(p) for p in (event.get('participants') or event.get('Participants') or [])),key=lambda p:-p['dmg'])
    out=[];seen=set()
    for p in people:
        key=p['name'].casefold()
        if not key or key in seen or p['guild'].casefold()!=_T('⟦game⟧').casefold():continue
        seen.add(key);out.append(dict(name=p['name'],player_id=roster.get(key,'')))
    return out

def issue_commander(db,row,event,roster,title,note,total,operator,now=None):
    """击杀指挥：从机器人记下的击杀记录里选一条。row 是 guild_kill_events 的那一行（dict），event 是原始击杀明细。"""
    _text(title,note,total)
    members=kill_members(event,roster)
    if not members:raise LimitedError(_T('这条击杀里找不到⟦guild⟧成员。'))
    face=dict(event=int(row['event_id']),day=row['bj_day'],killer=row['killer_name'],killer_ip=row.get('killer_ip'),killer_weapon=row.get('killer_weapon') or '',
              victim=row['victim_name'],victim_guild=row.get('victim_guild') or '',victim_ip=row.get('victim_ip'),victim_weapon=row.get('victim_weapon') or '',
              fame=int(row.get('fame') or 0),players=len(members))
    return _issue(db,'commander',row['event_id'],face,members,title,note,total,operator,now)

def festival_members(db,day,roster):
    """某一天（北京时间）出现在公会战报里的成员，按当天击杀从高到低；还有当天公会总击杀。"""
    import card_packs
    card_packs.tables(db)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='squad_snapshots'").fetchone():card_packs._index_battles(db)
    per={}
    for started,who,kills in db.execute('SELECT started,who,kills FROM cp_battle_rows'):
        d=card_packs._day(started)
        if d and d.isoformat()==day:per[who]=per.get(who,0)+int(kills or 0)
    display={str(n).casefold():str(n) for _,n in db.execute('SELECT id,name FROM roster')} if db.execute("SELECT 1 FROM sqlite_master WHERE name='roster'").fetchone() else {}
    out=[dict(name=display.get(w,w),player_id=roster.get(w,''),kills=k) for w,k in per.items()]
    out.sort(key=lambda m:(-m['kills'],m['name'].casefold()))
    return out,sum(per.values())

def issue_festival(db,kind,day,roster,title,note,total,operator,now=None,cny_title=''):
    """节日卡：选一个日期，那天出勤的人先得。圣诞卡面固定英文；新春卡面可以印一句中文标题。"""
    if kind not in ('xmas','cny'):raise LimitedError('节日只有圣诞和新春。')
    _text(title,note,total)
    try:day=datetime.strptime(str(day or ''),'%Y-%m-%d').date().isoformat()
    except ValueError:raise LimitedError('日期格式是 2026-12-25。')
    members,kills=festival_members(db,day,roster)
    if not members:raise LimitedError(_T('这一天没有⟦guild⟧出勤的战报记录。'))
    face=dict(day=day,players=len(members),kills=kills)
    if kind=='cny':
        cny_title=str(cny_title or '').strip()
        if len(cny_title)>8:raise LimitedError('新春卡面标题最多 8 个字。')
        face['title']=cny_title or '新春第一战'
    return _issue(db,kind,day,face,members,title,note,total,operator,now)

def issue_count(db,fields,names,roster,title,note,total,operator,now=None):
    """公会里程碑：数字和文字都手填；names 是可选的先得成员（游戏名，逗号或换行分开），不填就全部进拆卡池。"""
    _text(title,note,total)
    try:count=int(fields.get('count'));goal=int(fields.get('goal') or count)
    except (TypeError,ValueError):raise LimitedError('里程碑数字要填整数。')
    if count<=0 or goal<=0:raise LimitedError('里程碑数字要大于 0。')
    try:day=datetime.strptime(str(fields.get('day') or ''),'%Y-%m-%d').date().isoformat()
    except ValueError:raise LimitedError('日期格式是 2026-12-25。')
    days=fields.get('days')
    try:days=int(days) if str(days or '').strip() else None
    except ValueError:raise LimitedError('用了多少天要填整数。')
    face=dict(count=count,goal=goal,day=day,days=days,label=_english(fields.get('label'),'上方小字',24),unit=_english(fields.get('unit'),'单位',24),
              title=_english(fields.get('title_en'),'卡面大标题',24),sub=_english(fields.get('sub'),'副标题',40),by=_english(fields.get('by'),'达成者',20))
    members=[];seen=set();missing=[]
    for raw in str(names or '').replace('，',',').replace('\n',',').split(','):
        n=raw.strip();key=n.casefold()
        if not n or key in seen:continue
        seen.add(key)
        if key not in roster:missing.append(n);continue
        members.append(dict(name=n,player_id=roster[key]))
    if missing:raise LimitedError('名单里找不到这些成员：'+'、'.join(missing[:5]))
    return _issue(db,'count',f'{day}:{count}',face,members,title,note,total,operator,now)

LOOT_CAT=(('MOUNT_','MOUNT'),('ARMOR_','ARMOR'),('HEAD_','HELMET'),('SHOES_','BOOTS'),('CAPEITEM','CAPE'),('BAG','BAG'),('OFF_','OFF-HAND'),('2H_','WEAPON'),('MAIN_','WEAPON'),('POTION_','POTION'),('MEAL_','FOOD'))

def issue_loot(db,item,victim,guild,value,day,members,source,title,note,total,operator,now=None,name=''):
    """战利品：物品编号（含品阶和附魔，如 T8_MOUNT_MAMMOTH_BATTLE@1）+ 从谁身上拿的 + 估价；members 由调用方从一场战报或一条击杀里取。"""
    import re
    _text(title,note,total)
    item=str(item or '').strip().upper()
    if not re.fullmatch(r'T[1-8]_[A-Z0-9_]+(?:@[0-4])?',item):raise LimitedError('物品编号格式不对，请从搜索结果里选。')
    base=item.split('_',1)[1].split('@')[0]
    cat=next((c for p,c in LOOT_CAT if base.startswith(p)),'LOOT')
    try:value=int(float(value or 0))
    except (TypeError,ValueError):raise LimitedError('估价要填数字（银币）。')
    if value<0:raise LimitedError('估价不能是负数。')
    try:day=datetime.strptime(str(day or ''),'%Y-%m-%d').date().isoformat()
    except ValueError:raise LimitedError('日期格式是 2026-12-25。')
    if not members:raise LimitedError(_T('选的战报或击杀里没有⟦guild⟧成员。'))
    face=dict(item=item,cat=cat,name=_english(name,'物品英文名',30),victim=_english(victim,'原主人',30,True),guild=_english(guild,'原主人公会',20),
              value=value,day=day,players=len(members),source=str(source))
    return _issue(db,'loot',f'{source}:{item}',face,members,title,note,total,operator,now)


# 音频放在成员站 voice/ 目录；style 决定边框（聚光灯/冲撞裂纹/黑白上色/心电/克拉尼沙盘/追捕警灯/红镭射线帘）。
VOICES={
    'zaina':dict(word='我在哪',style='spot',audio='voice/zaina.m4a',book='在哪书'),
    'pinle':dict(word='拼了',style='crack',audio='voice/pinle.m4a',book='拼了书'),
    'meile':dict(word='不打了',style='mono',audio='voice/meile.m4a',book='没了书'),
    'geinai':dict(word='奶我',style='heal',audio='voice/geinai.m4a',book='给奶书'),
    'zanyang':dict(word='太牛了',style='sand',audio='voice/zanyang.m4a',book='赞扬书'),
    'mabi3':dict(word='别跑',style='siren',audio='voice/mabi3.m4a',book='马壁书'),
    'mabi4':dict(word='MOTHERFUCKER',style='curtain',audio='voice/mabi4.mp3',book='马壁书 · 终章'),
}

def issue_voice(db,key,title,note,total,operator,now=None,speaker='Player003'):
    """语录卡：选一段已备好的语音（VOICES 里的 key），全部编号进拆卡池。"""
    _text(title,note,total)
    key=str(key or '').strip()
    if key not in VOICES:raise LimitedError('没有这段语音。')
    v=VOICES[key];face=dict(key=key,word=v['word'],style=v['style'],audio=v['audio'],book=v['book'],speaker=_english(speaker,'说话人',20,True))
    return _issue(db,'voice',key,face,[],title,note,total,operator,now)

def _counts(db,eid):
    rows=dict(db.execute("SELECT COALESCE(source,'left'),COUNT(*) FROM limited_cards WHERE edition=? GROUP BY source",(eid,)).fetchall())
    return dict(present=rows.get('present',0),drawn=rows.get('pool',0),left=rows.get('left',0),reserve=rows.get('reserve',0),granted=rows.get('grant',0))

COLS=('id','kind','ref','title','note','total','face','issued_by','issued_at')
def _edition(db,row):
    e=dict(zip(COLS,row));e['face']=json.loads(e['face']);e.update(_counts(db,e['id']));e['kind_name']=KINDS.get(e['kind'],e['kind'])
    return e

def editions(db):
    _tables(db)
    return [_edition(db,r) for r in db.execute('SELECT * FROM limited_editions ORDER BY issued_at DESC')]

def edition_detail(db,eid):
    _tables(db)
    row=db.execute('SELECT * FROM limited_editions WHERE id=?',(str(eid),)).fetchone()
    if not row:raise LimitedError('没有这期限量卡。')
    out=_edition(db,row)
    out['cards']=[dict(zip(('serial','holder_id','holder_name','source','granted_at'),r)) for r in db.execute('SELECT serial,holder_id,holder_name,source,granted_at FROM limited_cards WHERE edition=? ORDER BY serial',(out['id'],))]
    return out

def issued_refs(db,kind='battle'):
    _tables(db)
    return {r[0] for r in db.execute('SELECT ref FROM limited_editions WHERE kind=?',(kind,))}

def update_text(db,eid,title,note):
    _tables(db)
    title=str(title or '').strip();note=str(note or '').strip()
    if not 1<=len(title)<=20:raise LimitedError('标题写 1–20 个字。')
    if len(note)>60:raise LimitedError('一句话写 60 字以内。')
    with db:
        if not db.execute('UPDATE limited_editions SET title=?,note=? WHERE id=?',(title,note,str(eid))).rowcount:raise LimitedError('没有这期限量卡。')
    return {'ok':True}

def revoke(db,eid):
    """撤回整期：只在池里一张都没被抽走时允许（发错了场次、发行量填错）。"""
    _tables(db);eid=str(eid)
    if not db.execute('SELECT 1 FROM limited_editions WHERE id=?',(eid,)).fetchone():raise LimitedError('没有这期限量卡。')
    if _counts(db,eid)['drawn']:raise LimitedError('已经有人拆卡抽到这期卡，不能撤回。')
    if _counts(db,eid)['granted']:raise LimitedError('这期 Free Loot 已经发给成员，不能撤回。')
    if db.execute('SELECT 1 FROM limited_gifts WHERE edition=?',(eid,)).fetchone():raise LimitedError('这期卡已经有人送出过，不能撤回。')
    with db:
        db.execute('DELETE FROM limited_cards WHERE edition=?',(eid,))
        db.execute('DELETE FROM limited_editions WHERE id=?',(eid,))
    return {'ok':True}

def member_cards(db,player_id):
    """某个成员手里的限量卡（第 6 步卡册用）。"""
    _tables(db)
    rows=db.execute('SELECT c.edition,c.serial,c.source,c.granted_at,e.total,e.title,e.note,e.kind,e.face,c.holder_name FROM limited_cards c JOIN limited_editions e ON e.id=c.edition WHERE c.holder_id=? ORDER BY c.granted_at DESC',(str(player_id),))
    out=[]
    for a,b,c,d,e,f,g,h,i,n in rows:
        face=json.loads(i)
        if h=='free_loot':face=free_loot_face(db,face,a,b,n)
        out.append(dict(edition=a,serial=b,source=c,granted_at=d,total=e,title=f,note=g,kind=h,face=face))
    return out


# ---- 赠卡（允许赠卡） ----
# 只有限量卡能送：战报/击杀/禅师这些是自己的战绩，送给别人就不对了。
# 直接转给对方（不用对方点接受），对方下次打开战卡页会看到拆礼物。不能附带 coin，送出后不能撤回。
GIFTS_PER_WEEK=3
GIFT_HOLD_DAYS=7          # 收到的赠卡 7 天内不能再转手，防止拿来倒卖/洗卡
GIFT_MESSAGE=30

def _week_start(now):
    d=datetime.fromtimestamp(now,BJ);d=(d-timedelta(days=d.weekday())).replace(hour=0,minute=0,second=0,microsecond=0)
    return d.timestamp()

def gift_quota(db,member,now=None):
    _tables(db);now=time.time() if now is None else now
    used=db.execute('SELECT COUNT(*) FROM limited_gifts WHERE from_id=? AND at>=?',(str(member),_week_start(now))).fetchone()[0]
    return dict(used=used,limit=GIFTS_PER_WEEK,left=max(0,GIFTS_PER_WEEK-used))

def gift(db,member,edition,serial,to_name,message='',now=None):
    """把自己手里的一张限量卡送给另一位在会成员。返回 {ok, to, title, serial}。"""
    _tables(db);now=time.time() if now is None else now
    member=str(member);to_name=str(to_name or '').strip();message=' '.join(str(message or '').split())
    if len(message)>GIFT_MESSAGE:raise LimitedError('留言写 %d 字以内。'%GIFT_MESSAGE)
    try:serial=int(serial)
    except (TypeError,ValueError):raise LimitedError('没有这张卡。') from None
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    with db:
        me=db.execute('SELECT name FROM roster WHERE id=? AND active=1',(member,)).fetchone()
        if not me:raise LimitedError('只有在会成员可以送卡。')
        to=db.execute('SELECT id,name FROM roster WHERE lower(name)=lower(?) AND active=1',(to_name,)).fetchone()
        if not to:raise LimitedError('找不到这位在会成员，名字要和游戏名一致。')
        if to[0]==member:raise LimitedError('不能送给自己。')
        card=db.execute('SELECT c.serial,e.title,e.total FROM limited_cards c JOIN limited_editions e ON e.id=c.edition WHERE c.edition=? AND c.serial=? AND c.holder_id=?',(str(edition),serial,member)).fetchone()
        if not card:raise LimitedError('这张卡不在你手里。')
        st=free_loot_status(db,edition,serial)
        if st and st['status']=='approved':raise LimitedError('这张 Free Loot 已经用掉了，不能再送出。')
        if st and st['status']=='pending':raise LimitedError('这张 Free Loot 正在申请使用，先撤回申请才能送出。')
        got=db.execute('SELECT at FROM limited_gifts WHERE edition=? AND serial=? AND to_id=? ORDER BY at DESC LIMIT 1',(str(edition),serial,member)).fetchone()
        if got and now-got[0]<GIFT_HOLD_DAYS*86400:
            raise LimitedError('收到的赠卡要拿满 %d 天才能再送出，还差 %d 天。'%(GIFT_HOLD_DAYS,int((GIFT_HOLD_DAYS*86400-(now-got[0]))//86400)+1))
        if gift_quota(db,member,now)['left']<=0:raise LimitedError('这周已经送了 %d 张，下周一再送。'%GIFTS_PER_WEEK)
        db.execute('UPDATE limited_cards SET holder_id=?,holder_name=? WHERE edition=? AND serial=?',(to[0],to[1],str(edition),serial))
        db.execute('INSERT INTO limited_gifts VALUES(?,?,?,?,?,?,?,?,?,NULL)',(__import__('uuid').uuid4().hex,str(edition),serial,member,me[0],to[0],to[1],message,now))
    return {'ok':True,'to':to[1],'title':card[1],'serial':serial,'total':card[2],'quota':gift_quota(db,member,now)}

def gift_history(db,edition,serial):
    _tables(db)
    return [dict(zip(('from_name','to_name','message','at'),r)) for r in db.execute('SELECT from_name,to_name,message,at FROM limited_gifts WHERE edition=? AND serial=? ORDER BY at',(str(edition),int(serial)))]

def gift_inbox(db,member):
    """还没拆开的赠卡（只算现在还在自己手里的）。"""
    _tables(db)
    rows=db.execute("""SELECT g.id,g.edition,g.serial,g.from_name,g.message,g.at,e.title,e.total,e.kind,e.face FROM limited_gifts g
        JOIN limited_editions e ON e.id=g.edition JOIN limited_cards c ON c.edition=g.edition AND c.serial=g.serial
        WHERE g.to_id=? AND g.seen_at IS NULL AND c.holder_id=? ORDER BY g.at""",(str(member),str(member)))
    return [dict(id=a,edition=b,serial=c,from_name=d,message=e,at=f,title=g,total=h,kind=i,face=json.loads(j)) for a,b,c,d,e,f,g,h,i,j in rows]

def gift_seen(db,member,ids,now=None):
    _tables(db);now=time.time() if now is None else now
    ids=[str(i) for i in (ids or [])][:50]
    with db:
        for i in ids:db.execute('UPDATE limited_gifts SET seen_at=? WHERE id=? AND to_id=? AND seen_at IS NULL',(now,i,str(member)))
    return {'ok':True}


# ---- S25 赛季纪念卡（稿：黑金、大号 25，限量 100，进拆卡池） ----
def issue_s25(db,title,note,total,operator,now=None):
    """S25 纪念卡只发一期（编号 001 起），全部进拆卡池。卡面只写赛季和名次，不放成员数据。"""
    return _issue(db,'s25','S25',dict(season=25,standing=2),[],title,note,total,operator,now)


# ---- Free Loot 特权卡（） ----
# 唯一的特权卡：持卡人当晚那场 MASS 舔到的 Loot 全部不用上交，不设上限。
# 每个赛季只发 5 张，编号 01–05；和其他限量卡一样全部进拆卡池，靠拆卡抽（“freeloot也丢池子里roll”）。管理员发放 grant_free_loot 保留给池外留存的旧数据。没用之前可以按限量卡规则转手（每周 3 张、收到 7 天后才能再送）。
# 使用：持卡人在那场 MASS 封存名单之前申请，管理员在后台确认才生效；驳回则卡退回、不算用掉。用掉的卡留在卡册里，盖“已使用”，不能再送。
# Reset Day 不能用（管理员在后台把那场标成 Reset Day；名字带 reset / 重置 的自动算）；一场 MASS 只能 1 个人用；
# 舔到队友掉的 8.3 装备，队友找来要归还（写在卡的规则说明里，靠人执行）。卡面：S35 钛金极简，S36 孟菲斯拼贴（前端按 face.style 选）。
FREE_LOOT_TOTAL=5
FREE_LOOT_STYLE={35:'titanium',36:'memphis'}

def _use_tables(db):
    _tables(db)
    db.execute('''CREATE TABLE IF NOT EXISTS free_loot_uses(id TEXT PRIMARY KEY,edition TEXT NOT NULL,serial INTEGER NOT NULL,
        member_id TEXT NOT NULL,member_name TEXT NOT NULL,activity TEXT NOT NULL,activity_name TEXT NOT NULL,activity_start TEXT NOT NULL,
        status TEXT NOT NULL,requested_at REAL NOT NULL,decided_by TEXT,decided_at REAL)''')
    db.execute('CREATE INDEX IF NOT EXISTS free_loot_uses_card ON free_loot_uses(edition,serial,status)')
    db.execute('CREATE TABLE IF NOT EXISTS free_loot_reset(activity TEXT PRIMARY KEY,operator TEXT NOT NULL,at REAL NOT NULL)')

RESET_WORDS=('reset','重置')
def _reset_ids(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='free_loot_reset'").fetchone():return set()
    return {r[0] for r in db.execute('SELECT activity FROM free_loot_reset')}

def set_reset_day(db,activity,on,operator,now=None):
    """管理员把一场 MASS 标成 / 取消 Reset Day。Reset Day 不能用 Free Loot；已经在申请中的会被一起驳回。"""
    _use_tables(db);now=time.time() if now is None else now;activity=str(activity or '')
    if activity not in _activities(db):raise LimitedError('没有这场 MASS。')
    with db:
        if on:
            db.execute('INSERT OR REPLACE INTO free_loot_reset VALUES(?,?,?)',(activity,str(operator or ''),now))
            n=db.execute("UPDATE free_loot_uses SET status='rejected',decided_by=?,decided_at=? WHERE activity=? AND status='pending'",('Reset Day',now,activity)).rowcount
        else:
            db.execute('DELETE FROM free_loot_reset WHERE activity=?',(activity,));n=0
    return {'ok':True,'rejected':n}

def issue_free_loot(db,season,title,note,operator,now=None):
    _use_tables(db)
    try:season=int(season)
    except (TypeError,ValueError):raise LimitedError('赛季写数字，比如 35。') from None
    if not 1<=season<=99:raise LimitedError('赛季写 1–99。')
    title=str(title or '').strip() or 'Free Loot · S%d'%season;note=str(note or '').strip()
    if len(title)>20:raise LimitedError('标题写 20 字以内。')
    if len(note)>60:raise LimitedError('一句话写 60 字以内。')
    eid='free_loot:S%d'%season
    if db.execute('SELECT 1 FROM limited_editions WHERE id=?',(eid,)).fetchone():raise LimitedError('这个赛季的 Free Loot 已经发行过了，每个赛季只有 5 张。')
    now=time.time() if now is None else now
    face=dict(type='free_loot',season=season,style=FREE_LOOT_STYLE.get(season,'titanium'))
    with db:
        db.execute('INSERT INTO limited_editions VALUES(?,?,?,?,?,?,?,?,?)',(eid,'free_loot','S%d'%season,title,note,FREE_LOOT_TOTAL,json.dumps(face),str(operator or ''),now))
        for serial in range(1,FREE_LOOT_TOTAL+1):
            db.execute('INSERT INTO limited_cards VALUES(?,?,NULL,NULL,NULL,NULL)',(eid,serial))
    return {'ok':True,'id':eid,'pool':FREE_LOOT_TOTAL,'reserve':0}

def _free_loot_card(db,edition,serial):
    row=db.execute("SELECT c.holder_id,c.holder_name,c.source,e.kind FROM limited_cards c JOIN limited_editions e ON e.id=c.edition WHERE c.edition=? AND c.serial=?",(str(edition),int(serial))).fetchone()
    if not row or row[3]!='free_loot':raise LimitedError('没有这张 Free Loot。')
    return row

def grant_free_loot(db,edition,serial,to_name,operator,now=None):
    """管理员把一张还没发出的 Free Loot 发给一位在会成员。"""
    _use_tables(db);now=time.time() if now is None else now
    try:serial=int(serial)
    except (TypeError,ValueError):raise LimitedError('没有这张 Free Loot。') from None
    with db:
        holder,_,source,_=_free_loot_card(db,edition,serial)
        if holder or source!='reserve':raise LimitedError('这张已经发出去了。')
        to=db.execute('SELECT id,name FROM roster WHERE lower(name)=lower(?) AND active=1',(str(to_name or '').strip(),)).fetchone()
        if not to:raise LimitedError('找不到这位在会成员，名字要和游戏名一致。')
        db.execute("UPDATE limited_cards SET holder_id=?,holder_name=?,source='grant',granted_at=? WHERE edition=? AND serial=? AND source='reserve'",(to[0],to[1],now,str(edition),serial))
    return {'ok':True,'to':to[1],'serial':serial}

USE_COLS=('id','edition','serial','member_id','member_name','activity','activity_name','activity_start','status','requested_at','decided_by','decided_at')
def free_loot_status(db,edition,serial):
    """这张卡当前的使用状态：申请中 pending / 已使用 approved；没有则 None。"""
    _use_tables(db)
    row=db.execute("SELECT * FROM free_loot_uses WHERE edition=? AND serial=? AND status IN ('pending','approved') ORDER BY requested_at DESC LIMIT 1",(str(edition),int(serial))).fetchone()
    return dict(zip(USE_COLS,row)) if row else None

def free_loot_face(db,face,edition,serial,holder_name):
    st=free_loot_status(db,edition,serial)
    out=dict(face,name=holder_name or '')
    if st and st['status']=='approved':out['used']=datetime.fromtimestamp(st['decided_at'],BJ).strftime('%m.%d');out['used_at']=st['activity_start']
    elif st:out['pending']=st['activity_start']
    return out

MASS_DB=brand.data('mass.sqlite3')

def mass_raw(db):
    """MASS 报名数据（trial_state）。正式环境存在 mass.sqlite3，不在主库 albion.sqlite3；
    2026-12-18 审查发现：只查主库时正式永远读不到场次，后台登记 Free Loot 必报“没有这场 MASS”。
    先看传进来的库（测试把两份放在一起），没有就只读打开 mass.sqlite3。"""
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='trial_state'").fetchone():
        row=db.execute('SELECT data FROM trial_state ORDER BY id LIMIT 1').fetchone()
        return row[0] if row else None
    if not MASS_DB.exists():return None
    stamp=tuple((f.stat().st_mtime_ns if f.exists() else 0) for f in (MASS_DB,MASS_DB.with_name(MASS_DB.name+'-wal')))
    if _MASS_CACHE.get('stamp')==stamp:return _MASS_CACHE.get('raw')      # 建卡池时每个成员都会查一遍，文件没变就不重读
    import sqlite3
    con=sqlite3.connect('file:%s?mode=ro'%MASS_DB.as_posix(),uri=True,timeout=5)
    try:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name='trial_state'").fetchone():raw=None
        else:
            row=con.execute('SELECT data FROM trial_state ORDER BY id LIMIT 1').fetchone()
            raw=row[0] if row else None
    finally:con.close()
    _MASS_CACHE.update(stamp=stamp,raw=raw)
    return raw
_MASS_CACHE={}

def _activities(db):
    raw=mass_raw(db)
    if not raw:return {}
    try:return dict((json.loads(raw).get('activities') or {}))
    except (ValueError,TypeError):return {}

def open_activities(db,now=None):
    """还没封存名单的 MASS（开打前 / 当晚），Free Loot 只能用在这些场次上。"""
    now=time.time() if now is None else now
    out=[]
    for a in _activities(db).values():
        if (a.get('state') or {}).get('sealed'):continue
        try:t=datetime.strptime(str(a.get('start',''))[:16],'%Y-%m-%dT%H:%M').replace(tzinfo=BJ).timestamp()
        except ValueError:continue
        if now-12*3600<=t<=now+14*86400:out.append(dict(id=str(a.get('id','')),name=str(a.get('name') or ''),start=str(a.get('start',''))[:16]))
    resets=_reset_ids(db)
    taken={r[0]:r[1] for r in db.execute("SELECT activity,member_name FROM free_loot_uses WHERE status IN ('pending','approved')")} if db.execute("SELECT 1 FROM sqlite_master WHERE name='free_loot_uses'").fetchone() else {}
    for a in out:
        a['reset']=a['id'] in resets or any(w in a['name'].lower() for w in RESET_WORDS)
        a['taken']=taken.get(a['id'],'')
    return sorted(out,key=lambda a:a['start'])

def request_free_loot(db,member,edition,serial,activity,now=None):
    _use_tables(db);now=time.time() if now is None else now;member=str(member)
    try:serial=int(serial)
    except (TypeError,ValueError):raise LimitedError('没有这张 Free Loot。') from None
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    with db:
        holder,name,_,_=_free_loot_card(db,edition,serial)
        if holder!=member:raise LimitedError('这张 Free Loot 不在你手里。')
        st=free_loot_status(db,edition,serial)
        if st:raise LimitedError('这张已经用掉了。' if st['status']=='approved' else '这张已经在申请中，等管理确认。')
        act=next((a for a in open_activities(db,now) if a['id']==str(activity)),None)
        if not act:raise LimitedError('这场 MASS 已经封存名单或不存在。Free Loot 要在封存名单之前申请。')
        if act['reset']:raise LimitedError('Reset Day 不能用 Free Loot。')
        if act['taken']:raise LimitedError('这场 MASS 已经有人用了 Free Loot，一场只能 1 个人用。')
        uid=__import__('uuid').uuid4().hex
        db.execute('INSERT INTO free_loot_uses VALUES(?,?,?,?,?,?,?,?,?,?,NULL,NULL)',(uid,str(edition),serial,member,name or '',act['id'],act['name'],act['start'],'pending',now))
    return {'ok':True,'id':uid,'activity':act}

def cancel_free_loot(db,member,use_id):
    _use_tables(db)
    with db:
        if not db.execute("UPDATE free_loot_uses SET status='cancelled' WHERE id=? AND member_id=? AND status='pending'",(str(use_id),str(member))).rowcount:
            raise LimitedError('没有可撤回的申请（可能已经被管理确认了）。')
    return {'ok':True}

def decide_free_loot(db,use_id,approve,operator,now=None):
    _use_tables(db);now=time.time() if now is None else now
    with db:
        row=db.execute('SELECT edition,serial,member_id FROM free_loot_uses WHERE id=? AND status=?',(str(use_id),'pending')).fetchone()
        if not row:raise LimitedError('这条申请已经处理过了。')
        holder=db.execute('SELECT holder_id FROM limited_cards WHERE edition=? AND serial=?',(row[0],row[1])).fetchone()
        if approve and (not holder or holder[0]!=row[2]):raise LimitedError('这张卡已经不在申请人手里，只能驳回。')
        if approve:
            act=db.execute('SELECT activity,activity_name FROM free_loot_uses WHERE id=?',(str(use_id),)).fetchone()
            if act[0] in _reset_ids(db) or any(w in str(act[1]).lower() for w in RESET_WORDS):raise LimitedError('这场是 Reset Day，不能用 Free Loot，只能驳回。')
            if db.execute("SELECT 1 FROM free_loot_uses WHERE activity=? AND status='approved' AND id<>?",(act[0],str(use_id))).fetchone():raise LimitedError('这场 MASS 已经有人用了 Free Loot，只能驳回。')
        db.execute('UPDATE free_loot_uses SET status=?,decided_by=?,decided_at=? WHERE id=?',('approved' if approve else 'rejected',str(operator or ''),now,str(use_id)))
    return {'ok':True}

def recent_activities(db,now=None):
    """后台登记 Free Loot 用：前 3 天到后 14 天的 MASS（封存与否都算），带 Reset Day / 已有人用 标记。"""
    _use_tables(db);now=time.time() if now is None else now
    out=[]
    for a in _activities(db).values():
        try:t=datetime.strptime(str(a.get('start',''))[:16],'%Y-%m-%dT%H:%M').replace(tzinfo=BJ).timestamp()
        except ValueError:continue
        if now-3*86400<=t<=now+14*86400:out.append(dict(id=str(a.get('id','')),name=str(a.get('name') or ''),start=str(a.get('start',''))[:16]))
    resets=_reset_ids(db)
    taken={r[0]:r[1] for r in db.execute("SELECT activity,member_name FROM free_loot_uses WHERE status IN ('pending','approved')")}
    for a in out:
        a['reset']=a['id'] in resets or any(w in a['name'].lower() for w in RESET_WORDS)
        a['taken']=taken.get(a['id'],'')
    return sorted(out,key=lambda a:a['start'],reverse=True)

def mark_free_loot_used(db,edition,serial,activity,operator,now=None):
    """Free Loot 不在网站申请，持卡人直接找管理员；管理员在后台直接登记“这张卡用在哪场 MASS”。"""
    _use_tables(db);now=time.time() if now is None else now
    try:serial=int(serial)
    except (TypeError,ValueError):raise LimitedError('没有这张 Free Loot。') from None
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    with db:
        holder,name,_,_=_free_loot_card(db,edition,serial)
        if not holder:raise LimitedError('这张 Free Loot 还没人持有。')
        st=free_loot_status(db,edition,serial)
        if st and st['status']=='approved':raise LimitedError('这张已经用掉了。')
        act=next((a for a in recent_activities(db,now) if a['id']==str(activity)),None)
        if not act:raise LimitedError('没有这场 MASS（只能登记前 3 天到后 14 天的场次）。')
        if act['reset']:raise LimitedError('Reset Day 不能用 Free Loot。')
        if act['taken']:raise LimitedError('这场 MASS 已经有人用了 Free Loot（%s），一场只能 1 个人用。'%act['taken'])
        if st:db.execute("UPDATE free_loot_uses SET status='cancelled' WHERE id=?",(st['id'],))   # 旧的网站申请作废
        uid=__import__('uuid').uuid4().hex
        db.execute('INSERT INTO free_loot_uses VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(uid,str(edition),serial,holder,name or '',act['id'],act['name'],act['start'],'approved',now,str(operator or ''),now))
    return {'ok':True,'id':uid,'holder':name,'activity':act}

def free_loot_detail(db,member,edition,serial,now=None):
    """成员卡片详情里用：这张卡的状态、可以选的 MASS。"""
    st=free_loot_status(db,edition,serial)
    return dict(status=st and st['status'],use=st and dict(id=st['id'],activity_name=st['activity_name'],activity_start=st['activity_start'],decided_at=st['decided_at']),
                activities=[] if st else open_activities(db,now))

def free_loot_admin(db):
    """后台：每个赛季的 5 张、持有人、使用记录；待确认的申请。"""
    _use_tables(db)
    eds=[]
    for eid,title,face in db.execute("SELECT id,title,face FROM limited_editions WHERE kind='free_loot' ORDER BY issued_at DESC").fetchall():
        cards=[]
        for serial,hid,hname,source in db.execute('SELECT serial,holder_id,holder_name,source FROM limited_cards WHERE edition=? ORDER BY serial',(eid,)).fetchall():
            st=free_loot_status(db,eid,serial)
            cards.append(dict(serial=serial,holder_name=hname,source=source,status=st and st['status'],activity_name=st and st['activity_name'],activity_start=st and st['activity_start']))
        eds.append(dict(id=eid,title=title,face=json.loads(face),cards=cards))
    pending=[dict(zip(USE_COLS,r)) for r in db.execute("SELECT * FROM free_loot_uses WHERE status='pending' ORDER BY activity_start,requested_at")]
    history=[dict(zip(USE_COLS,r)) for r in db.execute("SELECT * FROM free_loot_uses WHERE status IN ('approved','rejected') ORDER BY decided_at DESC LIMIT 30")]
    return dict(editions=eds,pending=pending,history=history,activities=recent_activities(db))


# ---- 赛季限定武器卡（弥散风格，“每个武器都发行10张，作为S35赛季的限定武器卡片”） ----
# 每把 8.4 金边武器（mass_assets 里有官方图标的 136 把）各一期，编号 01–10，全部进拆卡池。
# 一期 = 一把武器；抽卡时整季武器卡算作一个系列（shared_cards._series），不会因为有 136 期就淹没别的限量卡。
SEASON_WEAPON_TOTAL=10
SEASON_WEAPON_STYLE={35:'aurora'}
def season_weapons():
    import mass_assets,os
    here=os.path.dirname(os.path.abspath(__file__))
    icons=os.path.join(here,'..',_T('⟦guild⟧成员网站Demo'),'icons','elder')
    have={f.split('@')[0] for f in os.listdir(icons)} if os.path.isdir(icons) else None
    out=[]
    for w in mass_assets.EQUIPMENT:
        i=w.get('id','')
        if not i.startswith('T8_') or not ('_2H_' in i or '_MAIN_' in i):continue
        if have is not None and i not in have:continue
        out.append(dict(id=i,name=w.get('name') or i,en=w.get('en') or i))
    return out

def issue_season_weapons(db,season,operator,now=None,weapons=None):
    _tables(db)
    try:season=int(season)
    except (TypeError,ValueError):raise LimitedError('赛季写数字，比如 35。') from None
    if not 1<=season<=99:raise LimitedError('赛季写 1–99。')
    if db.execute("SELECT 1 FROM limited_editions WHERE kind='sweapon' AND ref LIKE ?",('S%d:%%'%season,)).fetchone():
        raise LimitedError('这个赛季的限定武器卡已经发行过了。')
    weapons=season_weapons() if weapons is None else weapons
    if not weapons:raise LimitedError('没有找到武器列表。')
    now=time.time() if now is None else now;style=SEASON_WEAPON_STYLE.get(season,'aurora')
    with db:
        for w in weapons:
            eid='sweapon:S%d:%s'%(season,w['id'])
            face=dict(type='sweapon',season=season,style=style,item=w['id'],en=w['en'])
            title=('S%d · %s'%(season,w['name']))[:20]
            db.execute('INSERT INTO limited_editions VALUES(?,?,?,?,?,?,?,?,?)',(eid,'sweapon','S%d:%s'%(season,w['id']),title,'',SEASON_WEAPON_TOTAL,json.dumps(face,ensure_ascii=False),str(operator or ''),now))
            for serial in range(1,SEASON_WEAPON_TOTAL+1):
                db.execute('INSERT INTO limited_cards VALUES(?,?,NULL,NULL,NULL,NULL)',(eid,serial))
    return {'ok':True,'season':season,'weapons':len(weapons),'pool':len(weapons)*SEASON_WEAPON_TOTAL}


# ---- 角色战卡（）：一张立绘 + 本人签名，卡面不写其他字。
# 发行 total 张；first_to 填了就把 No.01 直接发给这位在会成员（source='grant'），其余编号进拆卡池。
ROLE_ARTS={}

def issue_role(db,art,total,operator,first_to='',now=None):
    _tables(db)
    art=str(art or '').strip().lower()
    if art not in ROLE_ARTS:raise LimitedError('没有这张角色立绘。')
    try:total=int(total)
    except (TypeError,ValueError):raise LimitedError('发行量写数字。') from None
    if not 2<=total<=MAX_TOTAL:raise LimitedError(f'发行量写 2–{MAX_TOTAL}。')
    eid='role:'+art
    if db.execute('SELECT 1 FROM limited_editions WHERE id=?',(eid,)).fetchone():raise LimitedError('这张角色战卡已经发行过了，不能重印。')
    to=None
    if str(first_to or '').strip():
        to=db.execute('SELECT id,name FROM roster WHERE lower(name)=lower(?) AND active=1',(str(first_to).strip(),)).fetchone()
        if not to:raise LimitedError('找不到这位在会成员，名字要和游戏名一致。')
    now=time.time() if now is None else now
    sig=ROLE_ARTS[art];face=dict(type='role',art=art,sig=sig,present=0)
    with db:
        db.execute('INSERT INTO limited_editions VALUES(?,?,?,?,?,?,?,?,?)',(eid,'role',art,sig,'',total,json.dumps(face),str(operator or ''),now))
        for serial in range(1,total+1):
            if serial==1 and to:db.execute("INSERT INTO limited_cards VALUES(?,?,?,?,'grant',?)",(eid,1,to[0],to[1],now))
            else:db.execute('INSERT INTO limited_cards VALUES(?,?,NULL,NULL,NULL,NULL)',(eid,serial))
    return {'ok':True,'id':eid,'first_to':to and to[1],'pool':total-(1 if to else 0)}
