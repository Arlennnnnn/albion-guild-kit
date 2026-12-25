"""S25 纪念卡发行、Free Loot 特权卡（发放 / 转手 / 使用申请 / 管理确认）。"""
import json,sqlite3,unittest
from datetime import datetime,timedelta,timezone
import limited_cards as L

BJ=timezone(timedelta(hours=8))
NOW=datetime(2026,12,20,18,0,tzinfo=BJ).timestamp()

class FreeLootTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE roster(id TEXT PRIMARY KEY,name TEXT,active INTEGER)')
        self.db.executemany('INSERT INTO roster VALUES(?,?,1)',[('P1','Player003'),('P2','player006'),('P3','Alpha')])
        self.db.execute('CREATE TABLE trial_state(id INTEGER PRIMARY KEY,data TEXT)')
        acts={'m1':dict(id='m1',name='周六主团',start='2026-12-20T20:00',state={}),
              'm2':dict(id='m2',name='周日主团',start='2026-12-21T20:00',state={}),
              'old':dict(id='old',name='上周',start='2026-12-13T20:00',state={'sealed':True}),
              'r1':dict(id='r1',name='Reset 夜',start='2026-12-22T20:00',state={})}
        self.db.execute('INSERT INTO trial_state VALUES(1,?)',(json.dumps(dict(activities=acts)),))
        self.db.commit()

    def draw(self,serial,pid,name):
        """模拟拆卡抽到（和 shared_cards.draw 写法一致）。"""
        n=self.db.execute("UPDATE limited_cards SET holder_id=?,holder_name=?,source='pool',granted_at=? WHERE edition='free_loot:S35' AND serial=? AND source IS NULL",(pid,name,NOW,serial)).rowcount
        self.assertEqual(n,1);self.db.commit()

    def seal(self,aid):
        data=json.loads(self.db.execute('SELECT data FROM trial_state WHERE id=1').fetchone()[0])
        data['activities'][aid]['state']['sealed']=True
        self.db.execute('UPDATE trial_state SET data=? WHERE id=1',(json.dumps(data),));self.db.commit()

    def test_s25_goes_to_pool_once(self):
        r=L.issue_s25(self.db,'S25 纪念','',100,'admin',now=NOW)
        self.assertEqual((r['id'],r['pool']),('s25:S25',100))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM limited_cards WHERE source IS NULL').fetchone()[0],100)
        f=L.edition_detail(self.db,'s25:S25')['face']
        self.assertEqual((f['type'],f['season'],f['standing']),('s25',25,2))
        with self.assertRaises(L.LimitedError):L.issue_s25(self.db,'再来','',100,'admin')       # 只发一期

    def test_free_loot_issue_puts_five_cards_in_pool(self):
        r=L.issue_free_loot(self.db,35,'','','admin',now=NOW)
        self.assertEqual((r['id'],r['pool']),('free_loot:S35',5))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM limited_cards WHERE source IS NULL').fetchone()[0],5)   # 全部进拆卡池
        self.assertEqual(L.edition_detail(self.db,'free_loot:S35')['face']['style'],'titanium')
        self.assertEqual(json.loads(self.db.execute("SELECT face FROM limited_editions WHERE id='free_loot:S35'").fetchone()[0])['type'],'free_loot')
        L.issue_free_loot(self.db,36,'','','admin',now=NOW)
        self.assertEqual(L.edition_detail(self.db,'free_loot:S36')['face']['style'],'memphis')
        with self.assertRaises(L.LimitedError):L.issue_free_loot(self.db,35,'','','admin')      # 每赛季一次
        with self.assertRaises(L.LimitedError):L.issue_free_loot(self.db,'x','','','admin')

    def test_grant_use_approve_flow(self):
        L.issue_free_loot(self.db,35,'','','admin',now=NOW)
        self.draw(3,'P1','Player003')
        with self.assertRaises(L.LimitedError):L.grant_free_loot(self.db,'free_loot:S35',3,'Alpha','admin')   # 池里的卡不能手动发
        with self.assertRaises(L.LimitedError):L.revoke(self.db,'free_loot:S35')                              # 有人抽到就不能撤回
        cards=L.member_cards(self.db,'P1');self.assertEqual(len(cards),1)
        self.assertEqual((cards[0]['face']['name'],cards[0]['face'].get('used')),('Player003',None))
        d=L.free_loot_detail(self.db,'P1','free_loot:S35',3,now=NOW)
        self.assertEqual([a['id'] for a in d['activities']],['m1','m2','r1'])                                   # 已封存的上周不能选
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P2','free_loot:S35',3,'m1',now=NOW)   # 不在手里
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P1','free_loot:S35',3,'old',now=NOW)  # 已封存
        u=L.request_free_loot(self.db,'P1','free_loot:S35',3,'m1',now=NOW)
        self.assertEqual(L.free_loot_status(self.db,'free_loot:S35',3)['status'],'pending')
        self.assertIn('pending',L.member_cards(self.db,'P1')[0]['face'])
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P1','free_loot:S35',3,'m2',now=NOW)   # 已在申请中
        with self.assertRaises(L.LimitedError):L.gift(self.db,'P1','free_loot:S35',3,'Alpha',now=NOW)            # 申请中不能送
        self.assertEqual(L.free_loot_admin(self.db)['pending'][0]['activity_name'],'周六主团')
        L.decide_free_loot(self.db,u['id'],True,'admin',now=NOW+3600)
        face=L.member_cards(self.db,'P1')[0]['face'];self.assertEqual((face['used'],face['used_at']),('12.20','2026-12-20T20:00'))
        with self.assertRaises(L.LimitedError):L.decide_free_loot(self.db,u['id'],False,'admin')                  # 处理过了
        with self.assertRaises(L.LimitedError):L.gift(self.db,'P1','free_loot:S35',3,'Alpha',now=NOW+7200)       # 用掉不能送
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P1','free_loot:S35',3,'m2',now=NOW)  # 不能再用
        self.assertEqual(L.free_loot_detail(self.db,'P1','free_loot:S35',3,now=NOW)['status'],'approved')

    def test_reject_and_cancel_give_card_back(self):
        L.issue_free_loot(self.db,35,'','','admin',now=NOW)
        self.draw(1,'P1','Player003');self.draw(2,'P1','Player003')
        u=L.request_free_loot(self.db,'P1','free_loot:S35',1,'m1',now=NOW)
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P1','free_loot:S35',2,'m1',now=NOW)   # 同一场只能用 1 张
        L.cancel_free_loot(self.db,'P1',u['id'])
        self.assertIsNone(L.free_loot_status(self.db,'free_loot:S35',1))
        u=L.request_free_loot(self.db,'P1','free_loot:S35',1,'m1',now=NOW)
        L.decide_free_loot(self.db,u['id'],False,'admin',now=NOW)                    # 驳回：卡退回，不算用掉
        self.assertIsNone(L.free_loot_status(self.db,'free_loot:S35',1))
        with self.assertRaises(L.LimitedError):L.cancel_free_loot(self.db,'P1',u['id'])
        self.seal('m1')
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P1','free_loot:S35',1,'m1',now=NOW)   # 封存后不能再申请
        L.gift(self.db,'P1','free_loot:S35',1,'Alpha',now=NOW)                       # 没用过的可以转手
        self.assertEqual(L.member_cards(self.db,'P3')[0]['face']['name'],'Alpha')
        u=L.request_free_loot(self.db,'P3','free_loot:S35',1,'m2',now=NOW)
        self.assertEqual(u['activity']['name'],'周日主团')

    def test_reset_day_and_one_user_per_mass(self):
        """Reset Day 不能用；一场 MASS 只能 1 个人用。"""
        L.issue_free_loot(self.db,35,'','','admin',now=NOW)
        self.draw(1,'P1','Player003');self.draw(2,'P2','player006')
        acts={a['id']:a for a in L.open_activities(self.db,NOW)}
        self.assertTrue(acts['r1']['reset']);self.assertFalse(acts['m1']['reset'])           # 名字带 reset 自动算
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P1','free_loot:S35',1,'r1',now=NOW)
        u2=L.request_free_loot(self.db,'P2','free_loot:S35',2,'m2',now=NOW)
        u=L.request_free_loot(self.db,'P1','free_loot:S35',1,'m1',now=NOW)
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P2','free_loot:S35',2,'m1',now=NOW)   # 别人已申请这场
        self.assertEqual(L.open_activities(self.db,NOW)[0]['taken'],'Player003')
        r=L.set_reset_day(self.db,'m2',True,'admin',now=NOW)                                  # 管理员标 Reset Day，已申请的一起驳回
        self.assertEqual(r['rejected'],1);self.assertIsNone(L.free_loot_status(self.db,'free_loot:S35',2))
        with self.assertRaises(L.LimitedError):L.request_free_loot(self.db,'P2','free_loot:S35',2,'m2',now=NOW)
        with self.assertRaises(L.LimitedError):L.decide_free_loot(self.db,u2['id'],True,'admin')
        L.set_reset_day(self.db,'m2',False,'admin',now=NOW)
        L.request_free_loot(self.db,'P2','free_loot:S35',2,'m2',now=NOW)
        L.decide_free_loot(self.db,u['id'],True,'admin',now=NOW)
        with self.assertRaises(L.LimitedError):L.set_reset_day(self.db,'nope',True,'admin')

if __name__=='__main__':unittest.main()

class FreeLootAdminUseTest(unittest.TestCase):
    """Free Loot 不在网站申请，管理员直接登记。"""
    draw=FreeLootTest.draw;seal=FreeLootTest.seal
    def setUp(self):
        FreeLootTest.setUp(self)
        L.issue_free_loot(self.db,35,'Free Loot','','admin',now=NOW)
        self.draw(1,'P1','Player003');self.draw(2,'P2','player006')
    def test_admin_marks_used(self):
        r=L.mark_free_loot_used(self.db,'free_loot:S35',1,'m1','boss',now=NOW)
        self.assertEqual(r['holder'],'Player003')
        st=L.free_loot_status(self.db,'free_loot:S35',1);self.assertEqual((st['status'],st['activity'],st['decided_by']),('approved','m1','boss'))
        with self.assertRaises(L.LimitedError):L.mark_free_loot_used(self.db,'free_loot:S35',1,'m2','boss',now=NOW)   # 用过了
        with self.assertRaises(L.LimitedError):L.mark_free_loot_used(self.db,'free_loot:S35',2,'m1','boss',now=NOW)   # 一场只能 1 人
        with self.assertRaises(L.LimitedError):L.mark_free_loot_used(self.db,'free_loot:S35',2,'r1','boss',now=NOW)   # Reset Day
        with self.assertRaises(L.LimitedError):L.mark_free_loot_used(self.db,'free_loot:S35',3,'m2','boss',now=NOW)   # 还没人持有
    def test_sealed_recent_mass_can_be_logged(self):
        self.seal('m1')                                                                                     # 封存了也能补登记
        L.mark_free_loot_used(self.db,'free_loot:S35',2,'m1','boss',now=NOW)
        self.assertEqual(L.free_loot_status(self.db,'free_loot:S35',2)['status'],'approved')
        ids=[a['id'] for a in L.recent_activities(self.db,NOW)]      # 固定时间，免得过几天自己失败
        self.assertIn('m1',ids);self.assertNotIn('old',ids)                                                  # 一周前的不在可选里

