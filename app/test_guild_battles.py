import brand
from brand import T as _T
import json
import math
import sqlite3
import unittest

from guild_battles import GuildBattleStats, evaluate_battle, weapon_id


def battle(bid='1', total=100, allied=60, kills=2, deaths=1, item='T4_MAIN_MACE@1'):
    players = [dict(name='PlayerOne', guildName=_T('⟦game⟧'), allianceName='OWN', kills=kills, deaths=deaths, weapon={'type': item}), dict(name='PlayerTwo', guildName=_T('⟦game⟧'), allianceName='OWN', kills=3, deaths=0, weapon={'type':'T8_MAIN_HOLYSTAFF'})]
    players += [dict(name='Other'+str(i),guildName='Other',allianceName='OWN' if i+2<allied else 'ENEMY',kills=0,deaths=0) for i in range(total-2)]
    return dict(albionId=bid,startedAt='2026-11-10T12:00:00Z',totalPlayers=total,players=players)


class GuildBattles(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript('''CREATE TABLE squad_snapshots(battle TEXT PRIMARY KEY,data TEXT);
          CREATE TABLE roster(id TEXT PRIMARY KEY,name TEXT,kook TEXT,note TEXT);
          INSERT INTO roster VALUES('one','PlayerOne','private-kook','private-note');
          INSERT INTO roster VALUES('two','PlayerTwo','other-kook','other-note');
          CREATE TABLE bomb_teams(id TEXT,captain TEXT);
          INSERT INTO bomb_teams VALUES('team-two','two');
          CREATE TABLE bomb_members(member TEXT,team TEXT);
          INSERT INTO bomb_members VALUES('two','team-two');''')

    def tearDown(self):self.db.close()

    def insert(self,data):
        self.db.execute('INSERT INTO squad_snapshots VALUES(?,?)',(data['albionId'],json.dumps(data)))

    def report(self,**kwargs):return GuildBattleStats(self.db).report('PlayerOne',**kwargs)

    def test_boundaries_and_no_twenty_member_requirement(self):
        self.assertIsNotNone(evaluate_battle(battle())[0])
        self.assertIsNone(evaluate_battle(battle(total=99))[0])
        self.assertIsNone(evaluate_battle(battle(allied=59))[0])
        self.insert(battle())
        self.assertEqual(self.report()['guild']['battles'],1)

    def test_enemy_alliance_size_does_not_make_own_alliance_valid(self):
        d=battle(total=160,allied=59)
        self.assertIsNone(evaluate_battle(d)[0])

    def test_duplicate_participants_and_statistics_not_summed_twice(self):
        d=battle();d['players'].append(dict(d['players'][0]));d['totalPlayers']=101
        self.insert(d);r=self.report()
        self.assertEqual(r['battles'][0]['total'],100)
        self.assertEqual(r['me']['kills'],2)
        d['players'][-1]['kills']=99
        self.assertEqual(evaluate_battle(d)[1],'conflicting_duplicates')

    def test_duplicate_allies_cannot_reach_sixty(self):
        d=battle(allied=59);d['players'].append(dict(d['players'][0]));d['totalPlayers']=101
        self.assertEqual(evaluate_battle(d)[1],'alliance_below_60')

    def test_weapon_tier_enchantment_normalization_and_personal_sums(self):
        self.insert(battle());self.insert(battle('2',item='T8_MAIN_MACE@3',kills=4,deaths=2))
        r=self.report();w=r['weapons'][0]
        self.assertEqual((w['id'],w['attendance'],w['kills'],w['deaths']),('T8_MAIN_MACE',2,6,3))
        self.assertEqual(r['me']['attendance'],2)
        self.assertEqual(r['me']['kd'],2)
        self.assertEqual(weapon_id({'role':'battlemount','weapon':{'type':'T8_MAIN_MACE'}}),'BATTLE_MOUNT')

    def test_missing_groups_count_as_main_and_do_not_use_current_profiles(self):
        self.insert(battle());r=self.report()
        self.assertEqual(r['main']['kills'],5)
        self.assertEqual(r['main']['attendance'],2)
        self.assertEqual(r['unclassified']['attendance'],0)
        self.assertEqual(r['battles'][0]['main']['kills'],5)
        self.assertEqual(r['coverage']['unverified_to_main'],2)
        self.assertEqual(r['bomb_teams'][0]['kills'],0)
        current=self.report(grouping='current')
        self.assertEqual(current['main']['kills'],2)
        self.assertEqual(current['bomb_teams'][0]['kills'],3)
        self.assertEqual(self.report()['bomb_teams'][0]['kills'],0)

    def test_saved_groups_and_legacy_multiple_members_and_scope(self):
        self.db.executescript("CREATE TABLE group_locks(server TEXT,battle TEXT);CREATE TABLE squads(server TEXT,battle TEXT,member TEXT,captain TEXT);INSERT INTO group_locks VALUES('guild','1');INSERT INTO squads VALUES('guild','1','playerone','playertwo');INSERT INTO squads VALUES('guild','1','playertwo','playertwo');")
        self.insert(battle());r=self.report()
        self.assertEqual(r['bomb_teams'][0]['people'],2)
        self.assertEqual(r['bomb_teams'][0]['kills'],5)
        other=GuildBattleStats(self.db,'other-guild').report('PlayerOne')
        self.assertEqual(other['main']['kills'],5)
        self.assertEqual(other['unclassified']['kills'],0)

    def test_archives_take_priority_over_current_and_legacy(self):
        self.db.executescript("CREATE TABLE battle_archives(battle TEXT,groups_data TEXT);CREATE TABLE group_locks(server TEXT,battle TEXT);CREATE TABLE squads(server TEXT,battle TEXT,member TEXT,captain TEXT);INSERT INTO group_locks VALUES('guild','1');INSERT INTO squads VALUES('guild','1','playerone','playertwo');")
        self.db.execute('INSERT INTO battle_archives VALUES(?,?)',('1',json.dumps({'playerone':None,'playertwo':{'id':'two','name':'PlayerTwo'}})))
        self.insert(battle());r=self.report()
        self.assertEqual(r['main']['kills'],2);self.assertEqual(r['bomb_teams'][0]['kills'],3)
        self.assertEqual(r['guild']['kills'],r['main']['kills']+r['unclassified']['kills']+sum(b['kills'] for b in r['bomb_teams']))

    def test_zero_deaths_unknown_weapon_missing_viewer_privacy_and_read_only(self):
        self.insert(battle(kills=2,deaths=0,item=''))
        changes=self.db.total_changes;r=self.report()
        self.assertIsNone(r['me']['kd']);self.assertEqual(r['me']['kd_label'],'∞')
        self.assertEqual(r['weapons'][0]['id'],'UNKNOWN')
        json.dumps(r,allow_nan=False)
        self.assertNotIn('private-kook',str(r));self.assertNotIn('private-note',str(r))
        self.assertEqual(self.db.total_changes,changes)
        self.assertEqual(GuildBattleStats(self.db).report('Absent')['me']['attendance'],0)

    def test_ranges_and_invalid_input(self):
        self.insert(battle())
        self.assertEqual(self.report(start=1900000000)['guild']['battles'],0)
        for kwargs in [dict(start=math.nan),dict(start=-1),dict(start=2,end=1),dict(grouping='fake')]:
            with self.assertRaises(ValueError):self.report(**kwargs)


if __name__=='__main__':unittest.main()
