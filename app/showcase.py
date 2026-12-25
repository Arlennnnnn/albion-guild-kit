"""成员卡片展示页（）：成员从自己卡册里挑最多 MAX 张，所有成员都能看。
只存卡的 key 和顺序；读的时候按当前持有关系过滤（送走/被回收的卡自动从展示里消失）。"""
import json,time

MAX=10


class ShowcaseError(ValueError):pass


def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS cp_showcase(member TEXT PRIMARY KEY,keys TEXT NOT NULL,at REAL NOT NULL)')


def owned(db,member):
    """成员现在手里所有卡（与卡册同一套 key 和数据），按 key 索引。"""
    import card_packs as C,limited_cards as L,shared_cards as S
    C.tables(db)
    out={}
    for c in L.member_cards(db,member):
        k='limited:%s:%d'%(c['edition'],c['serial'])
        out[k]=dict(key=k,kind='limited',rarity='L',title=c['title'],kind_text=L.KINDS.get(c['kind'],'限量卡'),
                    data=dict(edition=c['edition'],serial=c['serial'],total=c['total'],face=c['face']))
    for c in S.owned(db,member)+C.id_cards(db,member):
        out[c['key']]=dict(key=c['key'],kind=c['kind'],rarity=c['rarity'],title=c['title'],kind_text=C.KIND_NAME.get(c['kind'],c['kind']),data=c['data'])
    return out


def _stored(db,member):
    row=db.execute('SELECT keys FROM cp_showcase WHERE member=?',(str(member),)).fetchone()
    try:return [str(k) for k in json.loads(row[0])] if row else []
    except ValueError:return []


def save(db,member,keys,now=None):
    tables(db)
    if not isinstance(keys,list) or any(not isinstance(k,str) for k in keys):raise ShowcaseError('展示卡格式不对。')
    if len(keys)>MAX:raise ShowcaseError('最多展示 %d 张。'%MAX)
    if len(set(keys))!=len(keys):raise ShowcaseError('同一张卡不能放两次。')
    have=owned(db,member)
    if any(k not in have for k in keys):raise ShowcaseError('只能展示自己卡册里的卡。')
    with db:db.execute('INSERT OR REPLACE INTO cp_showcase VALUES(?,?,?)',(str(member),json.dumps(keys),now or time.time()))
    return dict(ok=True,keys=keys)


def view(db,viewer,name=''):
    """看某人的展示页；name 为空看自己。只能看在册成员。"""
    tables(db)
    if name:
        row=db.execute('SELECT id,name,active FROM roster WHERE lower(name)=lower(?)',(str(name).strip(),)).fetchone()
        if not row or not row[2]:raise ShowcaseError('找不到这位成员。')
        member,display=row[0],row[1]
    else:
        member=str(viewer);r=db.execute('SELECT name FROM roster WHERE id=?',(member,)).fetchone();display=r[0] if r else ''
    have=owned(db,member)
    cards=[have[k] for k in _stored(db,member) if k in have]
    stats=dict(total=len(have),red=sum(1 for c in have.values() if c['rarity']=='X'),limited=sum(1 for c in have.values() if c['kind']=='limited'))
    return dict(name=display,mine=str(member)==str(viewer),max=MAX,cards=cards,stats=stats)
