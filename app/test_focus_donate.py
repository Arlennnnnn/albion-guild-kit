import asyncio
import base64
import sqlite3
import unittest
from datetime import datetime

from focus_donate import BJ, FocusDonate, period_start

JPEG = base64.b64encode(b'\xff\xd8\xff' + b'x' * 100).decode()


class FocusDonateTests(unittest.TestCase):
    def setUp(self):
        self.f = FocusDonate(sqlite3.connect(':memory:'))

        self.now = datetime(2026, 12, 16, 20, 0, tzinfo=BJ).timestamp()
        self.n = 0

    def shot(self, member='1'):
        """模拟已上传的截图：直接写一条上传记录。"""
        self.n += 1
        url = f'https://img.kookapp.cn/focus/{self.n}.jpg'
        self.f.db.execute('INSERT INTO focus_uploads (url,member,sha,created,donation) VALUES (?,?,?,?,NULL)', (url, member, f'sha{self.n}', self.now))
        return url

    def add(self, member, name, focus, item='剑', qty=1, now=None, level=9):
        return self.f.submit(member, name, focus, item, qty, [self.shot(member)], level, now=now or self.now)

    def test_period_start_is_monday_and_first_of_month_beijing(self):
        self.assertEqual(datetime.fromtimestamp(period_start('week', self.now), BJ), datetime(2026, 12, 14, tzinfo=BJ))
        self.assertEqual(datetime.fromtimestamp(period_start('month', self.now), BJ), datetime(2026, 12, 1, tzinfo=BJ))
        self.assertEqual(period_start('all', self.now), 0)

    def test_submit_validates(self):
        for focus, item, qty in ((0, '剑', 1), ('abc', '剑', 1), (300000, '剑', 1), (100, '', 1), (100, '剑', 0), (100, 'x' * 41, 1)):
            with self.assertRaises(ValueError):
                self.f.submit('1', 'A', focus, item, qty, [self.shot()], 9, now=self.now)
        for level in (None, 7, 12, 'x', '8.1'):
            with self.assertRaises(ValueError):
                self.f.submit('1', 'A', 100, '剑', 1, [self.shot()], level, now=self.now)
        r = self.f.submit('1', 'A', '12,000', '  阔刃   大剑 ', '3', [self.shot()], 'T10', '2H_CLAYMORE', now=self.now)
        self.assertEqual((r['focus'], r['item'], r['qty'], r['tier'], r['ench'], r['level'], r['item_id']), (12000, '阔刃 大剑', 3, 8, 2, 10, '2H_CLAYMORE'))
        self.assertEqual(self.f.submit('1', 'A', 1, '剑', 1, [self.shot()], 11, now=self.now)['ench'], 3)

    def test_images_required_owned_and_used_once(self):
        with self.assertRaises(ValueError):
            self.f.submit('1', 'A', 100, '剑', 1, [], 9, now=self.now)        # 没截图
        with self.assertRaises(ValueError):
            self.f.submit('1', 'A', 100, '剑', 1, [self.shot('2')], 9, now=self.now)      # 别人传的
        with self.assertRaises(ValueError):
            self.f.submit('1', 'A', 100, '剑', 1, ['https://img.kookapp.cn/none.jpg'], 9, now=self.now)
        with self.assertRaises(ValueError):
            self.f.submit('1', 'A', 100, '剑', 1, [self.shot() for _ in range(4)], 9, now=self.now)
        u = self.shot()
        r = self.f.submit('1', 'A', 100, '剑', 1, [u], 9, now=self.now)
        with self.assertRaises(ValueError):
            self.f.submit('1', 'A', 100, '剑', 1, [u], 9, now=self.now)        # 同一张不能登记两次
        self.f.delete('1', r['id'], now=self.now)
        self.f.submit('1', 'A', 100, '剑', 1, [u], 9, now=self.now)            # 删掉后可以重新用
        self.assertEqual(self.f.view('1', now=self.now)['recent'][0]['images'], [u])

    def test_upload_keeps_own_copy_and_rejects_reused_screenshot(self):
        async def send(_req):
            raise AssertionError('不应再传 KOOK 图床')
        url = asyncio.run(self.f.upload('1', 'data:image/jpeg;base64,' + JPEG, send))
        self.assertTrue(url.startswith('local:'))
        self.assertEqual(asyncio.run(self.f.upload('1', JPEG, send)), url)      # 还没登记，复用
        self.assertEqual(self.f.image(url), ('image/jpeg', base64.b64decode(JPEG)))   # 后台：任何一张都能看
        self.assertEqual(self.f.image(url, '1')[0], 'image/jpeg')              # 成员：自己的能看
        self.assertIsNone(self.f.image(url, '2'))                               # 别人的不能看
        self.assertIsNone(self.f.image('https://img.kookapp.cn/old.jpg'))       # 老 KOOK 地址没有存底
        self.f.submit('1', 'A', 100, '剑', 1, [url], 9, now=self.now)
        with self.assertRaises(ValueError):
            asyncio.run(self.f.upload('2', JPEG, send))                          # 已登记过
        with self.assertRaises(ValueError):
            asyncio.run(self.f.upload('1', base64.b64encode(b'GIF89a').decode(), send))

    def test_board_periods_and_latest_name(self):
        last_week = self.now - 5 * 86400       # 上周五
        last_month = self.now - 20 * 86400     # 11 月
        self.add('1', 'Alice', 5000, now=last_month)
        self.add('1', 'Alice2', 1000)
        self.add('2', 'Bob', 3000, '弓', 2, now=last_week)
        self.add('2', 'Bob', 500, '弓', 1)
        week, t = self.f.board('week', now=self.now)
        self.assertEqual([(r['name'], r['focus']) for r in week], [('Alice2', 1000), ('Bob', 500)])
        self.assertEqual(t, dict(focus=1500, qty=2, people=2))
        month, _ = self.f.board('month', now=self.now)
        self.assertEqual([(r['name'], r['focus']) for r in month], [('Bob', 3500), ('Alice2', 1000)])
        alltime, _ = self.f.board('all', now=self.now)
        self.assertEqual([(r['name'], r['focus'], r['count']) for r in alltime], [('Alice2', 6000, 2), ('Bob', 3500, 2)])

    def test_delete_own_within_24h_only(self):
        old = self.add('1', 'A', 100, now=self.now - 2 * 86400)
        new = self.add('1', 'A', 200)
        with self.assertRaises(ValueError):
            self.f.delete('2', new['id'], now=self.now)      # 别人的
        with self.assertRaises(ValueError):
            self.f.delete('1', old['id'], now=self.now)      # 超过 24 小时
        self.f.delete('1', new['id'], now=self.now)
        with self.assertRaises(ValueError):
            self.f.delete('1', new['id'], now=self.now)      # 已删
        v = self.f.view('1', 'all', now=self.now)
        self.assertEqual(v['totals']['all']['focus'], 100)
        self.assertEqual([(r['focus'], r['can_delete'], r['level']) for r in v['recent']], [(100, False, 9)])

    def test_view_marks_me_and_rank(self):
        self.add('1', 'A', 100)
        self.add('2', 'B', 900, '弓')
        v = self.f.view('1', 'week', now=self.now)
        self.assertEqual(v['my_rank'], 2)
        self.assertEqual([(r['name'], r['me']) for r in v['board']], [('B', False), ('A', True)])
        self.assertNotIn('member', v['board'][0])
        self.assertEqual(v['items'], ['剑'])

    def test_admin_list_and_void(self):
        a = self.add('1', 'Alpha', 300, '迷雾行者外套', 5)
        b = self.add('2', 'Beta', 900, '弓')
        c = self.add('1', 'Alpha', 50)
        self.f.delete('1', c['id'], now=self.now)                       # 成员自己删
        d = self.f.admin_list()
        self.assertEqual({r['id']: r['state'] for r in d['rows']}, {a['id']: 'active', b['id']: 'active', c['id']: 'deleted'})
        self.assertTrue(all(r['images'] for r in d['rows']))
        self.assertEqual(d['summary']['count'], 2)
        self.assertEqual([r['name'] for r in self.f.admin_list(q='迷雾')['rows']], ['Alpha'])
        for bad in (('', '重复'), ('管理员', '')):
            with self.assertRaises(ValueError):
                self.f.void(b['id'], *bad)
        self.f.void(b['id'], '管理员', '截图对不上', now=self.now)
        with self.assertRaises(ValueError):
            self.f.void(b['id'], '管理员', '再来一次')               # 已作废
        with self.assertRaises(ValueError):
            self.f.void(c['id'], '管理员', '成员已删的')             # 不在排行里
        v = self.f.view('2', 'all', now=self.now)
        self.assertEqual([r['name'] for r in v['board']], ['Alpha'])   # 作废的不计入排行
        self.assertEqual(v['recent'], [])                              # 成员自己的记录里也没了
        voided = self.f.admin_list('void')['rows']
        self.assertEqual([(r['id'], r['void_by'], r['void_note']) for r in voided], [(b['id'], '管理员', '截图对不上')])
        self.assertEqual([r['id'] for r in self.f.admin_list('active')['rows']], [a['id']])
        with self.assertRaises(ValueError):                            # 作废的截图不能再拿来重报
            self.f.submit('2', 'Beta', 900, '弓', 1, b['images'], 9, now=self.now)

    def test_old_table_gets_new_columns(self):
        db = sqlite3.connect(':memory:')
        db.execute('CREATE TABLE focus_donations (id INTEGER PRIMARY KEY AUTOINCREMENT,member TEXT NOT NULL,name TEXT NOT NULL,focus INTEGER NOT NULL,item TEXT NOT NULL,qty INTEGER NOT NULL,created REAL NOT NULL,deleted REAL)')
        db.execute("INSERT INTO focus_donations (member,name,focus,item,qty,created) VALUES ('1','A',100,'剑',1,?)", (self.now,))
        f = FocusDonate(db)
        r = f.view('1', 'all', now=self.now)['recent'][0]
        self.assertEqual((r['images'], r['tier'], r['ench']), ([], None, None))


if __name__ == '__main__':
    unittest.main()
