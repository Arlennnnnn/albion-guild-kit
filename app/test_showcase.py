import json,sqlite3,unittest
import card_packs as C,showcase as SC


class ShowcaseTest(unittest.TestCase):
    def setUp(self):
        db=self.db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE roster(id TEXT PRIMARY KEY,name TEXT,active INTEGER,kook TEXT,note TEXT)')
        db.execute('CREATE TABLE journal(id TEXT,member TEXT,kind TEXT,amount INTEGER,reason TEXT,operator TEXT,at REAL,x TEXT,ref TEXT)')
        db.executemany('INSERT INTO roster VALUES(?,?,?,"","")',[('P1','Alpha',1),('P2','Beta',1),('P3','Gone',0)])
        C.tables(db)
        with db:
            for i,r in enumerate('NXX'):
                db.execute("INSERT INTO cp_pool(id,seed,origin,kind,rarity,title,data,owner,created,drawn) VALUES(?,?,?,?,?,?,?,?,0,?)",('pool:c%d'%i,'s%d'%i,'Alpha','battle',r,'t',json.dumps({'kills':i}),'P1',i))
            db.execute("INSERT INTO cp_idcards VALUES('P1','E','Alpha',0,'draw','b')")

    def test_save_and_view(self):
        keys=['pool:c2','idstyle:E','pool:c0']
        have=SC.owned(self.db,'P1');self.assertTrue(set(keys)<=set(have),have.keys())
        SC.save(self.db,'P1',keys)
        v=SC.view(self.db,'P2','alpha')                                     # 别人按名字看，不分大小写
        self.assertEqual([c['key'] for c in v['cards']],keys)
        self.assertEqual((v['name'],v['mine'],v['stats']['total'],v['stats']['red']),('Alpha',False,4,2))
        self.assertTrue(SC.view(self.db,'P1')['mine'])
        with self.db:self.db.execute("UPDATE cp_pool SET owner='P2' WHERE id='pool:c2'")    # 送走的卡自动从展示里消失
        self.assertEqual([c['key'] for c in SC.view(self.db,'P2','Alpha')['cards']],['idstyle:E','pool:c0'])

    def test_rules(self):
        for bad,msg in ((['pool:c0','pool:c0'],'两次'),(['pool:zzz'],'自己卡册'),('x','格式'),(['k%d'%i for i in range(SC.MAX+1)],'最多')):
            with self.assertRaisesRegex(SC.ShowcaseError,msg):SC.save(self.db,'P1',bad)
        with self.assertRaisesRegex(SC.ShowcaseError,'找不到'):SC.view(self.db,'P1','Gone')   # 离会成员不能看
        self.assertEqual(SC.save(self.db,'P1',[])['keys'],[])
        self.assertEqual(SC.view(self.db,'P1','Beta')['cards'],[])


if __name__=='__main__':unittest.main()
