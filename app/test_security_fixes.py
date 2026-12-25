"""2026-12-24 开源前安全检查的回归测试。每条先在旧代码上复现过问题。"""
import asyncio
import base64
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from aiohttp import web

from albion import Albion
from giveaway import Giveaways

PNG = b'\x89PNG\r\n\x1a\n'


def message(text, guild, user='900'):
    replies = []

    async def reply(content, **_):
        replies.append(content)
    return SimpleNamespace(content=text, author_id=user, target_id='c', id='m%s' % time.time_ns(), extra={'guild_id': guild}, reply=reply, replies=replies)


class EngineBase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(self.dir.name)
        self.sent = []

        async def request(req):
            self.sent.append(req)
            if req.route == 'guild/view':
                return {'master_id': '900'}      # 发消息的人是“那个服务器”的服主
            return {'msg_id': 'x', 'roles': [], 'items': [], 'meta': {'page_total': 1}}
        self.bot = SimpleNamespace(guild_scope=None)
        self.g = Giveaways(self.bot, path=root / 'g.sqlite3', request=request)
        self.e = Albion(self.bot, self.g.admin, str(root / 'a.sqlite3'), send=request)
        self.bot.albion = self.e
        self.db = self.e.db
        cfg = self.e.siphon.config(); cfg['guild'] = 'home'
        self.e.siphon.configure(cfg)
        with self.db:
            for mid, name, kook in (('r1', 'Hero', '111'), ('r2', 'Other', '')):
                self.db.execute('INSERT INTO roster(id,name,kook,note,active) VALUES(?,?,?,?,1)', (mid, name, kook, ''))

    async def asyncTearDown(self):
        await self.e.close()
        self.g.store.db.close()
        self.dir.cleanup()

    def balance(self, member):
        return self.db.execute("SELECT COALESCE(SUM(amount),0) FROM journal WHERE member=? AND kind='coin'", (member,)).fetchone()[0]


class ForeignGuildTests(EngineBase):
    async def test_owner_of_another_server_is_not_our_admin(self):
        self.assertTrue(await self.g.admin(message('', 'home')))
        self.assertFalse(await self.g.admin(message('', 'foreign')))

    async def test_foreign_owner_cannot_touch_the_ledger(self):
        self.e.accounts.entry('r1', 'coin', 5000000, '入账', 'admin', 'seed')
        await self.e.handle(message('/装备清账 Hero | 5m | x', 'foreign'))
        self.assertEqual(self.balance('r1'), 5000000)
        await self.e.handle(message('/装备清账 Hero | 1m | x', 'home'))
        self.assertEqual(self.balance('r1'), 4000000)

    async def test_messages_from_other_servers_are_ignored(self):
        import bot
        self.assertTrue(bot.from_home(self.g, 'home'))
        self.assertTrue(bot.from_home(self.g, ''))          # 私聊照旧
        self.assertFalse(bot.from_home(self.g, 'foreign'))

    async def test_server_id_can_be_fixed_by_environment(self):
        with mock.patch.dict(os.environ, {'GUILDKIT_KOOK_GUILD': '777'}):
            self.assertEqual(self.e.siphon.config()['guild'], '777')
            self.assertFalse(await self.g.admin(message('', 'home')))

    async def test_error_reply_cannot_mention_everyone(self):
        with self.db:
            self.db.execute("UPDATE roster SET kook='900' WHERE id='r2'")
        for bad in ('x(met)all(met)x', '(m(met)et)all(met)'):
            m = message('/奖励提交 紫球 | 1 | ' + bad, 'home'); m.extra['quote'] = {'id': 'q'}
            await self.e.handle(m)
            self.assertTrue(m.replies)
            self.assertNotIn('(met)', ''.join(m.replies))


class LoginLimitTests(unittest.TestCase):
    def setUp(self):
        from member_portal import MemberPortal
        self.portal = MemberPortal
        self.db = sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE member_login_attempts(scope TEXT,at REAL)')

    def hit(self, account, ip='198.51.100.7'):
        self.portal.rate_check(SimpleNamespace(db=self.db), SimpleNamespace(remote=ip, headers={}), account)

    def test_spaces_do_not_open_a_new_counter(self):
        with self.assertRaises(web.HTTPTooManyRequests):
            for n in range(20):
                self.hit('Foo' + ' ' * n)

    def test_daily_cap_per_account(self):
        now = time.time()
        with self.db:
            self.db.executemany('INSERT INTO member_login_attempts VALUES(?,?)', [('acct:foo', now - 5000)] * 300)
        with self.assertRaises(web.HTTPTooManyRequests):
            self.hit('Foo')

    def test_ipv6_neighbours_share_a_counter(self):
        with self.assertRaises(web.HTTPTooManyRequests):
            for n in range(60):
                self.hit('user%d' % n, '2001:db8:1:2::%x' % (n + 1))


class AdminLoginLimitTests(unittest.TestCase):
    def access(self):
        from web_access import DashboardAccess
        a = DashboardAccess.__new__(DashboardAccess)
        a.attempts, a.public_host = {}, ''
        return a

    def test_stranger_cannot_lock_the_admin_out(self):
        a = self.access()
        with self.assertRaises(web.HTTPTooManyRequests):
            for _ in range(10):
                a.limit(SimpleNamespace(remote='198.51.100.1', host='h', headers={}), 'boss')
        a.limit(SimpleNamespace(remote='198.51.100.2', host='h', headers={}), 'boss')

    def test_table_overflow_does_not_lock_everyone(self):
        a = self.access()
        a.attempts = {('ip', str(n)): (1, time.time() + 900) for n in range(6000)}
        a.limit(SimpleNamespace(remote='198.51.100.2', host='h', headers={}), 'boss')
        self.assertLessEqual(len(a.attempts), 5003)


class SessionRestartTests(unittest.TestCase):
    def test_closing_the_service_keeps_admins_logged_in(self):
        from web_access import DashboardAccess, SessionStore
        db = sqlite3.connect(':memory:')
        a = DashboardAccess.__new__(DashboardAccess)
        a.ticket_users, a.invites, a.attempts, a.sessions = {}, {}, {}, SessionStore(db)
        a.sessions['sid'] = {'user': '1', 'guild': 'g', 'is_admin': True, 'expires': time.time() + 60}
        a.clear()                                             # 服务正常关闭
        self.assertEqual(SessionStore(db).get('sid')['user'], '1')      # 新进程读回来


class VideoTests(EngineBase):
    async def test_cannot_withdraw_the_video_a_claim_depends_on(self):
        gear = self.e.gear; v = gear.videos
        v.save_rules({'dps': True}, 14, nums={'newbie_days': 0, 'temp_days': 0})
        stamp = time.time() - 3600
        vid = v.submit('r1', 'Hero', 'dps', 'https://www.bilibili.com/video/BV1xx411c7mD')
        v.check('r1', 'dps', stamp)
        withdraw = getattr(v, 'withdraw')
        import json
        with self.db:
            self.db.execute("INSERT INTO gear_claims(id,event,member,name,guild,channel,data,status,note,operator,created,reviewed) VALUES('G1','E1','r1','Hero','home','',?,'pending','','',?,NULL)",
                            (json.dumps({'category': 'dps', 'stamp': stamp, 'items': []}), time.time()))
        with self.assertRaises(ValueError):
            withdraw('r1', vid)
        self.assertTrue(self.db.execute('SELECT 1 FROM gear_videos WHERE id=?', (vid,)).fetchone())
        gear.member_withdraw('r1', 'G1')
        withdraw('r1', vid)      # 先撤申请就能撤视频
        self.assertFalse(self.db.execute('SELECT 1 FROM gear_videos WHERE id=?', (vid,)).fetchone())


class StorageTests(EngineBase):
    async def test_withdrawn_reward_drops_its_image_copies(self):
        r = self.e.rewards
        with self.db:
            self.db.execute("INSERT INTO reward_web_uploads VALUES('https://img.kookapp.cn/attachments/a.png','r1','s1',?, '')", (time.time(),))
            self.db.execute("INSERT INTO reward_web_shots VALUES('https://img.kookapp.cn/attachments/a.png','image/png',?)", (PNG,))
        out = r.web_submit('r1', 'home', '紫球', 1, [], ['https://img.kookapp.cn/attachments/a.png'])
        r.web_withdraw('r1', out['id'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM reward_images').fetchone()[0], 0)

    async def test_reward_submissions_have_a_daily_cap(self):
        r = self.e.rewards
        with self.db:
            self.db.execute("INSERT INTO reward_web_uploads VALUES('https://img.kookapp.cn/attachments/a.png','r1','s1',?, '')", (time.time(),))
        with self.assertRaises(ValueError):
            for _ in range(60):
                r.web_withdraw('r1', r.web_submit('r1', 'home', '紫球', 1, [], ['https://img.kookapp.cn/attachments/a.png'])['id'])

    async def test_unused_focus_shots_are_cleaned(self):
        from focus_donate import FocusDonate
        f = FocusDonate(self.db)
        old = await f.upload('r1', base64.b64encode(PNG + b'1').decode())
        with self.db:
            self.db.execute('UPDATE focus_uploads SET created=created-5*86400')
        await f.upload('r1', base64.b64encode(PNG + b'2').decode())
        self.assertFalse(self.db.execute('SELECT 1 FROM focus_shots WHERE url=?', (old,)).fetchone())


class HeavyRequestTests(unittest.TestCase):
    def test_one_member_cannot_force_endless_rebuilds(self):
        from member_portal import MemberPortal
        p = MemberPortal.__new__(MemberPortal)
        built = []
        with self.assertRaises(web.HTTPTooManyRequests):
            for n in range(200):
                p.cached(('gb', 'Hero', n), 30, lambda: built.append(1))
        self.assertLess(len(built), 61)
        p.cached(('gb', 'Other', 1), 30, lambda: 1)      # 不影响别人


class WatchIdTests(unittest.IsolatedAsyncioTestCase):
    async def test_battle_id_must_be_a_number(self):
        from guild_watch import GuildWatch, WatchError
        w = GuildWatch.__new__(GuildWatch)
        w.groups = lambda: [{'guild_id': 'g', 'ids': ['g'], 'names': ['G']}]
        w.db = sqlite3.connect(':memory:')
        w.db.execute('CREATE TABLE watch_detail_cache(battle_id,guild_id,fetched_at,data)')
        called = []

        async def get(path, *a, **k):
            called.append(path); raise WatchError('x')
        for bad in ('../guilds/x', '1/../2', '', '1' * 30):
            with self.assertRaises(WatchError):
                await w.detail(SimpleNamespace(get=get), bad, 'g')
        self.assertEqual(called, [])


class CsvTests(unittest.TestCase):
    def test_formula_cells_are_neutralised(self):
        import voice_log
        for bad in ('=1+1', '+1', '-1', '@x', '\t=1'):
            self.assertTrue(voice_log.cell(bad).startswith("'"))
        self.assertEqual(voice_log.cell('Hero'), 'Hero')
        self.assertEqual(voice_log.cell(-3), -3)


if __name__ == '__main__':
    unittest.main()
