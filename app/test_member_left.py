"""手动标记离会：同步名册不会把人改回在会，账目保留，可恢复。"""
import sqlite3
import unittest

from admin_store import AdminStore

ROSTER = [{'Id': 'a', 'Name': 'Alpha'}, {'Id': 'b', 'Name': 'Beta'}]


class MemberLeftTests(unittest.TestCase):
    def setUp(self):
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.store.import_members(ROSTER)
        self.store.entry('a', 'coin', 500, '活动', '管理员', 'k1')

    def row(self, member='a'):
        return next(m for m in self.store.roster() if m['id'] == member)

    def test_mark_survives_sync_keeps_balance_and_can_be_restored(self):
        heard = []
        self.store.listeners.append(lambda: heard.append(1))
        self.assertEqual(self.store.mark_left('a', True, '管理员'), 'Alpha')
        self.assertEqual((self.row()['active'], self.row()['manual_left'], self.row()['balances']['coin']), (False, True, 500))
        self.store.import_members(ROSTER)
        self.assertFalse(self.row()['active'])
        self.assertTrue(self.row('b')['active'])
        self.store.mark_left('a', False, '管理员')
        self.assertEqual((self.row()['active'], self.row()['manual_left']), (True, False))
        self.store.import_members(ROSTER)
        self.assertTrue(self.row()['active'])
        self.assertEqual(len(heard), 4)

    def test_rules(self):
        self.store.import_members(ROSTER[:1])      # Beta 正常退会
        for args in (('b', True, '管理员'), ('b', False, '管理员'), ('zz', True, '管理员'), ('a', True, ' ')):
            with self.assertRaises(ValueError, msg=str(args)):
                self.store.mark_left(*args)
        self.assertEqual(self.store.manual_left(), set())


if __name__ == '__main__':
    unittest.main()
