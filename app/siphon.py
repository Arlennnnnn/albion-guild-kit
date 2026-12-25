"""独立虹吸库存：导入预览、持久化去重、批次撤销、通知发件箱。"""
import brand
from brand import T as _T
import os
import asyncio
from datetime import datetime,timedelta,timezone
import hashlib,json,secrets,time,uuid,re
from pathlib import Path
from khl import api
from siphon_excel import combine
from giveaway import safe_prize

BJ=timezone(timedelta(hours=8))


class Siphon:
    def __init__(self,engine):
        self.engine=engine;self.db=engine.db;self.lock=asyncio.Lock()
        for sql in [
            'CREATE TABLE IF NOT EXISTS siphon_exemptions (member_key TEXT PRIMARY KEY,enabled INTEGER NOT NULL,operator TEXT NOT NULL,updated REAL NOT NULL)',
            'CREATE TABLE IF NOT EXISTS siphon_exemption_log (id INTEGER PRIMARY KEY AUTOINCREMENT,member_key TEXT NOT NULL,enabled INTEGER NOT NULL,operator TEXT NOT NULL,created REAL NOT NULL)',
            'CREATE TABLE IF NOT EXISTS siphon_batches (id TEXT PRIMARY KEY,request TEXT UNIQUE,filename TEXT,created REAL,operator TEXT,state TEXT,void_reason TEXT,void_by TEXT,void_at REAL,report TEXT)',
            'CREATE TABLE IF NOT EXISTS siphon_entries (id TEXT PRIMARY KEY,batch TEXT,identity TEXT,name TEXT,member_key TEXT,at TEXT,amount INTEGER,reason TEXT,sources TEXT)',
            'CREATE INDEX IF NOT EXISTS siphon_identity ON siphon_entries(identity)',
            'CREATE TABLE IF NOT EXISTS siphon_rules (base TEXT PRIMARY KEY,keep INTEGER,note TEXT)',
            'CREATE TABLE IF NOT EXISTS siphon_staging (id TEXT PRIMARY KEY,created REAL,data TEXT)',
            'CREATE TABLE IF NOT EXISTS siphon_files (hash TEXT PRIMARY KEY,name TEXT,data BLOB,created REAL)',
            'CREATE TABLE IF NOT EXISTS siphon_config (id INTEGER PRIMARY KEY,data TEXT)',
            'CREATE TABLE IF NOT EXISTS siphon_jobs (id TEXT PRIMARY KEY,channel TEXT,pages TEXT,next_page INTEGER,state TEXT,error TEXT,next_try REAL,created REAL)']:
            self.db.execute(sql)
        self.db.execute('CREATE TABLE IF NOT EXISTS siphon_discord_channels (guild TEXT PRIMARY KEY,channel TEXT NOT NULL)')
        self.db.commit()

    def config(self):
        row=self.db.execute('SELECT data FROM siphon_config WHERE id=1').fetchone()
        data=json.loads(row[0]) if row else dict(enabled=False,guild='',channel='',after_import=True,weekly=True,weekday=0,hour=20,minute=0,baseline=True)
        fixed=os.environ.get('GUILDKIT_KOOK_GUILD','').strip()
        if fixed:data['guild']=fixed      # 部署时写死本公会服务器，后台也改不掉
        return data

    def configure(self,data):
        if any(type(data.get(k)) is not bool for k in ('enabled','after_import','weekly','baseline')):raise ValueError('通知开关无效。')
        for key,limit in [('weekday',6),('hour',23),('minute',59)]:
            if type(data.get(key)) is not int or not 0<=data[key]<=limit:raise ValueError('通知时间无效。')
        if data['enabled'] and (not data.get('guild') or not data.get('channel') or not data['baseline']):raise ValueError('请选择KOOK服务器和通知频道，并确认期初库存。')
        old=self.config();data=dict(data)
        same=all(old.get(k)==data.get(k) for k in ('weekday','hour','minute')) and old.get('enabled')
        data['schedule_start']=old.get('schedule_start',time.time()) if same else time.time()
        with self.db:
            if old.get('channel')!=data.get('channel'):
                self.db.execute("UPDATE siphon_jobs SET state='cancelled',error='通知频道已变更' WHERE state='pending' AND id NOT LIKE '%:discord'")
            self.db.execute('INSERT OR REPLACE INTO siphon_config VALUES(1,?)',(json.dumps(data),))

    def rules(self):return dict(self.db.execute('SELECT base,keep FROM siphon_rules'))

    def preview(self,files):
        result=combine(files,self.rules())
        return self.stage(result,files)

    def stage(self,result,files):
        identifier=secrets.token_urlsafe(24)
        with self.db:
            for name,data in files:self.db.execute('INSERT OR IGNORE INTO siphon_files VALUES(?,?,?,?)',(hashlib.sha256(data).hexdigest(),name,data,time.time()))
            self.db.execute('DELETE FROM siphon_staging WHERE created<?',(time.time()-86400,))
            self.db.execute('INSERT INTO siphon_staging VALUES(?,?,?)',(identifier,time.time(),json.dumps(result,ensure_ascii=False)))
        return self.decorate_preview(identifier,result)

    def active_identities(self):return {r[0] for r in self.db.execute("SELECT e.identity FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch WHERE b.state='active'")}

    def decorate_preview(self,identifier,result):
        existing=self.active_identities();new=[r for r in result['rows'] if r['identity'] not in existing]
        return dict(token=identifier,files=result['files'],raw=result['raw'],unique=result['unique'],duplicates=result['duplicates'],existing=result['unique']-len(new),new=len(new),net=sum(r['amount'] for r in new),start=result['start'],end=result['end'],errors=result['errors'],ambiguous=result['ambiguous'],sample=new[:30],members=len(result['members']))

    def commit(self,token,operator,decisions=None):
        if not operator.strip() or len(operator)>60:raise ValueError('请填写导入经办人。')
        decisions=decisions or {}
        old=self.db.execute('SELECT id,report FROM siphon_batches WHERE request=?',(token,)).fetchone()
        if old:return dict(id=old[0],**json.loads(old[1]))
        row=self.db.execute('SELECT created,data FROM siphon_staging WHERE id=?',(token,)).fetchone()
        if not row or row[0]<time.time()-86400:raise ValueError('预览已失效，请重新上传文件。')
        data=json.loads(row[1])
        if data['errors']:raise ValueError('有无效流水，未入账。请更正文件后重新上传。')
        for group in data['ambiguous']:
            keep=decisions.get(group['base'])
            if type(keep) is not int or not 1<=keep<=group['retained']:raise ValueError('请逐项确认同秒重复流水保留几笔。')
        choices={g['base']:decisions[g['base']] for g in data['ambiguous']}
        rows=[r for r in data['rows'] if r['ordinal']<=choices.get(r['base'],r['ordinal'])]
        identifier=uuid.uuid4().hex[:16]
        with self.db:
            existing=self.active_identities();new=[r for r in rows if r['identity'] not in existing]
            if not new:raise ValueError('没有新的流水，全部已入账；未创建重复批次。')
            report=dict(raw=data['raw'],inserted=len(new),duplicates=data['raw']-len(new),net=sum(r['amount'] for r in new),start=min(r['at'] for r in new),end=max(r['at'] for r in new),decisions=choices,files=data['files'])
            self.db.execute('INSERT INTO siphon_batches VALUES(?,?,?,?,?,?,?,?,?,?)',(identifier,token,' / '.join(f['file'] for f in data['files']),time.time(),operator,'active','','',None,json.dumps(report)))
            self.db.executemany('INSERT INTO siphon_entries VALUES(?,?,?,?,?,?,?,?,?)',[(uuid.uuid4().hex,identifier,r['identity'],r['name'],r['key'],r['at'],r['amount'],r['reason'],json.dumps(r['sources'],ensure_ascii=False)) for r in new])
            for base,keep in choices.items():self.db.execute('INSERT OR REPLACE INTO siphon_rules VALUES(?,?,?)',(base,keep,'导入时经办人 '+operator+' 确认'))
            self._enqueue('import-'+identifier)
        return dict(id=identifier,**report)

    def void(self,identifier,operator,reason):
        if not operator.strip() or len(operator)>60 or not reason.strip() or len(reason)>250:raise ValueError('请填写撤销人和原因。')
        with self.db:
            row=self.db.execute('SELECT state FROM siphon_batches WHERE id=?',(identifier,)).fetchone()
            if not row:raise ValueError('批次不存在。')
            if row[0]=='void':return
            self.db.execute("UPDATE siphon_batches SET state='void',void_reason=?,void_by=?,void_at=? WHERE id=?",(reason,operator,time.time(),identifier))
            self._enqueue('void-'+identifier)

    def adjust(self,name,amount,reason,operator,request):
        if not name.strip() or len(name)>100 or type(amount) is not int or not 0<abs(amount)<=10**9 or not reason.strip() or len(reason)>200 or not operator.strip() or len(operator)>60 or not request or len(request)>80:raise ValueError('请填写成员、非零整数数量、用途及经办人。')
        old=self.db.execute('SELECT b.id,e.name,e.amount,e.reason,b.operator FROM siphon_batches b JOIN siphon_entries e ON e.batch=b.id WHERE b.request=?',('adjust-'+request,)).fetchone()
        if old:
            if tuple(old[1:])!=(name.strip(),amount,'调整：'+reason,operator):raise ValueError('请求编号已用于另一笔调整，请刷新后重试。')
            return old[0]
        identifier=uuid.uuid4().hex[:16];at=datetime.now(BJ).strftime('%Y-%m-%d %H:%M:%S')
        with self.db:
            report=dict(inserted=1,raw=1,duplicates=0,net=amount,start=at,end=at)
            self.db.execute('INSERT INTO siphon_batches VALUES(?,?,?,?,?,?,?,?,?,?)',(identifier,'adjust-'+request,'手动调整',time.time(),operator,'active','','',None,json.dumps(report)))
            self.db.execute('INSERT INTO siphon_entries VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,identifier,'manual-'+request,name.strip(),name.strip().casefold(),at,amount,'调整：'+reason,'[]'))
            self._enqueue('adjust-'+identifier)
        return identifier

    def set_exempt(self,key,enabled,operator):
        if type(enabled) is not bool:raise ValueError('豁免开关无效。')
        key=str(key or '').strip().casefold();operator=str(operator or '').strip()
        if not operator or len(operator)>100:raise ValueError('经办人无效。')
        account=next((a for a in self.accounts() if a['key']==key),None)
        if account is None:raise ValueError('找不到这个虹吸账户。')
        if bool(account['exempt'])==enabled:return {'ok':True,'exempt':enabled}
        with self.db:
            now=time.time()
            self.db.execute('INSERT OR REPLACE INTO siphon_exemptions VALUES(?,?,?,?)',(key,int(enabled),operator,now))
            self.db.execute('INSERT INTO siphon_exemption_log(member_key,enabled,operator,created) VALUES(?,?,?,?)',(key,int(enabled),operator,now))
            self._prune_exempt_jobs()
        return {'ok':True,'exempt':enabled}

    def _prune_exempt_jobs(self):
        # Keep already-sent pages/progress intact; remove exempt recipients from remaining pages only.
        exempt={safe_prize(a['name']) for a in self.accounts() if a['exempt']}
        if not exempt:return
        for identifier,payload,next_page in self.db.execute("SELECT id,pages,next_page FROM siphon_jobs WHERE state='pending' AND id NOT LIKE '%:discord'").fetchall():      # Discord 的任务发送时才生成页面，不在这里修剪
            try:
                pages=json.loads(payload);remaining=[]
                for raw in pages[next_page:]:
                    cards=json.loads(raw);has_lines=False
                    for card in cards:
                        for module in card.get('modules',[]):
                            text=module.get('text',{})
                            if module.get('type')=='section' and text.get('type')=='kmarkdown':
                                lines=text.get('content','').splitlines()
                                lines=[line for line in lines if re.sub(r'^\(met\)[^()]+\(met\)\s*','',line).split('：**',1)[0] not in exempt]
                                text['content']='\n'.join(lines);has_lines=has_lines or bool(lines)
                    if has_lines:remaining.append(cards)
                if not remaining:
                    self.db.execute("UPDATE siphon_jobs SET state='cancelled',error='剩余提醒对象已豁免' WHERE id=?",(identifier,));continue
                kept=pages[:next_page]
                for i,cards in enumerate(remaining,next_page):
                    for card in cards:
                        for module in card.get('modules',[]):
                            if module.get('type')=='context':
                                for element in module.get('elements',[]):
                                    if 'content' in element:element['content']=re.sub(r'第\d+/\d+页',f'第{i+1}/{next_page+len(remaining)}页',element['content'])
                    kept.append(json.dumps(cards,ensure_ascii=False))
                self.db.execute('UPDATE siphon_jobs SET pages=? WHERE id=?',(json.dumps(kept,ensure_ascii=False),identifier))
            except (ValueError,TypeError,KeyError,AttributeError):
                self.db.execute("UPDATE siphon_jobs SET state='cancelled',error='豁免变更后旧通知格式无法核对，已停止发送' WHERE id=?",(identifier,))

    def accounts(self):
        roster={m['name'].casefold():m for m in self.engine.accounts.roster()}
        result={k:dict(key=k,name=m['name'],member=m['id'],active=m['active'],kook=m['kook'],discord=m.get('discord',''),deposit=0,withdrawal=0,balance=0,entries=0,last=None) for k,m in roster.items()}
        sql="SELECT e.member_key,e.name,SUM(CASE WHEN e.amount>0 THEN e.amount ELSE 0 END),SUM(CASE WHEN e.amount<0 THEN -e.amount ELSE 0 END),SUM(e.amount),COUNT(*),MAX(e.at) FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch WHERE b.state='active' GROUP BY e.member_key"
        for key,name,deposit,withdrawal,balance,entries,last in self.db.execute(sql):
            m=result.setdefault(key,dict(key=key,name=name,member='',active=False,kook=''))
            m.update(deposit=deposit,withdrawal=withdrawal,balance=balance,entries=entries,last=last)
        exempt={key for key, in self.db.execute('SELECT member_key FROM siphon_exemptions WHERE enabled=1')}
        for key,account in result.items():account['exempt']=key in exempt
        return sorted(result.values(),key=lambda m:(m['balance'],m['name'].casefold()))

    def ledger(self,key=None,page=1):
        if not 1<=page<=100000:raise ValueError('页码无效。')
        where=' WHERE e.member_key=?' if key else '';args=(key,) if key else ()
        count=self.db.execute('SELECT COUNT(*) FROM siphon_entries e'+where,args).fetchone()[0]
        rows=self.db.execute('SELECT e.id,e.batch,e.name,e.at,e.amount,e.reason,e.sources,b.state,b.operator,b.filename FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch'+where+' ORDER BY e.at DESC,e.id LIMIT 100 OFFSET ?',args+((page-1)*100,)).fetchall()
        keys=('id','batch','name','at','amount','reason','sources','state','operator','filename')
        return dict(total=count,page=page,rows=[dict(zip(keys,r)) for r in rows])

    def state(self):
        accounts=self.accounts()
        batches=[dict(zip(('id','filename','created','operator','state','void_reason','void_by','void_at','report'),r)) for r in self.db.execute('SELECT id,filename,created,operator,state,void_reason,void_by,void_at,report FROM siphon_batches ORDER BY created DESC')]
        for b in batches:b['report']=json.loads(b['report'])
        dates=self.db.execute("SELECT MIN(e.at),MAX(e.at),COUNT(*) FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch WHERE b.state='active'").fetchone()
        jobs=[dict(zip(('id','state','next_page','error','created'),r)) for r in self.db.execute('SELECT id,state,next_page,error,created FROM siphon_jobs ORDER BY created DESC LIMIT 20')]
        return dict(accounts=accounts,batches=batches,config=self.config(),jobs=jobs,start=dates[0],end=dates[1],entries=dates[2],net=sum(m['balance'] for m in accounts),negative=sum(m['balance']<0 for m in accounts),unbound_negative=sum(m['balance']<0 and not m['kook'] for m in accounts))

    def notification_pages(self,platform='kook'):
        state=self.state()
        rows=sorted((m for m in state['accounts'] if m['balance']<0 and not m['exempt']),key=lambda m:(m['balance'],m['name'].casefold()))
        pages=[]
        for i in range(0,len(rows),15):
            lines=[]
            for m in rows[i:i+15]:
                label=safe_prize(m['name'])
                if m['balance']<0:
                    who=('dc:'+m['discord']) if platform=='discord' and m.get('discord') else m['kook'] if platform=='kook' else ''
                    label=('(met)'+who+'(met) '+label) if who else label
                    lines.append(label+'：**'+str(m['balance'])+'** · 请补缴 '+str(-m['balance']))
                else:lines.append(label+'：'+str(m['balance']))
            modules=[{'type':'header','text':{'type':'plain-text','content':_T('⟦guild⟧ · 虹吸补缴提醒')}},{'type':'section','text':{'type':'kmarkdown','content':'\n'.join(lines)}},{'type':'context','elements':[{'type':'plain-text','content':'仅负库存 · 按欠缴数量由多到少 · 流水截至 '+str(state['end'] or '暂无')+' · 第'+str(i//15+1)+'/'+str((len(rows)+14)//15)+'页'}]}]
            pages.append(json.dumps([dict(type='card',theme='primary',color='#A28BC7',size='lg',modules=modules)],ensure_ascii=False))
        return pages

    def _enqueue_discord(self,identifier):
        row=self.db.execute('SELECT channel FROM siphon_discord_channels LIMIT 1').fetchone()
        job=identifier+':discord'
        if not row or self.db.execute('SELECT 1 FROM siphon_jobs WHERE id=?',(job,)).fetchone() or not self.notification_pages('discord'):return
        self.db.execute("UPDATE siphon_jobs SET state='cancelled',error='已由更新的库存通知替代' WHERE state='pending' AND id LIKE '%:discord' AND channel=?",(row[0],))
        # Discord 的通知在发送时才生成页面（总是最新的，豁免变更也自动生效），这里只记录“要发”。
        self.db.execute('INSERT OR IGNORE INTO siphon_jobs VALUES(?,?,?,0,?,?,0,?)',(job,row[0],'"live"','pending','',time.time()))      # 任务编号以 :discord 结尾 = Discord 的任务

    def _enqueue(self,identifier,manual=False):
        c=self.config()
        if not c['enabled'] or (not manual and not c['after_import']):return False
        self._enqueue_discord(identifier)
        if self.db.execute('SELECT 1 FROM siphon_jobs WHERE id=?',(identifier,)).fetchone():return True
        pages=self.notification_pages()
        if not pages:return False
        self.db.execute("UPDATE siphon_jobs SET state='cancelled',error='已由更新的库存通知替代' WHERE state='pending' AND id NOT LIKE '%:discord' AND channel=?",(c['channel'],))
        self.db.execute('INSERT OR IGNORE INTO siphon_jobs VALUES(?,?,?,0,?,?,0,?)',(identifier,c['channel'],json.dumps(pages,ensure_ascii=False),'pending','',time.time()))
        return True

    def notify(self,request):
        with self.db:
            if self.config()['enabled'] and not any(m['balance']<0 and not m['exempt'] for m in self.accounts()):raise ValueError('当前没有需要提醒的负库存成员（豁免成员不提醒）。')
            if not self._enqueue('manual-'+request,True):raise ValueError('请先启用并配置库存通知频道。')

    async def tick(self,now=None):
        async with self.lock:
            now=now or datetime.now(BJ);c=self.config()
            scheduled=(now-timedelta(days=(now.weekday()-c['weekday'])%7)).replace(hour=c['hour'],minute=c['minute'],second=0,microsecond=0)
            if scheduled>now:scheduled-=timedelta(days=7)
            if c['enabled'] and c['weekly'] and scheduled.timestamp()>=c.get('schedule_start',time.time()):
                with self.db:self._enqueue('weekly-'+scheduled.strftime('%Y-%m-%d'),True)
            if not c['enabled']:return
            platform=getattr(self.engine,'platform','kook')
            mine="id LIKE '%:discord'" if platform=='discord' else "id NOT LIKE '%:discord'"
            for identifier,channel,payload,next_page in self.db.execute("SELECT id,channel,pages,next_page FROM siphon_jobs WHERE state='pending' AND "+mine+" AND next_try<=? ORDER BY created LIMIT 1",(time.time(),)).fetchall():
                pages=self.notification_pages('discord') if payload=='"live"' else json.loads(payload)
                try:
                    for i in range(next_page,len(pages)):
                        await asyncio.wait_for(self.engine.send(api.Message.create(type=10,target_id=channel,content=pages[i])),25)
                        with self.db:self.db.execute('UPDATE siphon_jobs SET next_page=?,error=? WHERE id=?',(i+1,'',identifier))
                    with self.db:self.db.execute("UPDATE siphon_jobs SET state='sent' WHERE id=?",(identifier,))
                except Exception as error:
                    with self.db:self.db.execute('UPDATE siphon_jobs SET error=?,next_try=? WHERE id=?',(type(error).__name__,time.time()+300,identifier))

    async def worker(self):
        while True:
            try:await self.tick()
            except Exception:print('虹吸库存通知暂未完成，将稍后重试。',flush=True)
            await asyncio.sleep(30)

    async def handle(self,msg):
        raw=re.sub(r'^(?:\(met\)[\w:]+\(met\)[\s\u200b]*)+(?=/)','',(msg.content or '').strip())
        parts=raw.split(maxsplit=1)
        if not parts or parts[0] not in ('/虹吸','/我的虹吸','/虹吸库存','/虹吸频道'):return False
        if parts[0]=='/虹吸频道':      # Discord：管理员在要接收补缴提醒的频道发送（KOOK 的通知频道仍在后台配置）
            try:
                guild=str(msg.extra.get('guild_id') or '')
                if getattr(self.engine,'platform','kook')!='discord':raise ValueError('KOOK 的虹吸通知频道请在后台设置。')
                if not guild or not await self.engine.admin(msg):raise ValueError('仅服主或管理员可以设置虹吸通知频道。')
                with self.db:self.db.execute('INSERT OR REPLACE INTO siphon_discord_channels VALUES(?,?)',(guild,str(msg.target_id)))
                await msg.reply('此频道已设为虹吸补缴提醒频道（是否发送、发送时间沿用后台的虹吸通知设置）。')
            except ValueError as error:await msg.reply(str(error))
            return True
        if len(parts)>1:
            await msg.reply('发送 /虹吸 即可查询本人库存，无需填写其他人的ID。');return True
        try:
            row=self.engine.rewards.bound(msg.author_id)
            m=next(m for m in self.accounts() if m['key']==row[1].casefold())
            body=row[1]+' · 虹吸库存 '+str(m['balance'])+'\n存入 '+str(m['deposit'])+' / 取出 '+str(m['withdrawal'])+'\n流水截至 '+str(m['last'] or '暂无')
            if m['exempt']:body+='\n豁免 · 不发送补缴提醒'
            if m['balance']<0 and not m['exempt']:body+='\n请补缴 '+str(-m['balance'])
            await self.engine.send(api.Message.create(type=1,target_id=msg.target_id,temp_target_id=str(msg.author_id),content=body))
        except ValueError as error:await msg.reply(str(error))
        except Exception:await msg.reply('虹吸库存暂时查询失败，请稍后重试。')
        return True
