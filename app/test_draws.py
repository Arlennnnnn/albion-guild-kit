"""网站抽奖：发起、参加、退出、开奖、入账、实物发放。"""
import os
import sqlite3
import tempfile
import threading
import unittest

from admin_store import AdminStore
from draws import Draws, M

PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
T = 1_800_000_000.0


def fill(store, count=6):
    store.import_members([{'Id': 'm%d' % i, 'Name': 'P%d' % i} for i in range(count)])


class DrawTests(unittest.TestCase):
    def setUp(self):
        self.store = AdminStore(sqlite3.connect(':memory:'))
        self.db = self.store.db
        fill(self.store)
        self.d = Draws(self.store)

    def make(self, prizes=None, **over):
        data = dict(title='周末抽奖', note='', ends=T + 600, request='req-%08d' % self.db.execute('SELECT COUNT(*) FROM draws').fetchone()[0], prizes=prizes if prizes is not None else [dict(kind='coin', amount=2 * M, count=2), dict(kind='item', name='8.3 大剑', count=1)])
        data.update(over)
        return self.d.create(data, '管理员', T)

    def coins(self):
        return self.db.execute("SELECT member,amount FROM journal WHERE kind='coin'").fetchall()

    def test_bad_input_refused(self):
        coin = dict(kind='coin', amount=M, count=1)
        for over in (dict(title=''), dict(title='x' * 41), dict(ends=T + 5), dict(ends=T + 61 * 86400), dict(ends='明天'), dict(request='x'), dict(prizes=[]), dict(prizes=[coin] * 7), dict(prizes=['x']),
                     dict(prizes=[dict(coin, count=0)]), dict(prizes=[dict(coin, count=True)]), dict(prizes=[dict(coin, amount=1)]), dict(prizes=[dict(coin, amount=-M)]), dict(prizes=[dict(coin, amount=1.5)]),
                     dict(prizes=[dict(kind='item', name='', count=1)]), dict(prizes=[dict(kind='item', name='剑', count=1, image='data:text/html;base64,AAAA')]), dict(prizes=[dict(coin, count=60), dict(coin, count=60)]), dict(prizes=[dict(coin, kind='x')])):
            with self.assertRaises(ValueError, msg=str(over)):
                self.make(**over)
        with self.assertRaises(ValueError):
            self.d.create(dict(title='x', ends=T + 600, request='req-aaaaaaaa', prizes=[coin]), '', T)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM draws').fetchone()[0], 0)

    def test_same_request_creates_once(self):
        self.assertEqual(self.make(request='same-request'), self.make(request='same-request'))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM draws').fetchone()[0], 1)

    def test_join_once_leave_and_rejoin(self):
        draw = self.make()
        self.d.join('m0', draw, T + 1); self.d.join('m0', draw, T + 2)
        self.assertEqual(self.d.member_state('m0', T + 3)['draws'][0]['entries'], ['P0'])
        self.d.leave('m0', draw, T + 4)
        self.assertFalse(self.d.member_state('m0', T + 5)['draws'][0]['joined'])
        self.d.join('m0', draw, T + 6)
        self.assertTrue(self.d.member_state('m0', T + 7)['draws'][0]['joined'])

    def test_only_active_members_and_one_account_once(self):
        draw = self.make()
        self.db.execute("UPDATE roster SET kook='77' WHERE id IN ('m1','m2')"); self.db.execute("UPDATE roster SET active=0 WHERE id='m3'"); self.db.commit()
        self.d.join('m1', draw, T + 1)
        for who in ('m2', 'm3', 'nobody'):
            with self.assertRaises(ValueError, msg=who):
                self.d.join(who, draw, T + 2)

    def test_closed_draw_refuses_changes(self):
        draw = self.make(); self.d.join('m0', draw, T + 1)
        for act in (self.d.join, self.d.leave):      # 到点了但还没开奖
            with self.assertRaises(ValueError):
                act('m0', draw, T + 600)
        other = self.make(); self.d.cancel(other, '管理员', T + 5)
        with self.assertRaises(ValueError):
            self.d.join('m0', other, T + 6)

    def test_settle_pays_once_and_nobody_wins_twice(self):
        draw = self.make()
        for i in range(6):
            self.d.join('m%d' % i, draw, T + i)
        self.assertEqual(self.d.settle_due(T + 599), 0)
        self.assertEqual(self.d.settle_due(T + 600), 1)
        self.assertEqual(self.d.settle_due(T + 700), 0)
        row = self.d.admin_state(T + 701)['draws'][0]
        self.assertEqual((row['status'], len(row['wins']), len({w['member'] for w in row['wins']})), ('done', 3, 3))
        self.assertEqual([a for _, a in self.coins()], [2 * M, 2 * M])
        self.assertEqual({m for m, _ in self.coins()}, {w['member'] for w in row['wins'] if w['pos'] == 0})

    def test_fewer_people_than_prizes_top_prize_first(self):
        draw = self.make(); self.d.join('m4', draw, T + 1); self.d.settle_due(T + 600)
        row = self.d.member_state('m4', T + 601)['draws'][0]
        self.assertEqual((row['wins'], row['won']), ([dict(name='P4', pos=0)], dict(pos=0, done=True)))
        self.assertEqual(self.coins(), [('m4', 2 * M)])

    def test_nobody_joined(self):
        self.make(); self.d.settle_due(T + 600)
        row = self.d.admin_state(T + 601)['draws'][0]
        self.assertEqual((row['status'], row['wins'], self.coins()), ('done', [], []))

    def test_left_guild_before_draw_cannot_win(self):
        draw = self.make(); self.d.join('m0', draw, T + 1); self.d.join('m1', draw, T + 1)
        self.db.execute("UPDATE roster SET active=0 WHERE id='m0'"); self.db.commit(); self.d.settle_due(T + 600)
        self.assertEqual([w['member'] for w in self.d.admin_state(T + 601)['draws'][0]['wins']], ['m1'])

    def test_cancel_pays_nobody(self):
        draw = self.make(); self.d.join('m0', draw, T + 1); self.d.cancel(draw, '管理员', T + 2)
        self.assertEqual((self.d.settle_due(T + 600), self.coins()), (0, []))
        self.assertEqual(self.d.member_state('m0', T + 601)['draws'], [])
        with self.assertRaises(ValueError):
            self.d.cancel(draw, '管理员', T + 3)

    def test_deliver_items_only(self):
        draw = self.make()
        for i in range(6):
            self.d.join('m%d' % i, draw, T + i)
        self.d.settle_due(T + 600)
        wins = self.d.admin_state(T + 601)['draws'][0]['wins']
        item, coin = next(w for w in wins if w['pos'] == 1), next(w for w in wins if w['pos'] == 0)
        self.assertIsNone(item['done'])
        self.d.deliver(draw, item['member'], True, '管理员', T + 602)
        self.assertTrue(self.d.member_state(item['member'], T + 603)['draws'][0]['won']['done'])
        self.d.deliver(draw, item['member'], False, '管理员')
        self.assertIsNone(next(w for w in self.d.admin_state(T + 604)['draws'][0]['wins'] if w['pos'] == 1)['done'])
        with self.assertRaises(ValueError):
            self.d.deliver(draw, coin['member'], False, '管理员')

    def test_member_view_hides_ids_and_operator(self):
        draw = self.make(); self.d.join('m0', draw, T + 1); text = repr(self.d.member_state('m1', T + 2))
        self.assertNotIn('m0', text); self.assertNotIn('管理员', text)

    def test_image_saved(self):
        draw = self.make([dict(kind='item', name='剑', count=1, image=PNG)])
        self.assertEqual(self.d.image(draw, 0)['data'], PNG)
        self.assertTrue(self.d.member_state('m0', T + 1)['draws'][0]['prizes'][0]['image'])
        with self.assertRaises(ValueError):
            self.d.image(draw, 1)

    def test_every_entrant_has_the_same_chance(self):
        hits = {}
        for n in range(600):
            draw = self.make([dict(kind='item', name='剑', count=1)], request='fair-%06d' % n)
            for i in range(3):
                self.d.join('m%d' % i, draw, T + i)
            self.d.settle_due(T + 600)
            who = self.db.execute('SELECT member FROM draw_wins WHERE draw=?', (draw,)).fetchone()[0]; hits[who] = hits.get(who, 0) + 1
        self.assertTrue(all(130 < hits.get('m%d' % i, 0) < 270 for i in range(3)), hits)


class TwoProcessTests(unittest.TestCase):
    def test_two_connections_settle_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'x.sqlite3')
            store = AdminStore(sqlite3.connect(path)); fill(store); d = Draws(store)
            draw = d.create(dict(title='x', ends=T + 600, request='req-parallel', prizes=[dict(kind='coin', amount=M, count=3)]), '管理员', T)
            for i in range(6):
                d.join('m%d' % i, draw, T + i)
            done, gate = [], threading.Barrier(4)

            def go():
                own = AdminStore(sqlite3.connect(path, timeout=20)); mine = Draws(own); gate.wait(); done.append(mine.settle_due(T + 601)); own.db.close()
            threads = [threading.Thread(target=go) for _ in range(4)]
            [t.start() for t in threads]; [t.join() for t in threads]
            self.assertEqual((sum(done), store.db.execute("SELECT COUNT(*),SUM(amount) FROM journal WHERE request_id LIKE 'draw-%'").fetchone()), (1, (3, 3 * M)))
            store.db.close()


if __name__ == '__main__':
    unittest.main()
