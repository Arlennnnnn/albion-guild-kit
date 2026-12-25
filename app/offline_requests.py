"""持久化申请收件箱；只回补绑定/奖励，绝不重放查询、审批或记账指令。"""
import asyncio,json,re,time
from types import SimpleNamespace
from khl import api


MAX_ATTEMPTS=12      # 每 5 分钟试一次，最多 12 次（约 1 小时）


def application_command(content):
    raw=re.sub(r'^(?:\(met\)[\w:]+\(met\)[\s\u200b]*)+(?=/)','',(content or '').strip())
    parts=raw.split(maxsplit=1)
    if parts and parts[0].casefold()=='/bind':return '/绑定'      # 英文绑定命令，同样补收
    return parts[0] if parts and parts[0] in ('/绑定','/奖励提交') else None


class OfflineRequests:
    def __init__(self,engine):
        self.e=engine;self.db=engine.db;self.lock=asyncio.Lock();self.retry_after={};self.refused={}      # 频道历史读不了时先歇一阵，别每分钟都去敲
        self.db.execute('CREATE TABLE IF NOT EXISTS offline_channels (channel TEXT PRIMARY KEY,guild TEXT,since REAL,progress TEXT,error TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS offline_inbox (id TEXT PRIMARY KEY,channel TEXT,guild TEXT,payload TEXT,state TEXT,attempts INTEGER,next_try REAL,note TEXT)')
        self.db.execute('CREATE INDEX IF NOT EXISTS offline_inbox_pending ON offline_inbox(state,next_try)')
        self.db.commit();self.discover()

    def scope(self):
        """本进程负责的服务器：Discord 进程是自己的服务器，KOOK 进程是公会服务器（没配置就不限）。KOOK 和 Discord 的频道各扫各的，互不串台。"""
        if getattr(self.e,'platform','kook')=='discord':return str(getattr(self.e,'guild_scope',None) or '')
        return str(self.e.siphon.config().get('guild') or '') or None

    def watch(self,guild,channel):
        if not str(channel or '').strip():return      # 网站提交的奖励没有频道，不用去读
        with self.db:self.db.execute('INSERT OR IGNORE INTO offline_channels VALUES(?,?,?,NULL,?)',(str(channel),str(guild),time.time()*1000,''))

    def discover(self):
        primary=self.scope()
        pairs=list(self.db.execute('SELECT guild,channel FROM approval_channels'))+list(self.db.execute('SELECT DISTINCT guild,channel FROM binding_requests'))+list(self.db.execute('SELECT DISTINCT guild,channel FROM reward_claims'))
        for guild,channel in pairs:
            if not primary or str(guild)==str(primary):self.watch(guild,channel)

    def save(self,guild,channel,m):
        if not application_command(m.get('content')) or (m.get('author') or {}).get('bot'):return
        if str(m.get('type')) not in ('1','9'):return
        with self.db:self.db.execute('INSERT OR IGNORE INTO offline_inbox VALUES(?,?,?,?,?,0,0,?)',(str(m['id']),str(channel),str(guild),json.dumps(m,ensure_ascii=False),'pending',''))

    async def handle_live(self,msg):
        if (msg.content or '').strip()=='/离线频道':
            guild=msg.extra.get('guild_id')
            if not guild or not await self.e.admin(msg):
                await msg.reply('仅服务器服主或管理员可以设置离线申请频道。');return True
            self.watch(guild,msg.target_id)
            await msg.reply('此频道已启用离线申请补收，从现在起生效。只补收绑定和奖励申请，不补发旧查询或审批按钮操作。')
            return True
        if not application_command(msg.content) or not msg.extra.get('guild_id'):return False
        async with self.lock:
            guild=str(msg.extra['guild_id']);channel=str(msg.target_id);self.watch(guild,channel)
            quote=msg.extra.get('quote') or {}
            if not quote and getattr(msg,'quote',None):quote={'id':msg.quote.id}
            m=dict(id=str(msg.id),type=9,content=msg.content,author=msg.extra.get('author') or {'id':str(msg.author_id)},quote=quote)
            m['author']['id']=str(msg.author_id)
            self.save(guild,channel,m)
            await self.process(str(msg.id),live_reply=msg.reply)
        return True

    async def scan(self,channel,guild,since,progress):
        p=json.loads(progress) if progress else {'before':None,'top':since}
        for _ in range(20):
            args=dict(target_id=channel,page_size=50)
            if p['before']:args.update(msg_id=p['before'],flag='before')
            response=await asyncio.wait_for(self.e.send(api.Message.list(**args)),25)
            rows=response.get('items')
            if not isinstance(rows,list):raise ValueError('频道历史返回格式异常')
            boundary=False
            for m in rows:
                at=m.get('create_at')
                if not isinstance(at,(int,float)) or not m.get('id'):raise ValueError('历史消息缺少时间或编号')
                p['top']=max(p['top'],at)
                if at<since:boundary=True;continue
                self.save(guild,channel,m)
            if boundary or len(rows)<50:
                with self.db:self.db.execute('UPDATE offline_channels SET since=?,progress=NULL,error=? WHERE channel=?',(p['top'],'',channel))
                return
            oldest=min(enumerate(rows),key=lambda pair:(pair[1]['create_at'],-pair[0]))[1]['id']
            if oldest==p['before']:raise ValueError('频道历史重复分页')
            p['before']=oldest
            with self.db:self.db.execute('UPDATE offline_channels SET progress=?,error=? WHERE channel=?',(json.dumps(p),'',channel))
            await asyncio.sleep(.25)

    def saved(self,identifier):
        return bool(self.db.execute('SELECT 1 FROM binding_requests WHERE message=?',(identifier,)).fetchone() or self.db.execute('SELECT 1 FROM reward_claims WHERE message=?',(identifier,)).fetchone())

    async def process(self,identifier,live_reply=None):
        r=self.db.execute('SELECT channel,guild,payload,state,attempts,note FROM offline_inbox WHERE id=?',(identifier,)).fetchone()
        if not r or r[3] in ('done','rejected'):return
        channel,guild,payload,_,attempts,previous=r
        if self.saved(identifier):
            with self.db:self.db.execute("UPDATE offline_inbox SET state='done' WHERE id=?",(identifier,))
            return
        m=json.loads(payload);answers=[]
        async def reply(text):
            answers.append(text)
            if live_reply:await live_reply(text)
            elif text!=previous:await self.e.send(api.Message.create(type=1,target_id=channel,temp_target_id=str(m['author']['id']),content=text))
        msg=SimpleNamespace(id=identifier,content=m['content'],author_id=str(m['author']['id']),target_id=channel,extra={'guild_id':guild,'author':m['author'],'quote':m.get('quote') or {}},quote=None,reply=reply)
        try:
            if application_command(m['content'])=='/绑定':await self.e.bindings.handle(msg,self.e.send)
            else:await self.e.rewards.handle(msg,self.e.admin,self.e.send)
            state='done' if self.saved(identifier) else 'rejected'
            text=answers[-1] if answers else ''
            if state!='done' and any(x in text for x in ('尚未绑定','另一条待审批','未完成','暂','失败','another pending')):state='pending'
            if state=='pending' and attempts+1>=MAX_ATTEMPTS:state='rejected';text=(text+' （已重试多次仍未成功，已放弃；请重新发送命令）')[:1000]      # 不再无限重试
            with self.db:self.db.execute('UPDATE offline_inbox SET state=?,attempts=?,next_try=?,note=? WHERE id=?',(state,attempts+1,time.time()+300,text[:1000],identifier))
        except Exception:
            with self.db:self.db.execute('UPDATE offline_inbox SET attempts=?,next_try=?,state=? WHERE id=?',(attempts+1,time.time()+300,'rejected' if attempts+1>=MAX_ATTEMPTS else 'pending',identifier))

    async def tick(self):
        self.discover()
        scope=self.scope()
        for channel,guild,since,progress in self.db.execute('SELECT channel,guild,since,progress FROM offline_channels').fetchall():
            if not channel or scope and str(guild)!=scope:continue
            if self.retry_after.get(channel,0)>time.time():continue
            try:
                await self.scan(channel,guild,since,progress);self.retry_after.pop(channel,None);self.refused.pop(channel,None)
            except Exception as error:
                # 失败后 1 小时再试；平台连续 3 次明确拒绝（频道已删或没权限）改成一天一次。断网、超时不算拒绝，恢复后要尽快补收
                code=getattr(error,'err_code',None);n=self.refused[channel]=self.refused.get(channel,0)+1 if code is not None else 0
                hours=24 if n>=3 else 1;self.retry_after[channel]=time.time()+hours*3600
                reason=type(error).__name__+('' if code is None else ' %s %s'%(code,' '.join(str(getattr(error,'err_message','')).split())[:80]))
                with self.db:self.db.execute('UPDATE offline_channels SET error=? WHERE channel=?',(reason,channel))
                print(f'申请频道（尾号 {str(channel)[-4:]}）历史读取未完成，{hours} 小时后重试：{reason}',flush=True)
        rows=[r for r in self.db.execute("SELECT id,guild FROM offline_inbox WHERE state='pending' AND next_try<=? ORDER BY json_extract(payload,'$.create_at'),rowid LIMIT 200",(time.time(),)).fetchall() if not scope or str(r[1])==scope]
        rows=[(r[0],) for r in rows]
        for identifier, in rows:
            async with self.lock:await self.process(identifier)

    async def worker(self):
        while True:
            try:await self.tick()
            except Exception:print('离线申请补处理未完成，将稍后继续。',flush=True)
            await asyncio.sleep(60)
