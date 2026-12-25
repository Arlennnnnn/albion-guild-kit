import unittest
from albion import Albion
from repair_boxes import ROOM_SIZE, SEED, norm, room_names, similarity


def small_layout(rooms=2):
    return {r: ['%s%02d' % (r, i) for i in range(1, ROOM_SIZE + 1)] for r in 'AB'[:rooms]}


class RepairBoxTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def admin(msg):
            return False

        async def send(req):
            return {}
        self.e = Albion(None, admin, ':memory:', send=send)
        self.db = self.e.db
        self.boxes = self.e.boxes

    async def asyncTearDown(self):
        await self.e.close()

    def join(self, *names):
        self.e.accounts.import_members([{'Id': 'id-' + n, 'Name': n} for n in names])

    def register(self, *names):
        """模拟成员在机器人网站注册（激活账号）：之后补装箱才会给新成员分箱。"""
        self.db.execute('CREATE TABLE IF NOT EXISTS member_accounts (member TEXT PRIMARY KEY,kook TEXT NOT NULL,salt TEXT NOT NULL,password TEXT NOT NULL,updated REAL NOT NULL)')
        for n in names:
            self.db.execute("INSERT OR REPLACE INTO member_accounts VALUES(?,?,?,?,?)", ('id-' + n, '1', 's', 'p', 0))
        self.db.commit()
        self.boxes.reconcile()

    # ---- 近似匹配 ----
    def test_norm_similarity_and_room_names(self):
        self.assertEqual(norm('  Ａｌｉｃｅ_１ '), 'alice1')
        self.assertEqual(similarity('Silverleaf', 'silverleaf'), 1.0)
        self.assertGreater(similarity('silverlef', 'Silverleaf'), 0.85)      # 少打一个字母
        self.assertLess(similarity('abc', 'xyz'), 0.5)
        self.assertEqual(room_names(28)[:2] + room_names(28)[-2:], ['A', 'B', 'AA', 'AB'])
        self.assertEqual(len(SEED), 1)
        self.assertTrue(all(len(v) == ROOM_SIZE for v in SEED.values()))

    def test_resolve_accepts_typos_only_when_unique(self):
        self.join('Silverleaf', 'Ianternfox', 'moon666', 'moon667')
        self.assertEqual(self.boxes.resolve('silverleaf')['name'], 'Silverleaf')       # 大小写
        self.assertEqual(self.boxes.resolve('lanternfox')['name'], 'Ianternfox')     # 小写 L 误当大写 I
        self.assertEqual(self.boxes.resolve('silverlef')['name'], 'Silverleaf')        # 少打一个字
        self.assertIsNone(self.boxes.resolve('moon66'))                            # 同样像两个人，不自动选
        self.assertEqual({c['name'] for c in self.boxes.candidates('moon66')}, {'moon666', 'moon667'})
        self.assertIsNone(self.boxes.resolve('完全不像'))

    # ---- 导入位图 ----
    def test_seed_places_matches_keeps_unmatched_and_notes_second_names(self):
        names = ['A%02d' % i for i in range(1, ROOM_SIZE + 1)] + ['B%02d' % i for i in range(1, ROOM_SIZE + 1) if i not in (3, 5)]
        self.join(*names, 'Extra', 'Newcomer')
        layout = small_layout()
        layout['A'][1] = 'a02 / Extra'      # 一格两个名字
        layout['B'][2] = 'Typo?name'          # 名册里没有
        layout['B'][4] = 'Gone'               # 名册里有、但已经退会
        self.db.execute("INSERT INTO roster(id,name,active) VALUES('id-Gone','Gone',0)")
        self.db.commit()
        result = self.boxes.seed(layout)
        self.assertTrue(result['seeded'])
        view = self.boxes.view()
        cells = {r['room']: {c['slot']: c for c in r['cells']} for r in view['rooms']}
        self.assertEqual(cells['A'][2]['name'], 'A02')                         # 第一个名字放进格子
        self.assertEqual(cells['B'][3]['state'], 'unmatched')                  # 匹配不上：保留原文字，不清空
        self.assertEqual(cells['B'][3]['label'], 'Typo?name')
        self.assertEqual(cells['B'][5]['state'], 'empty')                      # 退会的人：箱子清空
        self.assertTrue(any('Gone' in n['text'] and '退会' in n['text'] for n in view['notes']))
        self.assertTrue(any('Extra' in n['text'] for n in view['notes']))
        self.assertTrue(any('Typo?name' in n['text'] for n in view['notes']))
        unboxed = {m['name'] for m in view['unboxed']}
        self.assertEqual(unboxed, {'Extra', 'Newcomer'})                       # 导入时已在会但没有箱子：只列出来，不自动塞
        self.assertEqual(self.boxes.box_map()['id-A01'], 'A1')
        self.assertEqual(self.boxes.seed(layout), {'seeded': False})           # 已经有箱子就不重复导入

    # ---- 手动编辑 ----
    def test_set_text_candidates_move_and_clear(self):
        self.join('Alpha', 'Alphb', 'Beta')
        self.boxes.seed({'A': ['Alpha', 'Beta'] + [''] * 12})
        answer = self.boxes.set_text('A', 3, 'alph')
        self.assertFalse(answer['ok'])                                         # 像两个人：返回候选让管理员选
        self.assertEqual({c['name'] for c in answer['candidates']}, {'Alpha', 'Alphb'})
        self.assertTrue(self.boxes.set_text('A', 3, 'alphb')['ok'])
        with self.assertRaises(ValueError):
            self.boxes.set_member('A', 4, 'id-Beta')                           # Beta 已经在 A2
        moved = self.boxes.set_member('A', 4, 'id-Beta', force=True)
        self.assertEqual(moved['moved_from'], 'A2')
        self.assertEqual(self.boxes.label_for('id-Beta'), 'A4')
        self.assertEqual(self.boxes.view()['rooms'][0]['cells'][1]['state'], 'empty')   # 旧箱子被清空
        self.boxes.set_text('A', 4, '')                                        # 清空输入框 = 清空箱子
        self.assertEqual(self.boxes.label_for('id-Beta'), '')
        with self.assertRaises(ValueError):
            self.boxes.set_member('Z', 1, 'id-Beta')
        with self.assertRaises(ValueError):
            self.boxes.set_member('A', 1, 'nobody')

    # ---- 自动分配 ----
    def test_leaver_frees_box_and_newcomer_gets_a_box_only_after_registering(self):
        self.join('M1', 'M2', 'M3')
        self.boxes.seed({'A': ['M1', 'M2', 'M3'] + [''] * 11})
        self.e.accounts.import_members([{'Id': 'id-M1', 'Name': 'M1'}, {'Id': 'id-M3', 'Name': 'M3'}])      # M2 退会
        self.assertEqual(self.boxes.label_for('id-M2'), '')
        self.assertEqual(self.boxes.view()['rooms'][0]['cells'][1]['state'], 'empty')
        self.e.accounts.import_members([{'Id': 'id-M1', 'Name': 'M1'}, {'Id': 'id-M3', 'Name': 'M3'}, {'Id': 'id-N1', 'Name': 'N1'}])
        self.assertEqual(self.boxes.label_for('id-N1'), '')                    # 入会了但还没注册机器人网站：先不分箱
        self.register('N1')
        self.assertEqual(self.boxes.label_for('id-N1'), 'A2')                  # 注册之后补进最靠前的空箱子
        self.e.accounts.import_members([{'Id': 'id-M1', 'Name': 'M1'}, {'Id': 'id-M3', 'Name': 'M3'}, {'Id': 'id-N1', 'Name': 'N1'}, {'Id': 'id-N2', 'Name': 'N2'}])
        self.assertEqual(self.boxes.label_for('id-N2'), '')
        self.register('N2')
        self.assertEqual(self.boxes.label_for('id-N2'), 'A4')

    def test_box_log_records_auto_and_manual_changes(self):
        self.join('M1', 'M2', 'M3')
        self.boxes.seed({'A': ['M1', 'M2', 'M3'] + [''] * 11})
        self.e.accounts.import_members([{'Id': 'id-M1', 'Name': 'M1'}, {'Id': 'id-M3', 'Name': 'M3'}])      # M2 退会
        self.e.accounts.import_members([{'Id': 'id-M1', 'Name': 'M1'}, {'Id': 'id-M3', 'Name': 'M3'}, {'Id': 'id-N1', 'Name': 'N1'}])
        self.register('N1')      # 自动分到 A2
        self.boxes.set_member('A', 5, 'id-M1', True, '小明')      # 手动把 M1 从 A1 搬到 A5
        self.boxes.set_text('A', 5, '', '小明')      # 清空 A5
        log = self.boxes.log()
        by_action = {r['action']: r for r in log}
        self.assertEqual((by_action['seed']['operator']), '管理员')
        self.assertEqual((by_action['auto_free']['box'], by_action['auto_free']['name']), ('A2', 'M2'))
        self.assertEqual((by_action['auto_assign']['box'], by_action['auto_assign']['name'], by_action['auto_assign']['operator']), ('A2', 'N1', '自动'))
        self.assertEqual((by_action['move']['box'], by_action['move']['detail'], by_action['move']['operator']), ('A5', '从 A1 搬来', '小明'))
        self.assertEqual((by_action['clear']['box'], by_action['clear']['name']), ('A5', 'M1'))
        self.assertEqual([r['action'] for r in log][:2], ['clear', 'move'])      # 新的在前
        self.assertEqual(self.boxes.view()['log'][0]['action'], 'clear')
        before = len(self.boxes.log())
        self.boxes.reconcile()      # 没有变化不重复记
        self.assertEqual(len(self.boxes.log()), before)

    def test_new_room_only_when_every_box_is_used_and_rejoiner_counts_as_new(self):
        everyone = ['P%02d' % i for i in range(1, ROOM_SIZE + 1)]
        self.join(*everyone)
        self.boxes.seed({'A': everyone})
        self.assertEqual(len(self.boxes.view()['rooms']), 1)
        self.join(*everyone, 'Late1')
        self.register('Late1')
        self.assertEqual(self.boxes.label_for('id-Late1'), 'B1')               # 14 个箱子都满了才开新房间
        self.assertEqual(len(self.boxes.view()['rooms']), 2)
        self.join(*everyone, 'Late1', 'Late2')
        self.register('Late2')
        self.assertEqual(self.boxes.label_for('id-Late2'), 'B2')               # 不会再开 C 房间
        self.register('P01')                                                   # P01 早就有机器人网站账号
        self.join(*everyone[1:], 'Late1', 'Late2')                             # P01 退会
        self.assertEqual(self.boxes.label_for('id-P01'), '')
        self.join(*everyone, 'Late1', 'Late2')                                 # P01 又回来：算新成员，已有账号，拿最靠前的空箱子
        self.assertEqual(self.boxes.label_for('id-P01'), 'A1')

    def test_unmatched_label_cells_are_not_considered_empty_and_unseeded_reconcile_does_nothing(self):
        self.join('X1')
        self.assertIn('skipped', self.boxes.reconcile())                       # 没导入位图时不乱分
        self.boxes.seed({'A': ['unknown-name'] + [''] * 13})
        self.join('X1', 'X2')
        self.register('X2')
        self.assertEqual(self.boxes.label_for('id-X2'), 'A2')                  # A1 被“未匹配”的名字占着，不能当成空箱子

    def test_activation_on_the_member_site_triggers_the_assignment(self):
        self.join('M1')
        self.boxes.seed({'A': ['M1'] + [''] * 13})
        self.join('M1', 'Fresh')
        self.assertEqual(self.boxes.label_for('id-Fresh'), '')
        import inspect
        import member_portal
        self.assertIn('self.e.boxes.reconcile()', inspect.getsource(member_portal.MemberPortal.activate))      # 激活账号后立刻分箱

    def test_box_label_reaches_member_site_viewer(self):
        from types import SimpleNamespace
        from member_trial import MemberTrial
        self.join('M1')
        self.boxes.seed({'A': ['M1'] + [''] * 13})
        trial = MemberTrial(SimpleNamespace(db=self.db, e=self.e))
        self.assertEqual(trial.viewer(('id-M1', 'M1', ''))['box'], 'A1')
        self.assertEqual(trial.viewer(('someone', 'x', ''))['box'], '')


if __name__ == '__main__':
    unittest.main()
