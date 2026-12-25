"""公会经济看板的汇总：币的归类与撤销、补装估价、出勤、虹吸。"""
import json
import sqlite3
import unittest

from admin_store import AdminStore

DAY = 86400
BASE = 1795000000


class EconomyTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.store = AdminStore(self.db)
        self.store.import_members([{'Id': 'a', 'Name': 'Alice'}, {'Id': 'b', 'Name': 'Bob'}, {'Id': 'c', 'Name': 'Cara'}])
        self.store.import_members([{'Id': 'a', 'Name': 'Alice'}, {'Id': 'b', 'Name': 'Bob'}])      # Cara 退会

    def post(self, key, member, amount, created=BASE + 10, reversal=None):
        identifier = 'id-' + key
        self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?)', (identifier, member, 'coin', amount, '说明', '管理员', created, reversal, key))
        return identifier

    def amounts(self, rows):
        return {r['key']: r['amount'] for r in rows if r['amount']}

    def test_coin_is_grouped_by_purpose_and_reversals_net_against_the_original(self):
        first = self.post('claim-x-0', 'a', 7000000)
        self.post('claim-x-1', 'b', 7000000)
        self.post('random-reversal', 'a', -7000000, reversal=first)
        self.post('mass-att-1-a', 'a', 100000)
        self.post('attendance-auto:1:b', 'b', 100000)
        self.post('batch-k-0', 'c', 500000)
        self.post('credit-abc', 'b', 200000)
        self.post('gear-1', 'b', -3000000)
        self.post('11111111-manual', 'a', 900000)
        self.post('22222222-manual', 'a', -400000)
        self.post('migration-a', 'a', 5000000)
        self.post('claim-old-0', 'a', 8000000, created=BASE - DAY)      # 范围外
        report = self.store.economy(BASE, BASE + DAY, now=BASE + DAY)
        self.assertEqual(self.amounts(report['issued']), {'reward': 7000000, 'attendance': 200000, 'batch': 500000, 'auto': 200000, 'manual_in': 900000})
        self.assertEqual(self.amounts(report['spent']), {'gear': 3000000, 'manual_out': 400000})
        self.assertEqual((report['issued_total'], report['spent_total']), (8800000, 3400000))
        people = {r['member']: r for r in report['members']}
        self.assertEqual((people['a']['coin_in'], people['a']['coin_out']), (1000000, 400000))
        self.assertEqual(people['a']['balance'], 100000 + 900000 - 400000 + 5000000 + 8000000)
        self.assertFalse(people['c']['active'])
        self.assertEqual(report['held']['left'], 500000)

    def test_card_pack_spend_is_its_own_category_net_of_refunds(self):
        self.post('cardpack-batch1', 'a', -2000000)
        self.post('cardpack-batch2', 'b', -4000000)
        self.post('cardpack-refund-kings-b-abc123', 'b', 2000000)      # 内测回收退款：冲减战卡抽卡，不算发出
        report = self.store.economy(BASE, BASE + DAY, now=BASE + DAY)
        self.assertEqual(self.amounts(report['spent']), {'cardpack': 4000000})
        self.assertEqual(self.amounts(report['issued']), {})
        people = {r['member']: r for r in report['members']}
        self.assertEqual((people['a']['coin_out'], people['b']['coin_out'], people['b']['coin_in']), (2000000, 2000000, 0))

    def test_gear_attendance_and_siphon(self):
        self.db.execute('CREATE TABLE gear_claims (id TEXT,member TEXT,name TEXT,data TEXT,status TEXT,created REAL)')
        for n, (member, status, data) in enumerate((('a', 'approved', {'value': 3000000, 'priced_at': 1, 'items': [{'count': 1}, {'count': 2}]}), ('a', 'done', {'items': [{}]}), ('a', 'pending', {'value': 9, 'priced_at': 1}), ('b', 'rejected', {'value': 9, 'priced_at': 1}))):
            self.db.execute('INSERT INTO gear_claims VALUES(?,?,?,?,?,?)', (str(n), member, member, json.dumps(data), status, BASE + 5))
        self.db.executescript('CREATE TABLE siphon_batches(id TEXT,state TEXT);CREATE TABLE siphon_entries(batch TEXT,member_key TEXT,at TEXT,amount INTEGER);CREATE TABLE siphon_exemptions(member_key TEXT,enabled INTEGER)')
        self.db.executemany('INSERT INTO siphon_batches VALUES(?,?)', [('on', 'active'), ('off', 'void')])
        import time
        at = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(BASE + 100))
        self.db.executemany('INSERT INTO siphon_entries VALUES(?,?,?,?)', [('on', 'alice', at, 100), ('on', 'bob', at, -500), ('off', 'bob', at, -999)])
        self.db.execute("INSERT INTO siphon_exemptions VALUES('bob',1)")
        start = time.strftime('%Y-%m-%dT%H:%M', time.gmtime(BASE + 3600 + 8 * 3600))
        activities = [
            {'start': start, 'state': {'rowEdits': {'t:0': 'alice', 't:1': 'Bob', 't:2': 'Stranger'}, 'rowTags': {'t:1': {'tag': 'no_show', 'name': 'Bob'}}, 'pool': [{'name': 'Cara', 'tag': 'walk_in'}]}},
            {'start': start, 'cancelled': True, 'state': {'rowEdits': {'t:0': 'Alice'}}},
            {'start': '2020-01-01T20:00', 'state': {'rowEdits': {'t:0': 'Alice'}}},
        ]
        battles = {'included': 4, 'members': [{'name': 'ALICE', 'attendance': 3}, {'name': 'Bob', 'attendance': 0}, {'name': 'Outsider', 'attendance': 2}]}
        report = self.store.economy(BASE, BASE + DAY, battles, activities, now=BASE + DAY)
        self.assertEqual((report['gear']['value'], report['gear']['claims'], report['gear']['pieces'], report['gear']['unpriced']), (3000000, 2, 4, 1))      # 没估过价的那条算 1 件缺价
        people = {r['member']: r for r in report['members']}
        self.assertEqual((people['a']['gear_value'], people['a']['zvz'], people['a']['mass']), (3000000, 3, 1))
        self.assertEqual(people['c']['mass'], 1)
        self.assertNotIn('b', people)
        self.assertEqual((report['mass']['sessions'], report['mass']['unknown']), (1, ['Stranger']))
        s = report['siphon']
        self.assertEqual((s['deposit'], s['withdraw'], s['net'], s['net_without_exempt']), (100, 500, -400, 100))

    def test_empty_store_returns_zeroes(self):
        report = self.store.economy(0, BASE, now=BASE)
        self.assertEqual((report['issued_total'], report['members'], report['siphon']), (0, [], None))


if __name__ == '__main__':
    unittest.main()
