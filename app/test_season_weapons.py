"""S35 赛季限定武器卡：每把 8.4 武器一期、每期 10 张进池；抽卡时整季算一个系列。"""
import random,sqlite3,unittest
import limited_cards as L
import shared_cards as SC

W=[dict(id='T8_2H_CLAYMORE',name='阔刃大剑',en='Claymore'),dict(id='T8_MAIN_DAGGER',name='匕首',en='Dagger'),dict(id='T8_2H_BOW',name='弓',en='Bow')]

class SeasonWeaponTest(unittest.TestCase):
    def setUp(self):self.db=sqlite3.connect(':memory:')

    def test_issue_ten_per_weapon_once(self):
        r=L.issue_season_weapons(self.db,35,'admin',now=1,weapons=W)
        self.assertEqual((r['weapons'],r['pool']),(3,30))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM limited_cards WHERE edition='sweapon:S35:T8_2H_CLAYMORE' AND source IS NULL").fetchone()[0],10)
        f=L.edition_detail(self.db,'sweapon:S35:T8_MAIN_DAGGER')['face']
        self.assertEqual((f['type'],f['season'],f['style'],f['item'],f['en']),('sweapon',35,'aurora','T8_MAIN_DAGGER','Dagger'))
        with self.assertRaises(L.LimitedError):L.issue_season_weapons(self.db,35,'admin',weapons=W)
        L.issue_season_weapons(self.db,36,'admin',weapons=W[:1])       # 下个赛季可以再发

    def test_real_weapon_list_has_english_names(self):
        ws=L.season_weapons()
        self.assertEqual(len(ws),136)
        self.assertTrue(all(w['en'].isascii() and w['en'] for w in ws))

    def test_series_counts_as_one_edition_when_drawing(self):
        L.issue_season_weapons(self.db,35,'admin',weapons=W*1)
        L.issue_s25(self.db,'S25','',30,'admin')
        pool=L._tables(self.db) or self.db.execute('SELECT edition,serial FROM limited_cards WHERE source IS NULL').fetchall()
        self.assertEqual(SC._series('sweapon:S35:T8_2H_BOW'),'sweapon:S35')
        self.assertEqual(SC._series('s25:S25'),'s25:S25')
        class C:_rand=random.Random(7)
        hits={'s':0,'w':0};weapons=set()
        for _ in range(2000):
            e,n=SC._pick_limited(C,pool,set(),set())
            if e.startswith('sweapon:'):hits['w']+=1;weapons.add(e)
            else:hits['s']+=1
        # 两个系列各 30 张：√30 一样，所以各占一半左右（不会因为武器分成 3 期就占 3/4）
        self.assertTrue(800<hits['w']<1200,hits)
        self.assertEqual(len(weapons),3)

    def test_same_pack_no_second_weapon_card(self):
        L.issue_season_weapons(self.db,35,'admin',weapons=W)
        L.issue_s25(self.db,'S25','',30,'admin')
        pool=self.db.execute('SELECT edition,serial FROM limited_cards WHERE source IS NULL').fetchall()
        class C:_rand=random.Random(1)
        for _ in range(200):
            e,n=SC._pick_limited(C,pool,set(),{('limited','sweapon:S35')})
            self.assertEqual(e,'s25:S25')

    def test_new_weapon_preferred_inside_series(self):
        L.issue_season_weapons(self.db,35,'admin',weapons=W)
        pool=self.db.execute('SELECT edition,serial FROM limited_cards WHERE source IS NULL').fetchall()
        class C:_rand=random.Random(3)
        owned={'sweapon:S35:T8_2H_CLAYMORE','sweapon:S35:T8_MAIN_DAGGER'}
        got=[SC._pick_limited(C,pool,owned,set())[0] for _ in range(1400)]
        bow=got.count('sweapon:S35:T8_2H_BOW')
        self.assertTrue(bow>800,bow)      # 没有的那把权重 ×3：约 3/5

if __name__=='__main__':unittest.main()
