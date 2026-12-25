import brand
from brand import T as _T
import asyncio
import sqlite3
import time
import unittest
from types import SimpleNamespace
from admin_store import AdminStore, money, parse_m
from rewards import Rewards
from giveaway import Giveaways


class RewardTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.accounts=AdminStore(self.db)
        self.accounts.import_members([{'Id':str(i),'Name':'Player'+str(i)} for i in range(1,5)])
        for i in range(1,4):self.accounts.update(str(i),str(i*111),'')
        self.rewards=Rewards(self.accounts)

    def tearDown(self):self.db.close()
    def balance(self,member):return next(m for m in self.accounts.roster() if m['id']==member)['balances']['coin']
    def submit(self,**changes):
        args=dict(guild='g',channel='c',message='m',evidence='e',author='111',kind='金风',quantity=1,users=['222','333','222','111'],url='https://img.kookapp.cn/evidence.png')
        args.update(changes)
        return self.rewards.submit(**args)

    def test_admin_summary_by_week_month_total(self):
        self.rewards.set_rates({'金风':20000000,'紫球':2000000},'admin')
        now=time.mktime((2026,12,16,12,0,0,0,0,0))-time.timezone
        a=self.submit(message='a',evidence='ea',users=['222']);self.rewards.review(a,True,'admin')            # 本周
        b=self.submit(message='b',evidence='eb',kind='紫球',quantity=3,users=['222']);self.rewards.review(b,True,'admin')   # 上个月
        c=self.submit(message='c',evidence='ec',users=['222']);self.rewards.review(c,True,'admin')            # 本周，但 Player2 那份被撤销
        self.submit(message='d',evidence='ed',kind='紫球',quantity=2,users=['222'])                          # 待审
        self.submit(message='e',evidence='ee',users=['222']);self.rewards.review(self.rewards.claims()[0]['id'],False,'admin','x')  # 驳回
        self.db.execute("UPDATE journal SET created=? WHERE request_id LIKE ?",(now-3600,'claim-'+a+'-%'))
        self.db.execute("UPDATE journal SET created=? WHERE request_id LIKE ?",(now-30*86400,'claim-'+b+'-%'))
        self.db.execute("UPDATE journal SET created=? WHERE request_id LIKE ?",(now-3600,'claim-'+c+'-%'));self.db.commit()
        two=self.db.execute("SELECT id FROM journal WHERE request_id LIKE ? AND member='2'",('claim-'+c+'-%',)).fetchone()[0]
        self.accounts.reverse(two,'admin')
        out=self.rewards.admin_summary(0,None,now)
        self.assertEqual(out['month'],'2026-12')
        self.assertEqual(time.strftime('%Y-%m-%d %a',time.gmtime(out['week']['start']+8*3600)),'2026-12-14 Mon')
        p2=next(r for r in out['rows'] if r['name']=='Player2');p1=next(r for r in out['rows'] if r['name']=='Player1')
        paid=lambda claim,m:self.db.execute("SELECT amount FROM journal WHERE request_id LIKE ? AND member=?",('claim-'+claim+'-%',m)).fetchone()[0]
        self.assertEqual(p2['week'],dict(balls=0,vortex=1,coin=paid(a,'2'),claims=1))       # c 那份已撤销，不算
        self.assertEqual(p2['month'],p2['week'])
        self.assertEqual(p2['total'],dict(balls=3,vortex=1,coin=paid(a,'2')+paid(b,'2'),claims=2))
        self.assertEqual(p2['pending'],2)
        self.assertEqual(p1['week']['claims'],2)                                              # Player1 两份都在
        self.assertEqual(out['sums']['total']['coin'],sum(r['total']['coin'] for r in out['rows']))
        last=self.rewards.admin_summary(0,'2026-11',now)
        self.assertEqual(next(r for r in last['rows'] if r['name']=='Player2')['month']['balls'],3)
        prev=self.rewards.admin_summary(1,None,now)
        self.assertEqual(next(r for r in prev['rows'] if r['name']=='Player2')['week']['claims'],0)
        self.assertEqual(self.rewards.admin_summary(0,'bad',now)['month'],'2026-12')
        # 入账后申请被改成驳回、但 Player3 那份没扣回：钱确实拿了，照算
        self.db.execute("UPDATE reward_claims SET status='rejected' WHERE id=?",(a,));self.db.commit()
        again=self.rewards.admin_summary(0,None,now)
        self.assertEqual(next(r for r in again['rows'] if r['name']=='Player2')['week']['claims'],1)
        net=self.db.execute("SELECT SUM(amount) FROM journal WHERE request_id LIKE 'claim-%' OR reversal IN (SELECT id FROM journal WHERE request_id LIKE 'claim-%')").fetchone()[0]
        self.assertEqual(again['sums']['total']['coin'],net)                                   # 和流水净额对得上

    def test_typed_names_may_be_separated_by_spaces_and_at_signs(self):
        import re
        # “Player1 @player2 @Player3”：空格分隔、带 @、不分大小写
        names=[n for n in re.split(r'[,，、;；\s]+','Player1 @player2 @Player3') if n]
        self.assertEqual(self.rewards.resolve_members(names),['111','222','333'])

    def test_discord_mention_links_to_kook_bound_member_by_discord_name(self):
        # 被 @ 的 Discord 成员自己没绑定，但他的 Discord 昵称就是名册里已绑定 KOOK 的游戏角色名
        self.assertEqual(self.rewards.link_mentions(['dc:999'],{'dc:999':['其他名字','player2']}),['222'])
        self.assertEqual(self.rewards.link_mentions(['dc:999'],{'dc:999':['路人甲']}),['dc:999'])      # 对不上：保持原样，后面提示尚未绑定
        self.assertEqual(self.rewards.link_mentions(['111','dc:5'],{}),['111','dc:5'])
        self.assertEqual(self.rewards.link_mentions(['dc:999'],{'dc:999':['Player4']}),['m:4'])      # 名册里有这个在会角色但还没绑定：也按他入账
        self.accounts.update('2','','')

    def test_unbound_guild_member_is_credited_by_game_id(self):
        self.assertEqual(self.rewards.resolve_members(['Player4']),['m:4'])      # 在会但没绑定 KOOK/Discord
        self.assertEqual(self.rewards.bound('m:4')[1],'Player4')
        identifier=self.submit(users=['222','m:4'])
        people=self.rewards.claims()[0]['data']['people']
        self.assertEqual([p['name'] for p in people],['Player1','Player2','Player4'])
        self.rewards.review(identifier,True,'admin')
        self.assertEqual(self.balance('4'),people[2]['amount'])
        self.assertGreater(self.balance('4'),0)
        # 已经退会的不能入账
        self.db.execute("UPDATE roster SET active=0 WHERE id='4'");self.db.commit()
        with self.assertRaises(ValueError):self.rewards.resolve_members(['Player4'])
        with self.assertRaises(ValueError):self.rewards.bound('m:4')
        with self.assertRaises(ValueError):self.rewards.bound('m:999')

    def test_same_person_by_mention_and_by_name_counts_once(self):
        self.accounts.update('4','444','')
        self.submit(message='m2',evidence='e2',users=['m:4','444'])
        self.assertEqual(len(self.rewards.claims()[0]['data']['people']),2)      # 提交人 + Player4 一份

    def test_discord_screenshots_are_saved_and_served(self):
        identifier=self.submit(url='https://cdn.discordapp.com/attachments/1/2/a.png?ex=1')
        calls=[]
        def fake(url):
            calls.append(url)
            return 'image/png',b'PNGXXXX'
        self.rewards._fetch_image=staticmethod(fake)
        saved=asyncio.run(self.rewards.cache_images(identifier,['https://cdn.discordapp.com/attachments/1/2/a.png?ex=1','https://img.kookapp.cn/k.png']))
        self.assertEqual(saved,[0])      # KOOK 的链接不保存
        self.assertEqual(self.rewards.image(identifier,0)[0],'image/png')
        self.assertIsNone(self.rewards.image(identifier,1))
        data=self.rewards.claims()[0]['data']
        self.assertEqual((data['cached'],data['id']),([0],identifier))
        self.assertEqual(self.rewards.purge_images(),0)      # 刚提交的不会被清
        self.db.execute('UPDATE reward_claims SET created=? WHERE id=?',(time.time()-86400*40,identifier));self.db.commit()
        self.assertEqual(self.rewards.purge_images(),1)      # 超过约一个月的清掉
        self.assertIsNone(self.rewards.image(identifier,0))

    def test_reward_rates_default_edit_and_zero_means_closed(self):
        r=self.rewards.rates()
        self.assertEqual((r['紫球'],r['金球'],r['紫风'],r['金风']),(2000000,10000000,4000000,20000000))
        self.assertEqual((r['蓝球'],r['绿球'],r['蓝风'],r['绿风']),(0,0,0,0))      # 新类别默认关闭
        with self.assertRaises(ValueError):self.submit(kind='绿风')      # 价格 0：不能提交
        self.rewards.set_rates({'绿风':1500000,'紫球':0,'蓝球':500000},'admin')
        self.assertEqual(self.rewards.rates()['绿风'],1500000)
        identifier=self.submit(kind='绿风',quantity=2)
        self.assertEqual(self.rewards.claims()[0]['data']['total'],3000000)      # 按后台设的价
        with self.assertRaises(ValueError):self.submit(message='m2',evidence='e2',kind='紫球')      # 被设成 0 的老类别也关闭
        for bad in ({'黄球':1},{'绿风':-1},{'绿风':1.5}):
            with self.assertRaises(ValueError):self.rewards.set_rates(bad,'admin')
        with self.assertRaises(ValueError):self.rewards.set_rates({'绿风':1},'')
        text=self.rewards.help_text()
        self.assertIn('绿风1.5m',text);self.assertIn('蓝球0.5m',text);self.assertNotIn('紫球2m',text);self.assertNotIn('蓝风',text)
        self.rewards.review(identifier,True,'admin')      # 审核照常入账

    def test_mass_attendance_pays_per_signed_up_session_and_is_configurable(self):
        r=self.rewards
        S=lambda *ids:[{'id':i,'name':'场'+i} for i in ids]
        self.assertEqual({k:v for k,v in r.mass_attendance().items() if k!='table'},{'enabled':False,'amount':100000,'mode':'coin'})      # 默认关闭，100k，发 coin(不是抽奖券)
        self.assertFalse(r.pay_mass_attendance('2026-11-20',[{'name':'Player1','activities':S('a1')}],'admin')['enabled'])
        self.assertEqual(self.balance('1'),0)
        with self.assertRaises(ValueError):r.set_mass_attendance(True,100000,'')
        r.set_mass_attendance(True,150000,'admin')
        payers=[{'name':'Player1','activities':S('a1','a2')},{'name':'player2','activities':S('a1')},{'name':'@Player3','activities':S('a2')},{'name':'Nobody','activities':S('a1')}]
        out=r.pay_mass_attendance('2026-11-20',payers,'admin')      # 不分大小写、带 @、名册里没有
        self.assertEqual((out['paid'],out['sessions'],out['amount'],out['skipped'],out['already']),(3,4,600000,['Nobody'],0))
        self.assertEqual([self.balance(str(i)) for i in (1,2,3)],[300000,150000,150000])      # Player1 填了两场：两份
        again=r.pay_mass_attendance('2026-11-20',payers+[{'name':'Player4','activities':S('a1')}],'admin')      # 重新封存：已发的场次不重复，只补新增
        self.assertEqual((again['sessions'],again['already']),(1,4))
        self.assertEqual((self.balance('1'),self.balance('4')),(300000,150000))
        r.pay_mass_attendance('2026-11-21',[{'name':'Player1','activities':S('b1')}],'admin')      # 另一天另一场再发
        self.assertEqual(self.balance('1'),450000)
        self.db.execute("UPDATE roster SET active=0 WHERE id='2'");self.db.commit()
        self.assertEqual(r.pay_mass_attendance('2026-11-22',[{'name':'Player2','activities':S('c1')}],'admin')['skipped'],['Player2'])      # 已退会不发
        hist=r.mass_attendance_history()
        d20=next(h for h in hist if h['day']=='2026-11-20')
        self.assertEqual((d20['sessions'],d20['people'],d20['count'],d20['total']),(2,4,5,750000))
        self.assertIn('Player1×2',d20['names'])
        r.set_mass_attendance(False,0,'admin')
        self.assertFalse(r.mass_attendance()['enabled'])

    def test_enabling_signup_reward_turns_off_the_per_battle_auto_attendance(self):
        from attendance_auto import AttendanceAuto
        AttendanceAuto(SimpleNamespace(db=self.db))      # 建 attendance_auto_config(默认启用)
        self.assertEqual(self.db.execute('SELECT enabled FROM attendance_auto_config').fetchone()[0],1)
        self.rewards.set_mass_attendance(True,100000,'admin')
        self.assertEqual(self.db.execute('SELECT enabled FROM attendance_auto_config').fetchone()[0],0)

    def test_copied_nicknames_with_guild_prefix_resolve_to_the_game_id(self):
        r=self.rewards
        for text in ('称号】Player2','【称号】Player2','前缀】player2','[称号]Player2','@【称号】Player2','Player2【称号】','Player2（称号）'):
            self.assertEqual(r.resolve_members([text]),['222'],text)      # 名册里的角色名只有字母数字，取出来对
        with self.assertRaises(ValueError):r.resolve_members(['称号】Nobodyxx'])      # 对不上还是报错
        with self.assertRaises(ValueError):r.resolve_members(['称号】Player2 Player3'])      # 一段里有两个名册角色：不猜
        with self.assertRaises(ValueError):r.resolve_members(['称号】'])      # 没有英文数字片段
        self.db.execute("UPDATE roster SET active=0 WHERE id='4'");self.db.commit()
        with self.assertRaises(ValueError):r.resolve_members(['前缀】Player4'])      # 已退会的不算

    def test_missing_game_id_error_suggests_close_names(self):
        with self.assertRaises(ValueError) as ctx:self.rewards.resolve_members(['Playr2'])      # 少打一个字母
        self.assertIn('你是不是想写：Player2',str(ctx.exception))
        with self.assertRaises(ValueError) as ctx:self.rewards.resolve_members(['ZzzzzzNoOne'])
        self.assertIn('名册里没有游戏角色“ZzzzzzNoOne”',str(ctx.exception))
        self.assertNotIn('你是不是想写',str(ctx.exception))
        self.assertEqual(self.rewards.similar_names('player'),['Player1','Player2','Player3'])

    def test_name_splitting_in_the_real_handler_does_not_cut_names_containing_s(self):
        import re,inspect,rewards
        src=inspect.getsource(rewards.Rewards.handle)
        pattern=re.search(r"re\.split\(r'(\[[^']*\]\+)',rest\)",src).group(1)      # 取出 handler 里真正使用的分隔正则
        self.assertEqual([n for n in re.split(pattern,'Player007, Player008/Player009 和 Player010；Player011') if n],['Player007','Player008','Player009','Player010','Player011'])

    def test_typed_names_may_use_slashes_and_chinese_conjunctions(self):
        import re
        names=[n for n in re.split(r'[,，、;；/&＆+＋和及与\s]+','Player1/@Player2和Player3 + Player4') if n]
        self.assertEqual(names,['Player1','@Player2','Player3','Player4'])

    def test_web_submission_uploads_to_kook_and_follows_the_normal_review(self):
        import base64
        r=self.rewards
        sent=[]
        async def send(req):
            sent.append(req.route)
            return {'url':'https://img.kookapp.cn/assets/web-%d.jpg'%len(sent)}
        shot=lambda tag:'data:image/jpeg;base64,'+base64.b64encode(bytes([255,216,255])+tag.encode()*30).decode()
        up=lambda member,image:asyncio.run(r.web_upload(member,image,send))
        with self.assertRaises(ValueError):up('1','data:image/jpeg;base64,'+base64.b64encode(b'not-an-image').decode())
        with self.assertRaises(ValueError):up('999',shot('a'))
        url=up('1',shot('a'))
        self.assertEqual(up('1',shot('a')),url)      # 同一张没提交前复用，不重复上传
        self.assertEqual(sent,['asset/create'])
        options=r.web_options('1')
        self.assertEqual([k['kind'] for k in options['kinds']],['紫球','金球','紫风','金风'])      # 只列开放的类别
        self.assertEqual([m['name'] for m in options['members']],['Player1','Player2','Player3','Player4'])
        for bad in (dict(urls=[]),dict(urls=['https://img.kookapp.cn/other.png']),dict(teammates=['999']),dict(quantity=0),dict(quantity='1'),dict(kind='绿风')):
            args=dict(member='1',guild='g',kind='金风',quantity=1,teammates=['2'],urls=[url]);args.update(bad)
            with self.assertRaises(ValueError,msg=bad):r.web_submit(**args)
        with self.assertRaises(ValueError):r.web_submit('2','g','金风',1,[],[url])      # 别人传的截图不能用
        self.assertEqual(r.claims(),[])
        out=r.web_submit('1','g','金风',1,['2','4','1'],[url])      # 4 号没绑定也能带；自己重复只算一次
        claim=r.claims()[0]
        self.assertEqual((claim['id'],claim['status'],claim['author']),(out['id'],'pending','m:1'))
        self.assertEqual([p['name'] for p in claim['data']['people']],['Player1','Player2','Player4'])
        self.assertEqual(claim['data']['images'],[url])
        self.assertEqual((claim['data']['cached'],claim['data']['id']),([0],out['id']))      # 网页截图存了一份，后台从 /api/reward-image 看
        self.assertEqual(r.image(out['id'],0),('image/jpeg',bytes([255,216,255])+b'a'*30))
        with self.assertRaises(ValueError):r.web_submit('1','g','金风',1,[],[url])      # 同一张不能再提交
        with self.assertRaises(ValueError):up('2',shot('a'))                          # 别人上传同一张也不行
        history=r.web_history('4')
        self.assertEqual((history[0]['id'],history[0]['status'],history[0]['mine_submitted'],history[0]['share']),(out['id'],'pending',False,claim['data']['people'][2]['amount']))
        with self.assertRaises(ValueError):r.web_withdraw('4',out['id'])               # 只有提交人能撤回
        self.assertTrue(r.web_withdraw('1',out['id'])['withdrawn'])
        h=r.web_history('1')[0];self.assertEqual((h['status'],h['withdrawn']),('rejected',True))
        with self.assertRaises(ValueError):r.review(out['id'],True,'admin','','g')     # 撤回后后台不能再通过
        with self.assertRaises(ValueError):r.web_withdraw('1',out['id'])               # 不能重复撤回
        again=up('1',shot('a'))                                                       # 撤回后截图可以重新提交
        out=r.web_submit('1','g','金风',1,['2'],[again])
        r.review(out['id'],False,'admin','截图不清楚','g')
        with self.assertRaises(ValueError):r.web_withdraw('1',out['id'])               # 已审核的不能撤回
        self.assertFalse(r.web_history('1')[0]['withdrawn'])
        again=up('1',shot('a'))                                                       # 被拒后可以重新提交
        out2=r.web_submit('1','g','紫球',2,['2'],[again])
        r.review(out2['id'],True,'admin','','g')
        self.assertEqual(self.balance('1')+self.balance('2'),4000000)

    def test_exact_m_units(self):
        self.assertEqual(money(10000000),'10m')
        self.assertEqual(money(0),'0m')
        self.assertEqual(money(-2000000),'-2m')
        self.assertEqual(money(1),'0.000001m')
        self.assertEqual(parse_m('2.123456m'),2123456)
        for bad in ('nan','inf','0','-2','0.0000001','xx'):
            with self.assertRaises(ValueError):parse_m(bad)

    def test_review_is_atomic_conserves_total_and_idempotent(self):
        identifier=self.submit()
        self.assertEqual(self.balance('1'),0)
        row=self.rewards.claims()[0]
        self.assertEqual(len(row['data']['people']),3)
        amounts=[p['amount'] for p in row['data']['people']]
        self.assertEqual(sum(amounts),20000000)
        self.assertLessEqual(max(amounts)-min(amounts),1)
        self.rewards.review(identifier,True,'admin')
        self.rewards.review(identifier,True,'admin')
        self.assertEqual(sum(self.balance(str(i)) for i in range(1,4)),20000000)
        self.assertEqual(len(self.accounts.entries()),3)
        with self.assertRaises(ValueError):self.rewards.review(identifier,False,'admin')

    def test_changed_binding_rolls_back_all_recipients(self):
        identifier=self.submit()
        self.accounts.update('3','999','')
        with self.assertRaises(ValueError):self.rewards.review(identifier,True,'admin')
        self.assertEqual(len(self.accounts.entries()),0)
        self.assertEqual(self.rewards.claims()[0]['status'],'pending')

    def test_database_failure_mid_review_rolls_back_all_entries(self):
        identifier=self.submit()
        self.db.execute("CREATE TRIGGER fail_second BEFORE INSERT ON journal WHEN NEW.member='2' BEGIN SELECT RAISE(ABORT,'simulated failure'); END")
        self.db.commit()
        with self.assertRaises(sqlite3.IntegrityError):self.rewards.review(identifier,True,'admin')
        self.assertEqual(len(self.accounts.entries()),0)
        self.assertEqual(self.rewards.claims()[0]['status'],'pending')

    def test_duplicate_proof_unbound_members_and_reject(self):
        identifier=self.submit()
        self.assertEqual(self.submit(),identifier)
        with self.assertRaises(ValueError):self.submit(message='other')
        with self.assertRaises(ValueError):self.submit(message='new',evidence='new',users=['444'])
        with self.assertRaises(ValueError):self.rewards.review(identifier,True,'admin',guild='other')
        self.rewards.review(identifier,False,'admin','不是有效截图')
        self.assertEqual(len(self.accounts.entries()),0)

    def test_gear_clear_checks_balance_preserves_audit_and_retries(self):
        self.accounts.entry('1','coin',4000000,'期初','admin','initial')
        self.rewards.clear('1',2000000,'8.3装备','admin','gear1')
        self.rewards.clear('1',2000000,'8.3装备','admin','gear1')
        self.assertEqual(self.balance('1'),2000000)
        with self.assertRaises(ValueError):self.rewards.clear('1',3000000,'装备','admin','gear2')
        self.assertEqual(self.balance('1'),2000000)
        entry=next(e for e in self.accounts.entries() if e['amount']<0)
        self.accounts.reverse(entry['id'],'admin')
        self.assertEqual(self.balance('1'),4000000)

    def test_unbound_winner_credit_survives_restart_and_reconcile(self):
        self.rewards.credit('draw-1-444','444',10000000,'抽奖中奖')
        self.assertEqual(self.balance('4'),0)
        self.accounts.update('4','444','')
        rewards=Rewards(self.accounts)
        rewards.reconcile()
        rewards.credit('draw-1-444','444',10000000,'抽奖中奖')
        self.assertEqual(self.balance('4'),10000000)

    def test_legacy_silver_migrates_once_without_converting_points(self):
        db=sqlite3.connect(':memory:')
        a=AdminStore(db)
        a.import_members([{'Id':'x','Name':'X'}])
        db.execute('DELETE FROM account_migrations')
        db.execute("INSERT INTO journal VALUES('old','x','silver',10000000,'旧余额','旧系统',0,NULL,'old')")
        db.execute("INSERT INTO journal VALUES('points','x','contribution',999,'贡献','旧系统',0,NULL,'points')")
        db.commit()
        a=AdminStore(db);a=AdminStore(db)
        self.assertEqual(a.roster()[0]['balances'],{'coin':10000000})
        self.assertEqual(db.execute('SELECT count(*) FROM journal').fetchone()[0],3)
        db.close()


class CommandTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_event_reference_resolves_official_quote_and_deduplicates(self):
        from khl import HTTPRequester
        t=RewardTests();t.setUp()
        try:
            replies=[];seen=[]
            async def reply(s):replies.append(s)
            async def admin(m):return False
            async def call(req):
                identifier=req.params['params']['msg_id'];seen.append(identifier)
                if identifier=='event-internal-id':raise HTTPRequester.APIRequestFailed('GET','message/view',{},40012,'invalid message')
                if identifier=='command-message':return {'id':identifier,'channel_id':'c','author':{'id':'111'},'quote':{'id':'official-image-id'}}
                self.assertEqual(identifier,'official-image-id')
                return {'id':identifier,'type':2,'channel_id':'c','author':{'id':'111'},'content':'https://img.kookapp.cn/proof.png'}
            msg=SimpleNamespace(content='/奖励提交 紫球 | 1',extra={'guild_id':'g','quote':{'id':'event-internal-id'}},author_id='111',target_id='c',id='command-message',quote=SimpleNamespace(id='event-internal-id'),reply=reply)
            await t.rewards.handle(msg,admin,call)
            self.assertEqual(seen,['event-internal-id','command-message','official-image-id'])
            self.assertIn('已提交',replies[-1])
            self.assertEqual(t.rewards.claims()[0]['evidence'],'official-image-id')
            msg.id='another-command'
            msg.extra['quote']['id']='official-image-id'
            await t.rewards.handle(msg,admin,call)
            self.assertIn('已有申请',replies[-1])
            self.assertEqual(len(t.rewards.claims()),1)
            self.assertEqual(t.balance('1'),0)
        finally:t.tearDown()

    async def test_closed_reward_kind_gets_no_reply_at_all(self):
        t=RewardTests();t.setUp()
        try:
            replies=[];calls=[]
            async def reply(s):replies.append(s)
            async def admin(m):return False
            async def call(req):calls.append(req)
            t.rewards.set_rates({'金球':0},'admin')
            msg=SimpleNamespace(content='/奖励提交 金球 | 1',extra={'guild_id':'g','quote':{'id':'x'}},author_id='111',target_id='c',id='cmd',reply=reply)
            handled=await t.rewards.handle(msg,admin,call)
            self.assertTrue(handled)      # 命令被接住了，但机器人完全没反应
            self.assertEqual((replies,calls,t.rewards.claims()),([],[],[]))
            msg2=SimpleNamespace(content='/奖励帮助',extra={'guild_id':'g'},author_id='111',target_id='c',id='h',reply=reply)
            await t.rewards.handle(msg2,admin,call)
            self.assertNotIn('金球',replies[-1])
        finally:t.tearDown()

    async def test_reference_recovery_rejects_foreign_command(self):
        from khl import HTTPRequester
        t=RewardTests();t.setUp()
        try:
            async def call(req):
                if req.params['params']['msg_id']=='bad':raise HTTPRequester.APIRequestFailed('GET','message/view',{},40012,'invalid message')
                return {'channel_id':'other-channel','author':{'id':'222'},'quote':{'id':'foreign-image'}}
            msg=SimpleNamespace(id='m',target_id='c',author_id='111')
            with self.assertRaises(ValueError):await t.rewards.read_evidence(msg,'bad',call)
            self.assertFalse(t.rewards.claims())
        finally:t.tearDown()

    async def test_unbound_submitter_gets_specific_message_without_reading_api(self):
        t=RewardTests();t.setUp()
        try:
            replies=[]
            t.accounts.update('1','','')
            async def reply(s):replies.append(s)
            async def admin(m):return False
            async def call(req):raise AssertionError('unbound request must not fetch images')
            msg=SimpleNamespace(content='/奖励提交 紫球 | 1',extra={'guild_id':'g'},author_id='111',target_id='c',id='m',quote=SimpleNamespace(id='e'),reply=reply)
            await t.rewards.handle(msg,admin,call)
            self.assertIn('你尚未绑定游戏角色',replies[-1])
            self.assertFalse(t.rewards.claims())
        finally:t.tearDown()

    async def test_real_sdk_quote_id_and_kook_image_card(self):
        import json
        from khl.message import PublicQuotedMessage
        t=RewardTests();t.setUp()
        try:
            replies=[]
            raw_quote={'id':'actual-image-id','type':10,'content':'[]','author':{'id':'111'}}
            quote=PublicQuotedMessage(**raw_quote)
            # 此版本SDK仅识别旧字段rong_id，必须读取事件中的id。
            self.assertIsNone(quote.id)
            async def reply(s):replies.append(s)
            async def admin(m):return False
            async def call(req):
                self.assertEqual(req.params['params']['msg_id'],'actual-image-id')
                return {'id':'actual-image-id','type':10,'channel_id':'c','author':{'id':'111'},'attachments':None,'content':json.dumps([{'type':'card','modules':[{'type':'container','elements':[{'type':'image','src':'https://img.kookapp.cn/one.png'},{'type':'image','src':'https://img.kookapp.cn/two.png'}]}]}])}
            msg=SimpleNamespace(content='(met)111(met) /奖励提交 紫球 | 1 | (met)222(met)',extra={'guild_id':'g','quote':raw_quote},author_id='111',target_id='c',id='m',quote=quote,reply=reply)
            self.assertTrue(await t.rewards.handle(msg,admin,call))
            row=t.rewards.claims()[0]
            self.assertEqual(row['evidence'],'actual-image-id')
            self.assertEqual(len(row['data']['images']),2)
            self.assertEqual([p['user'] for p in row['data']['people']],['111','222'])
            self.assertIn('已提交',replies[-1])
        finally:t.tearDown()

    def test_image_validation_keeps_author_channel_and_actual_images_required(self):
        import json
        from rewards import evidence_images
        good={'type':10,'channel_id':'c','author':{'id':'111'},'content':json.dumps([{'type':'card','modules':[{'type':'image-group','elements':[{'type':'image','src':'https://img.kookapp.cn/proof.png'}]}]}])}
        self.assertEqual(len(evidence_images(good,'c','111')),1)
        for changed in ({'author':{'id':'222'}},{'channel_id':'other'},{'content':'not json'},{'content':'[{"type":"card","modules":[]}]'},{'type':9}):
            with self.subTest(changed=changed),self.assertRaises(ValueError):evidence_images({**good,**changed},'c','111')

    async def test_reply_auto_mention_is_recognized_and_team_mentions_preserved(self):
        for prefix in ('(met)111(met) ', '(met)111(met)\u00a0', '(met)111(met)\u200b '):
            with self.subTest(prefix=prefix):
                t=RewardTests();t.setUp()
                try:
                    replies=[]
                    async def reply(s):replies.append(s)
                    async def admin(m):return False
                    async def call(req):return {'type':2,'channel_id':'c','author':{'id':'111'},'content':'https://img.kookapp.cn/proof.png'}
                    msg=SimpleNamespace(content=prefix+'/奖励提交 紫球 | 1 | (met)222(met) (met)333(met)',extra={'guild_id':'g'},author_id='111',target_id='c',id='m',quote=SimpleNamespace(id='e'),reply=reply)
                    self.assertTrue(await t.rewards.handle(msg,admin,call))
                    row=t.rewards.claims()[0]
                    self.assertEqual([p['user'] for p in row['data']['people']],['111','222','333'])
                    self.assertEqual(sum(p['amount'] for p in row['data']['people']),2000000)
                    self.assertIn('已提交，等待管理员审核',replies[-1])
                    self.assertEqual(t.balance('1'),0)
                finally:t.tearDown()

    async def test_web_review_history_and_gear_endpoints(self):
        import aiohttp
        from aiohttp.test_utils import TestClient,TestServer
        from albion import Albion
        from dashboard import Dashboard
        async def deny(msg):return False
        async def no_send(req):raise AssertionError('no external sends')
        engine=Albion(None,deny,':memory:',send=no_send)
        dashboard=Dashboard(SimpleNamespace(albion=engine))
        client=TestClient(TestServer(dashboard.application()),cookie_jar=aiohttp.CookieJar(unsafe=True))
        await client.start_server();dashboard.port=client.port
        try:
            engine.accounts.import_members([{'Id':'p','Name':'P'}]);engine.accounts.update('p','111','')
            identifier=engine.rewards.submit('g','c','m','e','111','紫风',1,[],'https://img.kookapp.cn/proof.png')
            await client.get('/?key='+dashboard.token)
            origin={'Origin':f'http://127.0.0.1:{client.port}'}
            self.assertEqual((await client.get('/api/history')).status,200)
            r=await client.post('/api/reward-review',json={'id':identifier,'approve':True,'operator':'admin'},headers=origin)
            self.assertEqual(r.status,200)
            r=await client.post('/api/gear-clear',json={'member':'p','amount_m':'1.5','reason':'装备','operator':'admin','request_id':'one'},headers=origin)
            self.assertEqual(r.status,200)
            state=await (await client.get('/api/state')).json()
            self.assertEqual(state['members'][0]['balances'],{'coin':2500000})
            self.assertEqual(state['claims'][0]['status'],'approved')
            r=await client.post('/api/gear-clear',json={'member':'p','amount_m':'3','reason':'装备','operator':'admin','request_id':'two'},headers=origin)
            self.assertEqual(r.status,400)
            self.assertEqual(engine.accounts.roster()[0]['balances']['coin'],2500000)
        finally:await client.close();await engine.close()

    async def test_submit_requires_own_image_and_admin_review(self):
        t=RewardTests();t.setUp()
        try:
            replies=[];allowed=False
            async def reply(s):replies.append(s)
            async def admin(m):return allowed
            async def call(req):return {'type':2,'channel_id':'c','author':{'id':'111'},'content':'https://img.kookapp.cn/proof.png'}
            msg=SimpleNamespace(content='/奖励提交 紫球 | 2 | (met)222(met)',extra={'guild_id':'g'},author_id='111',target_id='c',id='m',quote=SimpleNamespace(id='e'),reply=reply)
            self.assertTrue(await t.rewards.handle(msg,admin,call))
            identifier=t.rewards.claims()[0]['id']
            msg.content='/奖励审核 '+identifier+' 通过'
            await t.rewards.handle(msg,admin,call)
            self.assertEqual(t.balance('1'),0)
            allowed=True
            await t.rewards.handle(msg,admin,call)
            self.assertEqual(t.balance('1'),2000000)
            self.assertEqual(t.balance('2'),2000000)
        finally:t.tearDown()

    async def test_giveaway_retry_never_credits_twice(self):
        t=RewardTests();t.setUp()
        giveaways=None
        try:
            fail=True
            async def request(req):
                if fail:raise OSError('notification failed')
                return {'msg_id':'result'}
            giveaways=Giveaways(None,':memory:',request=request)
            giveaways.reward_accounts=t.rewards
            item={'id':'draw','state':'selected','channel':'c','message':'m','prize':_T('⟦coin⟧2m'),'count':1,'deadline':time.time()-1,'winners':['111'],'candidates':['111'],'coin_amount':2000000,'format':'card-v6'}
            with self.assertRaises(OSError):await giveaways.settle(item)
            self.assertEqual(t.balance('1'),2000000)
            fail=False
            await giveaways.settle(item)
            self.assertEqual(t.balance('1'),2000000)
            self.assertEqual(item['state'],'done')
        finally:
            if giveaways:giveaways.store.db.close()
            t.tearDown()
