import brand
from brand import T as _T
import asyncio
import json
import time
from datetime import datetime,timezone
import unittest
from albion import Albion
from squads import OWN_GUILD_ID
from zvz_policy import evaluate
from attendance_auto import AttendanceAuto


def fixture(n=20,total=100,bid='1'):
    iso=lambda age:datetime.fromtimestamp(time.time()-age,timezone.utc).isoformat()
    players=[dict(name='Member'+str(i),guildName=_T('⟦game⟧'),kills=1,deaths=1,killFame=10) for i in range(n)]
    data=dict(albionId=int(bid),startedAt=iso(7200),finishedAt=iso(1200),totalPlayers=total,
        guilds=[dict(albionId=OWN_GUILD_ID,name=_T('⟦game⟧'))],players=players)
    official=dict(id=int(bid),players={('p'+str(i).zfill(21)):dict(name=p['name'],guildId=OWN_GUILD_ID) for i,p in enumerate(players)})
    return data,official


class AttendanceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def admin(msg):return False
        async def send(req):raise AssertionError('测试禁止发送消息')
        self.engine=Albion(None,admin,':memory:',send=send)
        self.a=self.engine.attendance;self.db=self.engine.db
        self.db.execute('UPDATE attendance_auto_config SET activated=?',(time.time()-10000,));self.db.commit()
        self.calls=[];self.data,self.official=fixture()
        async def get(path,params=None,ttl=60):
            self.calls.append(path)
            if path.startswith('/bb/battles/'):return self.data
            if path.startswith('/battles/'):return self.official
            raise AssertionError('意外API调用：'+path)
        self.engine.source.get=get

    async def asyncTearDown(self):await self.engine.close()

    async def test_total_100_guildkit_20_boundary_and_rat_excluded_from_stats(self):
        for n,total,expected in [(1,500,False),(19,100,False),(20,99,False),(20,100,True)]:
            self.assertEqual(evaluate(fixture(n,total)[0])[1],expected)
        for bid,n in [('1',1),('2',19),('3',20)]:
            data,_=fixture(n,bid=bid);self.engine.history.index(data)
            self.db.execute('INSERT INTO squad_snapshots VALUES(?,?)',(bid,json.dumps(data)))
        self.db.commit();stats=self.engine.history.overview()
        self.assertEqual((stats['included'],stats['excluded'],stats['missing']),(1,2,0))
        self.assertEqual((stats['kills'],stats['deaths']),(20,20))
        self.assertEqual(len(stats['battles']),1)
        self.assertEqual(next(m for m in stats['members'] if m['name']=='Member0')['attendance'],1)

    async def test_automatic_2m_exact_once_restart_and_identity_dedup(self):
        await self.a.process(self.data)
        self.assertEqual(self.db.execute('SELECT SUM(amount) FROM journal').fetchone()[0],2000000)
        self.assertEqual(self.a.summary()['paid'],20)
        await self.a.process(self.data)
        again=AttendanceAuto(self.engine);await again.process(self.data)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0],20)
        self.assertEqual(again.pay(self.data,self.official)['amount'],0)

    async def test_invalid_and_pre_activation_reports_never_pay(self):
        self.data,self.official=fixture(19)
        await self.a.process(self.data)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT status FROM attendance_auto_reports').fetchone()[0],'excluded')
        self.db.execute('DELETE FROM attendance_auto_reports');self.db.execute('UPDATE attendance_auto_config SET activated=?',(time.time(),));self.db.commit()
        self.calls.clear();self.data,self.official=fixture()
        await self.a.process(self.data)
        self.assertFalse(self.calls)

    async def test_running_battle_waits_and_refreshed_report_is_rechecked(self):
        original=dict(self.data);original['finishedAt']=datetime.now(timezone.utc).isoformat()
        await self.a.process(original);self.assertFalse(self.calls)
        # 旧快照够人数，最终刷新仅19人：不能按旧快照发钱。
        self.data,self.official=fixture(19)
        await self.a.process(fixture()[0])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0],0)

    async def test_unknown_or_conflicting_character_identity_blocks_entire_battle(self):
        self.official['players'].pop(next(iter(self.official['players'])))
        await self.a.process(self.data)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0],0)
        self.assertEqual(self.a.summary()['pending'],1)

    async def test_database_failure_rolls_back_all_people(self):
        self.db.execute("CREATE TRIGGER reject_member BEFORE INSERT ON journal WHEN NEW.member='p000000000000000000019' BEGIN SELECT RAISE(ABORT,'failure'); END");self.db.commit()
        with self.assertRaises(Exception):self.a.pay(self.data,self.official)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM attendance_payouts').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM roster').fetchone()[0],0)

    async def test_existing_manual_reward_is_not_paid_twice(self):
        member=next(iter(self.official['players']))
        self.engine.accounts.import_members([{'Id':member,'Name':'Member0'}])
        self.engine.accounts.entry(member,'coin',100000,'旧奖励','管理员','legacy')
        self.db.execute('INSERT INTO attendance_payouts VALUES(?,?,?,?,?)',('1','member0',member,100000,'legacy'));self.db.commit()
        self.assertEqual(self.a.pay(self.data,self.official)['amount'],1900000)
        self.assertEqual(self.db.execute('SELECT SUM(amount) FROM journal').fetchone()[0],2000000)

    async def test_historical_audit_is_readonly_and_does_not_reverse_legacy_payments(self):
        data,_=fixture(1);self.db.execute('INSERT INTO squad_snapshots VALUES(?,?)',('1',json.dumps(data)))
        self.db.execute('INSERT INTO attendance_payouts VALUES(?,?,?,?,?)',('1','member0','p',100000,'legacy'));self.db.commit()
        before=list(self.db.iterdump());audit=self.a.historical_audit()
        self.assertEqual((audit['excluded_attendance'],audit['amount']),(1,100000))
        self.assertEqual(before,list(self.db.iterdump()))

    async def test_worker_syncs_without_opening_dashboard(self):
        async def sync():
            self.engine.history.index(self.data)
            self.db.execute('INSERT OR REPLACE INTO squad_snapshots VALUES(?,?)',('1',json.dumps(self.data)));self.db.commit()
        self.engine.history.ensure_latest=lambda:setattr(self.engine.history,'task',asyncio.create_task(sync()))
        await self.a.tick();await self.a.tick()
        self.assertEqual(self.a.summary()['amount'],2000000)

    async def test_updated_report_pays_only_newly_added_participant(self):
        await self.a.process(self.data)
        self.data,self.official=fixture(21)
        await self.a.process(self.data);await self.a.process(self.data)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0],21)
        self.assertEqual(self.a.summary()['amount'],2100000)
        self.assertEqual(self.db.execute('SELECT paid,amount FROM attendance_auto_reports WHERE battle=?',('1',)).fetchone(),(21,2100000))

    async def test_newly_collected_report_is_checked_without_waiting_for_worker(self):
        await self.engine.squads.snapshot('1')
        self.assertEqual(self.a.summary()['amount'],2000000)
