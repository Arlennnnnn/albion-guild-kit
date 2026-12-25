import brand
from brand import T as _T
import sqlite3,unittest
import limited_cards as L
L.ROLE_ARTS['exemplar']='Exemplar'

def battle(bid=123456789,guildkit=5):
    players=[dict(name=f'Us{i}',guildName=_T('⟦game⟧'),kills=i,deaths=1,killFame=i*1000) for i in range(guildkit)]
    players+=[dict(name='Foe',guildName='PLAC',kills=3,deaths=9,killFame=5000)]
    return dict(albionId=bid,startedAt='2026-12-09T14:51:53Z',finishedAt='2026-12-09T15:07:50Z',totalPlayers=200,totalKills=412,totalFame=303607944,
        guilds=[dict(name='PLAC',alliance='WPZ',players=128,kills=91,deaths=191,killFame=81_000_000),
                dict(name=_T('⟦game⟧'),alliance='fuck',players=45,kills=98,deaths=47,killFame=65_800_000),
                dict(name='ZGZS',alliance='',players=29,kills=47,deaths=28,killFame=1)],players=players)

class LimitedCardsTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.roster={'us4':'P4','us0':'P0'}
        self._pf=L.PRESENT_FIRST;L.PRESENT_FIRST=True      # 下面多数用例测的是“在场先得”的旧规则
    def tearDown(self):L.PRESENT_FIRST=self._pf
    def test_default_puts_every_serial_in_pool(self):
        L.PRESENT_FIRST=False      # 上线规则：谁都不先得，全部进拆卡池
        r=L.issue_battle(self.db,battle(),self.roster,'力克 PLAC','',20,'admin')
        self.assertEqual((r['present'],r['pool']),(0,20))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM limited_cards WHERE source IS NULL').fetchone()[0],20)

    def test_voice_card_all_in_pool_with_chinese_word(self):
        r=L.issue_voice(self.db,'mabi3','圣经 · 别跑','',100,'admin',now=100)
        self.assertEqual((r['id'],r['present'],r['pool']),('voice:mabi3',0,100))      # 语录卡不按在场先得
        f=L.edition_detail(self.db,r['id'])['face']
        self.assertEqual((f['type'],f['word'],f['style'],f['audio'],f['speaker']),('voice','别跑','siren','voice/mabi3.m4a','Player003'))
        with self.assertRaises(L.LimitedError):L.issue_voice(self.db,'mabi3','x','',100,'a')     # 不能重印
        with self.assertRaises(L.LimitedError):L.issue_voice(self.db,'mabi1','x','',100,'a')     # 已删掉的那段
        self.assertEqual(len({v['style'] for v in L.VOICES.values()}),len(L.VOICES))              # 每张边框都不同

    def test_issue_gives_present_first_rest_in_pool(self):
        r=L.issue_battle(self.db,battle(),self.roster,'以少打多','45 打 128',20,'admin',now=100)
        self.assertEqual((r['present'],r['pool']),(5,15))
        d=L.edition_detail(self.db,r['id'])
        self.assertEqual(d['face']['us']['players'],45);self.assertEqual(d['face']['them']['name'],'PLAC');self.assertEqual(d['face']['minutes'],16)
        self.assertEqual([c['holder_name'] for c in d['cards'][:5]],['Us4','Us3','Us2','Us1','Us0'])   # 击杀声望高的编号靠前
        self.assertEqual(d['cards'][0]['holder_id'],'P4');self.assertEqual(d['cards'][1]['holder_id'],'')
        self.assertTrue(all(c['holder_name'] is None for c in d['cards'][5:]))
        self.assertEqual((d['present'],d['drawn'],d['left']),(5,0,15))
        self.assertEqual(L.member_cards(self.db,'P4')[0]['serial'],1)

    def test_players_counted_when_guild_entry_has_none(self):
        b=battle();b['guilds'][1].pop('players')
        self.assertEqual(L.battle_face(b)['us']['players'],5)

    def test_no_reprint_and_validation(self):
        L.issue_battle(self.db,battle(),self.roster,'一场','',20,'a')
        with self.assertRaises(L.LimitedError):L.issue_battle(self.db,battle(),self.roster,'再来','',30,'a')
        with self.assertRaises(L.LimitedError):L.issue_battle(self.db,battle(2),self.roster,'','',20,'a')
        with self.assertRaises(L.LimitedError):L.issue_battle(self.db,battle(3),self.roster,'太多','',9999,'a')
        with self.assertRaises(L.LimitedError):L.issue_battle(self.db,battle(4,guildkit=12),self.roster,'不够','',12,'a')
        with self.assertRaises(L.LimitedError):L.issue_battle(self.db,battle(5,guildkit=0),self.roster,'没人','',20,'a')
        self.assertEqual(L.issued_refs(self.db),{'123456789'})

    def test_edit_and_revoke(self):
        eid=L.issue_battle(self.db,battle(),self.roster,'一场','',20,'a')['id']
        L.update_text(self.db,eid,'改名','一句话')
        self.assertEqual(L.editions(self.db)[0]['title'],'改名')
        self.db.execute("UPDATE limited_cards SET holder_name='X',source='pool' WHERE edition=? AND serial=20",(eid,))
        with self.assertRaises(L.LimitedError):L.revoke(self.db,eid)
        self.db.execute("UPDATE limited_cards SET holder_name=NULL,source=NULL WHERE edition=? AND serial=20",(eid,))
        L.revoke(self.db,eid)
        self.assertEqual(L.editions(self.db),[])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM limited_cards').fetchone()[0],0)

if __name__=='__main__':unittest.main()


class LimitedKindsTest(unittest.TestCase):
    """2026-12-11：事件卡和战利品卡。"""
    def setUp(self):
        self._pf=L.PRESENT_FIRST;L.PRESENT_FIRST=True;self.addCleanup(setattr,L,'PRESENT_FIRST',self._pf)      # 这些用例测“在场先得”的旧规则
        self.db=sqlite3.connect(':memory:');self.roster={'us4':'P4','us0':'P0','alpha':'PA'}

    def test_wipe_uses_battle_and_english_quote(self):
        r=L.issue_wipe(self.db,battle(),self.roster,'We will be back','翻车夜','',20,'admin',now=100)
        f=L.edition_detail(self.db,r['id'])['face']
        self.assertEqual((r['id'],f['type'],f['day'],f['kills'],f['deaths'],f['quote']),('wipe:123456789','wipe','2026-12-09',98,47,'We will be back'))
        with self.assertRaises(L.LimitedError):L.issue_wipe(self.db,battle(1),self.roster,'下次再来','x','',20,'a')    # 卡面不印中文

    def test_commander_from_kill(self):
        row=dict(event_id=77,bj_day='2026-12-10',killer_name='Us4',killer_ip=1400,killer_weapon='T8_MAIN_DAGGER',victim_name='BigCall',victim_guild='PLAC',victim_ip=1500,victim_weapon='T8_2H_MACE',fame=900000)
        event={'Killer':{'Name':'Us4','GuildName':_T('⟦game⟧')},'Participants':[{'Name':'Foe','GuildName':'X','DamageDone':9},{'Name':'Us0','GuildName':_T('⟦game⟧'),'DamageDone':5},{'Name':'Us4','GuildName':_T('⟦game⟧'),'DamageDone':1}]}
        r=L.issue_commander(self.db,row,event,self.roster,'斩首','',20,'admin',now=100)
        d=L.edition_detail(self.db,r['id'])
        self.assertEqual((r['id'],r['present'],d['face']['type'],d['face']['victim'],d['face']['players']),('commander:77',2,'commander','BigCall',2))
        self.assertEqual([(c['holder_name'],c['holder_id']) for c in d['cards'][:2]],[('Us4','P4'),('Us0','P0')])    # 最后一击排第一
        stored={'killer':{'name':'Us0','guild':_T('⟦game⟧')},'participants':[{'name':'Healer','guild':'PLAC','damage':0},{'name':'Us4','guild':_T('⟦game⟧'),'damage':300}]}   # 机器人存的精简格式
        self.assertEqual([m['name'] for m in L.kill_members(stored,self.roster)],['Us0','Us4'])

    def test_festival_by_day_and_count_and_loot(self):
        import json
        self.db.execute('CREATE TABLE roster(id TEXT PRIMARY KEY,name TEXT,active INTEGER,kook TEXT,note TEXT)')
        self.db.execute("INSERT INTO roster VALUES('PA','Alpha',1,'','')")
        self.db.execute('CREATE TABLE squad_snapshots(battle TEXT PRIMARY KEY,data TEXT)')
        snap=dict(albionId=9,startedAt='2026-12-25T13:00:00Z',finishedAt='2026-12-25T13:20:00Z',totalPlayers=50,totalKills=10,totalFame=1,
            guilds=[dict(name=_T('⟦game⟧'),players=2,kills=7,deaths=1,killFame=1),dict(name='PLAC',players=9,kills=1,deaths=7,killFame=1)],
            players=[dict(name='Alpha',guildName=_T('⟦game⟧'),kills=5,deaths=0,killFame=500),dict(name='Beta',guildName=_T('⟦game⟧'),kills=2,deaths=1,killFame=200)])
        self.db.execute('INSERT INTO squad_snapshots VALUES(?,?)',('9',json.dumps(snap)))
        r=L.issue_festival(self.db,'xmas','2026-12-25',self.roster,'圣诞夜','',20,'admin',now=100)
        f=L.edition_detail(self.db,r['id'])['face']
        self.assertEqual((r['id'],f['players'],f['kills'],r['present']),('xmas:2026-12-25',2,7,2))
        with self.assertRaises(L.LimitedError):L.issue_festival(self.db,'cny','2026-12-26',self.roster,'x','',20,'a')   # 那天没出勤
        c=L.issue_count(self.db,dict(count=10000,goal=10000,day='2026-12-20',label='GUILD KILLS',unit='KILLS',title_en='THE 10K MARK',by=_T('⟦guild_en⟧')),'Alpha',self.roster,'一万杀','',30,'admin',now=100)
        self.assertEqual((c['present'],L.edition_detail(self.db,c['id'])['face']['title']),(1,'THE 10K MARK'))
        with self.assertRaises(L.LimitedError):L.issue_count(self.db,dict(count=5,day='2026-12-20',label='公会'),'',self.roster,'x','',30,'a')
        with self.assertRaises(L.LimitedError):L.issue_count(self.db,dict(count=6,day='2026-12-20'),'Nobody',self.roster,'x','',30,'a')
        members=[dict(name='Alpha',player_id='PA')]
        lo=L.issue_loot(self.db,'t8_mount_mammoth_battle@1','BigCall','PLAC','3500000','2026-12-24',members,'kill-77','猛犸','',20,'admin',now=100)
        f=L.edition_detail(self.db,lo['id'])['face']
        self.assertEqual((lo['id'],f['item'],f['cat'],f['value'],f['type']),('loot:kill-77:T8_MOUNT_MAMMOTH_BATTLE@1','T8_MOUNT_MAMMOTH_BATTLE@1','MOUNT',3500000,'loot'))
        with self.assertRaises(L.LimitedError):L.issue_loot(self.db,'猛犸','B','','1','2026-12-24',members,'x','t','',20,'a')


class RoleCardTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE roster(id TEXT,name TEXT,active INTEGER)')
        self.db.executemany('INSERT INTO roster VALUES(?,?,?)',[('p1','Exemplar',1),('p2','Gone',0)])
    def test_first_serial_goes_to_member_rest_in_pool(self):
        r=L.issue_role(self.db,'exemplar',20,'admin',first_to='exemplar',now=100)
        self.assertEqual((r['id'],r['first_to'],r['pool']),('role:exemplar','Exemplar',19))
        self.assertEqual(self.db.execute("SELECT holder_id,holder_name,source FROM limited_cards WHERE serial=1").fetchone(),('p1','Exemplar','grant'))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM limited_cards WHERE source IS NULL').fetchone()[0],19)
        f=L.edition_detail(self.db,r['id'])['face'];self.assertEqual((f['type'],f['art'],f['sig']),('role','exemplar','Exemplar'))
        self.assertEqual([c['edition'] for c in L.member_cards(self.db,'p1')],['role:exemplar'])
        with self.assertRaises(L.LimitedError):L.issue_role(self.db,'exemplar',20,'admin')        # 不能重印
    def test_rejects_unknown_art_inactive_member_and_bad_total(self):
        with self.assertRaises(L.LimitedError):L.issue_role(self.db,'nobody',20,'a')
        with self.assertRaises(L.LimitedError):L.issue_role(self.db,'exemplar',20,'a',first_to='Gone')
        with self.assertRaises(L.LimitedError):L.issue_role(self.db,'exemplar',1,'a')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM sqlite_master WHERE name=\'limited_editions\'').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM limited_editions').fetchone()[0],0)
