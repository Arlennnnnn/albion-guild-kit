"""成员账号：KOOK本人激活、独立密码、与管理后台隔离。"""
import brand
from brand import T as _T
import base64
import asyncio
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import time
from urllib.parse import urlsplit
from aiohttp import web
from khl import api

# 成员网站账号绑定的是“激活时的平台身份”：KOOK 用户 ID，或 Discord 的 dc:<id>；每次登录/取会话都要核对名册里这个角色现在仍绑定着同一个平台账号。
BOUND = "(CASE WHEN a.kook LIKE 'dc:%' THEN 'dc:'||COALESCE(r.discord,'') ELSE r.kook END)=a.kook AND a.kook NOT IN ('','dc:')"
BOUND_T = BOUND.replace('a.kook', 't.kook')
# 英文网站命令（不分大小写），给不读中文的 Discord 成员用
SITE_ENGLISH = {'/website': '/网站', '/activate': '/网站激活', '/resetpassword': '/网站重置密码'}
SITE_ERRORS_EN = {
    _T('请在⟦guild⟧公会服务器使用此指令。'): _T('Please use this command in the ⟦guild_en⟧ guild server.'),
    _T('请在⟦guild⟧公会服务器获取网站入口。'): _T('Please use this command in the ⟦guild_en⟧ guild server.'),
    '请先 /绑定 游戏角色名，并等待管理员通过。': 'Link your account first: send /bind <character name> and wait for an officer to approve.',
    '成员网站公网地址必须是HTTPS域名根地址。': 'The member site address is misconfigured. Please tell an officer.',
}


def digest(value):return hashlib.sha256(value.encode()).hexdigest()
def password_hash(password,salt):return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1,dklen=32).hex()

class MemberPortal:
    def website_url(self, token=''):
        configured=os.environ.get('GUILDKIT_MEMBER_SITE_URL','').strip().rstrip('/')
        if configured:
            parsed=urlsplit(configured)
            if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or parsed.port not in (None,443):
                raise ValueError('成员网站公网地址必须是HTTPS域名根地址。')
            base=configured+'/'
        else:
            base=(self.d.access.public_url or f'http://127.0.0.1:{self.d.port}')+'/members/'
        # A fragment-only change can leave KOOK's existing webview running old JS/ticket state.
        # This independent, non-secret nonce forces a fresh navigation; the credential stays in the fragment.
        return base+(('?open='+secrets.token_hex(6)+'#activate='+token) if token else '')

    def __init__(self,dashboard):
        self.d=dashboard;self.e=dashboard.albion;self.db=self.e.db
        for sql in (
            'CREATE TABLE IF NOT EXISTS member_accounts (member TEXT PRIMARY KEY,kook TEXT NOT NULL,salt TEXT NOT NULL,password TEXT NOT NULL,updated REAL NOT NULL)',
            'CREATE TABLE IF NOT EXISTS member_activation (token TEXT PRIMARY KEY,member TEXT,kook TEXT,expires REAL)',
            'CREATE TABLE IF NOT EXISTS member_sessions (token TEXT PRIMARY KEY,member TEXT,expires REAL)',
            'CREATE TABLE IF NOT EXISTS member_login_attempts (scope TEXT,at REAL)','CREATE INDEX IF NOT EXISTS member_login_attempts_scope ON member_login_attempts(scope,at)'):
            self.db.execute(sql)
        self.db.commit();self.auth_lock=asyncio.Lock()
        from member_trial import MemberTrial
        self.trial=MemberTrial(self)
        from focus_donate import FocusDonate
        self.focus=FocusDonate(self.db)      # 捐精：成员自报专注，只做统计和排行
        from member_weapons import MemberWeapons
        self.weapons=MemberWeapons(self.db,lambda:{e['id'] for e in self.d.mass.equipment()})

    def transport(self,request):
        access=self.d.access;local={f'127.0.0.1:{self.d.port}',f'localhost:{self.d.port}'}
        remote=bool(access.public_host and request.host==access.public_host)
        if not remote and request.host not in local:raise web.HTTPForbidden(text='访问地址无效。')
        if remote:
            peer=request.transport.get_extra_info('peername') if request.transport else None
            if not peer or peer[0] not in ('127.0.0.1','::1') or request.headers.get('X-Forwarded-Proto')!='https':raise web.HTTPForbidden(text='请使用HTTPS入口。')
        if request.method not in ('GET','HEAD'):
            origins={access.public_url} if remote else {'http://'+host for host in local}
            # 微信小程序的请求没有 Origin。它用 X-Client: miniprogram + X-Member-Token 头认证，不用 Cookie：
            # 浏览器跨站发请求带不了自定义头（会先预检，服务端不放行），所以跳过 Origin 检查不会引入跨站请求伪造。
            if not self.mini(request) and request.headers.get('Origin') not in origins:raise web.HTTPForbidden(text='请求来源无效。')
            if request.content_type!='application/json':raise web.HTTPUnsupportedMediaType()
        return remote

    @staticmethod
    def mini(request):return request.headers.get('X-Client')=='miniprogram'

    def session_token(self,request):
        """小程序只认请求头里的令牌，网页只认 Cookie，两边互不串用。"""
        return request.headers.get('X-Member-Token','') if self.mini(request) else request.cookies.get('guildkit_member','')

    def identity(self,request):
        token=self.session_token(request)
        row=self.db.execute('SELECT r.id,r.name,a.kook FROM member_sessions s JOIN member_accounts a ON a.member=s.member JOIN roster r ON r.id=a.member WHERE s.token=? AND s.expires>? AND r.active=1 AND '+BOUND,(digest(token),time.time())).fetchone() if token else None
        if not row:raise web.HTTPUnauthorized(text='请登录成员网站。')
        return row

    async def guard(self,request,handler):
        try:
            self.transport(request)
            if request.path not in ('/members/','/members/app.js','/members/style.css','/members/api/login','/members/api/activate','/members/trial-api/session'):
                request['member_identity']=self.identity(request)
            started=time.monotonic()
            result=await handler(request)
            if time.monotonic()-started>=1.0:print('成员接口慢请求 %.1fs %s'%(time.monotonic()-started,request.path),flush=True)      # 记下来，方便分清是后端慢还是线路慢
        except web.HTTPException as error:
            result=web.json_response({'error':error.text},status=error.status)
        except (ValueError,KeyError,TypeError) as error:result=web.json_response({'error':str(error)},status=400)
        except Exception:
            print('成员网站请求暂未完成：'+request.path,flush=True)
            result=web.json_response({'error':'请求暂未完成，请稍后重试。'},status=503)
        result.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        return result

    @staticmethod
    async def read_limited(request,limit,message):
        """读完整个请求体，超过 limit 字节就报 message。content.read(n) 只返回“目前已到的”数据，
        大请求(截图)分几段到达时一次读不全，所以要循环读到结尾，不能读一次就用 at_eof() 判断。"""
        if request.content_length and request.content_length>limit:raise ValueError(message)
        buf=bytearray()
        while True:
            chunk=await request.content.read(65536)
            if not chunk:break
            buf+=chunk
            if len(buf)>limit:raise ValueError(message)
        return bytes(buf)

    async def body(self,request):
        raw=await self.read_limited(request,4096,'请求内容过长。')
        data=json.loads(raw)
        if not isinstance(data,dict):raise ValueError('请求格式无效。')
        return data

    def guild_configured(self):
        """公会公会服务器：KOOK 进程用 KOOK 公会，Discord 进程用自己的服务器。"""
        if getattr(self.e,'platform','kook')=='discord':return str(getattr(self.e,'guild_scope',None) or '')
        return str(self.e.siphon.config().get('guild') or getattr(self.e,'guild_scope',None) or '')

    def activate_ticket(self,user,guild):
        configured=self.guild_configured()
        if not configured or configured!=str(guild):raise ValueError(_T('请在⟦guild⟧公会服务器获取网站入口。'))
        owner=self.e.accounts.member_for_user(user)      # KOOK 用户 ID，或 Discord 的 dc:<id>
        rows=self.db.execute('SELECT id FROM roster WHERE id=? AND active=1',(owner,)).fetchall() if owner else []
        if len(rows)!=1:raise ValueError('请先 /绑定 游戏角色名，并等待管理员通过。')
        token=secrets.token_urlsafe(32)
        with self.db:
            self.db.execute('DELETE FROM member_activation WHERE member=? OR expires<?',(rows[0][0],time.time()))
            self.db.execute('INSERT INTO member_activation VALUES(?,?,?,?)',(digest(token),rows[0][0],str(user),time.time()+600))
        return token

    async def handle(self,msg):
        command=re.sub(r'^(?:\(met\)[\w:]+\(met\)\s*)+(?=/)','',(msg.content or '').strip())
        en=command.casefold() in SITE_ENGLISH      # 英文命令：同一套逻辑，卡片和提示改英文
        if en:command=SITE_ENGLISH[command.casefold()]
        if command not in ('/网站','/网站激活','/网站重置密码'):return False
        try:
            guild=str(msg.extra.get('guild_id') or '');user=str(msg.author_id)
            if command=='/网站':
                configured=self.guild_configured()
                if not configured or guild!=configured:raise ValueError(_T('请在⟦guild⟧公会服务器使用此指令。'))
                owner=self.e.accounts.member_for_user(user)
                bound=self.db.execute('SELECT a.member FROM member_accounts a JOIN roster r ON r.id=a.member WHERE r.id=? AND r.active=1 AND '+BOUND,(owner,)).fetchone() if owner else None
            else:bound=None
            token=None if bound else self.activate_ticket(user,guild)
            url=self.website_url(token)
            if en:hint='Log in to see your ledger and attendance.' if bound else 'For you only, valid for 10 minutes. Setting a new password signs out your old logins.'
            else:hint='登录后查看个人账目和出勤。' if bound else '仅本人可用，10分钟有效。设置新密码后旧登录失效。'
            if not self.d.access.public_url and not os.environ.get('GUILDKIT_MEMBER_SITE_URL','').strip():hint+=' The site is reached through an encrypted cloud link for now.' if en else ' 目前需通过云端加密连接访问；域名开放后成员可直接进入。'
            title,button=(_T('⟦guild_en⟧ Member Site'),'Open member site') if en else (_T('⟦guild⟧成员网站'),'打开成员网站')
            card=[dict(type='card',theme='primary',size='lg',modules=[{'type':'header','text':{'type':'plain-text','content':title}},{'type':'section','text':{'type':'plain-text','content':hint}},{'type':'action-group','elements':[{'type':'button','theme':'primary','click':'link','value':url,'text':{'type':'plain-text','content':button}}]}])]
            await self.e.send(api.Message.create(type=10,target_id=msg.target_id,temp_target_id=user,content=json.dumps(card,ensure_ascii=False)))
        except ValueError as error:
            print('网站入口未发出(%s)：%s'%(command,str(error)[:60]),flush=True)      # 记下原因，方便成员说“发送没用”时排查
            await msg.reply(SITE_ERRORS_EN.get(str(error),str(error)) if en else str(error))
        except Exception as error:
            print('网站入口发送失败(%s)：%s'%(command,type(error).__name__),flush=True)
            await msg.reply('Could not send the website link. Please try again later.' if en else '网站入口暂未发送，请稍后重试。')
        return True

    def rate_check(self,request,account):
        # 不信任未经校验的转发IP；同时限制全站密码尝试量，避免散列计算挤占机器人。
        now=time.time();ip=request.remote or 'unknown';account=account.strip()
        if ip in ('127.0.0.1','::1'):

            # 攻击者可借此每次换一个“来源 IP”绕过按 IP 限制。nginx 那条会用 $remote_addr 覆盖 X-Forwarded-For，
            # 成员网关则不带 X-Forwarded-For；所以有 X-Forwarded-For 时只信它，没有时才信网关给的 X-Guildkit-Client-IP。
            forwarded=request.headers.get('X-Forwarded-For','')
            source=forwarded.split(',')[-1].strip() if forwarded else request.headers.get('X-Guildkit-Client-IP','')
            try:ip=str(ipaddress.ip_address(source))
            except ValueError:pass
        if ':' in ip:      # IPv6 一家就有一整段地址，按 /64 算同一个来源
            try:ip=str(ipaddress.ip_network(ip+'/64',strict=False))
            except ValueError:pass
        scopes=('ip:'+ip,'name:'+ip+'|'+account.casefold()[:100],'acct:'+account.casefold()[:100])      # 来源+账号 8 次；单个账号全网合计 60 次（防分散猜密码）；别人换个来源试错不会锁住本人
        with self.db:
            self.db.execute('DELETE FROM member_login_attempts WHERE at<?',(now-86400,))
            daily=self.db.execute('SELECT COUNT(*) FROM member_login_attempts WHERE scope=?',(scopes[2],)).fetchone()[0]
            for scope in scopes:
                limit=40 if scope.startswith('ip:') else 60 if scope.startswith('acct:') else 8
                if self.db.execute('SELECT COUNT(*) FROM member_login_attempts WHERE scope=? AND at>=?',(scope,now-900)).fetchone()[0]>=limit or (scope is scopes[2] and daily>=300):      # 6 位数字密码：单账号一天最多试 300 次
                    # 账号维度（全网合计）被别人故意试错锁住时，本人仍可在 KOOK/Discord 发 /网站激活 重设密码登录（激活走单独的计数）
                    raise web.HTTPTooManyRequests(text='尝试次数较多，请15分钟后再试；急用可在 KOOK 或 Discord 发送 /网站激活 重新设置密码登录。' if scope.startswith('acct:') else '尝试次数较多，请15分钟后再试。')
            self.db.executemany('INSERT INTO member_login_attempts VALUES(?,?)',[(scope,now) for scope in scopes])

    async def activate(self,request):
        data=await self.body(request);token=data.get('token');password=data.get('password')
        if not isinstance(token,str) or len(token)>128:raise ValueError('激活入口已失效，请在 KOOK 或 Discord 发送 /网站激活 重新获取。')
        if not isinstance(password,str) or not re.fullmatch(r'\d{6}',password):raise ValueError('请设置6位数字密码。')
        if len(set(password))==1 or password in ('123456','654321','012345'):raise ValueError('密码太容易猜，请勿使用相同数字或123456等连续数字。')
        async with self.auth_lock:
            self.rate_check(request,'activation:'+digest(token))
            row=self.db.execute('SELECT t.member,t.kook FROM member_activation t JOIN roster r ON r.id=t.member WHERE t.token=? AND t.expires>? AND r.active=1 AND '+BOUND_T,(digest(token),time.time())).fetchone()
            if not row:raise ValueError('激活入口已失效，请在 KOOK 或 Discord 发送 /网站激活 重新获取。')
            salt=secrets.token_hex(16);encoded=await asyncio.to_thread(password_hash,password,salt)
            # 散列计算期间，绑定和激活票据可能被其他请求撤销，写入前再次校验。
            if not self.db.execute('SELECT 1 FROM member_activation t JOIN roster r ON r.id=t.member WHERE t.token=? AND t.expires>? AND r.active=1 AND '+BOUND_T,(digest(token),time.time())).fetchone():raise ValueError('角色绑定或入口已变化，请重新获取。')
            with self.db:
                self.db.execute('INSERT OR REPLACE INTO member_accounts VALUES(?,?,?,?,?)',(*row,salt,encoded,time.time()))
                self.db.execute('DELETE FROM member_activation WHERE member=?',(row[0],))
                self.db.execute('DELETE FROM member_sessions WHERE member=?',(row[0],))
            try:self.e.boxes.reconcile()      # 新成员注册机器人网站后，自动分补装箱
            except Exception:print('补装箱自动分配暂未完成，将在下次同步名册时重试。',flush=True)
            return self.session_response(row[0],request)

    def session_response(self,member,request):
        token=secrets.token_urlsafe(32)
        with self.db:
            self.db.execute('DELETE FROM member_sessions WHERE expires<?',(time.time(),))
            self.db.execute('INSERT INTO member_sessions VALUES(?,?,?)',(digest(token),member,time.time()+7*86400))
        if self.mini(request):
            return web.json_response({'ok':True,'token':token,'expires_in':7*86400})   # 小程序把令牌存在本机，之后放进 X-Member-Token
        result=web.json_response({'ok':True});result.set_cookie('guildkit_member',token,httponly=True,secure=bool(self.d.access.public_host and request.host==self.d.access.public_host),samesite='Strict',path='/members/',max_age=7*86400)
        return result

    async def login(self,request):
        data=await self.body(request);name=data.get('name');password=data.get('password')
        if not isinstance(name,str) or not 1<=len(name)<=100 or not isinstance(password,str) or not 1<=len(password)<=128:raise ValueError('请填写角色名和密码。')
        name=name.strip()      # 限速和查库用同一个写法，不然多加几个空格就是新的计数
        async with self.auth_lock:
            self.rate_check(request,name)
            rows=self.db.execute('SELECT a.member,a.salt,a.password,a.kook FROM member_accounts a JOIN roster r ON r.id=a.member WHERE lower(r.name)=lower(?) AND r.active=1 AND '+BOUND,(name.strip(),)).fetchall()
            row=rows[0] if len(rows)==1 else None
            salt=row[1] if row else '00'*16
            value=await asyncio.to_thread(password_hash,password,salt)
            if not row or not hmac.compare_digest(value,row[2]):raise web.HTTPUnauthorized(text='角色名或密码不正确。')
            valid=self.db.execute('SELECT 1 FROM member_accounts a JOIN roster r ON r.id=a.member WHERE a.member=? AND a.password=? AND r.active=1 AND '+BOUND,(row[0],row[2])).fetchone()
            if not valid:raise web.HTTPUnauthorized(text='账号状态已变化，请重新登录。')
            return self.session_response(row[0],request)

    async def logout(self,request):
        with self.db:self.db.execute('DELETE FROM member_sessions WHERE token=?',(digest(self.session_token(request)),))
        result=web.json_response({'ok':True});result.del_cookie('guildkit_member',path='/members/');return result

    async def summary(self,request):
        member,name,_=request['member_identity'];db=self.db
        balance=db.execute('SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind=?',(member,'coin')).fetchone()[0]
        energy=next((a for a in self.e.siphon.accounts() if a['key']==name.casefold()),{})
        from guild_battles import GuildBattleStats
        stats=self.cached(('sm',name),30,lambda:GuildBattleStats(db,self.e.siphon.config().get('guild','')).report(name)['me'])
        return web.json_response(dict(name=name,coin=balance,siphon={k:energy.get(k,0) for k in ('balance','deposit','withdrawal','entries','last','exempt')},attendance={k:stats.get(k,0) for k in ('attendance','kills','deaths','fame')},mass_enabled=True,badges_enabled=True))

    async def account_summary(self,request):
        member,name,_=request['member_identity']
        balance,income,outflow=self.db.execute("SELECT COALESCE(SUM(amount),0),COALESCE(SUM(CASE WHEN amount>0 THEN amount ELSE 0 END),0),COALESCE(SUM(CASE WHEN amount<0 THEN -amount ELSE 0 END),0) FROM journal WHERE member=? AND kind='coin'",(member,)).fetchone()
        energy=next((a for a in self.e.siphon.accounts() if a['key']==name.casefold()),{})
        return web.json_response(dict(name=name,coin=balance,coin_totals={'in':income,'out':outflow},siphon={k:energy.get(k,0) for k in ('balance','deposit','withdrawal','entries','last','exempt')}))

    async def coin(self,request):
        member=request['member_identity'][0];page=self.page(request)
        count=self.db.execute("SELECT COUNT(*) FROM journal WHERE member=? AND kind='coin'",(member,)).fetchone()[0]
        rows=self.db.execute("SELECT j.created,j.amount,j.reason,j.reversal,EXISTS(SELECT 1 FROM journal x WHERE x.reversal=j.id) FROM journal j WHERE j.member=? AND j.kind='coin' ORDER BY j.created DESC,j.id LIMIT 50 OFFSET ?",(member,(page-1)*50)).fetchall()
        return web.json_response(dict(total=count,page=page,rows=[dict(zip(('at','amount','reason','reversal','reversed'),r)) for r in rows]))

    async def siphon(self,request):
        name=request['member_identity'][1];page=self.page(request)
        result=self.e.siphon.ledger(name.casefold(),page)
        # 不返回截图、导入来源文件、经办人账号等管理字段。
        return web.json_response(dict(total=result['total'],page=page,rows=[{k:r[k] for k in ('at','amount','reason','state')} for r in result['rows']]))

    async def balances(self,request):
        # 用户明确要求成员可查看公会余额名单；只暴露名称/余额/在会状态。
        rows=self.db.execute("SELECT r.name,r.active,COALESCE(SUM(j.amount),0) FROM roster r LEFT JOIN journal j ON j.member=r.id AND j.kind='coin' GROUP BY r.id ORDER BY 3 DESC,r.name COLLATE NOCASE").fetchall()
        return web.json_response([dict(name=n,active=bool(a),balance=b) for n,a,b in rows])

    @staticmethod
    def page(request):
        page=int(request.query.get('page','1'))
        if not 1<=page<=100000:raise ValueError('页码无效。')
        return page

    async def attendance(self,request):
        from guild_battles import GuildBattleStats
        _,name,_=request['member_identity']
        report=self.cached(('at',name),30,lambda:GuildBattleStats(self.db,self.e.siphon.config().get('guild','')).report(name))
        rows=[dict(battle=b['id'],at=b['at'],kills=b['me']['kills'],deaths=b['me']['deaths'],weapon=b['me']['weapon'],source='战报') for b in report['battles'] if b['me']]
        page=self.page(request)
        return web.json_response(dict(total=len(rows),page=page,rows=rows[(page-1)*50:page*50],note=_T('已保存战报：整场≥100人、⟦guild⟧所属联盟≥60人。此处仅计战报出勤。')))

    def cached(self,key,ttl,build):
        """成员站的重计算接口(战报/武器进度/徽章)短时间缓存：晚高峰几十人同时登录，每人每次现算会把单线程的事件循环占满，连别的请求都卡住。"""
        store=self.__dict__.setdefault('_result_cache',{});now=time.time();hit=store.get(key)
        if hit and now-hit[0]<ttl:return hit[1]
        # 同一个人一分钟内最多逼服务器重算 60 次：换着参数刷会让网站和机器人一起卡住
        builds=self.__dict__.setdefault('_builds',{});who=str(key[1]);recent=[t for t in builds.get(who,()) if now-t<60]
        if len(recent)>=60:raise web.HTTPTooManyRequests(text='操作太频繁，请一分钟后再试。')
        builds[who]=recent+[now]
        if len(builds)>1000:
            for k in [k for k,v in builds.items() if now-v[-1]>=60]:builds.pop(k,None)
        value=build();store[key]=(now,value)
        if len(store)>800:
            for k in [k for k,v in store.items() if now-v[0]>=ttl*2]:store.pop(k,None)
            while len(store)>800:store.pop(next(iter(store)))
        return value

    def spend(self,kind,member,limit):
        """不能走缓存的提交类接口：同一个人每分钟最多 limit 次。"""
        store=self.__dict__.setdefault('_spends',{});now=time.time();key=(kind,str(member));recent=[t for t in store.get(key,()) if now-t<60]
        if len(recent)>=limit:raise web.HTTPTooManyRequests(text='操作太频繁，请一分钟后再试。')
        store[key]=recent+[now]
        if len(store)>1000:
            for k in [k for k,v in store.items() if now-v[-1]>=60]:store.pop(k,None)

    def forget(self,member):
        store=self.__dict__.get('_result_cache',{})
        for k in [k for k in store if k[1]==member]:store.pop(k,None)

    async def guild_battles(self,request):
        from guild_battles import GuildBattleStats
        # Viewer comes only from the authenticated session, never a query parameter.
        name=request['member_identity'][1]
        grouping=request.query.get('grouping','saved')
        start=float(request.query.get('from','0'))
        end=float(request.query.get('to',str(time.time())))
        rule=request.query.get('scope','history')
        if rule not in ('history','recent'):raise ValueError('Invalid battle rule')
        bucket=None if 'to' not in request.query else end
        report=self.cached(('gb',name,grouping,start,bucket,rule),30,lambda:GuildBattleStats(self.db,self.e.siphon.config().get('guild','')).report(name,start=start,end=end,grouping=grouping,rule=rule))
        return web.json_response(report)

    async def weapon_progress(self,request):
        from member_progress import MemberProgress
        from guild_membership import report_from_path
        member,name,_=request['member_identity']
        def build():
            result=MemberProgress(self.db).report(member,name)
            result['membership']=report_from_path(self.d.mass.path,member)
            return result
        return web.json_response(self.cached(('wp',member),30,build))

    async def weapon_display(self,request):
        from member_progress import MemberProgress
        member,name,_=request['member_identity'];data=await self.body(request)
        if not isinstance(data.get('weapon'),str):raise ValueError('请选择武器。')
        self.spend('weapon',member,10)      # 每次都要重算全部战绩，很重
        try:result=MemberProgress(self.db).select(member,name,data['weapon'])
        except PermissionError as error:raise web.HTTPForbidden(text=str(error))
        self.forget(member)
        return web.json_response(result)

    async def honors(self,request):
        from honor_badges import HonorBadges
        member,name,_=request['member_identity']
        return web.json_response(self.cached(('hn',member),20,lambda:HonorBadges(self.db).report(member,name)))

    async def honors_ack(self,request):
        from honor_badges import HonorBadges
        member=request['member_identity'][0];data=await self.body(request);self.forget(member)
        return web.json_response(HonorBadges(self.db).acknowledge(member,data.get('ids'),'read' if request.path.endswith('-read') else 'announced'))

    # ---- 关注公会：后台设置关注的公会与人数门槛，成员只读查看概览与某一场的出勤/反推组队（caller 由管理员标注）----
    async def watch_view(self,request):
        from albion import AlbionError
        try:return web.json_response(await self.d.watch().overview(self.d.albion.source))
        except AlbionError as error:raise ValueError(str(error))

    async def watch_battle(self,request):
        from albion import AlbionError
        # 没收录的场次要现查游戏接口，每人一小时最多 20 场，不让人换着编号刷光接口额度
        wanted=request.query.get('id','');watch=self.d.watch()
        if not watch.db.execute('SELECT 1 FROM watch_detail_cache WHERE battle_id=? UNION SELECT 1 FROM watch_battles WHERE battle_id=?',(wanted,wanted)).fetchone():
            asked=self.__dict__.setdefault('_watch_asked',{});who=request['member_identity'][0];now=time.time()
            recent=[t for t in asked.get(who,()) if now-t<3600]
            if len(recent)>=20:raise web.HTTPTooManyRequests(text='操作太频繁，请稍后再试。')
            asked[who]=recent+[now]
        try:return web.json_response(await watch.detail(self.d.albion.source,wanted,request.query.get('guild','')))
        except AlbionError as error:raise ValueError(str(error))

    # ---- MASS：成员只能看，并给自己（会话里的角色）报名/取消/换位置；名字永远取自登录会话，不接受请求里的名字 ----
    async def mass_view(self,request):
        name=request['member_identity'][1]
        return web.json_response(self.d.mass.member_view(name,request.query.get('id') or None,request.query.get('since')))

    async def mass_signup(self,request):
        name=request['member_identity'][1];data=await self.body(request)
        if isinstance(data.get('ids'),list):   # 同晚多个时间段：同一个位置一次报多场（全成功或全不改）
            return web.json_response(self.d.mass.member_signup_multi(data['ids'],str(data.get('key','')),name,weapon=str(data.get('weapon') or '') or None))
        return web.json_response(self.d.mass.member_signup(str(data.get('id','')),str(data.get('key','')),name,weapon=str(data.get('weapon') or '') or None))

    async def mass_cancel(self,request):
        name=request['member_identity'][1];data=await self.body(request)
        return web.json_response(self.d.mass.member_cancel(str(data.get('id','')),name))

    # ---- 我的 MASS 武器：主玩/可补位各最多 3 把，只能看和改自己的（身份只取自登录会话） ----
    async def mass_weapons(self,request):
        return web.json_response(self.weapons.get(request['member_identity'][0]))

    async def mass_weapons_save(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.weapons.save(member,data.get('main'),data.get('fill')))

    # ---- 补装板块：死亡记录与申请只取自登录会话里的角色 ----
    async def regear_board(self,request):
        member,name,_=request['member_identity']
        try:board=await self.e.gear.member_board(member,name)
        except ValueError:raise
        except Exception as error:raise ValueError('死亡记录暂时读取失败，请稍后再试。')
        slot={}
        try:
            view=self.d.mass.member_view(name)
            active=view.get('active') or {}
            row=next((r for r in active.get('rows',[]) if r.get('member') and str(r['member']).strip().casefold()==name.casefold()),None)
            if row:
                role=row.get('role') if row.get('role') in ('dps','support','healer','tank') else 'dps'
                slot=dict(category=role,equipment=row.get('equipment'),team=row.get('team'),activity=active.get('name',''),start=active.get('start'))
        except Exception:slot={}
        board['mass']=slot
        board['name']=name
        return web.json_response(board)

    async def focus_view(self,request):
        member=request['member_identity'][0]
        return web.json_response(self.focus.view(member,request.query.get('period','week')))

    async def focus_submit(self,request):
        member,name,_=request['member_identity'];data=await self.body(request)
        self.focus.submit(member,name,data.get('focus'),data.get('item'),data.get('qty'),data.get('images'),data.get('level'),data.get('item_id'))
        return web.json_response(self.focus.view(member,str(data.get('period','week'))))

    async def focus_shot(self,request):
        member=request['member_identity'][0]
        # 截图随请求以 base64 上传，只对截图接口放宽请求大小
        raw=await self.read_limited(request,1300*1024,'截图太大，请换一张更小的。')
        data=json.loads(raw)
        if not isinstance(data,dict):raise ValueError('请求格式无效。')
        return web.json_response({'url':await self.focus.upload(member,data.get('image'),self.e.send)})

    async def focus_image(self,request):
        got=self.focus.image(request.query.get('id',''),request['member_identity'][0])
        if not got:raise ValueError('截图已失效。')
        return web.json_response({'data':'data:%s;base64,%s'%(got[0],base64.b64encode(got[1]).decode('ascii'))})

    async def focus_delete(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        try:rid=int(data.get('id'))
        except (TypeError,ValueError):raise ValueError('找不到这条记录。')
        self.focus.delete(member,rid)
        return web.json_response(self.focus.view(member,str(data.get('period','week'))))

    async def regear_submit(self,request):
        member,name,_=request['member_identity'];data=await self.body(request)
        event=str(data.get('event','')).strip()
        if not re.fullmatch(r'\d{1,20}',event):raise ValueError('死亡记录编号不正确。')
        return web.json_response(await self.e.gear.member_request(member,name,event,str(data.get('category',''))))

    async def regear_notice(self,request):
        return web.json_response(self.e.gear.notice.full())

    async def regear_videos(self,request):
        member=request['member_identity'][0];q=request.query
        v=self.e.gear.videos
        return web.json_response(dict(**v.member_view(member),library=v.library(q.get('category',''),q.get('weapon',''),q.get('grade',''),q.get('q',''),q.get('page','1') if str(q.get('page','1')).isdigit() else 1)))

    async def regear_video_submit(self,request):
        member,name,_=request['member_identity'];data=await self.body(request)
        self.e.gear.videos.submit(member,name,str(data.get('category','')),data.get('url'),data.get('note',''))
        return web.json_response(self.e.gear.videos.member_view(member))

    async def regear_video_comments(self,request):
        member=request['member_identity'][0]
        return web.json_response(dict(rows=self.e.gear.videos.comments(str(request.query.get('id','')).strip(),member)))

    async def regear_video_comment(self,request):
        member,name,_=request['member_identity'];data=await self.body(request);v=self.e.gear.videos
        vid=str(data.get('id','')).strip()
        if data.get('delete'):
            vid=v.delete_comment(str(data.get('delete')).strip(),member)
            return web.json_response(dict(rows=v.comments(vid,member)))
        return web.json_response(dict(rows=v.add_comment(vid,member,name,data.get('text',''))))

    async def regear_video_withdraw(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        self.e.gear.videos.withdraw(member,str(data.get('id','')).strip())
        return web.json_response(self.e.gear.videos.member_view(member))

    async def regear_withdraw(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.e.gear.member_withdraw(member,str(data.get('id','')).strip()))

    async def reward_withdraw(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        self.e.rewards.web_withdraw(member,str(data.get('id','')).strip())
        return web.json_response({**self.e.rewards.web_options(member),'history':self.e.rewards.web_history(member),'stats':self.e.rewards.web_stats(member)})

    async def regear_shot(self,request):
        member,name,_=request['member_identity']
        # 截图随请求一起以 base64 上传，只对这个接口放宽请求大小（其余接口仍是 4KB）。
        raw=await self.read_limited(request,1300*1024,'截图太大，请换一张更小的。')
        data=json.loads(raw)
        if not isinstance(data,dict):raise ValueError('请求格式无效。')
        return web.json_response(self.e.gear.member_siphon(member,name,str(data.get('category','')),data.get('image'),data.get('items')))

    # ---- 成员网站提交奖励：身份只取自登录会话；审核走后台“奖励审核”同一套 ----
    async def reward_options(self,request):
        member=request['member_identity'][0]
        return web.json_response({**self.e.rewards.web_options(member),'history':self.e.rewards.web_history(member),'stats':self.e.rewards.web_stats(member)})

    async def reward_shot(self,request):
        member=request['member_identity'][0]
        # 截图随请求一起以 base64 上传，只对这个接口放宽请求大小
        raw=await self.read_limited(request,1300*1024,'截图太大，请换一张更小的。')
        data=json.loads(raw)
        if not isinstance(data,dict):raise ValueError('请求格式无效。')
        return web.json_response({'url':await self.e.rewards.web_upload(member,data.get('image'),self.e.send)})

    async def reward_submit(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        guild=str(self.e.siphon.config().get('guild') or '')
        return web.json_response(self.e.rewards.web_submit(member,guild,str(data.get('kind','')),data.get('quantity'),data.get('teammates') or [],data.get('images') or []))

    # ---- 抽奖：身份只取自登录会话；撕签/扣券/扣coin 在 raffle.py 里一个事务完成 ----
    async def raffle_view(self,request):
        member=request['member_identity'][0]
        return web.json_response(self.e.raffle.member_state(member))

    async def raffle_draw(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.e.raffle.draw(member,str(data.get('box','')),data.get('numbers')))

    async def auction_view(self,request):
        return web.json_response(self.e.auction.member_state(request['member_identity'][0]))

    async def blindbox_view(self,request):
        return web.json_response(self.e.blindbox.member_state(request['member_identity'][0]))

    async def blindbox_buy(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.e.blindbox.buy(member,str(data.get('series','')),data.get('count'),numbers=data.get('numbers')))

    async def blindbox_exchange(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.e.blindbox.exchange(member,str(data.get('prize',''))))

    async def blindbox_decompose(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.e.blindbox.decompose(member,str(data.get('series','')),str(data.get('card','')),data.get('qty')))

    async def blindbox_image(self,request):
        return web.json_response(self.e.blindbox.image(request.query.get('id','')))

    # ---- 拆卡（取代盲盒）：卡册、抽卡、看卡 ----
    def _kill_db(self):
        mass=getattr(self.d,'mass',None)
        try:return mass._store().db if mass else None
        except Exception:return None

    async def cards_view(self,request):
        import card_packs
        return web.json_response(card_packs.member_state(self.db,request['member_identity'][0],self._kill_db()))

    async def cards_draw(self,request):
        import card_packs
        member=request['member_identity'][0];data=await self.body(request)
        count=data.get('count')
        if type(count) is not int:raise ValueError('现在只有五连抽。')
        return web.json_response(card_packs.draw(self.db,member,count,kill_db=self._kill_db()))

    async def cards_gift(self,request):
        import shared_cards
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(shared_cards.gift(self.db,member,str(data.get('key','')),data.get('to',''),data.get('message','')))

    async def cards_freeloot_use(self,request):
        import limited_cards
        member=request['member_identity'][0];data=await self.body(request)
        key=str(data.get('key',''))
        if not key.startswith('limited:'):raise ValueError('没有这张 Free Loot。')
        edition,_,serial=key[8:].rpartition(':')
        return web.json_response(limited_cards.request_free_loot(self.db,member,edition,serial,str(data.get('activity',''))))

    async def cards_freeloot_cancel(self,request):
        import limited_cards
        data=await self.body(request)
        return web.json_response(limited_cards.cancel_free_loot(self.db,request['member_identity'][0],str(data.get('use',''))))

    async def cards_gift_seen(self,request):
        import shared_cards
        data=await self.body(request)
        return web.json_response(shared_cards.seen(self.db,request['member_identity'][0],data.get('ids') if isinstance(data.get('ids'),list) else []))

    async def cards_style(self,request):
        import card_packs
        data=await self.body(request)
        return web.json_response(card_packs.set_style(self.db,request['member_identity'][0],data.get('style','')))

    async def cards_showcase(self,request):
        import showcase
        return web.json_response(showcase.view(self.db,request['member_identity'][0],request.query.get('q','')))

    async def cards_showcase_save(self,request):
        import showcase
        data=await self.body(request)
        return web.json_response(showcase.save(self.db,request['member_identity'][0],data.get('keys')))

    async def isle_rank(self,request):
        import isle_rank
        return web.json_response(isle_rank.view(self.db,request['member_identity'][0]))

    async def isle_rank_save(self,request):
        import isle_rank
        data=await self.body(request);me=request['member_identity'][0];self.spend('isle',me,30)
        if data.get('op')=='start':return web.json_response(isle_rank.start(self.db,me,data.get('track')))
        return web.json_response(isle_rank.finish(self.db,me,data.get('run'),data.get('ms')))

    async def card_styles(self,request):
        import card_packs
        return web.json_response({'styles':card_packs.name_styles(self.db)})

    async def card_detail(self,request):
        import card_packs
        return web.json_response(card_packs.card_detail(self.db,request['member_identity'][0],request.query.get('key',''),self._kill_db()))

    async def auction_image(self,request):
        return web.json_response(self.e.auction.image(request.query.get('id','')))

    async def draws_view(self,request):
        return web.json_response(self.e.draws.member_state(request['member_identity'][0]))

    async def draws_image(self,request):
        return web.json_response(self.e.draws.image(*(request.query.get('id','')+'.').split('.')[:2]))

    async def draws_join(self,request):
        data=await self.body(request);me=request['member_identity'][0];self.spend('draws',me,40)
        (self.e.draws.leave if data.get('leave') is True else self.e.draws.join)(me,str(data.get('id','')))
        return web.json_response(self.e.draws.member_state(me))

    async def auction_bid(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.e.auction.bid(member,str(data.get('id','')),data.get('amount')))

    async def raffle_pool_draw(self,request):
        member=request['member_identity'][0];data=await self.body(request)
        return web.json_response(self.e.raffle.draw_pool(member,str(data.get('pool','')),data.get('count')))

    async def raffle_claim(self,request):
        member=request['member_identity'][0];await self.body(request)
        return web.json_response(self.e.raffle.claim_potions(member))

    async def mass_seals(self,request):
        # 只返回管理员已封存的按天记录；不含封存人。
        return web.json_response({'records':self.d.seal_records_view()})

    async def index(self,request):
        from member_portal_ui import HTML
        return web.Response(text=HTML,content_type='text/html')
    async def asset(self,request):
        from member_portal_ui import CSS,JS
        return web.Response(text=CSS if request.path.endswith('.css') else JS,content_type='text/css' if request.path.endswith('.css') else 'application/javascript')
    def routes(self):
        return self.trial.routes()+[web.get('/members/',self.index),web.get('/members/style.css',self.asset),web.get('/members/app.js',self.asset),web.post('/members/api/login',self.login),web.post('/members/api/activate',self.activate),web.post('/members/api/logout',self.logout),web.get('/members/api/me',self.summary),web.get('/members/api/coin',self.coin),web.get('/members/api/siphon',self.siphon),web.get('/members/api/balances',self.balances),web.get('/members/api/attendance',self.attendance),web.get('/members/api/guild-battles',self.guild_battles),web.get('/members/api/weapon-progress',self.weapon_progress),web.post('/members/api/weapon-display',self.weapon_display),web.get('/members/api/honors',self.honors),web.post('/members/api/honors-read',self.honors_ack),web.post('/members/api/honors-announced',self.honors_ack),web.get('/members/api/mass',self.mass_view),web.post('/members/api/mass-signup',self.mass_signup),web.post('/members/api/mass-cancel',self.mass_cancel),web.get('/members/api/mass-seals',self.mass_seals),web.get('/members/api/reward',self.reward_options),web.post('/members/api/reward-shot',self.reward_shot),web.post('/members/api/reward-submit',self.reward_submit),web.get('/members/api/regear',self.regear_board),web.post('/members/api/regear-submit',self.regear_submit),web.post('/members/api/regear-shot',self.regear_shot),web.get('/members/api/watch',self.watch_view),web.get('/members/api/watch-battle',self.watch_battle),web.get('/members/api/mass-weapons',self.mass_weapons),web.post('/members/api/mass-weapons',self.mass_weapons_save)]
