import json,sqlite3,unittest
from datetime import datetime
import card_packs,limited_cards as L,monthly_kings as K

def ts(s):return datetime.fromisoformat(s).replace(tzinfo=L.BJ).timestamp()

class MonthlyKingsTest(unittest.TestCase):
    def setUp(self):
        self.db=db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE roster(id TEXT PRIMARY KEY,name TEXT,active INTEGER)')
        db.executemany('INSERT INTO roster VALUES(?,?,1)',[('P1','Alpha'),('P2','Bravo'),('P3','Charlie'),('P4','Delta')])
        card_packs.tables(db)
        rows=[
            ('b1','alpha','Alpha','2026-11-02T12:00:00Z',20,2,900),('b2','alpha','Alpha','2026-11-20T12:00:00Z',10,3,100),
            ('b1','bravo','Bravo','2026-11-02T12:00:00Z',30,5,5000),('b1','charlie','Charlie','2026-11-02T12:00:00Z',7,1,10),
            ('b0','delta','Delta','2026-10-31T15:30:00Z',99,0,1),
            ('b9','delta','Delta','2026-11-30T16:30:00Z',99,0,1)]
        db.executemany('INSERT INTO cp_battle_rows VALUES(?,?,?,?,?,?,?)',rows)
        def mass(m,act,day):db.execute('INSERT INTO cp_tickets VALUES(?,?,?,?,?,?,?,?)',(f'{m}{act}',m,1,'x',f'mass-{act}-{m}','op',0,json.dumps(dict(activity=act,day=day,label=''))))
        for d in (3,4,5,6,9,10):mass('P3',f'a{d}',f'2026-11-{d:02d}')
        mass('P3','a10b','2026-11-10')                                 # 同一天两场：天数不加，场数加
        for d in (1,2,3,4,5,6):mass('P1',f'a{d}',f'2026-11-{d:02d}')    # 也 6 天，但只有 6 场 → 输给 Charlie 的 7 场
        mass('P2','a1','2026-11-01');mass('P4','x','2026-12-01')
        db.execute('CREATE TABLE site_weapon_evidence(member TEXT,battle TEXT,weapon TEXT,at REAL,kills INTEGER,deaths INTEGER,PRIMARY KEY(member,battle))')
        db.executemany('INSERT INTO site_weapon_evidence VALUES(?,?,?,?,0,0)',[('P2','b1','T7_2H_CLAYMORE@2',ts('2026-11-02T20:00:00')),('P2','b2','T8_2H_CLAYMORE',ts('2026-11-03T20:00:00')),
                                                                           ('P2','b3','T8_MAIN_MACE',ts('2026-11-04T20:00:00')),('P2','b4','T8_MAIN_MACE',ts('2026-10-04T20:00:00'))])
        self.now=ts('2026-12-01T00:20:00')

    def test_month_boundary_and_grace(self):
        self.assertEqual(K.last_month(ts('2026-12-01T00:20:00')),'2026-11')
        self.assertEqual(K.last_month(ts('2026-12-01T00:05:00')),'2026-10')   # 00:10 前还不结算 11 月
        self.assertEqual(K.last_month(ts('2027-01-15T12:00:00')),'2026-12')

    def test_settle_issues_both_kings_once(self):
        made=K.settle(self.db,self.now)
        self.assertEqual(made,['killking:2026-11','attking:2026-11'])
        k=L.edition_detail(self.db,'killking:2026-11');f=k['face']
        self.assertEqual((k['total'],f['type'],f['name'],f['kills'],f['kd'],f['battles']),(20,'killking','Bravo',30,'6.0',1))
        self.assertEqual(f['runners'],[['Alpha',30],['Charlie',7]])
        self.assertEqual(f['weapon'],'T8_2H_CLAYMORE')                     # T7@2 归成 T8；10 月那把不算
        self.assertEqual((k['cards'][0]['holder_id'],k['cards'][0]['source']),('P2','present'))
        self.assertEqual((k['present'],k['left']),(1,19))
        a=L.edition_detail(self.db,'attking:2026-11');g=a['face']
        self.assertEqual((g['name'],g['days'],g['mass'],g['streak']),('Charlie',[3,4,5,6,9,10],7,[3,6]))
        self.assertEqual(g['runners'],[['Alpha',6],['Bravo',1]])
        self.assertEqual(a['cards'][0]['holder_id'],'P3')
        self.assertEqual(K.settle(self.db,self.now+3600),[])               # 不重发
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM limited_cards WHERE source IS NULL').fetchone()[0],38)

    def test_empty_month_is_skipped_for_good(self):
        self.assertEqual(K.settle(self.db,ts('2026-10-01T01:00:00')),[])    # 9 月什么都没有
        self.assertEqual(self.db.execute("SELECT kind,result FROM monthly_kings_done WHERE month='2026-09' ORDER BY kind").fetchall(),[('attking','skip'),('killking','skip')])
        self.assertFalse(self.db.execute("SELECT 1 FROM limited_editions WHERE ref='2026-09'").fetchone())

    def test_streak_and_kinds_named(self):
        self.assertEqual(K._streak([1,2,3,7,8,9,10,20]),[7,10])
        self.assertEqual(K._streak([5]),[5,5])
        self.assertEqual(L.KINDS['killking'],'月度击杀王');self.assertEqual(L.KINDS['attking'],'月度出勤王')

    def test_pack_entry_settles_and_never_raises(self):
        card_packs._settle_kings(self.db,self.now)
        self.assertTrue(self.db.execute("SELECT 1 FROM limited_editions WHERE id='killking:2026-11'").fetchone())
        bad=sqlite3.connect(':memory:');card_packs._settle_kings(bad,self.now)   # 没有名单表也不报错

if __name__=='__main__':unittest.main()
