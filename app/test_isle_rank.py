import sqlite3,unittest
import isle_rank as R


class IsleRank(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE roster(id TEXT PRIMARY KEY,name TEXT,active INTEGER,kook TEXT,note TEXT)')
        self.db.executemany('INSERT INTO roster VALUES(?,?,?,?,?)',[(str(i),'M%d'%i,1,'','') for i in range(1,41)]+[('99','Gone',0,'','')])

    def run_one(self,m,track,ms,now=1000.0):
        r=R.start(self.db,m,track,now)['run'];return R.finish(self.db,m,r,ms,now+ms/1000+4)

    def test_keeps_best_only(self):
        self.assertTrue(self.run_one('1','sky',80000)['best'])
        self.assertFalse(self.run_one('1','sky',90000)['best'])
        v=self.run_one('1','sky',70500);self.assertTrue(v['best'])
        self.assertEqual((v['tracks']['sky']['me'],v['tracks']['sea']['me']),({'rank':1,'ms':70500},None))
        self.assertEqual(self.db.execute('SELECT runs FROM isle_best').fetchone()[0],3)

    def test_rejects_impossible(self):
        r=R.start(self.db,'1','sky',1000)['run']
        for ms in (1000,float('nan'),True,'80000',10**9):
            with self.assertRaises(R.RankError):R.finish(self.db,'1',r,ms,2000)
        with self.assertRaises(R.RankError):R.finish(self.db,'1',r,80000,1050)      # 才过了 50 秒，报 80 秒
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM isle_best').fetchone()[0],0)

    def test_run_is_single_use_and_personal(self):
        r=R.start(self.db,'1','sea',1000)['run']
        with self.assertRaises(R.RankError):R.finish(self.db,'2',r,80000,1200)
        R.finish(self.db,'1',r,80000,1200)
        with self.assertRaises(R.RankError):R.finish(self.db,'1',r,70000,1300)
        old=R.start(self.db,'1','sea',2000)['run'];R.start(self.db,'1','sky',2001)
        with self.assertRaises(R.RankError):R.finish(self.db,'1',old,80000,2200)
        late=R.start(self.db,'1','sea',3000)['run']
        with self.assertRaises(R.RankError):R.finish(self.db,'1',late,80000,3000+R.KEEP+1)

    def test_roster_and_track(self):
        with self.assertRaises(R.RankError):R.start(self.db,'99','sky')
        with self.assertRaises(R.RankError):R.start(self.db,'404','sky')
        with self.assertRaises(R.RankError):R.start(self.db,'1','moon')
        self.run_one('1','sky',70000);self.run_one('2','sky',80000);self.db.execute("UPDATE roster SET active=0 WHERE id='1'")
        v=R.view(self.db,'2');self.assertEqual((v['tracks']['sky']['total'],v['tracks']['sky']['me']['rank']),(1,1))

    def test_own_row_outside_top(self):
        for i in range(1,41):self.run_one(str(i),'sky',60000+i*100)
        t=R.view(self.db,'40')['tracks']['sky']
        self.assertEqual((len(t['rows']),t['total'],t['me']['rank'],t['rows'][-1]['n']),(R.TOP+1,40,40,'M40'))
        self.assertTrue(t['rows'][-1]['me']);self.assertNotIn('member',t['rows'][0])


if __name__=='__main__':unittest.main()
