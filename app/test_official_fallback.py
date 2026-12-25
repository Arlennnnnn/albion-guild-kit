import brand
from brand import T as _T
import unittest
from albion import AlbionAPI,AlbionError,official_battle
from guild_battles import evaluate_battle

def battle():
 players={str(i):dict(id=str(i),name='P'+str(i),guildId='ExampleGuildId00000000' if i<20 else 'other',guildName=_T('⟦game⟧') if i<20 else 'Other',allianceName='A' if i<60 else 'B',kills=1,deaths=1,killFame=10) for i in range(100)}
 return dict(id=123,startTime='2026-11-28T12:00:00Z',endTime='2026-11-28T13:00:00Z',players=players,guilds={'ExampleGuildId00000000':dict(id='ExampleGuildId00000000',name=_T('⟦game⟧'))},alliances={})
class OfficialFallback(unittest.IsolatedAsyncioTestCase):
 def test_normalize_preserves_stats_and_unknown_weapon(self):
  d=official_battle(battle(),'123');e,why=evaluate_battle(d)
  self.assertTrue(e,why);self.assertEqual(e['allied'],60);self.assertEqual(len(e['players']),20)
  self.assertTrue(all(p['weapon'] is None for p in d['players']))
 def test_reject_missing_stats_duplicate_and_wrong_id(self):
  for mode in ['stats','duplicate','id']:
   b=battle()
   if mode=='stats':del b['players']['1']['kills']
   if mode=='duplicate':b['players']['1']['name']='P0'
   if mode=='id':b['id']=999
   with self.assertRaises(AlbionError):official_battle(b,'123')
 async def test_403_switches_list_and_detail_with_pagination(self):
  a=AlbionAPI();calls=[]
  async def primary(path,params=None,ttl=60):
   calls.append((path,params))
   if path.startswith('/bb/'):raise AlbionError('HTTP 403')
   return [battle()] if path=='/battles' else battle()
  a._get_primary=primary
  rows=await a.get('/bb/battles',{'search':_T('⟦game⟧'),'page':2})
  self.assertEqual(rows[0]['albionId'],123);self.assertEqual(calls[-1][1]['offset'],50)
  d=await a.get('/bb/battles/123');self.assertEqual(d['data_source'],'official-asia')
  self.assertEqual(sum(p.startswith('/bb/') for p,_ in calls),1)
 async def test_refresh_keeps_saved_equipment_when_only_official_data_is_available(self):
  import json,sqlite3
  from types import SimpleNamespace
  from squads import Squads
  rich=official_battle(battle(),'123');del rich['equipment_complete'];del rich['data_source']
  for p in rich['players']:p['weapon']={'name':'T8_MAIN_SWORD'}
  async def get(path,params=None,ttl=60):return official_battle(battle(),'123')
  parent=SimpleNamespace(db=sqlite3.connect(':memory:'),source=SimpleNamespace(get=get))
  squads=Squads(parent)
  parent.db.execute('INSERT INTO squad_snapshots VALUES(?,?)',('123',json.dumps(rich)))
  kept=await squads.snapshot('123',refresh=True)
  self.assertTrue(all(p['weapon'] for p in kept['players']))
  self.assertTrue(all(p['weapon'] for p in json.loads(parent.db.execute('SELECT data FROM squad_snapshots').fetchone()[0])['players']))
  parent.db.execute('DELETE FROM squad_snapshots')
  fresh=await squads.snapshot('123',refresh=True)      # 本地没有时照常保存官方数据
  self.assertEqual(fresh['data_source'],'official-asia')
 async def test_equipment_is_filled_from_kill_events_and_survives_refresh(self):
  import json,sqlite3,time
  from types import SimpleNamespace
  from squads import Squads
  from battle_archive import BattleArchive
  db=sqlite3.connect(':memory:');calls=[];state={'fail':False,'kills':2}
  who=lambda n,w,ip=1500:dict(Name=n,AverageItemPower=ip,Equipment={'MainHand':{'Type':w,'Quality':4}} if w else {})
  async def get(path,params=None,ttl=60):
   if path.startswith('/bb/'):
    d=official_battle(battle(),'123');d['totalKills']=state['kills'];d['finishedAt']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime());return d      # 刚结束的战斗，归档前允许刷新
   calls.append((path,params,ttl))
   if state['fail']:raise AlbionError(_T('⟦region⟧数据暂不可用'))
   return [dict(EventId=1,Killer=who('p0','T8_MAIN_MACE@3'),Victim=who('P1','T6_2H_HOLYSTAFF_HELL'),Participants=[who('P0','T8_MAIN_MACE@3')],GroupMembers=[who('P2','T4_MAIN_MACE',0),who('stranger','T4_MAIN_MACE')]),
           dict(EventId=2,Killer=who('P0','T7_2H_BOW'),Victim=who('P3',None),Participants=[],GroupMembers=[])]
  e=SimpleNamespace(db=db,source=SimpleNamespace(get=get),siphon=SimpleNamespace(config=lambda:{}))
  e.squads=Squads(e)
  db.executescript('CREATE TABLE battle_index (id TEXT PRIMARY KEY,started REAL,players INTEGER,data TEXT);CREATE TABLE roster(id TEXT,name TEXT)')
  db.execute('CREATE TABLE bomb_members(member TEXT,team TEXT)');db.execute('CREATE TABLE bomb_teams(id TEXT,captain TEXT)')
  db.execute("INSERT INTO battle_index VALUES('123',?,100,'{}')",(time.time()-3600,))
  rich=dict(albionId=9,players=[dict(name='x',role='tank',weapon=dict(name='MAIN_MACE',type='T4_MAIN_MACE'))])
  db.execute('INSERT INTO squad_snapshots VALUES(?,?)',('9',json.dumps(rich)))
  e.archive=BattleArchive(e)
  await e.squads.snapshot('123')
  state['fail']=True
  self.assertEqual(await e.archive.fill_pending(gap=0),1)
  saved=lambda:json.loads(db.execute("SELECT data FROM squad_snapshots WHERE battle='123'").fetchone()[0])
  self.assertNotIn('events_filled',saved())      # 读取失败：下轮再补
  state['fail']=False
  await e.archive.fill_pending(gap=0)
  by={p['name']:p for p in saved()['players']}
  self.assertEqual((by['P0']['weapon']['type'],by['P0']['weapon']['name'],by['P0']['role'],by['P0']['ip']),('T8_MAIN_MACE@3','MAIN_MACE','tank',1500))
  self.assertEqual(by['P1']['weapon']['name'],'2H_HOLYSTAFF_HELL');self.assertEqual(by['P2']['role'],'tank')
  self.assertFalse(by['P3']['weapon']);self.assertEqual(saved()['events_filled'],2)
  self.assertEqual(calls[-1][2],0)
  self.assertEqual(await e.archive.fill_pending(gap=0),0)      # 补过且击杀数没变就不再读
  state['kills']=5
  await e.squads.snapshot('123',refresh=True)
  self.assertEqual({p['name']:p for p in saved()['players']}['P0']['weapon']['type'],'T8_MAIN_MACE@3')      # 刷新不清掉已补装备
  self.assertEqual(saved()['totalKills'],5)
  self.assertEqual(await e.archive.fill_pending(gap=0),1)      # 击杀变多了再补一次
 async def test_429_does_not_switch_source(self):
  a=AlbionAPI();calls=[]
  async def primary(path,params=None,ttl=60):calls.append(path);raise AlbionError(_T('⟦region⟧接口正在限流'))
  a._get_primary=primary
  with self.assertRaises(AlbionError):await a.get('/bb/battles/123')
  self.assertEqual(calls,['/bb/battles/123'])
