import json
import sqlite3
import unittest
from datetime import datetime,timezone
from honor_badges import HonorBadges,CATALOG

NOW=datetime(2026,11,14,12,tzinfo=timezone.utc).timestamp()


def battle(identifier='1',kills=12,deaths=0,at=NOW-3600,weapon='T8_MAIN_HOLYSTAFF',end=None):
    return dict(id=identifier,at=at,end=at+300 if end is None else end,me=dict(kills=kills,deaths=deaths,weapon=weapon))


def history(*battles):return dict(battles=list(battles),rule={'total_minimum':100,'alliance_minimum':60},latest=None)


class Honors(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.service=HonorBadges(self.db)

    def tearDown(self):self.db.close()

    def report(self,*battles,member='one'):
        return self.service.report(member,'PlayerOne',NOW,history(*battles))

    def mass(self,i,**values):
        data=dict(start=NOW-100000+i*60,end=NOW-99970+i*60,attended=True,complete=True)
        data.update(values)
        self.db.execute('INSERT INTO honor_activity_evidence VALUES(?,?,?)',('one',str(i),json.dumps(data)))
        self.db.commit()

    def ids(self,result):return {b['id'] for b in result['badges']}

    def test_empty_does_not_leak_locked_catalog(self):
        result=self.report()
        self.assertEqual(result['badges'],[]);self.assertEqual(result['unread'],0)
        self.assertNotIn('catalog',result);self.assertNotIn('locked',result)

    def test_strict_more_than_ten_and_thirty(self):
        self.assertNotIn(2,self.ids(self.report(battle(kills=10))))
        self.assertIn(2,self.ids(self.report(battle(kills=11))))
        self.assertNotIn(4,self.ids(self.report(battle('1',30))))
        self.assertIn(4,self.ids(self.report(battle('1',31))))

    def test_kd_fun_and_repeat_is_per_battle_not_page_visit(self):
        r=self.report(battle('1',12,5),battle('2',1,8))
        self.assertTrue({16,17}<=self.ids(r));self.assertNotIn(18,self.ids(r))
        one=next(b for b in r['badges'] if b['id']==16)
        self.assertEqual(one['occurrences'],2)
        r2=self.report(battle('1',12,5),battle('2',1,8))
        self.assertEqual(one,next(b for b in r2['badges'] if b['id']==16))

    def test_midnight_day_is_beijing_and_cross_midnight_is_not_guessed(self):
        midnight=datetime(2026,11,13,16,tzinfo=timezone.utc).timestamp()
        self.assertNotIn(4,self.ids(self.report(battle('1',20,at=midnight-600),battle('2',20,at=midnight+60))))
        self.assertNotIn(4,self.ids(self.report(battle('1',40,at=midnight-60,end=midnight+60))))
        self.assertIn(4,self.ids(self.report(battle('1',20,at=midnight+60),battle('2',20,at=midnight+600))))

    def test_partial_record_cannot_grant_punctual_absence_or_tenure(self):
        self.mass(1)
        ids=self.ids(self.report())
        self.assertTrue({19,21,32}<=ids)
        self.assertFalse(ids&{20,25,27,28,29,30,31,33,34,35,36,37,38,39,40})

    def test_unknown_time_breaks_punctual_streak(self):
        for i in range(1,12):
            self.mass(i,registered_at=NOW-200000,arrived_at=None if i==5 else NOW-100000+i*60-10)
        self.assertNotIn(29,self.ids(self.report()))
        self.assertIn(28,self.ids(self.report()))

    def test_cancelled_excused_and_unknown_absence_not_punished(self):
        self.mass(1,registered_at=NOW-200000,attended=False)
        self.mass(2,registered_at=NOW-200000,attended=False,absence_confirmed=True,excused=True)
        self.mass(3,registered_at=NOW-200000,attended=False,absence_confirmed=True,cancelled=True)
        self.assertNotIn(39,self.ids(self.report()))
        self.mass(4,registered_at=NOW-200000,attended=False,absence_confirmed=True)
        r=self.report();b=next(b for b in r['badges'] if b['id']==39)
        self.assertTrue(b['private']);self.assertNotIn(40,self.ids(r))

    def test_read_is_member_scoped_and_notice_is_separate(self):
        r=self.report(battle());ids=list(self.ids(r));count=r['unread']
        self.service.acknowledge('other',ids)
        self.assertEqual(self.report(battle())['unread'],count)
        self.service.acknowledge('one',ids,'announced')
        r=self.report(battle());self.assertEqual(r['unannounced'],[]);self.assertEqual(r['unread'],count)
        self.service.acknowledge('one',[ids[0]])
        self.assertEqual(self.report(battle())['unread'],count-1)
        with self.assertRaises(ValueError):self.service.acknowledge('one',[True])
        with self.assertRaises(ValueError):self.service.acknowledge('one','all')

    def test_correction_removes_invalid_badge_and_keeps_audit_row(self):
        self.assertIn(2,self.ids(self.report(battle(kills=12))))
        self.assertNotIn(2,self.ids(self.report(battle(kills=1))))
        self.assertEqual(self.db.execute('SELECT active FROM honor_awards WHERE member=? AND badge=2',('one',)).fetchone()[0],0)

    def test_roles_mass_and_battle_do_not_double_count(self):
        for i in range(9):self.mass(i,role='healer')
        mstart=NOW-100000
        self.assertNotIn(9,self.ids(self.report(battle(at=mstart,weapon='T8_MAIN_HOLYSTAFF'))))
        self.assertIn(9,self.ids(self.report(battle(at=NOW-500,weapon='T8_MAIN_HOLYSTAFF'))))

    def test_all_forty_rules_have_reachable_automatic_evidence(self):
        self.assertEqual(len(CATALOG),40)
        i=0
        for role,count in [('healer',100),('tank',50),('support',50),('battle_mount',50),('dps',5)]:
            for _ in range(count):
                i+=1;self.mass(i,role=role,registered_at=NOW-200000,arrived_at=NOW-100000+i*60-30,commemorative=True)
        for date in range(3):
            i+=1;self.mass(i,start=NOW-86400*date,end=NOW-86400*date+1,unregistered=True)
        for _ in range(5):i+=1;self.mass(i,unregistered=True)
        for _ in range(3):i+=1;self.mass(i,registered_at=NOW-200000,attended=False,absence_confirmed=True)
        self.db.execute('INSERT INTO honor_membership_evidence VALUES(?,?,?)',('one',NOW-800*86400,NOW-300000));self.db.commit()
        r=self.report(battle('1',10000,8),battle('2',9,0),battle('3',5,0))
        self.assertEqual(self.ids(r),set(range(1,41)))

    def test_persistence_after_new_service_and_no_financial_tables(self):
        r=self.report(battle())
        other=HonorBadges(self.db)
        self.assertEqual(r,other.report('one','PlayerOne',NOW,history(battle())))
        tables={r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertNotIn('journal',tables);self.assertNotIn('site_weapon_preferences',tables)
