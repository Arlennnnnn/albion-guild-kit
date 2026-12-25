"""LAN trial -> SSH-forwarded member API, preserving per-member cloud sessions.
No admin endpoints, arbitrary destinations, or local identities are forwarded.
"""
from http.cookies import SimpleCookie
from urllib.parse import urlsplit,urlencode,parse_qs
import re,urllib.request,urllib.error,json
import ipaddress
GET={'draws','draws-image','isle-rank','cards-showcase','regear-notice','regear-videos','regear-video-comments','mass-weapons','card-styles','session','mass','mass-seals','watch','watch-battle','member-progress','guild-battles','battle-detail','honors','coin','siphon','balances','siphon-balances','siphon-months','summary','account-summary','regear','focus','reward','raffle','auction','auction-image','cards','card-detail','focus-image'}
POST={'draws-join','isle-rank','cards-showcase','regear-video-submit','regear-video-withdraw','regear-video-comment','mass-weapons','cards-gift','cards-gift-seen','cards-freeloot-use','cards-freeloot-cancel','cards-style','login','activate','logout','language','mass-signup','mass-cancel','member-progress','honors-read','honors-announced','regear-submit','regear-withdraw','reward-withdraw','focus-submit','focus-delete','focus-shot','regear-shot','reward-shot','reward-submit','raffle-draw','auction-bid','raffle-pool-draw','raffle-claim','cards-draw'}
class CloudMemberProxy:
 def __init__(self,origin,host='127.0.0.1:8765'):
  parsed=urlsplit(origin)
  if parsed.scheme!='http' or parsed.hostname!='127.0.0.1' or parsed.path not in ('','/') or parsed.query or parsed.fragment or parsed.username:raise ValueError('Cloud bridge must use a local SSH forward')
  if not re.fullmatch(r'127\.0\.0\.1:\d{2,5}',host):raise ValueError('Cloud member host invalid')
  self.origin=origin.rstrip('/');self.host=host
 def request(self,operation,method='GET',data=None,cookie='',query='',client_ip=''):
  if operation not in (GET if method=='GET' else POST):return 403,{'error':'测试站不允许此操作。'},None
  query_data=parse_qs(query);safe={k:v[0] for k,v in query_data.items() if k in ('id','since','page','grouping','from','to','scope','guild','key','category','weapon','grade','q','period')}
  path='/members/api/'+operation if operation in ('login','activate','logout') else '/members/trial-api/'+operation
  jar=SimpleCookie()
  try:jar.load(cookie)
  except Exception:pass
  headers={'Host':self.host,'Origin':'http://'+self.host,'Accept':'application/json'}
  if client_ip:
   try:headers['X-Guildkit-Client-IP']=str(ipaddress.ip_address(client_ip))
   except ValueError:pass
  if 'guildkit_member' in jar:headers['Cookie']='guildkit_member='+jar['guildkit_member'].value
  body=None
  if method=='POST':body=json.dumps(data or {},ensure_ascii=False).encode('utf-8');headers['Content-Type']='application/json'
  req=urllib.request.Request(self.origin+path+('?' + urlencode(safe) if safe else ''),data=body,headers=headers,method=method)
  try:
   with urllib.request.urlopen(req,timeout=25) as response:status=response.status;value=json.loads(response.read());set_cookie=response.headers.get('Set-Cookie')
  except urllib.error.HTTPError as error:
   status=error.code;set_cookie=None
   try:value=json.loads(error.read())
   except Exception:value={'error':'云端登录或请求失败。'}
  except (urllib.error.URLError,TimeoutError,OSError):return 503,{'error':'云端连接暂不可用，请稍后重试。'},None
  if set_cookie:
   target=SimpleCookie();target.load(set_cookie)
   if 'guildkit_member' in target:
    target['guildkit_member']['path']='/';set_cookie=target['guildkit_member'].OutputString()
   else:set_cookie=None
  if status==200 and operation in ('login','activate'):
   _,session,_=self.request('session',cookie=set_cookie or cookie)
   value={'state':'ok','viewer':session.get('viewer')}
   if not value['viewer']:return 503,{'error':'云端会话未建立，请重试。'},None
  return status,value,set_cookie
