import brand
from brand import T as _T
import sqlite3,unittest
from datetime import datetime,timezone,timedelta
from kill_feed import store_events
from kill_cards import issue_cards,player_cards,card_detail,summary,notable_add,notable_remove,notable_list,notable_candidates,NotableError

J=_T('⟦game⟧').casefold();BJ=timezone(timedelta(hours=8))
def ts(day,i=0):return (datetime.fromisoformat(day+'T12:00:00').replace(tzinfo=BJ)+timedelta(seconds=i)).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def ev(eid,killer='a',day='2026-12-09',ip=1500,victim=None,kf=1000):
    return {'EventId':eid,'BattleId':eid,'TimeStamp':ts(day,eid),'TotalVictimKillFame':1,
            'Killer':{'Id':killer,'Name':'N'+killer,'GuildId':J,'AverageItemPower':1400,'Equipment':{}},
            'Victim':{'Id':victim or 'v%d'%eid,'Name':'V%d'%eid,'GuildName':'PLAC','AverageItemPower':ip,'KillFame':kf,'Equipment':{}},'Participants':[]}
NOW=datetime(2026,12,10,9,tzinfo=BJ).timestamp()

class CardTests(unittest.TestCase):
    def setUp(self):self.db=sqlite3.connect(':memory:')
    def kinds(self):return sorted((r[0],r[1],r[2]) for r in self.db.execute('SELECT kind,rarity,tier FROM kill_cards'))
    def test_high_ip_three_tiers(self):
        store_events(self.db,[ev(1,ip=1699.9),ev(2,ip=1700),ev(3,ip=1850),ev(4,ip=1946)],J)
        issue_cards(self.db,NOW)
        self.assertEqual(self.kinds(),[('high_ip','epic',1800),('high_ip','rare',1700),('high_ip','secret',1900)])
    def test_king_highest_tier_only_and_only_after_day_ends(self):
        store_events(self.db,[ev(i,day='2026-12-09') for i in range(1,23)]+[ev(100+i,day='2026-12-10') for i in range(12)],J)
        issue_cards(self.db,NOW)
        self.assertEqual(self.kinds(),[('king','epic',20)])
        card=player_cards(self.db,'a')[0];self.assertEqual(card['day'],'2026-12-09');self.assertIn('22 杀',card['title'])
        issue_cards(self.db,NOW+86400)          # 12-10 过完才出当天的
        self.assertEqual(self.kinds(),[('king','epic',20),('king','rare',10)])
    def test_king_boundaries(self):
        for n,tier,rarity in ((9,None,None),(10,10,'rare'),(15,15,'rare'),(29,20,'epic'),(30,30,'epic'),(50,50,'secret')):
            db=sqlite3.connect(':memory:');store_events(db,[ev(i) for i in range(1,n+1)],J);issue_cards(db,NOW)
            got=db.execute("SELECT rarity,tier FROM kill_cards WHERE kind='king'").fetchall()
            self.assertEqual(got,[(rarity,tier)] if tier else [],n)
    def test_milestones_point_at_nth_kill(self):
        days=['2026-11-%02d'%d for d in range(1,31)]
        store_events(self.db,[ev(i,day=days[i%30]) for i in range(1,706)],J)
        issue_cards(self.db,NOW)
        ms=self.db.execute("SELECT tier,rarity,event_id FROM kill_cards WHERE kind='milestone' ORDER BY tier").fetchall()
        order=[r[0] for r in self.db.execute("SELECT event_id FROM guild_kill_events ORDER BY at,event_id")]
        self.assertEqual(ms,[(100,'rare',order[99]),(200,'epic',order[199]),(300,'epic',order[299]),(500,'secret',order[499]),(700,'secret',order[699])])   # 六档：没到 1000 不出
    def test_notable_and_idempotent(self):
        store_events(self.db,[ev(1,victim='star',ip=1750),ev(2,victim='star'),ev(3,victim='other',ip=1600)],J)
        with self.assertRaises(NotableError):notable_add(self.db,'star','Star','G','长'*61,op:='KOOK:1')     # 备注选填，只限长度
        self.assertEqual([c['player_id'] for c in notable_candidates(self.db)],['star','other'])
        notable_add(self.db,'star','Star','G','排行榜第一',op,now=NOW)
        self.assertEqual([c['player_id'] for c in notable_candidates(self.db)],['other'])
        first=issue_cards(self.db,NOW);self.assertEqual(sorted(first),['ip:1','notable:1','notable:2'])
        self.assertEqual(issue_cards(self.db,NOW+60),[])
        notable_remove(self.db,'star');issue_cards(self.db,NOW+120)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM kill_cards WHERE kind='notable'").fetchone()[0],2)   # 已发的不收回
        self.assertEqual(notable_list(self.db),[])
    def test_notable_without_note(self):
        store_events(self.db,[ev(1,victim='star',ip=1750)],J)
        notable_add(self.db,'star','Star','G','','KOOK:1',now=NOW)        # 不写备注也能加
        self.assertEqual(notable_list(self.db)[0]['note'],'')
        issue_cards(self.db,NOW)
        self.assertEqual(self.db.execute("SELECT title FROM kill_cards WHERE kind='notable'").fetchone()[0],'击杀名人 V1')
    def test_detail_and_summary(self):
        store_events(self.db,[ev(5,ip=1910)],J);issue_cards(self.db,NOW)
        d=card_detail(self.db,'ip:5');self.assertEqual(d['event']['victim']['ip'],1910);self.assertEqual(d['rarity'],'secret')
        self.assertEqual(summary(self.db)['by_kind']['high_ip'],{'secret':1})
        self.assertIsNone(card_detail(self.db,'nope'))

if __name__=='__main__':unittest.main()
