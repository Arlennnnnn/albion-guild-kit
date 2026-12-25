import brand
from brand import T as _T
import asyncio
from datetime import datetime,timezone
import json
import sqlite3
import time
from types import SimpleNamespace
import unittest
from admin_store import AdminStore
from squads import Squads
from war_history import WarHistory


def payload(identifier,players=100,age=3600):
    iso=datetime.fromtimestamp(time.time()-age,timezone.utc).isoformat()
    return {'albionId':identifier,'startedAt':iso,'finishedAt':iso,'totalPlayers':players,
            'guilds':[{'name':_T('⟦game⟧'),'albionId':'ExampleGuildId00000000'}],
            'players':[{'name':'Member','guildName':_T('⟦game⟧'),'kills':2,'deaths':1,'killFame':100,'role':'range'}]+[
                {'name':'GuildMember'+str(i),'guildName':_T('⟦game⟧'),'kills':0,'deaths':0,'killFame':0,'role':'range'} for i in range(1,20)]}


class History(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db=sqlite3.connect(':memory:')
        self.accounts=AdminStore(self.db)
        self.accounts.import_members([{'Id':'p','Name':'Member'},{'Id':'c','Name':'Captain'}])
        self.data={str(n):payload(n) for n in (1,2,3)}
        async def get(path,params=None,ttl=60):
            if path.endswith('/members'):return [{'Id':'p','Name':'Member'},{'Id':'c','Name':'Captain'}]
            if path=='/bb/battles':return [self.data['1']]
            return self.data[path.rsplit('/',1)[1]]
        self.parent=SimpleNamespace(db=self.db,accounts=self.accounts,source=SimpleNamespace(get=get))
        self.parent.squads=Squads(self.parent)
        self.history=WarHistory(self.parent)

    async def asyncTearDown(self):
        await self.history.close()
        self.db.close()

    async def test_100_inclusive_99_excluded_old_excluded_and_missing_explicit(self):
        cases=[payload(1,100),payload(2,99),payload(3,150,31*86400),payload(4,200)]
        for data in cases:
            self.history.index(data)
            if data['albionId']!=4:
                self.db.execute('INSERT INTO squad_snapshots VALUES (?,?)',(str(data['albionId']),json.dumps(data)))
        self.db.commit()
        result=self.history.overview()
        self.assertEqual(result['qualifying'],2)
        self.assertEqual(result['included'],1)
        self.assertEqual(result['missing'],1)
        member=next(m for m in result['members'] if m['id']=='p')
        self.assertEqual((member['attendance'],member['kills'],member['deaths']),(1,2,1))
        # 重复入库同一编号不会重复统计。
        self.history.index(cases[0])
        self.assertEqual(self.history.overview()['included'],1)

    async def test_sync_populates_details_and_completion(self):
        await self.history.sync30()
        self.assertTrue(self.history.status['complete'])
        self.assertFalse(self.history.status['running'])
        self.assertEqual(self.history.overview()['included'],1)

    async def test_history_custom_range_includes_old_records(self):
        data=payload(8,200,60*86400)
        self.history.index(data)
        self.db.execute('INSERT INTO squad_snapshots VALUES (?,?)',('8',json.dumps(data)))
        self.db.commit()
        self.assertEqual(self.history.overview()['included'],0)
        self.assertEqual(self.history.overview(start=0)['included'],1)
        self.assertEqual(self.history.overview(start=0,minimum=300)['included'],0)

    async def test_list_only_includes_kd_when_detail_is_known(self):
        brief=payload(1)
        brief['guilds']=[{'name':_T('⟦game⟧'),'albionId':'ExampleGuildId00000000','killFame':100}]
        self.assertNotIn('kills',self.history.decorate(brief)['guilds'][0])
        full=payload(1)
        full['guilds'][0].update(kills=2,deaths=1)
        self.db.execute('INSERT INTO squad_snapshots VALUES (?,?)',('1',json.dumps(full)))
        self.db.commit()
        self.assertEqual(self.history.decorate(brief)['guilds'][0]['kills'],2)
        self.assertNotIn('kills',brief['guilds'][0])

    async def test_failed_detail_does_not_count_as_absence_or_complete(self):
        async def fail(bid):raise OSError('temporary')
        self.parent.squads.snapshot=fail
        await self.history.sync30()
        self.assertFalse(self.history.status['complete'])
        result=self.history.overview()
        self.assertEqual(result['included'],0)
        self.assertEqual(result['missing'],1)
        self.assertTrue(all(m['rate'] is None for m in result['members']))

    async def test_profiles_work_without_captain_participating_and_history_frozen(self):
        self.accounts.create_team('c')
        self.accounts.assign_team(['p'],'c')
        players={'member':self.data['1']['players'][0]}
        assigned=self.parent.squads.assignments('server','1',players)
        self.assertEqual(assigned,{'member':'captain'})
        self.assertEqual(self.parent.squads.captain_name('captain',players),'Captain')
        self.accounts.assign_team(['p'],'')
        self.assertEqual(self.parent.squads.assignments('server','1',players),assigned)
        self.assertEqual(self.parent.squads.assignments('server','2',players),{})
        self.assertEqual(self.parent.squads.assignments('server','1',players,rebuild=True),{})

    async def test_team_assignment_unique_and_captain_cannot_leave(self):
        self.accounts.create_team('c')
        self.accounts.assign_team(['p'],'c')
        self.assertEqual(next(m for m in self.accounts.roster() if m['id']=='p')['team'],'c')
        with self.assertRaises(ValueError):self.accounts.assign_team(['c'],'')
        self.accounts.dissolve_team('c')
        self.assertTrue(all(not m['team'] for m in self.accounts.roster()))
