import brand
from brand import T as _T
import json
import sqlite3
import unittest
from datetime import datetime, timedelta, timezone

from mass_suggest import rank, weapon_history

BJ = timezone(timedelta(hours=8))


def iso(day, hour=20):
    return datetime(2026, 11, day, hour, 0, tzinfo=BJ).astimezone(timezone.utc).isoformat()


def battle(bid, day, picks):
    """picks: [(名字, 武器类型)]；补足人数使战报符合资格规则。"""
    players = [dict(name=n, guildName=_T('⟦game⟧'), allianceName='ALLY', kills=1, deaths=0, weapon={'type': w}) for n, w in picks]
    players += [dict(name=f'f{bid}{i}', guildName='Friends', allianceName='ALLY', kills=1, deaths=1, weapon={'type': 'T8_2H_AXE'}) for i in range(60)]
    players += [dict(name=f'e{bid}{i}', guildName='Foe', allianceName='FOE', kills=2, deaths=0, weapon={'type': 'T8_2H_AXE'}) for i in range(50)]
    return dict(albionId=bid, startedAt=iso(day), finishedAt=iso(day), players=players)


def source(*battles):
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE squad_snapshots(battle TEXT PRIMARY KEY,data TEXT)')
    for b in battles:
        db.execute('INSERT INTO squad_snapshots VALUES(?,?)', (b['albionId'], json.dumps(b)))
    return db


class Suggest(unittest.TestCase):
    def setUp(self):
        self.db = source(
            battle('1', 10, [('Ann', 'T8_MAIN_MACE'), ('Bob', 'T8_MAIN_MACE'), ('Cat', 'T8_2H_BOW')]),
            battle('2', 11, [('Ann', 'T8_MAIN_MACE'), ('Bob', 'T8_MAIN_HOLYSTAFF'), ('Cat', 'T8_2H_BOW')]),
            battle('3', 12, [('Ann', 'T7_MAIN_MACE@3'), ('Dan', 'T8_MAIN_MACE')]),
        )
        self.history = weapon_history(self.db)

    def test_history_counts_per_weapon_and_ignores_tier_enchant(self):
        self.assertEqual(self.history['ann']['weapons']['T8_MAIN_MACE']['n'], 3)    # T7@3 也算同一把武器
        self.assertEqual(self.history['ann']['total'], 3)
        self.assertEqual(self.history['bob']['weapons']['T8_MAIN_HOLYSTAFF']['n'], 1)

    def test_rank_puts_weapon_users_first_by_count_then_recency(self):
        roster = ['Zed', 'Cat', 'Dan', 'Bob', 'Ann', 'Eve']
        favourite, rest = rank(self.history, roster, 'T8_MAIN_MACE', busy=['Dan'])
        self.assertEqual([m['name'] for m in favourite], ['Ann', 'Dan', 'Bob'])      # Ann 3 次最多；Dan 与 Bob 都是 1 次，Dan 用得更近
        self.assertEqual([m['count'] for m in favourite], [3, 1, 1])
        self.assertTrue(favourite[1]['busy'])                                         # Dan 已在别的位置，标记 busy 但仍保留在列表里
        self.assertEqual([m['name'] for m in rest][:1], ['Cat'])                      # 其他成员按总出勤多的在前
        self.assertEqual({m['name'] for m in rest}, {'Cat', 'Zed', 'Eve'})
        self.assertEqual([m['name'] for m in rest][-2:], ['Eve', 'Zed'])              # 没有记录的按字母

    def test_unknown_weapon_has_no_favourites_and_missing_table_is_empty(self):
        favourite, rest = rank(self.history, ['Ann', 'Bob'], 'T8_2H_NATURESTAFF')
        self.assertEqual(favourite, [])
        self.assertEqual(len(rest), 2)
        self.assertEqual(weapon_history(sqlite3.connect(':memory:')), {})


class Presence(unittest.IsolatedAsyncioTestCase):
    def test_merge_puts_voice_first_then_online_inside_groups(self):
        from mass_suggest import merge_presence
        history = weapon_history(source(
            battle('1', 10, [('Ann', 'T8_MAIN_MACE'), ('Bob', 'T8_MAIN_MACE'), ('Dan', 'T8_MAIN_MACE')]),
            battle('2', 11, [('Ann', 'T8_MAIN_MACE'), ('Bob', 'T8_MAIN_MACE')])))
        favourite, rest = rank(history, ['Ann', 'Bob', 'Dan', 'Eve', 'Fay'], 'T8_MAIN_MACE')
        presence = {'Bob': {'voice': '作战1', 'online': True}, 'Eve': {'voice': '作战1', 'online': True}, 'Dan': {'voice': '', 'online': True}, 'Fay': {'voice': '', 'online': True}}
        groups = merge_presence(favourite, rest, presence)
        # ① 常玩这把武器且在线：语音频道里的 Bob 在前，其次 Dan（在线，没在语音）；Ann 没在线所以不在这组
        self.assertEqual([m['name'] for m in groups['online_favourite']], ['Bob', 'Dan'])
        self.assertEqual(groups['online_favourite'][0]['voice'], '作战1')
        # ② 没玩过这把武器但在线：语音里的 Eve 在前，再是 Fay
        self.assertEqual([m['name'] for m in groups['online_others']], ['Eve', 'Fay'])
        # ③ 常玩但不在线、④ 其他
        self.assertEqual([m['name'] for m in groups['favourite']], ['Ann'])
        self.assertEqual(groups['others'], [])
        self.assertTrue(all('online' in m and 'count' in m and 'total' in m for g in groups.values() for m in g))   # 每行都带这把武器次数和总出勤

    def test_without_kook_everything_falls_back_to_weapon_order(self):
        from mass_suggest import merge_presence
        history = weapon_history(source(battle('1', 10, [('Ann', 'T8_MAIN_MACE'), ('Bob', 'T8_2H_BOW')])))
        favourite, rest = rank(history, ['Ann', 'Bob', 'Cid'], 'T8_MAIN_MACE')
        groups = merge_presence(favourite, rest, {})
        self.assertEqual((groups['online_favourite'], groups['online_others']), ([], []))
        self.assertEqual([m['name'] for m in groups['favourite']], ['Ann'])
        self.assertEqual([m['name'] for m in groups['others']], ['Bob', 'Cid'])

    async def test_dashboard_presence_reads_kook_and_degrades_gracefully(self):
        from types import SimpleNamespace
        from albion import Albion
        from dashboard import Dashboard

        async def deny(msg):
            return False

        async def send(req):
            return {}

        class Gate:
            async def exec_paged_req(self, req, **kw):
                if req.route == 'channel/list':
                    return [{'id': 'v1', 'name': '作战语音', 'type': 2}, {'id': 't1', 'name': '聊天', 'type': 1}, {'id': 'cat', 'name': '分类', 'type': 2, 'is_category': True}]
                return [{'id': '111', 'nickname': 'PlayerOne', 'username': 'x1', 'online': True}, {'id': '222', 'nickname': 'Other', 'username': 'x2', 'online': False},
                        {'id': '333', 'nickname': 'PlayerThree', 'username': 'x3', 'online': True}]

            async def exec_req(self, req):
                assert req.route == 'channel/user-list'
                return [{'id': '222'}]

        e = Albion(None, deny, ':memory:', send=send)
        try:
            c = e.siphon.config()
            c['guild'] = 'guild'
            e.siphon.configure(c)
            e.accounts.import_members([{'Id': 'one', 'Name': 'PlayerOne'}, {'Id': 'two', 'Name': 'PlayerTwo'}, {'Id': 'three', 'Name': 'PlayerThree'}])
            e.accounts.update('two', '222', '')     # 绑定了 KOOK：PlayerTwo = 222，在语音频道（不在线标记也算在线）
            d = Dashboard(SimpleNamespace(albion=e, client=SimpleNamespace(gate=Gate())))
            result = await d.kook_presence()
            self.assertTrue(result['available'])
            names = result['by_name']
            self.assertEqual(names['PlayerTwo'], {'voice': '作战语音', 'online': True, 'bound': True})
            self.assertEqual(names['PlayerOne'], {'voice': '', 'online': True, 'bound': False})     # 昵称完全一致
            self.assertEqual(names['PlayerThree']['online'], True)
            # 读不到 KOOK：不抛错，available=False
            broken = Dashboard(SimpleNamespace(albion=e))
            res = await broken.kook_presence()
            self.assertFalse(res['available'])
            self.assertEqual(res['by_name'], {})
        finally:
            await e.close()


if __name__ == '__main__':
    unittest.main()
