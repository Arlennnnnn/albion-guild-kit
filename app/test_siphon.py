import asyncio
from datetime import datetime,timedelta
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from albion import Albion
from siphon import BJ
from siphon_excel import combine,parse_rows

HEADER=['日期','玩家','原因','数量']
def rows(*values):return {'流水':[HEADER,*values]}
A=['2026-09-01 12:00:00','Player','存入',10]
B=['2026-09-01 13:00:00','Player','取出',-14]


class ParserTests(unittest.TestCase):
    def test_multiset_overlap_and_explicit_resolution(self):
        data={'one':rows(A,A,B),'two':rows(A,B)}
        with patch('siphon_excel.read_excel',side_effect=lambda b,n:data[n]):r=combine([('one',b'1'),('two',b'2')])
        self.assertEqual((r['raw'],r['unique'],r['duplicates']),(5,3,2))
        self.assertEqual(len(r['ambiguous']),1)
        base=r['ambiguous'][0]['base']
        with patch('siphon_excel.read_excel',side_effect=lambda b,n:data[n]):resolved=combine([('one',b'1'),('two',b'2')],{base:1})
        self.assertEqual((resolved['unique'],resolved['duplicates']),(2,3))
    def test_invalid_direction_formula_and_timestamp_do_not_silently_import(self):
        good,bad=parse_rows(rows(A,['bad','Player','存入',1],['2026-09-01','Player','取出',10],['2026-09-01','=unsafe','存入',1]),'bad.xlsx')
        self.assertEqual(len(good),1);self.assertEqual(len(bad),3)
    def test_case_insensitive_player_and_excel_time_rounding(self):
        a=['2026-09-01 12:00:00','PLAYER','存入',10]
        with patch('siphon_excel.read_excel',side_effect=lambda b,n:rows(A) if n=='a' else rows(a)):
            r=combine([('a',b'a'),('b',b'b')])
        self.assertEqual(r['unique'],1)


class SiphonTests(unittest.IsolatedAsyncioTestCase):
    async def test_http_upload_origin_confirmation_and_original_download(self):
        import aiohttp
        from aiohttp.test_utils import TestClient,TestServer
        from dashboard import Dashboard
        d=Dashboard(SimpleNamespace(albion=self.engine))
        client=TestClient(TestServer(d.application()),cookie_jar=aiohttp.CookieJar(unsafe=True))
        await client.start_server();d.port=client.port
        try:
            await client.get('/?key='+d.token)
            def data():
                f=aiohttp.FormData();f.add_field('files',b'fixture',filename='weekly.xlsx',content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');return f
            r=await client.post('/api/siphon-upload',data=data());self.assertEqual(r.status,403)
            origin={'Origin':f'http://127.0.0.1:{client.port}'}
            with patch('siphon_excel.read_excel',return_value=rows(A,B)):
                r=await client.post('/api/siphon-upload',data=data(),headers=origin)
            self.assertEqual(r.status,200);p=await r.json();self.assertEqual(p['new'],2)
            r=await client.post('/api/siphon-commit',json={'token':p['token'],'operator':'admin'},headers=origin)
            self.assertEqual(r.status,200);self.assertEqual(self.stock(),-4)
            import hashlib
            r=await client.get('/api/siphon-file/'+hashlib.sha256(b'fixture').hexdigest())
            self.assertEqual(await r.read(),b'fixture')
            r=await client.get('/api/siphon-ledger?key=player&page=1')
            self.assertEqual((await r.json())['total'],2)
        finally:await client.close()

    async def asyncSetUp(self):
        self.sent=[];self.fail_at=None
        async def deny(msg):return False
        async def send(req):
            if self.fail_at is not None and len(self.sent)==self.fail_at:raise OSError('test transport')
            self.sent.append(req.params['json']);return {'msg_id':str(len(self.sent))}
        self.engine=Albion(None,deny,':memory:',send=send)
        self.engine.accounts.import_members([{'Id':'p','Name':'Player'},{'Id':'q','Name':'Other'}])
        self.engine.accounts.update('p','111','')
        self.s=self.engine.siphon
    async def asyncTearDown(self):await self.engine.close()
    def preview(self,data=None):
        with patch('siphon_excel.read_excel',return_value=data or rows(A,B)):
            return self.s.preview([('week.xlsx',b'fixture')])
    def stock(self):return next(m['balance'] for m in self.s.accounts() if m['key']=='player')
    def configure(self):
        c=self.s.config();c.update(enabled=True,guild='g',channel='c');self.s.configure(c)
    async def test_commit_repeat_overlapping_and_void_reimport(self):
        p=self.preview();r=self.s.commit(p['token'],'admin')
        self.assertEqual(self.stock(),-4)
        self.assertEqual(r,self.s.commit(p['token'],'admin'))
        p=self.preview();self.assertEqual(p['new'],0)
        with self.assertRaises(ValueError):self.s.commit(p['token'],'admin')
        self.s.void(r['id'],'admin','导错');self.s.void(r['id'],'admin','重试')
        self.assertEqual(self.stock(),0)
        self.s.commit(self.preview()['token'],'admin');self.assertEqual(self.stock(),-4)
        self.assertEqual(len(self.s.ledger()['rows']),4)
    async def test_errors_and_unresolved_same_second_block_whole_batch(self):
        p=self.preview(rows(A,['2026-09-01','Player','取出',4]))
        with self.assertRaises(ValueError):self.s.commit(p['token'],'admin')
        p=self.preview(rows(A,A))
        with self.assertRaises(ValueError):self.s.commit(p['token'],'admin')
        base=p['ambiguous'][0]['base'];self.s.commit(p['token'],'admin',{base:1})
        self.assertEqual(self.stock(),10)
        p=self.preview(rows(A,A));self.assertEqual(p['new'],0)
    async def test_manual_adjustment_is_idempotent_and_no_coin_effect(self):
        self.s.adjust('Player',-9,'更正','admin','one')
        self.s.adjust('Player',-9,'更正','admin','one')
        with self.assertRaises(ValueError):self.s.adjust('Player',10,'更正','admin','one')
        self.assertEqual(self.stock(),-9)
        self.assertEqual(self.engine.accounts.roster()[0]['balances']['coin'],0)
    async def test_weekly_catchup_restart_and_bound_mentions_only(self):
        self.s.commit(self.preview()['token'],'admin');self.configure()
        now=datetime.now(BJ);monday=(now+timedelta(days=(7-now.weekday())%7+7)).replace(hour=21,minute=0,second=0)
        await self.s.tick(monday)
        self.assertTrue(self.sent)
        self.assertIn('(met)111(met)',self.sent[0]['content'])
        self.assertIn('补缴 4',self.sent[0]['content'])
        count=len(self.sent);await self.s.tick(monday);self.assertEqual(len(self.sent),count)
    async def test_notification_retries_from_confirmed_page_and_pauses_when_disabled(self):
        self.engine.accounts.import_members([{'Id':str(i),'Name':'M'+str(i)} for i in range(40)])
        for i in range(40):self.s.adjust('M'+str(i),-1,'测试','admin','negative-'+str(i))
        self.configure();self.s.notify('one');self.fail_at=1
        await self.s.tick();self.assertEqual(len(self.sent),1)
        self.assertEqual(self.s.state()['jobs'][0]['next_page'],1)
        self.fail_at=None
        self.engine.db.execute('UPDATE siphon_jobs SET next_try=0');self.engine.db.commit()
        await self.s.tick();self.assertEqual(len(self.sent),3)
        self.assertEqual(self.s.state()['jobs'][0]['state'],'sent')

    async def test_only_negative_sorted_debt_and_unbound_game_id_only(self):
        self.s.adjust('Player',-4,'测试','admin','p')
        self.s.adjust('Other',-90,'测试','admin','q')
        self.s.adjust('Positive',100,'测试','admin','positive')
        content=self.s.notification_pages()[0]
        self.assertLess(content.index('Other'),content.index('Player'))
        self.assertIn('(met)111(met)',content)
        self.assertNotIn('Positive',content)
        self.assertNotIn('未绑定',content)
        self.assertNotIn('无法@',content)

    async def test_no_negative_members_produces_no_reminder(self):
        self.s.adjust('Player',5,'测试','admin','positive')
        self.assertEqual(self.s.notification_pages(),[])
    async def test_member_query_private(self):
        self.s.commit(self.preview()['token'],'admin')
        async def reply(s):pass
        msg=SimpleNamespace(content='/我的虹吸',author_id='111',target_id='c',reply=reply)
        await self.s.handle(msg)
        self.assertEqual(self.sent[-1]['temp_target_id'],'111')
        self.assertIn('库存 -4',self.sent[-1]['content'])

    async def test_siphon_command_positive_stock_is_self_only(self):
        self.s.adjust('Player',20,'测试','admin','self-query')
        replies=[]
        async def reply(s):replies.append(s)
        msg=SimpleNamespace(content='(met)111(met) /虹吸',author_id='111',target_id='c',reply=reply)
        self.assertTrue(await self.s.handle(msg))
        self.assertEqual(self.sent[-1]['temp_target_id'],'111')
        self.assertIn('库存 20',self.sent[-1]['content'])
        self.assertEqual(self.s.notification_pages(),[])
        count=len(self.sent);msg.content='/虹吸 Other'
        await self.s.handle(msg);self.assertEqual(len(self.sent),count)
        msg.content='/虹吸';msg.author_id='unbound'
        await self.s.handle(msg);self.assertEqual(len(self.sent),count)
        self.assertIn('尚未绑定',replies[-1])

