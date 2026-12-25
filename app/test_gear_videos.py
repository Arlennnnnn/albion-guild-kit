import sqlite3
import time
import unittest

from gear_replace import CATEGORIES
from gear_videos import GearVideos, GRACE


class GearVideosTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE gear_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        self.v = GearVideos(self.db, CATEGORIES)

    def test_rules_default_off_and_save(self):
        self.assertFalse(any(self.v.rules().values()))
        self.assertTrue(self.v.covers('m1', 'tank', time.time()))
        s = self.v.save_rules({'tank': True, 't10': True}, 10)
        self.assertEqual((s['rules']['tank'], s['rules']['dps'], s['days']), (True, False, 10))
        with self.assertRaises(ValueError):
            self.v.save_rules({}, 0)

    def test_submit_validation(self):
        for bad in ('javascript:alert(1)', 'ftp://x/y', 'https://a.com/"x', 'https://u:p@a.com/', ''):
            with self.assertRaises(ValueError):
                self.v.submit('m1', 'A', 'tank', bad)
        with self.assertRaises(ValueError):
            self.v.submit('m1', 'A', 'nope', 'https://b23.tv/x')
        self.v.submit('m1', 'A', 'tank', 'https://b23.tv/x')
        with self.assertRaises(ValueError):
            self.v.submit('m1', 'A', 'tank', 'https://b23.tv/x')

    def test_gate_needs_approved_video_in_window(self):
        self.v.save_rules({'tank': True}, 14, nums={'newbie_days': 0, 'temp_days': 0})
        now = time.time()
        with self.assertRaises(ValueError):
            self.v.check('m1', 'tank', now)
        self.v.check('m1', 'dps', now)          # 不需要视频的位置不受影响
        vid = self.v.submit('m1', 'A', 'tank', 'https://b23.tv/x')
        self.v.check('m1', 'tank', now - GRACE + 60)      # 待审：只管提交前 48 小时内的死亡
        with self.assertRaises(ValueError):
            self.v.check('m1', 'tank', now + 3600)
        with self.assertRaises(ValueError):
            self.v.review(vid, 'approve', 'op', grade='11')
        with self.assertRaises(ValueError):
            self.v.review(vid, 'approve', '', grade='8')
        r = self.v.review(vid, 'approve', 'op', weapon='T8_2H_FLAIL', grade='8', tags='开团, 走位,开团', comment='不错')
        self.assertEqual((r['status'], r['weapon_name'], r['tags']), ('approved', '晨星', ['开团', '走位']))
        self.v.check('m1', 'tank', now)
        self.v.check('m1', 'tank', now - GRACE + 60)
        with self.assertRaises(ValueError):
            self.v.check('m1', 'tank', now - GRACE - 60)
        with self.assertRaises(ValueError):
            self.v.check('m1', 'tank', now + 15 * 86400)
        with self.assertRaises(ValueError):      # 只对本人有效
            self.v.check('m2', 'tank', now)
        view = self.v.member_view('m1')
        tank = next(p for p in view['positions'] if p['id'] == 'tank')
        self.assertTrue(tank['required'] and tank['open'])
        self.assertFalse(next(p for p in self.v.member_view('m2')['positions'] if p['id'] == 'tank')['open'])

    def test_dps_low_score_opens_fewer_days(self):
        self.v.save_rules({'dps': True, 'tank': True}, 14, nums={'newbie_days': 0, 'temp_days': 0})
        now = time.time()
        for who, cat, grade in (('lo', 'dps', '5'), ('ok', 'dps', '6'), ('tk', 'tank', '3')):
            vid = self.v.submit(who, who, cat, 'https://b23.tv/' + who)
            self.v.review(vid, 'approve', 'op', grade=grade)
        self.v.check('lo', 'dps', now + 6 * 86400)
        with self.assertRaises(ValueError):          # DPS 5 分：只开 7 天
            self.v.check('lo', 'dps', now + 8 * 86400)
        self.v.check('ok', 'dps', now + 13 * 86400)  # DPS 6 分：照常 14 天
        self.v.check('tk', 'tank', now + 13 * 86400) # 别的位置不受影响
        self.v.save_rules({'dps': True}, 14, nums={'low_score': 0})
        self.v.check('lo', 'dps', now + 13 * 86400)  # 后台设 0 = 不区分

    def test_reject_needs_reason_and_revokes(self):
        self.v.save_rules({'tank': True}, 14, nums={'newbie_days': 0, 'temp_days': 0})
        vid = self.v.submit('m1', 'A', 'tank', 'https://b23.tv/x')
        self.v.review(vid, 'approve', 'op', grade='6')
        with self.assertRaises(ValueError):
            self.v.review(vid, 'reject', 'op')
        self.v.review(vid, 'reject', 'op', comment='链接打不开')
        with self.assertRaises(ValueError):
            self.v.check('m1', 'tank', time.time())

    def test_withdraw_and_library_visibility(self):
        a = self.v.submit('m1', 'A', 'tank', 'https://b23.tv/a', note='私人备注')
        b = self.v.submit('m1', 'A', 'dps', 'https://b23.tv/b')
        c = self.v.submit('m2', 'B', 'healer', 'https://b23.tv/c')
        with self.assertRaises(ValueError):
            self.v.withdraw('m2', a)
        self.v.withdraw('m1', b)
        self.v.review(a, 'approve', 'op', weapon='T8_2H_FLAIL', grade='10', tags=['开团'])
        self.v.review(c, 'approve', 'op', grade='4')
        with self.assertRaises(ValueError):      # 已审不能撤回
            self.v.withdraw('m1', a)
        lib = self.v.library()
        self.assertEqual([r['id'] for r in lib['rows']], [a, c])        # 高分排前
        self.assertEqual([r['id'] for r in self.v.library(grade='8')['rows']], [a])     # 筛选 8 分及以上
        self.assertEqual(lib['rows'][0]['note'], '私人备注')
        self.assertEqual(self.v.library(category='healer')['total'], 1)
        self.assertEqual(self.v.library(q='开团')['total'], 1)
        self.assertEqual(self.v.library(q='%')['total'], 0)
        self.assertEqual(lib['weapons'], [dict(id='T8_2H_FLAIL', name='晨星')])
        self.assertEqual(self.v.admin_list('approved')['counts'], {'pending': 0, 'approved': 2, 'rejected': 0})


    def test_library_t10_under_dps(self):
        a = self.v.submit('m1', '甲', 'dps', 'https://www.bilibili.com/video/BV1aa411c7d1')
        b = self.v.submit('m2', '乙', 't10', 'https://www.bilibili.com/video/BV1aa411c7d2')
        c = self.v.submit('m3', '丙', 'tank', 'https://www.bilibili.com/video/BV1aa411c7d3')
        for i, w in ((a, 'T8_MAIN_DAGGER_HELL'), (b, 'T8_2H_CLAYMORE'), (c, 'T8_2H_FLAIL')):
            self.v.review(i, 'approve', '管理员', weapon=w, grade='8')
        lib = self.v.library(category='dps')
        self.assertEqual(sorted(r['id'] for r in lib['rows']), sorted([a, b]))
        self.assertEqual(sorted(w['id'] for w in lib['weapons']), ['T8_2H_CLAYMORE', 'T8_MAIN_DAGGER_HELL'])
        self.assertEqual(lib['counts'], {'dps': 2, 'tank': 1})
        self.assertEqual(lib['all'], 3)
        self.assertEqual(self.v.library(category='tank')['total'], 1)

    def test_launch_newbie_and_pending_windows(self):
        firsts = {}
        v = GearVideos(self.db, CATEGORIES, first_mass=lambda m: firsts.get(m))
        t0 = time.time() - 60 * 86400
        v.save_rules({'dps': True}, 14, now=t0)                        # 刚开始要求：所有人开放 7 天，之前的死亡也算
        v.check('old', 'dps', t0 - 3 * 86400)
        v.check('old', 'dps', t0 + 7 * 86400 - 60)
        with self.assertRaises(ValueError):
            v.check('old', 'dps', t0 + 7 * 86400 + 60)
        v.save_rules({'dps': True}, 14, now=t0 + 30 * 86400)             # 已经开着再保存，不会重新给开放期
        self.assertEqual(v.launches()['dps'], t0 + 7 * 86400)
        firsts['new'] = t0 + 20 * 86400                                   # 新人：第一次 MASS 起 7 天
        v.check('new', 'dps', t0 + 26 * 86400)
        with self.assertRaises(ValueError):
            v.check('new', 'dps', t0 + 28 * 86400)
        vid = v.submit('new', '新', 'dps', 'https://b23.tv/n')            # 审核中：先开 3 天
        made = self.db.execute('SELECT created FROM gear_videos WHERE id=?', (vid,)).fetchone()[0]
        v.check('new', 'dps', made + 2 * 86400)
        with self.assertRaises(ValueError):
            v.check('new', 'dps', made + 4 * 86400)
        until, src = v.access('new', 'dps', made + 3600)
        self.assertEqual((round(until - made), src), (3 * 86400, 'pending'))
        v.review(vid, 'approve', 'op', grade='6')                      # 通过后按 14 天
        v.check('new', 'dps', made + 13 * 86400)
        vid2 = v.submit('x', 'X', 'dps', 'https://b23.tv/x2')
        v.review(vid2, 'reject', 'op', comment='不是本人')                # 驳回立即收回
        with self.assertRaises(ValueError):
            v.check('x', 'dps', time.time())
        s = v.save_rules({'dps': True}, 14, {'newbie_days': 5, 'temp_days': 2, 'remind_hours': 24})
        self.assertEqual(s['nums'], {'newbie_days': 5, 'temp_days': 2, 'remind_hours': 24, 'per_ticket': 2, 'bomb_exempt': 1, 'low_score': 6, 'low_days': 7})
        with self.assertRaises(ValueError):
            v.save_rules({'dps': True}, 14, {'temp_days': 99})
        pos = next(p for p in v.member_view('new')['positions'] if p['id'] == 'dps')
        self.assertTrue(pos['open'] and pos['source'] == 'video')

    def test_scores_oc_tiers_and_legacy_grades(self):
        a = self.v.submit('m1', 'A', 'tank', 'https://b23.tv/a')
        self.v.review(a, 'approve', 'op', grade='9')
        self.assertEqual(self.v.library()['rows'][0]['grade_name'], '9 分')
        self.assertEqual([self.v.oc_for(g) for g in ('5', '6', '7', '8', '9', '10', '')], [0, 10, 10, 30, 50, 50, 0])
        self.v.save_rules({}, 14, oc_tiers=[[7, 20], [10, 100]])
        self.assertEqual(self.v.settings()['oc_tiers'], [[7, 20], [10, 100]])
        self.assertEqual([self.v.oc_for(g) for g in ('6', '7', '9', '10')], [0, 20, 20, 100])
        for bad in ([[0, 5]], [[11, 5]], [[6, -1]], [[6, 5], [6, 9]], 'x'):
            with self.assertRaises(ValueError):
                self.v.save_rules({}, 14, oc_tiers=bad)
        self.db.execute("UPDATE gear_videos SET grade='good' WHERE id=?", (a,))        # 之前审过的保留旧标签
        GearVideos(self.db, CATEGORIES)
        self.assertEqual(self.db.execute('SELECT grade FROM gear_videos WHERE id=?', (a,)).fetchone()[0], 'good')
        self.assertEqual(self.v.library()['rows'][0]['grade_name'], '优秀')
        c = self.v.submit('m2', 'C', 'tank', 'https://b23.tv/c')
        self.v.review(c, 'approve', 'op', grade='7')
        self.assertEqual([r['id'] for r in self.v.library()['rows']], [a, c])             # 优秀按 8 分排在 7 分前
        self.assertEqual([r['id'] for r in self.v.library(grade='8')['rows']], [a])
        self.assertEqual(self.v.oc_for('good'), 0)                                      # 旧标签不按档位发 OC
        with self.assertRaises(ValueError):
            self.v.review(c, 'approve', 'op', grade='good')                             # 新审核只能打分


    def test_member_comments(self):
        a = self.v.submit('m1', 'A', 'tank', 'https://b23.tv/a')
        with self.assertRaises(ValueError):
            self.v.add_comment(a, 'm2', 'B', '待审的不能评论')
        self.v.review(a, 'approve', 'op', grade='8')
        t = 1000.0
        rows = self.v.add_comment(a, 'm2', 'B', '  开团那下很漂亮\r\n\n\n\n学到了 ', now=t)
        self.assertEqual([(r['name'], r['text'], r['mine']) for r in rows], [('B', '开团那下很漂亮\n\n学到了', True)])
        with self.assertRaises(ValueError):
            self.v.add_comment(a, 'm2', 'B', '太快', now=t + 3)                   # 10 秒内不能连发
        for bad in ('', '   ', 'x' * 301):
            with self.assertRaises(ValueError):
                self.v.add_comment(a, 'm3', 'C', bad, now=t + 100)
        self.v.add_comment(a, 'm3', 'C', '+1', now=t + 20)
        self.assertEqual(self.v.library()['rows'][0]['comments'], 2)
        self.assertEqual([r['mine'] for r in self.v.comments(a, 'm3')], [False, True])
        cid = self.v.comments(a)[0]['id']
        with self.assertRaises(ValueError):
            self.v.delete_comment(cid, 'm3')                                      # 不能删别人的
        self.assertEqual(self.v.delete_comment(cid, 'm2'), a)
        self.assertEqual([r['text'] for r in self.v.comments(a)], ['+1'])
        self.v.delete_comment(self.v.comments(a)[0]['id'], None, '管理员')         # 后台可以删任何一条
        self.assertEqual(self.v.comments(a), [])
        self.assertEqual(self.v.admin_list('approved')['rows'][0]['comments'], 0)
        for i in range(50):
            self.db.execute("INSERT INTO gear_video_comments(id,video,member,name,text,created) VALUES(?,?,?,?,?,?)", ('X%d' % i, a, 'm4', 'D', 'x', t + i))
        with self.assertRaises(ValueError):
            self.v.add_comment(a, 'm4', 'D', '超过每天上限', now=t + 3600)


if __name__ == '__main__':
    unittest.main()
