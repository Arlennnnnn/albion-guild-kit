"""Shared LAN trial data only. This is NOT production login or ledger storage."""
import json
import re
import sqlite3
import time
from pathlib import Path


class SharedConflict(Exception):
    pass


class TrialShared:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(self.path,timeout=10)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS trial_state(id INTEGER PRIMARY KEY,revision INTEGER NOT NULL,data TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS trial_backups(revision INTEGER PRIMARY KEY,data TEXT,at REAL);
          CREATE TABLE IF NOT EXISTS trial_imports(client TEXT PRIMARY KEY,platform TEXT,data TEXT,at REAL);
        ''')

    def close(self):self.db.close()

    def state(self):
        row=self.db.execute('SELECT revision,data FROM trial_state WHERE id=1').fetchone()
        return dict(revision=row[0],data=json.loads(row[1]),initialized=True) if row else dict(revision=0,data=None,initialized=False)

    @staticmethod
    def validate(data):
        if not isinstance(data,dict) or set(data)-{'activities','templates','defaultActivityId','ledger'}:raise ValueError('Invalid shared data')
        for field in ('activities','templates'):
            if not isinstance(data.get(field),dict) or len(data[field])>1000:raise ValueError('Invalid records')
            for key,row in data[field].items():
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,120}',key) or not isinstance(row,dict):raise ValueError('Invalid record identity')
        for activity in data['activities'].values():
            state=activity.get('state') or {}
            config=state.get('massConfig') or {}
            teams=config.get('teams') or []
            if not 1<=len(teams)<=20 or any(len(team.get('slots',[]))!=20 for team in teams):raise ValueError('每队必须有20个岗位。')
            bombs=config.get('bombs') or []
            if not isinstance(bombs,list) or len(bombs)>4 or any(not isinstance(b,dict) or not 1<=len(b.get('slots') or [])<=100 for b in bombs):raise ValueError('炸弹队人数需为1–100人。')
            names=[]
            for team in [*teams,*bombs,{'id':'special','slots':config.get('special',[])}]:
                for i,_ in enumerate(team['slots']):
                    key=team['id']+':'+str(i)
                    name=(state.get('rowEdits') or {}).get(key,'')
                    if name:
                        if not isinstance(name,str) or len(name)>100:raise ValueError('Invalid member')
                        names.append(name.casefold())
            reg=state.get('reg') or {}
            if reg.get('slot'):
                names.append('player001')
            if len(names)!=len(set(names)):raise ValueError('同一成员不能重复占位。')
        if data.get('defaultActivityId') not in data['activities'] and not (not data['activities'] and data.get('defaultActivityId')==''):raise ValueError('Missing current activity')
        if not isinstance(data.get('ledger',[]),list):raise ValueError('Invalid trial ledger')

    def bootstrap(self,client,platform,data):
        self.validate(data)
        raw=json.dumps(data,ensure_ascii=False)
        previous=self.state()
        with self.db:
            inserted=self.db.execute('INSERT OR IGNORE INTO trial_imports VALUES(?,?,?,?)',(str(client)[:120],str(platform)[:20],raw,time.time())).rowcount
            # A phone's older browser cache must not initialize over the desktop edits.
            if platform=='desktop' and not self.db.execute('SELECT 1 FROM trial_state WHERE id=1').fetchone():
                self.db.execute('INSERT INTO trial_state VALUES(1,1,?)',(raw,))
        result=self.state()
        meaningful=bool(data['templates']) or any(key!='demo-original' or activity.get('state',{}).get('rowWeaponEdits') or any(activity.get('state',{}).get('rowEdits',{}).values()) for key,activity in data['activities'].items())
        result['legacy_backup_available']=bool(previous['initialized'] and inserted and meaningful and data!=previous['data'])
        return result

    def recover(self,client):
        row=self.db.execute('SELECT data FROM trial_imports WHERE client=?',(str(client)[:120],)).fetchone()
        if not row:raise ValueError('没有找到此设备的原配置备份。')
        incoming=json.loads(row[0]);operations=[]
        suffix='-recovered-'+str(int(time.time()*1000))
        for kind in ('templates','activities'):
            for key,value in incoming[kind].items():
                new_key=key[:75]+suffix;value=json.loads(json.dumps(value));value['id']=new_key;value['name']='Recovered · '+str(value.get('name') or key)
                operations.append(dict(path=[kind,new_key],oldExists=False,value=value))
        return self.patch(operations)

    @staticmethod
    def lookup(data,path):
        cursor=data
        for part in path:
            if not isinstance(cursor,dict) or part not in cursor:return False,None
            cursor=cursor[part]
        return True,cursor

    def patch(self,operations):
        if not isinstance(operations,list) or len(operations)>3000:raise ValueError('Invalid changes')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            old=self.state()
            if not old['initialized']:raise SharedConflict('请先在电脑打开页面，迁入原有配置。')
            data=json.loads(json.dumps(old['data']))
            for op in operations:
                path=op.get('path')
                if not isinstance(path,list) or not 1<=len(path)<=12 or any(not isinstance(p,str) or p in ('__proto__','constructor','prototype') for p in path):raise ValueError('Invalid change path')
                exists,value=self.lookup(data,path)
                desired=op.get('value');delete=bool(op.get('delete'))
                if exists == (not delete) and (delete or value==desired):continue
                if exists!=bool(op.get('oldExists')) or exists and value!=op.get('old'):
                    raise SharedConflict('另一设备已修改同一处内容；已保留本机修改，请选择重新读取或重试。')
                cursor=data
                for part in path[:-1]:
                    if part not in cursor:cursor[part]={}
                    cursor=cursor[part]
                    if not isinstance(cursor,dict):raise SharedConflict('配置结构已改变，请重新读取。')
                if delete:cursor.pop(path[-1],None)
                else:cursor[path[-1]]=desired
            self.validate(data)
            raw=json.dumps(data,ensure_ascii=False)
            self.db.execute('INSERT OR IGNORE INTO trial_backups VALUES(?,?,?)',(old['revision'],json.dumps(old['data'],ensure_ascii=False),time.time()))
            self.db.execute('UPDATE trial_state SET revision=?,data=? WHERE id=1',(old['revision']+1,raw))
            self.db.execute('DELETE FROM trial_backups WHERE revision<?',(old['revision']-200,))      # 历史版本只保留最近 200 个，避免库文件无限增长
            self.db.commit()
            return self.state()
        except Exception:
            self.db.rollback();raise
