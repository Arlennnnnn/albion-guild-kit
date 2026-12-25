import brand
from brand import T as _T
import json
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mass_admin import MassAdmin, MassError
from mass_seal import MassSeals, SealError, aggregate, load_battles
from trial_shared import TrialShared

BJ = timezone(timedelta(hours=8))
NOW = datetime(2026, 11, 21, 8, 0, tzinfo=BJ).timestamp()


def iso(year, month, day, hour, minute):
    return datetime(year, month, day, hour, minute, tzinfo=BJ).astimezone(timezone.utc).isoformat()


def battle_data(bid, started, guild=('Ann', 'Bob', 'Cat'), allies=60, enemies=50, kills=(5, 3, 2)):
    players = []
    for i, name in enumerate(guild):
        players.append(dict(name=name, guildName=_T('⟦game⟧'), allianceName='ALLY', kills=kills[i], deaths=i, weapon={'type': 'T8_MAIN_MACE'}))
    for i in range(allies):
        players.append(dict(name=f'friend{bid}{i}', guildName='Friends', allianceName='ALLY', kills=1, deaths=1, weapon={'type': 'T8_2H_AXE'}))
    for i in range(enemies):
        players.append(dict(name=f'enemy{bid}{i}', guildName='Foe', allianceName='FOE', kills=9, deaths=0, weapon={'type': 'T8_2H_AXE'}))
    return dict(albionId=bid, startedAt=started, finishedAt=started, players=players)


def source_db(*battles):
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE squad_snapshots(battle TEXT PRIMARY KEY,data TEXT)')
    for b in battles:
        db.execute('INSERT INTO squad_snapshots VALUES(?,?)', (b['albionId'], json.dumps(b)))
    return db


def doc(*activities):
    return {'activities': {a[0]: {'id': a[0], 'name': a[1], 'start': a[2], 'state': {}, **({'end': a[3]} if len(a) > 3 else {})} for a in activities},
            'templates': {}, 'defaultActivityId': activities[0][0], 'ledger': []}


class Aggregation(unittest.TestCase):
    def test_counts_kills_and_members(self):
        src = source_db(battle_data('1', iso(2026, 11, 20, 20, 40)), battle_data('2', iso(2026, 11, 20, 21, 10), guild=('Ann', 'Dan', 'Cat'), kills=(1, 7, 0)))
        stats = aggregate(load_battles(src))
        self.assertEqual(stats['battles'], 2)
        self.assertEqual(stats['guild_players'], 4)                       # Ann Bob Cat Dan
        self.assertEqual(stats['alliance_players'], 4 + 120)              # 公会 4 人 + 每场不同的 60 个盟友
        self.assertEqual(stats['guild_kills'], 10 + 8)
        self.assertEqual(stats['alliance_kills'], (10 + 60) + (8 + 60))   # 联盟击杀包含公会自己的
        ann = next(m for m in stats['members'] if m['name'] == 'Ann')
        self.assertEqual((ann['kills'], ann['deaths'], ann['battles']), (6, 0, 2))
        self.assertEqual(stats['members'][0]['name'], 'Dan')              # 按击杀排序

    def test_battles_below_rules_are_ignored(self):
        small = battle_data('9', iso(2026, 11, 20, 20, 0), allies=10, enemies=10)
        self.assertEqual(load_battles(source_db(small)), [])


class Sealing(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = sqlite3.connect(Path(self.dir.name) / 'trial.sqlite3')
        self.seals = MassSeals(self.store)
        self.src = source_db(battle_data('1', iso(2026, 11, 20, 20, 40)), battle_data('2', iso(2026, 11, 20, 22, 30)), battle_data('3', iso(2026, 11, 19, 21, 0)))
        self.document = doc(('m1', 'Saturday', '2026-11-20T20:30', '2026-11-20T22:00'), ('m2', 'Late', '2026-11-20T22:20'))

    def tearDown(self):
        self.store.close()
        self.dir.cleanup()

    def test_candidates_list_activities_and_days(self):
        rows = self.seals.candidates(self.src, self.document, now=NOW)
        by = {r['id']: r for r in rows}
        self.assertEqual(by['mass:m1']['battles'], 1)
        self.assertEqual(by['mass:m2']['battles'], 1)
        self.assertEqual(by['day:2026-11-20']['battles'], 2)
        self.assertEqual(by['day:2026-11-19']['battles'], 1)
        self.assertFalse(any(r['sealed'] for r in rows))

    def test_seal_by_mass_by_day_and_members_only_see_sealed(self):
        self.assertEqual(self.seals.records(), [])
        self.seals.seal('mass', 'm1', 'KOOK:1', self.src, self.document, now=NOW)
        self.seals.seal('day', '2026-11-20', 'KOOK:1', self.src, self.document, now=NOW + 5)
        records = self.seals.records()
        self.assertEqual({r['id'] for r in records}, {'mass:m1', 'day:2026-11-20'})
        self.assertTrue(all('sealed_by' not in r for r in records))        # 不暴露后台操作人
        day = next(r for r in records if r['kind'] == 'day')
        self.assertEqual((day['battles'], day['guild_kills']), (2, 20))
        self.assertEqual(day['sealed_at'], NOW + 5)
        self.assertTrue(next(r for r in self.seals.candidates(self.src, self.document, now=NOW) if r['id'] == 'mass:m1')['sealed'])
        self.assertFalse(any(r['id'] == 'day:2026-11-19' for r in records))

    def test_seal_keeps_squad_layout_when_given(self):
        squads = [{'id': '1', 'start': '2026-11-20T12:00:00Z', 'attendance': 3, 'kills': 5, 'deaths': 2, 'main_caller': 'A', 'commander_role': 'main', 'truncated': False,
                   'squads': [{'key': 'a', 'label': '1', 'bomb': False, 'caller': 'A', 'size': 1, 'kills': 1, 'deaths': 0,
                               'players': [{'name': 'A', 'weapon': 'T8_2H_BOW', 'role_key': 'dps', 'kills': 1, 'deaths': 0, 'fame': 10, 'ip': 1500, 'call': 'main'}]}]}]
        result = self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=NOW, squads=squads)
        self.assertNotIn('squads', result)                                   # 封存返回的概要不带大块数据
        saved = self.seals.records()[0]
        self.assertEqual(saved['squads'][0]['squads'][0]['players'][0]['call'], 'main')
        self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=NOW + 1)      # 没传队伍配置也能封存（老流程）
        self.assertNotIn('squads', self.seals.records()[0])

    def test_seal_keeps_attendance_and_accepts_manual_battles(self):
        from mass_seal import manual_battle
        attendance = [{'id': 'm1', 'name': 'Sat', 'start': '2026-11-20T20:30', 'filled': 3, 'joined': 2, 'late': [{'name': 'Ann', 'minutes': 25}], 'lateMinutes': 20,
                       'walk_in': ['Walker'], 'no_show': ['Bob'], 'standby': []}]
        small = battle_data('50', iso(2026, 11, 20, 23, 50), allies=5, enemies=5, kills=(4, 1, 0))                # 不够100人，自动封存不会算它
        extra = manual_battle(small)
        self.assertTrue(extra['manual'])
        result = self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=NOW, attendance=attendance, extra=[extra])
        self.assertEqual(result['battles'], 3)                                                                       # 原来2场 + 手动补1场
        self.assertNotIn('attendance', result)
        saved = self.seals.records()[0]
        self.assertEqual(saved['extra_battles'], ['50'])
        self.assertEqual(saved['attendance'][0]['late'][0]['minutes'], 25)
        self.assertEqual(saved['guild_kills'], 20 + 5)                                                               # 补充战报里公会的击杀计入
        with self.assertRaises(SealError):
            manual_battle(dict(albionId='9', startedAt=iso(2026, 11, 20, 20, 0), players=[dict(name='x', guildName='Other', kills=1, deaths=0)]))   # 没有公会成员
        self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=NOW + 1, extra=[manual_battle(battle_data('1', iso(2026, 11, 20, 20, 40)))])   # 补充的战报已在窗内：不重复
        self.assertEqual(self.seals.records()[0]['battles'], 2)
        self.assertNotIn('attendance', self.seals.records()[0])

    def test_snapshot_is_frozen_and_reseal_updates_time(self):
        self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=NOW)
        self.src.execute('DELETE FROM squad_snapshots')
        self.assertEqual(self.seals.records()[0]['battles'], 2)             # 战报没了，已封存的不变
        with self.assertRaises(SealError):
            self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=NOW + 10)  # 没有战报不能再封
        self.src.execute('INSERT INTO squad_snapshots VALUES(?,?)', ('7', json.dumps(battle_data('7', iso(2026, 11, 20, 20, 0)))))
        self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=NOW + 20)
        self.assertEqual((self.seals.records()[0]['battles'], self.seals.records()[0]['sealed_at']), (1, NOW + 20))

    def test_unseal_hides_record(self):
        self.seals.seal('mass', 'm1', 'a', self.src, self.document, now=NOW)
        self.seals.unseal('mass:m1')
        self.assertEqual(self.seals.records(), [])
        with self.assertRaises(SealError):
            self.seals.unseal('mass:m1')

    def test_load_battles_is_cached_until_the_snapshot_table_changes(self):
        import mass_seal
        first = mass_seal.load_battles(self.src)
        self.assertIs(mass_seal.load_battles(self.src), first)                         # 没变：直接用上次的解析结果
        row = self.src.execute('SELECT battle,data FROM squad_snapshots LIMIT 1').fetchone()
        with self.src:
            self.src.execute('INSERT OR REPLACE INTO squad_snapshots VALUES(?,?)', row)  # 同一场战报被重新保存：rowid 变了，必须重新解析
        self.assertIsNot(mass_seal.load_battles(self.src), first)
        self.assertEqual([b['id'] for b in mass_seal.load_battles(self.src)], [b['id'] for b in first])

    def test_today_can_be_sealed_as_soon_as_battles_exist(self):
        now = datetime(2026, 11, 20, 23, 0, tzinfo=BJ).timestamp()      # 20 日晚 23 点：这一天还没结束
        result = self.seals.seal('day', '2026-11-20', 'a', self.src, self.document, now=now)
        self.assertGreaterEqual(result['battles'], 1)
        self.assertLessEqual(self.seals.records()[0]['end'], now + 1)
        with self.assertRaises(SealError):                              # 还没开始的日子仍然不行
            self.seals.seal('day', '2026-11-22', 'a', self.src, self.document, now=now)

    def test_rules_future_empty_and_custom_end(self):
        with self.assertRaises(SealError):
            self.seals.seal('day', '2026-11-21', 'a', self.src, self.document, now=NOW)          # 当天还没结束（现在是 21 日早上 8 点）
        with self.assertRaises(SealError):
            self.seals.seal('day', '2026-11-18', 'a', self.src, self.document, now=NOW)          # 没有战报
        with self.assertRaises(SealError):
            self.seals.seal('mass', 'nope', 'a', self.src, self.document, now=NOW)
        with self.assertRaises(SealError):
            self.seals.seal('week', 'x', 'a', self.src, self.document, now=NOW)
        with self.assertRaises(SealError):
            self.seals.seal('mass', 'm1', 'a', self.src, self.document, end='2026-11-20T20:00', now=NOW)
        wide = self.seals.seal('mass', 'm2', 'a', self.src, self.document, end='2026-11-20T23:00', now=NOW)
        self.assertEqual(wide['battles'], 1)


class AdminHook(unittest.TestCase):
    def test_admin_seals_through_mass_admin_and_audits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'trial.sqlite3'
            seed = TrialShared(path)
            cfg = {'teams': [{'id': 'one', 'slots': [{'equipment': 'T8_MAIN_MACE', 'role': 'tank'}] * 20}], 'special': [{'equipment': 'ROLE_LOOTER', 'role': 'looter'}]}
            state = {'massConfig': cfg, 'rowEdits': {'one:%d' % i: '' for i in range(20)} | {'special:0': ''}}
            seed.bootstrap('c', 'desktop', {'activities': {'m1': {'id': 'm1', 'name': 'Sat', 'start': '2026-11-20T20:30', 'end': '2026-11-20T22:00', 'state': state}}, 'templates': {}, 'defaultActivityId': 'm1', 'ledger': []})
            seed.close()
            admin = MassAdmin(path)
            src = source_db(battle_data('1', iso(2026, 11, 20, 20, 40)))
            old = time.time
            try:
                overview = admin.seal_overview(src)
                self.assertEqual({c['kind'] for c in overview['candidates']}, {'day'})
                result = admin.seal_record('day', '2026-11-20', src, 'KOOK:9', now=NOW)
                self.assertEqual(result['guild_players'], 3)
                with self.assertRaises(MassError):
                    admin.seal_record('mass', 'm1', src, 'KOOK:9', now=NOW)
                admin.unseal_record('day:2026-11-20', 'KOOK:9')
                self.assertEqual(admin._seals().records(), [])
                audit = path.with_suffix('.mass-audit.jsonl').read_text(encoding='utf-8')
                self.assertIn('seal-record', audit)
                self.assertIn('unseal-record', audit)
            finally:
                time.time = old
                admin.close()


if __name__ == '__main__':
    unittest.main()
