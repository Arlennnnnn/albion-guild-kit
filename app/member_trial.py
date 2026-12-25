"""Authenticated data adapter for the LAN member trial; no admin or bulk writes."""
from aiohttp import web
import json
from datetime import datetime,timedelta,timezone
LANGS=('zh-CN','zh-TW','en','th','ko','vi')
class MemberTrial:
 def __init__(self,portal):
  self.p=portal
  self.p.db.execute('CREATE TABLE IF NOT EXISTS member_site_languages(member TEXT PRIMARY KEY,language TEXT NOT NULL)')
  self.p.db.commit()
 def viewer(self,identity):
  member,name,_=identity
  row=self.p.db.execute('SELECT language FROM member_site_languages WHERE member=?',(member,)).fetchone()
  box=''
  try:box=self.p.e.boxes.label_for(member)
  except Exception:pass
  try:
   import card_packs;cards=card_packs.visible_to(self.p.db,member)
  except Exception:cards=False
  return dict(id=member,name=name,lang=row[0] if row else None,box=box,cards=cards)
 async def api(self,request):
  operation=request.match_info['operation']
  if operation=='session' and request.method=='GET':
   try:return web.json_response(dict(logged=True,viewer=self.viewer(self.p.identity(request))))
   except web.HTTPUnauthorized:return web.json_response(dict(logged=False,viewer=None))
  identity=request['member_identity']
  if operation!='card-styles' and (operation.startswith('card-') or operation.startswith('cards')):
   import card_packs
   if not card_packs.visible_to(self.p.db,identity[0]):raise web.HTTPForbidden(text='战卡还没开放。')
  if operation=='account-summary' and request.method=='GET':return await self.p.account_summary(request)
  get={'draws':self.p.draws_view,'draws-image':self.p.draws_image,'isle-rank':self.p.isle_rank,'cards-showcase':self.p.cards_showcase,'mass':self.p.mass_view,'card-styles':self.p.card_styles,'mass-seals':self.p.mass_seals,'watch':self.p.watch_view,'watch-battle':self.p.watch_battle,'member-progress':self.p.weapon_progress,'guild-battles':self.p.guild_battles,'honors':self.p.honors,'coin':self.p.coin,'siphon':self.p.siphon,'balances':self.p.balances,'summary':self.p.summary,'regear':self.p.regear_board,'regear-videos':self.p.regear_videos,'regear-video-comments':self.p.regear_video_comments,'regear-notice':self.p.regear_notice,'focus':self.p.focus_view,'focus-image':self.p.focus_image,'cards':self.p.cards_view,'card-detail':self.p.card_detail,'reward':self.p.reward_options,'raffle':self.p.raffle_view,'auction':self.p.auction_view,'auction-image':self.p.auction_image,'mass-weapons':self.p.mass_weapons}
  post={'draws-join':self.p.draws_join,'isle-rank':self.p.isle_rank_save,'cards-showcase':self.p.cards_showcase_save,'cards-draw':self.p.cards_draw,'cards-gift':self.p.cards_gift,'cards-freeloot-use':self.p.cards_freeloot_use,'cards-freeloot-cancel':self.p.cards_freeloot_cancel,'cards-gift-seen':self.p.cards_gift_seen,'cards-style':self.p.cards_style,'raffle-draw':self.p.raffle_draw,'auction-bid':self.p.auction_bid,'raffle-pool-draw':self.p.raffle_pool_draw,'raffle-claim':self.p.raffle_claim,'mass-signup':self.p.mass_signup,'mass-cancel':self.p.mass_cancel,'member-progress':self.p.weapon_display,'honors-read':self.p.honors_ack,'honors-announced':self.p.honors_ack,'regear-submit':self.p.regear_submit,'regear-withdraw':self.p.regear_withdraw,'regear-video-submit':self.p.regear_video_submit,'regear-video-withdraw':self.p.regear_video_withdraw,'regear-video-comment':self.p.regear_video_comment,'reward-withdraw':self.p.reward_withdraw,'focus-submit':self.p.focus_submit,'focus-delete':self.p.focus_delete,'focus-shot':self.p.focus_shot,'regear-shot':self.p.regear_shot,'reward-shot':self.p.reward_shot,'reward-submit':self.p.reward_submit,'mass-weapons':self.p.mass_weapons_save}
  if request.method=='GET' and operation in get:return await get[operation](request)
  if request.method=='POST' and operation in post:return await post[operation](request)
  if operation=='battle-detail' and request.method=='GET':
   from battle_detail import combined
   wanted=request.query.get('id','')
   return web.json_response(self.p.cached(('bd',identity[1],wanted),20,lambda:combined(self.p.db,wanted,identity[1])))
  if operation=='language' and request.method=='POST':
   data=await self.p.body(request);language=data.get('lang')
   if language not in LANGS:raise ValueError('不支持此语言。')
   with self.p.db:self.p.db.execute('INSERT OR REPLACE INTO member_site_languages VALUES(?,?)',(identity[0],language))
   return web.json_response(dict(ok=True,lang=language))
  if operation=='siphon-months' and request.method=='GET':
   now=datetime.now(timezone(timedelta(hours=8)));first=now.replace(day=1)
   months=[now.strftime('%Y-%m'),(first-timedelta(days=1)).strftime('%Y-%m')]
   values=dict(self.p.db.execute("SELECT substr(e.at,1,7),SUM(-e.amount) FROM siphon_entries e JOIN siphon_batches b ON b.id=e.batch WHERE e.member_key=? AND b.state='active' AND e.amount<0 AND substr(e.at,1,7) IN (?,?) GROUP BY substr(e.at,1,7)",(identity[1].casefold(),*months)))
   return web.json_response(dict(current_month=months[0],current=values.get(months[0],0),previous_month=months[1],previous=values.get(months[1],0)))
  if operation=='siphon-balances' and request.method=='GET':
   active={m['name'].casefold():bool(m['active']) for m in self.p.e.accounts.roster()}
   return web.json_response([dict(name=a.get('name') or a['key'],balance=a['balance'],active=active.get(a['key'],False),exempt=bool(a['exempt'])) for a in self.p.e.siphon.accounts()])
  raise web.HTTPNotFound(text='测试接口不存在。')
 def routes(self):return [web.get('/members/trial-api/{operation}',self.api),web.post('/members/trial-api/{operation}',self.api)]
