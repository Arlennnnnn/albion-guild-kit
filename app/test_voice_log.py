import sqlite3
import unittest
from datetime import datetime

from voice_log import BJ, VoiceError, VoiceLog

SAT = datetime(2026, 11, 14, 20, 30, tzinfo=BJ).timestamp()


def snap(*people, available=True, error=''):
    return {'available': available, 'error': error,
            'users': [dict(kook_id=p[0], name=p[1], member=p[2] if len(p) > 2 else p[1], channel=p[3] if len(p) > 3 else 'CTA', channel_id=p[4] if len(p) > 4 else 'c1') for p in people]}


class VoiceLogTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.v = VoiceLog(self.db)

    def session(self, minutes=60):
        return self.v.create_session('周六 CTA', SAT, SAT + minutes * 60)['id']

    def run_ticks(self, sid, plan, step=60):
        """plan：{第几分钟: 快照}；其余分钟沿用空快照。"""
        for i in range(0, 61):
            self.v.tick(plan.get(i, snap()), SAT + i * step)

    def test_settings_validation_and_defaults(self):
        self.assertEqual(self.v.settings()['threshold_pct'], 80)
        saved = self.v.save_settings({'threshold_pct': 70, 'recurring': [{'name': '周六 CTA', 'weekday': 5, 'start': '20:30', 'minutes': 120}]})
        self.assertEqual((saved['threshold_pct'], saved['recurring'][0]['weekday']), (70, 5))
        self.assertEqual(self.v.settings()['threshold_pct'], 70)
        for bad in ({'interval': 5}, {'threshold_pct': 5}, {'recurring': [{'weekday': 9, 'start': '20:30', 'minutes': 60}]},
                    {'recurring': [{'weekday': 1, 'start': '25:00', 'minutes': 60}]}, {'mass_minutes': 'abc'}):
            with self.assertRaises(VoiceError):
                self.v.save_settings(bad)

    def test_session_validation_and_duplicates(self):
        with self.assertRaises(VoiceError):
            self.v.create_session('', SAT, SAT + 60)
        with self.assertRaises(VoiceError):
            self.v.create_session('x', SAT, SAT - 1)
        with self.assertRaises(VoiceError):
            self.v.create_session('x', SAT, SAT + 13 * 3600)
        self.session()
        with self.assertRaises(VoiceError):
            self.session()                                                    # 同一开始时间的手动时段已存在

    def test_stays_durations_rejoin_late_and_threshold(self):
        sid = self.session(60)
        plan = {}
        for i in range(0, 61):
            people = [('a', 'Alice')]                                        # Alice 全程
            if 10 <= i < 30:
                people.append(('b', 'Bob'))                                  # Bob 只在 10~30 分钟
            if i < 5 or 15 <= i < 60:
                people.append(('c', 'Cara'))                                 # Cara 中间掉线 10 分钟又回来
            if i >= 20:
                people.append(('g', 'Guest', ''))                            # 非名册访客
            plan[i] = snap(*people)
        self.run_ticks(sid, plan)
        d = self.v.detail(sid, now=SAT + 4000)
        by = {m['name']: m for m in d['members']}
        self.assertEqual(by['Alice']['minutes'], 60.0)
        self.assertTrue(by['Alice']['qualified'])
        self.assertFalse(by['Bob']['qualified'])                              # 20 分钟 < 80%
        self.assertEqual(by['Bob']['minutes'], 20.0)
        self.assertEqual(by['Cara']['rejoins'], 1)                            # 掉线后重连一次
        self.assertTrue(by['Cara']['qualified'] or by['Cara']['minutes'] >= 50)
        self.assertEqual(by['Bob']['late_min'], 10)                           # 10 分钟后才进来 → 迟到 10 分钟
        self.assertEqual(by['Bob']['early_min'], 30)                          # 30 分钟就走了 → 早退 30 分钟
        self.assertEqual(d['guests'], ['Guest'])
        self.assertEqual(d['summary']['peak'], 4)
        self.assertEqual(d['summary']['participants'], 4)

    def test_unavailable_snapshot_is_a_gap_not_an_empty_room(self):
        sid = self.session(10)
        self.v.tick(snap(('a', 'Alice')), SAT)
        self.v.tick(snap(available=False, error='Timeout'), SAT + 60)
        self.v.tick(snap(('a', 'Alice')), SAT + 120)
        d = self.v.detail(sid, now=SAT + 3000)
        self.assertEqual(d['summary']['gaps'], 1)
        self.assertEqual(d['summary']['peak'], 1)
        self.assertEqual(d['members'][0]['rejoins'], 0)                       # 一次读取失败不算掉线（容忍 2.5 个间隔）

    def test_interval_and_session_window_are_respected(self):
        sid = self.session(10)
        self.assertEqual(self.v.tick(snap(('a', 'A')), SAT - 5), 0)           # 时段还没开始
        self.assertEqual(self.v.tick(snap(('a', 'A')), SAT), 1)
        self.assertEqual(self.v.tick(snap(('a', 'A')), SAT + 20), 0)          # 没到下一次采样
        self.assertEqual(self.v.tick(snap(('a', 'A')), SAT + 60), 1)
        self.assertEqual(self.v.tick(snap(('a', 'A')), SAT + 11 * 60), 0)     # 已结束
        self.v.save_settings({'channels': ['c2']})
        self.assertEqual(self.v.tick(snap(('a', 'A', 'A', 'CTA', 'c1')), SAT + 120), 1)
        self.assertEqual(self.v.timeline(self.v.session(sid))[-1]['total'], 0)  # 只统计选中的频道

    def test_auto_sessions_from_recurring_rule_and_mass(self):
        self.v.save_settings({'recurring': [{'name': '周六 CTA', 'weekday': 5, 'start': '20:30', 'minutes': 120}]})
        created = self.v.ensure_sessions(now=SAT - 3600)
        self.assertEqual([c['name'] for c in created], ['周六 CTA'])
        self.assertEqual(created[0]['end'] - created[0]['start'], 7200)
        self.assertEqual(self.v.ensure_sessions(now=SAT - 3500), [])          # 不重复创建
        self.v.save_settings({'recurring': [], 'mass_pre_min': 15, 'mass_minutes': 150})
        made = self.v.ensure_sessions(now=SAT + 86400 * 7 - 3600, masses=[{'id': 'm1', 'name': 'Saturday ZvZ', 'start': '2026-11-21T20:30'}])
        self.assertEqual(made[0]['id'], 'mass:m1')
        self.assertEqual(made[0]['start'], SAT + 86400 * 7 - 15 * 60)           # 开组前 15 分钟开始记
        self.v.save_settings({'auto_mass': False})
        self.assertEqual(self.v.ensure_sessions(now=SAT + 86400 * 7 - 3600, masses=[{'id': 'm2', 'start': '2026-11-21T21:00'}]), [])

    def test_gap_report_against_signups_and_battle(self):
        sid = self.session(60)
        self.run_ticks(sid, {i: snap(('a', 'Alice'), ('b', 'Bob'), ('w', 'Walker')) for i in range(61)})
        signups = {'alice': dict(name='Alice', team='1'), 'bob': dict(name='Bob', team='1'), 'cara': dict(name='Cara', team='2'), 'dan': dict(name='Dan', team='2')}
        d = self.v.detail(sid, signups=signups, battle={'alice', 'walker', 'eve'}, now=SAT + 4000)
        g = d['gaps']
        self.assertEqual(sorted(x['name'] for x in g['signed_absent']), ['Cara', 'Dan'])    # 报名了没来
        self.assertEqual([x['name'] for x in g['walk_in']], ['Walker'])                     # 没报名却在场
        self.assertEqual([x['name'] for x in g['no_battle']], ['Bob'])                      # 语音达标但战报没出勤
        self.assertEqual(g['battle_no_voice'], ['eve'])                                     # 战报有出勤但没进语音
        self.assertIsNone(self.v.detail(sid, now=SAT + 4000)['gaps'])                       # 没传报名/战报就不做对比

    def test_member_history_export_stop_and_delete(self):
        sid = self.session(60)
        self.run_ticks(sid, {i: snap(('a', 'Alice')) for i in range(61)})
        h = self.v.member_history(now=SAT + 7200)
        self.assertEqual((h['total_sessions'], h['rows'][0]['name'], h['rows'][0]['rate']), (1, 'Alice', 100))
        csv_text = self.v.export_csv(sid, now=SAT + 7200)
        self.assertIn('Alice', csv_text)
        self.assertTrue(csv_text.startswith('﻿'))
        live = self.v.create_session('临时', SAT + 9000, SAT + 12000)['id']
        self.assertEqual(self.v.stop(live, now=SAT + 10000)['end'], SAT + 10000)
        with self.assertRaises(VoiceError):
            self.v.stop(sid, now=SAT + 7200)                                  # 已结束的不能再“结束”
        self.v.delete(sid)
        self.assertEqual([s['id'] for s in self.v.sessions()], [live])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM voice_stays').fetchone()[0], 0)


if __name__ == '__main__':
    unittest.main()
