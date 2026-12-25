"""后台本地/HTTPS反向代理登录；远程登录仅接受KOOK私发的一次性入口。"""
import brand
from brand import T as _T
import hmac
import asyncio
import hashlib
import ipaddress
import json
import os
import secrets
import time
from types import SimpleNamespace
from urllib.parse import urlsplit
from aiohttp import web


class SessionStore:
    """后台登录会话：内存里一份，同时写进数据库（只存会话号的哈希），服务重启后读回来，管理员不用重新登录（2026-12-21）。"""
    KEEP = ('user', 'guild', 'is_admin', 'password_version', 'expires')

    def __init__(self, db):
        self.db = db
        self.live = {}
        db.execute('CREATE TABLE IF NOT EXISTS dashboard_sessions(sid TEXT PRIMARY KEY,guild TEXT NOT NULL,user TEXT NOT NULL,data TEXT NOT NULL,expires REAL NOT NULL)')
        db.commit()

    @staticmethod
    def _key(sid):
        return hashlib.sha256(str(sid).encode()).hexdigest()

    def __getitem__(self, sid):
        return self.live[sid]

    def __contains__(self, sid):
        return self.get(sid) is not None

    def get(self, sid, default=None):
        if not sid:
            return default
        found = self.live.get(sid)
        if found is not None:
            return found
        row = self.db.execute('SELECT data,expires FROM dashboard_sessions WHERE sid=?', (self._key(sid),)).fetchone()
        if not row or row[1] <= time.time():
            return default
        try:
            identity = json.loads(row[0])
        except ValueError:
            return default
        identity['expires'] = row[1]
        self.live[sid] = identity
        return identity

    def __setitem__(self, sid, identity):
        self.live[sid] = identity
        data = json.dumps({k: identity.get(k) for k in self.KEEP})
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO dashboard_sessions VALUES(?,?,?,?,?)', (self._key(sid), str(identity.get('guild', '')), str(identity.get('user', '')), data, float(identity.get('expires', 0))))

    def pop(self, sid, default=None):
        found = self.live.pop(sid, None)
        if sid:
            with self.db:
                self.db.execute('DELETE FROM dashboard_sessions WHERE sid=?', (self._key(sid),))
        return found if found is not None else default

    def prune(self, now):
        self.live = {k: v for k, v in self.live.items() if v['expires'] > now}
        with self.db:
            self.db.execute('DELETE FROM dashboard_sessions WHERE expires<=?', (now,))

    def drop_user(self, guild, user):
        self.live = {k: v for k, v in self.live.items() if not (v['guild'] == guild and v['user'] == user)}
        with self.db:
            self.db.execute('DELETE FROM dashboard_sessions WHERE guild=? AND user=?', (str(guild), str(user)))

    def clear(self):
        self.live.clear()
        with self.db:
            self.db.execute('DELETE FROM dashboard_sessions')


class DashboardAccess:
    def __init__(self,dashboard):
        self.dashboard=dashboard
        self.public_url=os.environ.get('GUILDKIT_PUBLIC_URL','').strip().rstrip('/')
        self.public_host=''
        if self.public_url:
            url=urlsplit(self.public_url)
            if url.scheme!='https' or not url.hostname or url.username or url.password or url.path or url.query or url.fragment or url.port not in (None,443):
                raise ValueError('后台公网地址必须是HTTPS域名根地址。')
            try:ipaddress.ip_address(url.hostname)
            except ValueError:pass
            else:raise ValueError('后台公网地址请使用域名。')
            self.public_host=url.hostname.lower()
            self.public_url='https://'+self.public_host
        self.ticket_users={}
        self.sessions=SessionStore(dashboard.albion.db)
        self.invites={}
        self.attempts={}
        self.auth_lock=asyncio.Lock()
        dashboard.albion.db.execute('''CREATE TABLE IF NOT EXISTS dashboard_passwords(
          guild TEXT NOT NULL,user TEXT NOT NULL,salt TEXT NOT NULL DEFAULT '',password TEXT NOT NULL DEFAULT '',
          granted INTEGER NOT NULL DEFAULT 0,granted_by TEXT NOT NULL DEFAULT '',version TEXT NOT NULL,
          PRIMARY KEY(guild,user))''')
        dashboard.albion.db.commit()

    def granted(self,guild,user):
        return bool(self.dashboard.albion.db.execute('SELECT 1 FROM dashboard_passwords WHERE guild=? AND user=? AND granted=1',(str(guild),str(user))).fetchone())

    def issue(self,user,guild,is_admin):
        now=time.time();d=self.dashboard
        d.login_tickets={key:value for key,value in d.login_tickets.items() if value>now}
        self.ticket_users={key:value for key,value in self.ticket_users.items() if key in d.login_tickets}
        self.sessions.prune(now)
        if len(d.login_tickets)>=100:raise ValueError('入口申请过多，请稍后重试。')
        ticket=secrets.token_urlsafe(32)
        d.login_tickets[ticket]=now+300
        self.ticket_users[ticket]={'user':str(user),'guild':str(guild),'is_admin':bool(is_admin)}
        return ticket

    async def principal_allowed(self,identity):
        d=self.dashboard;guild=identity['guild'];user=identity['user']
        configured=d.albion.siphon.config().get('guild')
        if configured and str(configured)!=guild:return False
        if d.delegated(guild,user):return True
        if not identity.get('is_admin'):return False
        # 管理员身份定期向KOOK核验，失败时不放行。
        now=time.time()
        if now-identity.get('checked',0)<60:return identity.get('verified',False)
        try:allowed=await d.albion.admin(SimpleNamespace(author_id=user,extra={'guild_id':guild}))
        except Exception:allowed=False
        identity.update(checked=now,verified=bool(allowed))
        return bool(allowed)

    async def authorize(self,request):
        d=self.dashboard
        local={f'127.0.0.1:{d.port}',f'localhost:{d.port}'}
        remote=bool(self.public_host and request.host==self.public_host)
        if not remote and request.host not in local:raise web.HTTPForbidden(text='后台访问地址无效。')
        if remote:
            peer=request.transport.get_extra_info('peername') if request.transport else None
            if not peer or peer[0] not in ('127.0.0.1','::1') or request.headers.get('X-Forwarded-Proto')!='https':
                raise web.HTTPForbidden(text='请使用HTTPS后台入口。')
        origins={self.public_url} if remote else {'http://'+host for host in local}
        if request.method not in ('GET','HEAD'):
            if request.headers.get('Origin') not in origins:raise web.HTTPForbidden(text='请求来源无效。')
            if request.content_type!='application/json' and not (request.path in ('/api/siphon-upload','/api/gear-price-upload') and request.content_type=='multipart/form-data'):
                raise web.HTTPUnsupportedMediaType()
        if request.path in ('/api/admin-login','/api/admin-activate') and request.method=='POST':return
        if request.path=='/' and request.query.get('setup')=='1':
            request['dashboard_login']=True
            return
        supplied=request.query.get('key','')
        if request.path=='/' and supplied:
            expires=d.login_tickets.pop(supplied,0)
            identity=self.ticket_users.pop(supplied,None)
            legacy=not remote and hmac.compare_digest(supplied,d.token)
            valid_ticket=expires>time.time() and identity is not None and await self.principal_allowed(identity)
            if legacy or valid_ticket:
                sid=d.token if legacy else secrets.token_urlsafe(32)
                if not legacy:
                    identity['expires']=time.time()+12*3600
                    self.sessions[sid]=identity
                response=web.HTTPFound('/')
                response.set_cookie('guildkit_session',sid,httponly=True,secure=remote,samesite='Strict',path='/',max_age=12*3600)
                response.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
                raise response
            raise web.HTTPUnauthorized(text='入口已失效，请在KOOK重新发送 /后台。',headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
        cookie=request.cookies.get('guildkit_session','')
        if not remote and cookie and hmac.compare_digest(cookie,d.token):return
        identity=self.sessions.get(cookie)
        if identity and identity.get('password_version'):
            row=self.dashboard.albion.db.execute('SELECT version,password FROM dashboard_passwords WHERE guild=? AND user=?',(identity['guild'],identity['user'])).fetchone()
            if not row or not row[1] or row[0]!=identity['password_version']:
                self.sessions.pop(cookie,None);identity=None
        if not identity or identity['expires']<=time.time() or not await self.principal_allowed(identity):
            self.sessions.pop(cookie,None)
            if request.path=='/' and request.method in ('GET','HEAD'):
                request['dashboard_login']=True
                return
            raise web.HTTPUnauthorized(text='请在KOOK发送 /后台 获取本人登录入口。',headers={'Cache-Control':'no-store'})
        request['dashboard_user']=identity['user']

    def guild(self):return str(self.dashboard.albion.siphon.config().get('guild') or '')

    async def owner(self,request):
        user=request.get('dashboard_user')
        if not user:return not self.public_host  # authenticated local preview/master entry only
        from khl import api
        try:
            info=await self.dashboard.albion.send(api.Guild.view(guild_id=self.guild()))
            return str(info.get('master_id') or '')==user
        except Exception:return False

    async def auth_body(self,request):
        if request.content_length and request.content_length>4096:raise web.HTTPRequestEntityTooLarge(max_size=4096,actual_size=request.content_length)
        value=await request.json()
        if not isinstance(value,dict):raise ValueError('请求内容无效。')
        return value

    @staticmethod
    def user_id(value):
        # KOOK 用户 ID 是纯数字；Discord 用户 ID 一律写成 "dc:<数字>"（和其它模块一致，两个平台不会撞号）
        if isinstance(value,str) and value.startswith('dc:'):
            digits=value[3:]
            if digits.isascii() and digits.isdecimal() and 15<=len(digits)<=22:return value
            raise ValueError('Discord 用户 ID 无效。')
        if not isinstance(value,str) or not value.isascii() or not value.isdecimal() or not 1<=len(value)<=30:
            raise ValueError('请填写数字形式的 KOOK 用户 ID。')
        return value

    def resolve_user(self,value):
        if not isinstance(value,str) or not 1<=len(value.strip())<=100:
            raise ValueError('请填写准确的游戏 ID。')
        value=value.strip()
        # Exact roster names only; never grant an approximate search result.
        rows=self.dashboard.albion.db.execute('SELECT kook,COALESCE(discord,\'\') FROM roster WHERE name=? COLLATE NOCASE AND active=1',(value,)).fetchall()
        if rows:
            if len(rows)!=1:raise ValueError('游戏 ID 不唯一，请先核对成员名册。')
            kook,discord=rows[0]
            if kook:return self.user_id(kook)
            if discord:return self.user_id('dc:'+discord)     # 只绑了 Discord 的管理员
            raise ValueError('该游戏 ID 尚未绑定 KOOK 或 Discord，请先在成员管理中完成绑定。')
        # Compatibility for existing KOOK-ID accounts and internal account actions.
        if value.isascii() and value.isdecimal():return self.user_id(value)
        raise ValueError('未找到这个在会游戏 ID，请填写完整角色名。')

    def game_name(self,user):
        user=str(user or '')
        if user.startswith('dc:'):rows=self.dashboard.albion.db.execute('SELECT name FROM roster WHERE discord=? AND active=1',(user[3:],)).fetchall()
        else:rows=self.dashboard.albion.db.execute('SELECT name FROM roster WHERE kook=? AND active=1',(user,)).fetchall()
        return rows[0][0] if len(rows)==1 else ''

    @staticmethod
    def password_hash(password,salt):
        return hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

    def limit(self,request,user):
        now=time.time()
        self.attempts={k:v for k,v in self.attempts.items() if v[1]>now}
        peer=request.remote or 'unknown'
        if self.public_host and request.host==self.public_host:
            forwarded=request.headers.get('X-Forwarded-For','').split(',')[-1].strip()
            try:peer=str(ipaddress.ip_address(forwarded))
            except ValueError:pass
        if len(self.attempts)>5000:      # 记录太多时丢掉最旧的，不能因此把所有人挡在外面
            for k in list(self.attempts)[:len(self.attempts)-5000]:self.attempts.pop(k)
        # 同一来源对同一账号 5 次；单个账号全网合计 60 次。陌生人输错不会马上锁住本人
        keys=[('user',user+'|'+peer),('ip',peer),('acct',user)]
        if any(self.attempts.get(k,(0,0))[0]>=cap for k,cap in zip(keys,(5,30,60))):
            raise web.HTTPTooManyRequests(text='尝试次数较多，请15分钟后重试。',headers={'Retry-After':'900'})
        for key in keys:
            count,until=self.attempts.get(key,(0,now+900));self.attempts[key]=(count+1,until)

    def forget_attempts(self,user):
        self.attempts={k:v for k,v in self.attempts.items() if not(k[0]=='acct' and k[1]==user or k[0]=='user' and k[1].rsplit('|',1)[0]==user)}

    def session_response(self,request,identity):
        sid=secrets.token_urlsafe(32);identity['expires']=time.time()+12*3600;self.sessions[sid]=identity
        response=web.json_response({'ok':True})
        response.set_cookie('guildkit_session',sid,httponly=True,secure=bool(self.public_host and request.host==self.public_host),samesite='Strict',path='/',max_age=12*3600)
        return response

    async def password_login(self,request):
        data=await self.auth_body(request);password=data.get('password')
        try:user=self.resolve_user(data.get('user'))
        except ValueError:
            # Unknown names still use the normal hash and generic login error.
            value=data.get('user')
            if not isinstance(value,str) or not 1<=len(value.strip())<=100:raise ValueError('请填写游戏 ID 和密码。')
            user='unknown:'+value.strip().casefold()
        if not isinstance(password,str) or not 1<=len(password)<=128:raise ValueError('请填写管理员 ID 和密码。')
        async with self.auth_lock:
            self.limit(request,user);guild=self.guild()
            row=self.dashboard.albion.db.execute('SELECT salt,password,version FROM dashboard_passwords WHERE guild=? AND user=?',(guild,user)).fetchone()
            encoded=await asyncio.to_thread(self.password_hash,password,row[0] if row and row[0] else '00'*16)
            current=self.dashboard.albion.db.execute('SELECT salt,password,version FROM dashboard_passwords WHERE guild=? AND user=?',(guild,user)).fetchone()
            identity={'user':user,'guild':guild,'is_admin':True}
            if not row or row!=current or not row[1] or not hmac.compare_digest(encoded,row[1]) or not await self.principal_allowed(identity):
                raise web.HTTPUnauthorized(text='管理员 ID 或密码不正确，或尚未获得权限。')
            identity['password_version']=row[2];self.forget_attempts(user)
            return self.session_response(request,identity)

    async def auth_status(self,request):
        user=request.get('dashboard_user','');guild=self.guild();owner=await self.owner(request)
        row=self.dashboard.albion.db.execute('SELECT password FROM dashboard_passwords WHERE guild=? AND user=?',(guild,user)).fetchone()
        accounts=[]
        if owner:
            accounts=[{'user':u,'name':self.game_name(u),'ready':bool(p)} for u,p in self.dashboard.albion.db.execute('SELECT user,password FROM dashboard_passwords WHERE guild=? AND granted=1 ORDER BY user',(guild,))]
        return web.json_response({'user':user,'name':self.game_name(user),'owner':owner,'password_ready':bool(row and row[0]),'accounts':accounts})

    async def auth_manage(self,request):
        if not await self.owner(request):raise web.HTTPForbidden(text='只有公会服主可以管理管理员 ID。')
        data=await self.auth_body(request);user=self.resolve_user(data.get('user'));action=data.get('action');guild=self.guild();db=self.dashboard.albion.db
        if not guild:raise ValueError('请先配置 KOOK 公会。')
        if action not in ('invite','revoke'):raise ValueError('管理员操作无效。')
        if action=='revoke' and user==request.get('dashboard_user'):raise ValueError('不能在此撤销自己，请使用修改密码。')
        with db:
            if action=='revoke':
                db.execute('DELETE FROM dashboard_passwords WHERE guild=? AND user=?',(guild,user))
                # Also remove the earlier game-character delegation for this KOOK identity.
                if user.startswith('dc:'):db.execute('DELETE FROM dashboard_delegates WHERE guild=? AND member IN (SELECT id FROM roster WHERE discord=?)',(guild,user[3:]))
                else:db.execute('DELETE FROM dashboard_delegates WHERE guild=? AND member IN (SELECT id FROM roster WHERE kook=?)',(guild,user))
            else:
                db.execute('INSERT INTO dashboard_passwords(guild,user,granted,granted_by,version) VALUES(?,?,1,?,?) ON CONFLICT(guild,user) DO UPDATE SET granted=1,granted_by=excluded.granted_by,salt=\'\',password=\'\',version=excluded.version',(guild,user,request.get('dashboard_user','local-owner'),secrets.token_hex(16)))
        self.sessions.drop_user(guild,user)
        now=time.time();self.invites={k:v for k,v in self.invites.items() if v['expires']>now and not(v['user']==user and v['guild']==guild)}
        if action=='revoke':return web.json_response({'ok':True})
        token=secrets.token_urlsafe(32)
        self.invites[hashlib.sha256(token.encode()).hexdigest()]={'user':user,'guild':guild,'expires':now+1800}
        return web.json_response({'ok':True,'url':(self.public_url or f'http://127.0.0.1:{self.dashboard.port}')+'/?setup=1#setup='+token})

    async def set_password(self,request):
        data=await self.auth_body(request);user=request.get('dashboard_user');guild=self.guild()
        if not user:raise ValueError('请通过 KOOK /后台 以本人身份登录后设置密码。')
        return await self.save_password(request,user,guild,data)

    async def activate(self,request):
        data=await self.auth_body(request);user=self.resolve_user(data.get('user'));token=data.get('token')
        if not isinstance(token,str) or not 20<=len(token)<=100:raise ValueError('设置入口已失效，请联系服主重新生成。')
        async with self.auth_lock:
            self.limit(request,user);digest=hashlib.sha256(token.encode()).hexdigest();invite=self.invites.get(digest)
            if not invite or invite['expires']<=time.time() or invite['user']!=user or invite['guild']!=self.guild() or not self.granted(invite['guild'],user):
                raise ValueError('设置入口已失效或 ID 不匹配，请联系服主。')
            response=await self.save_password(request,user,invite['guild'],data,invite=digest)
            return response

    async def save_password(self,request,user,guild,data,invite=None):
        password=data.get('password');confirm=data.get('confirm')
        if not isinstance(password,str) or not 6<=len(password)<=128:raise ValueError('管理员密码请填写6至128位。')
        if password!=confirm:raise ValueError('两次密码不一致。')
        db=self.dashboard.albion.db;before=db.execute('SELECT salt,password,version FROM dashboard_passwords WHERE guild=? AND user=?',(guild,user)).fetchone()
        if not invite and before and before[1]:
            current=data.get('current')
            if not isinstance(current,str) or not 1<=len(current)<=128:raise ValueError('请填写当前管理员密码。')
            self.limit(request,user)
            encoded=await asyncio.to_thread(self.password_hash,current,before[0])
            if not hmac.compare_digest(encoded,before[1]):raise ValueError('当前管理员密码不正确。')
        salt=secrets.token_hex(16);encoded=await asyncio.to_thread(self.password_hash,password,salt)
        if db.execute('SELECT salt,password,version FROM dashboard_passwords WHERE guild=? AND user=?',(guild,user)).fetchone()!=before:
            raise ValueError('账号已变化，请重新打开入口。')
        if invite:
            record=self.invites.get(invite)
            if not record or record['expires']<=time.time() or not self.granted(guild,user):raise ValueError('设置入口已失效。')
        version=secrets.token_hex(16)
        with db:db.execute('INSERT INTO dashboard_passwords(guild,user,salt,password,version) VALUES(?,?,?,?,?) ON CONFLICT(guild,user) DO UPDATE SET salt=excluded.salt,password=excluded.password,version=excluded.version',(guild,user,salt,encoded,version))
        if invite:self.invites.pop(invite,None)
        self.sessions.drop_user(guild,user)
        self.forget_attempts(user)
        return self.session_response(request,{'user':user,'guild':guild,'is_admin':True,'password_version':version})

    async def logout(self,request):
        self.sessions.pop(request.cookies.get('guildkit_session',''),None)
        response=web.json_response({'ok':True});response.del_cookie('guildkit_session',path='/');return response

    def login_page(self):
        nonce=secrets.token_urlsafe(24)
        html=_T('''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>⟦guild⟧公会 · 管理员登录</title>
<style> *{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#edf1f6;color:#223046;font:14px/1.6 system-ui,sans-serif;padding:24px}main{width:100%;max-width:380px;background:white;border-radius:16px;padding:30px;box-shadow:0 12px 40px #17233412}.brand{display:flex;gap:10px;align-items:center;margin-bottom:24px}.brand b{display:grid;place-items:center;width:36px;height:36px;background:#c8242c;border-radius:10px;color:white;font-size:24px}h1{font-size:23px;margin:0 0 8px}p{color:#475569;margin:0 0 20px}label{display:grid;gap:6px;margin-bottom:15px;font-weight:600}input{width:100%;height:42px;border:1px solid #b6c1cf;border-radius:8px;padding:0 11px;font:inherit}input:focus-visible,button:focus-visible{outline:2px solid #b42336;outline-offset:2px}button{width:100%;height:42px;border:0;border-radius:8px;background:#bd2434;color:white;font:600 14px system-ui;cursor:pointer}button:disabled{opacity:.6;cursor:wait}small{display:block;color:#475569;font-size:12px;margin-top:18px}#error{color:#a7192c;margin:12px 0;white-space:pre-wrap}[hidden]{display:none!important}::selection{background:#ffdce1}</style></head>
<body><main><div class="brand"><b>J</b><strong>⟦guild⟧公会</strong></div><h1 id="title">管理员登录</h1><p id="hint">使用已授权的游戏 ID 和管理员密码。</p><form id="login"><label>游戏 ID / Game ID<input name="user" autocomplete="username" maxlength="100" required></label><label>管理员密码 / Password<input name="password" type="password" autocomplete="current-password" maxlength="128" required></label><label id="confirmLabel" hidden>确认密码 / Confirm password<input name="confirm" type="password" autocomplete="new-password" maxlength="128"></label><div id="error" role="alert" hidden></div><button id="submit">登录后台 / Log in</button></form><small id="help">首次使用或忘记密码：在 KOOK 发送 /后台，进入“⟦bot⟧与通知 → 管理员登录”设置；也可联系公会服主获取开通链接。</small></main>
<script nonce="NONCE">(()=>{const form=document.querySelector('#login'),error=document.querySelector('#error'),button=document.querySelector('#submit');const token=new URLSearchParams(location.hash.slice(1)).get('setup')||'';if(token){history.replaceState(null,'','/?setup=1');document.querySelector('#title').textContent='设置管理员密码';document.querySelector('#hint').textContent='填写服主授权的游戏 ID，并设置至少6位的独立密码。';document.querySelector('#confirmLabel').hidden=false;form.elements.confirm.required=true;form.elements.password.autocomplete='new-password';form.elements.password.minLength=6;button.textContent='设置密码并登录 / Set password';document.querySelector('#help').textContent='开通链接30分钟内有效，仅可使用一次。以后直接打开管理员网址登录。';}form.onsubmit=async e=>{e.preventDefault();error.hidden=true;if(token&&form.elements.password.value!==form.elements.confirm.value){error.textContent='两次密码不一致。';error.hidden=false;return;}button.disabled=true;try{const body={user:form.elements.user.value.trim(),password:form.elements.password.value};if(token){body.token=token;body.confirm=form.elements.confirm.value;}const response=await fetch(token?'/api/admin-activate':'/api/admin-login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!response.ok){const text=await response.text();let message=text;try{message=JSON.parse(text).error||text;}catch{}throw Error(message||'登录未完成，请检查 ID 和密码后重试。');}location.replace('/');}catch(e){error.textContent=e.message;error.hidden=false;button.disabled=false;}}})();</script></body></html>''').replace('NONCE',nonce)
        response=web.Response(text=html,content_type='text/html')
        response.headers['Content-Security-Policy']=f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        return response

    def clear(self):

        self.ticket_users.clear();self.sessions.live.clear();self.invites.clear();self.attempts.clear()
