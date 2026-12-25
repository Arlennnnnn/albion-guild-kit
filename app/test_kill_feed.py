import brand
from brand import T as _T
import asyncio,sqlite3,unittest
from types import SimpleNamespace
import kill_feed
from kill_feed import store_events,fetch_new,kills_on_day,coverage,compact

J=_T('⟦game⟧').casefold()
def ev(eid,killer='k1',guild=J,ts='2026-12-09T16:30:00.1234567Z',ip=1750.5,mount='T8_MOUNT_MAMMOTH_BATTLE'):
    return {'EventId':eid,'BattleId':eid,'TimeStamp':ts,'TotalVictimKillFame':120000,
            'Killer':{'Id':killer,'Name':'Killer'+killer,'GuildId':guild,'GuildName':_T('⟦game⟧'),'AverageItemPower':1500,'Equipment':{'MainHand':{'Type':'T8_2H_BOW','Quality':4}}},
            'Victim':{'Id':'v%d'%eid,'Name':'Vic','GuildId':'x','GuildName':'PLAC','AllianceName':'A','AverageItemPower':ip,
                      'Equipment':{'MainHand':{'Type':'T7_MAIN_DAGGER','Quality':2},'Mount':{'Type':mount,'Quality':1}},'Inventory':[None,{'Type':'T4_BAG','Count':1}]},
            'Participants':[{'Id':killer,'Name':'Killer'+killer,'GuildName':_T('⟦game⟧'),'DamageDone':900.4,'SupportHealingDone':0,'Equipment':{'MainHand':{'Type':'T8_2H_BOW'}}}]}

class StoreTests(unittest.TestCase):
    def setUp(self):self.db=sqlite3.connect(':memory:')
    def test_dedup_and_only_guildkit_killers(self):
        self.assertEqual(store_events(self.db,[ev(1),ev(2,guild='other'),ev(3)],J),[1,3])
        self.assertEqual(store_events(self.db,[ev(1),ev(3),ev(4)],J),[4])
        self.assertEqual(coverage(self.db)['events'],3)
    def test_bj_day_and_solo_battle_id(self):
        store_events(self.db,[ev(1,ts='2026-12-09T16:30:00Z'),ev(2,ts='2026-12-09T15:59:59Z')],J)
        days=dict(self.db.execute('SELECT event_id,bj_day FROM guild_kill_events'))
        self.assertEqual(days,{1:'2026-12-10',2:'2026-12-09'})
        self.assertIsNone(self.db.execute('SELECT battle_id FROM guild_kill_events WHERE event_id=1').fetchone()[0])
    def test_fields_for_cards(self):
        store_events(self.db,[ev(7)],J)
        row=self.db.execute('SELECT victim_ip,victim_mount,killer_weapon,victim_guild,fame FROM guild_kill_events').fetchone()
        self.assertEqual(row,(1750.5,'T8_MOUNT_MAMMOTH_BATTLE','T8_2H_BOW','PLAC',120000))
        detail=compact(ev(7));self.assertEqual(detail['participants'][0]['damage'],900)
        self.assertEqual(detail['victim_inventory'],[{'type':'T4_BAG','count':1}])
    def test_kills_on_day(self):
        store_events(self.db,[ev(i,killer='a') for i in range(1,4)]+[ev(9,killer='b',ip=1900)],J)
        rows=kills_on_day(self.db,'2026-12-10')
        self.assertEqual([(r['killer_id'],r['kills']) for r in rows],[('a',3),('b',1)])

class Source:
    def __init__(self,pages):self.pages=pages;self.calls=[]
    async def get(self,path,params=None,ttl=60):
        self.calls.append(dict(params));return self.pages.get(params['offset'],[])

class FetchTests(unittest.IsolatedAsyncioTestCase):
    async def test_first_run_backfills_then_stops_at_known(self):
        db=sqlite3.connect(':memory:')
        page=lambda start:[ev(i) for i in range(start,start-51,-1)]
        src=Source({0:page(200),51:page(149),102:page(98)[:10]})
        self.assertEqual(await fetch_new(src,db,J,now=1000.0),112)
        self.assertEqual(len(src.calls),3)
        self.assertTrue(all(c['_']!=src.calls[0]['_'] for c in src.calls[1:]))     # 每页绕开旧缓存
        src2=Source({0:[ev(201)]+page(200)[:50],51:page(150)})
        self.assertEqual(await fetch_new(src2,db,J,now=2000.0),1)
        self.assertEqual(len(src2.calls),2)          # 第二页全是旧的就停
        self.assertIsNone(coverage(db)['gap_before'])
    async def test_gap_recorded_when_limit_reached(self):
        db=sqlite3.connect(':memory:')
        await fetch_new(Source({0:[ev(1)]}),db,J,now=1000.0)
        counter=iter(range(10**6,0,-1))
        pages={o:[ev(next(counter)) for _ in range(51)] for o in list(range(0,kill_feed.MAX_OFFSET,51))+[kill_feed.MAX_OFFSET]}
        await fetch_new(Source(pages),db,J,now=2000.0)
        self.assertEqual(coverage(db)['gap_before'],'2000.0')

class FlakySource(Source):
    def __init__(self,pages,fail_at):super().__init__(pages);self.fail_at=fail_at
    async def get(self,path,params=None,ttl=60):
        if params['offset']==self.fail_at:self.fail_at=None;raise RuntimeError('HTTP 502')
        return await super().get(path,params,ttl)

class ResumeTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_page_resumes_backfill_next_round(self):
        db=sqlite3.connect(':memory:')
        page=lambda start:[ev(i) for i in range(start,start-51,-1)]
        src=FlakySource({0:page(200),51:page(149),102:page(98)[:10]},fail_at=51)
        self.assertEqual(await fetch_new(src,db,J,now=1000.0),51)
        self.assertIsNone(kill_feed._meta(db,'backfill_done'))
        self.assertEqual(await fetch_new(src,db,J,now=1300.0),61)     # 第一页全旧也继续往后补
        self.assertEqual(kill_feed._meta(db,'backfill_done'),'1300.0')
    async def test_first_page_failure_raises(self):
        with self.assertRaises(RuntimeError):await fetch_new(FlakySource({},fail_at=0),sqlite3.connect(':memory:'),J,now=1.0)

if __name__=='__main__':unittest.main()
