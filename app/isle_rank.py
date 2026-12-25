"""公会岛划船排行榜（）：浮空水道和环岛划船赛，每人每条赛道只留最好成绩。
成绩由玩家的浏览器算出来再上报，服务器只能挡住明显不可能的：要先开局登记，用时不能短于下限，也不能比真实经过的时间还长。
所以榜单只作荣誉展示，不发公会币。"""
import math,secrets,time

TRACKS={'sky':(45_000,900_000),'sea':(45_000,900_000)}      # 赛道:(最短毫秒, 最长毫秒)
TOP=30
COUNTDOWN=2.0       # 倒数 3 秒以上才开始计时，留一点余量
KEEP=3600


class RankError(ValueError):pass


def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS isle_runs(id TEXT PRIMARY KEY,member TEXT NOT NULL,track TEXT NOT NULL,at REAL NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS isle_best(member TEXT NOT NULL,track TEXT NOT NULL,ms INTEGER NOT NULL,at REAL NOT NULL,runs INTEGER NOT NULL DEFAULT 1,PRIMARY KEY(member,track))')


def _active(db,member):
    row=db.execute('SELECT active FROM roster WHERE id=?',(str(member),)).fetchone()
    if not row or not row[0]:raise RankError('只有在册成员的成绩能上榜。')


def start(db,member,track,now=None):
    tables(db);now=now or time.time();member=str(member)
    if track not in TRACKS:raise RankError('没有这条赛道。')
    _active(db,member);run=secrets.token_urlsafe(12)
    with db:      # 每人同时只有一局有效，重新开始就作废上一局
        db.execute('DELETE FROM isle_runs WHERE member=? OR at<?',(member,now-KEEP))
        db.execute('INSERT INTO isle_runs VALUES(?,?,?,?)',(run,member,track,now))
    return dict(run=run)


def finish(db,member,run,ms,now=None):
    tables(db);now=now or time.time();member=str(member)
    if isinstance(ms,bool) or not isinstance(ms,(int,float)) or not math.isfinite(ms):raise RankError('成绩格式不对。')
    ms=int(ms);_active(db,member)
    with db:
        row=db.execute('SELECT track,at FROM isle_runs WHERE id=? AND member=?',(str(run or ''),member)).fetchone()
        if not row or now-row[1]>KEEP:raise RankError('这一局已经失效，成绩没有上传。')
        track,at=row;low,high=TRACKS[track]
        if not low<=ms<=high or ms/1000>now-at-COUNTDOWN+1:raise RankError('这个成绩不合理，没有上传。')
        db.execute('DELETE FROM isle_runs WHERE id=?',(str(run),))
        old=db.execute('SELECT ms FROM isle_best WHERE member=? AND track=?',(member,track)).fetchone()
        if not old:db.execute('INSERT INTO isle_best VALUES(?,?,?,?,1)',(member,track,ms,now))
        elif ms<old[0]:db.execute('UPDATE isle_best SET ms=?,at=?,runs=runs+1 WHERE member=? AND track=?',(ms,now,member,track))
        else:db.execute('UPDATE isle_best SET runs=runs+1 WHERE member=? AND track=?',(member,track))
    return dict(view(db,member),track=track,best=not old or ms<old[0])


def view(db,member,styles=None):
    """两条赛道的榜单。退会的人不显示，也不占名次。"""
    tables(db);member=str(member)
    if styles is None:
        import card_packs;styles=card_packs.name_styles(db)
    out={}
    for track in TRACKS:
        rows=db.execute('SELECT b.member,r.name,b.ms,b.at FROM isle_best b JOIN roster r ON r.id=b.member WHERE b.track=? AND r.active=1 ORDER BY b.ms,b.at',(track,)).fetchall()
        def item(m,n,ms,at):
            d=dict(n=n,s=(styles.get(str(n).lower()) or {}).get('s',''),ms=ms,at=int(at))
            if str(m)==member:d['me']=True
            return d
        mine=next((i for i,r in enumerate(rows) if str(r[0])==member),None)
        top=[item(*r) for r in rows[:TOP]]
        if mine is not None and mine>=TOP:top.append(item(*rows[mine]))
        out[track]=dict(rows=top,total=len(rows),me=None if mine is None else dict(rank=mine+1,ms=rows[mine][2]))
    return dict(tracks=out)
