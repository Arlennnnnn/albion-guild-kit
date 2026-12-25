"""成员自己填的“我的 MASS 武器”：主玩最多 3 把（按熟练度排，有顺序）、可补位最多 3 把（不排名）。
成员网站只能改自己的（身份取自登录会话）；后台 MASS 点开成员时只读显示。只记武器 ID，不分 T 级。"""
import json,time

LIMIT=3
TABLE='CREATE TABLE IF NOT EXISTS member_mass_weapons (member TEXT PRIMARY KEY,main TEXT NOT NULL,fill TEXT NOT NULL,updated REAL NOT NULL)'


class MemberWeapons:
    def __init__(self,db,valid_ids):
        """valid_ids：返回当前 MASS 武器目录 ID 集合的函数（含战争坐骑 BATTLE_MOUNT）。"""
        self.db=db;self.valid_ids=valid_ids
        db.execute(TABLE);db.commit()

    @staticmethod
    def _empty():return {'main':[],'fill':[],'updated':None}

    def get(self,member):
        row=self.db.execute('SELECT main,fill,updated FROM member_mass_weapons WHERE member=?',(member,)).fetchone()
        if not row:return self._empty()
        try:main,fill=json.loads(row[0]),json.loads(row[1])
        except ValueError:return self._empty()
        return {'main':[x for x in main if isinstance(x,str)][:LIMIT],'fill':[x for x in fill if isinstance(x,str)][:LIMIT],'updated':row[2]}

    def by_name(self,name):
        """后台按游戏 ID 查：先精确匹配，再不分大小写。查不到成员或没填返回 None。"""
        row=self.db.execute('SELECT id FROM roster WHERE name=? ORDER BY active DESC LIMIT 1',(name,)).fetchone() \
            or self.db.execute('SELECT id FROM roster WHERE name=? COLLATE NOCASE ORDER BY active DESC LIMIT 1',(name,)).fetchone()
        if not row:return None
        data=self.get(row[0])
        return data if data['main'] or data['fill'] else None

    def _clean(self,value,label,valid):
        if value is None:value=[]
        if not isinstance(value,list):raise ValueError(label+'格式无效。')
        out=[]
        for item in value:
            if not isinstance(item,str) or item not in valid:raise ValueError(label+'里有不认识的武器，请刷新页面后重选。')
            if item in out:raise ValueError(label+'里有重复的武器。')
            out.append(item)
        if len(out)>LIMIT:raise ValueError(label+'最多 %d 把。'%LIMIT)
        return out

    def save(self,member,main,fill,now=None):
        valid=set(self.valid_ids())
        main=self._clean(main,'主玩武器',valid);fill=self._clean(fill,'可补位武器',valid)
        if set(main)&set(fill):raise ValueError('同一把武器不能既是主玩又是补位。')
        with self.db:
            if not main and not fill:
                self.db.execute('DELETE FROM member_mass_weapons WHERE member=?',(member,))
                return self._empty()
            stamp=time.time() if now is None else now
            self.db.execute('INSERT OR REPLACE INTO member_mass_weapons VALUES(?,?,?,?)',(member,json.dumps(main),json.dumps(fill),stamp))
        return {'main':main,'fill':fill,'updated':stamp}
