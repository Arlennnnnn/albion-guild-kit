import brand
from brand import T as _T
import sqlite3,unittest
from datetime import datetime,timezone
from types import SimpleNamespace
from unittest.mock import patch
from guild_membership import record_albiondb,observe_roster,mark_checked,membership_report,parse_public_history,MembershipTracker

NOW=datetime(2026,11,16,12,tzinfo=timezone.utc).timestamp()
class GuildMembershipTests(unittest.TestCase):
 def setUp(self):self.db=sqlite3.connect(':memory:')
 def tearDown(self):self.db.close()
 def test_earliest_guildkit_spell_wins_over_rejoin_and_other_guild(self):
  rows=[{'guild':_T('⟦game⟧'),'first_seen_day':'2026-08-10'},{'guild':_T('⟦game⟧'),'first_seen_day':'2024-06-24'},{'guild':_T('⟦game⟧ 055'),'first_seen_day':'2023-01-01'}]
  record_albiondb(self.db,'one','Player',rows,now=NOW)
  report=membership_report(self.db,'one',NOW)
  self.assertEqual(report['first_seen_day'],'2024-06-24');self.assertEqual(report['days'],875)
  self.assertEqual(report['source'],'albiondb');self.assertFalse(report['continuous'])
  self.assertIsNone(membership_report(self.db,'another',NOW))
  self.assertFalse(self.db.execute("SELECT name FROM sqlite_master WHERE name IN ('journal','honor_membership_evidence')").fetchall())
 def test_missing_history_uses_persistent_current_join_detection(self):
  self.assertEqual(observe_roster(self.db,[{'Id':'one','Name':'Player'}],NOW),['one'])
  mark_checked(self.db,'one','no_history',NOW)
  self.assertEqual(membership_report(self.db,'one',NOW)['days'],0)
  observe_roster(self.db,[{'Id':'one','Name':'Player'}],NOW+86400)
  self.assertEqual(membership_report(self.db,'one',NOW+86400)['days'],1)
  self.assertEqual(membership_report(self.db,'one',NOW)['source'],'site_observed')
 def test_rejoin_resets_local_time_without_erasing_earliest_history(self):
  observe_roster(self.db,[{'Id':'one','Name':'A'}],NOW-86400)
  record_albiondb(self.db,'one','A',[{'guild':_T('⟦game⟧'),'first_seen_day':'2024-06-24'}],NOW)
  observe_roster(self.db,[{'Id':'two','Name':'B'}],NOW)
  observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW+3*86400)
  self.assertEqual(membership_report(self.db,'one',NOW+3*86400)['first_seen_day'],'2024-06-24')
  self.assertEqual(self.db.execute("SELECT current_join_at FROM guild_membership_tracking WHERE member='one'").fetchone()[0],NOW+3*86400)
 def test_failed_roster_and_future_dates_cannot_replace_records(self):
  observe_roster(self.db,[{'Id':'one','Name':'A'}],NOW)
  with self.assertRaises(ValueError):observe_roster(self.db,[],NOW)
  with self.assertRaises(ValueError):record_albiondb(self.db,'one','A',[{'guild':_T('⟦game⟧'),'first_seen_day':'2099-01-01'}],NOW)
  self.assertEqual(self.db.execute('SELECT active FROM guild_membership_tracking').fetchone()[0],1)
 def test_login_required_is_not_no_history(self):
  self.assertEqual(parse_public_history('Login required to view this history')[0],'needs_login')
  html=_T('<table><tr><th>GUILD</th><th>FIRST SEEN</th></tr><tr><td>⟦game⟧</td><td>Jun 24, 2024</td></tr><tr><td>⟦game⟧</td><td>Aug 10, 2026</td></tr></table>')
  status,rows=parse_public_history(html);self.assertEqual(status,'found');self.assertEqual(len(rows),2)
 def test_beijing_calendar_day_not_browser_timezone(self):
  record_albiondb(self.db,'one','A',[{'guild':_T('⟦game⟧'),'first_seen_day':'2026-11-16'}],NOW)
  later=datetime(2026,11,16,16,tzinfo=timezone.utc).timestamp()
  self.assertEqual(membership_report(self.db,'one',later)['days'],1)

class MembershipPolling(unittest.IsolatedAsyncioTestCase):
 async def test_new_member_is_checked_and_auth_failure_keeps_site_fallback(self):
  db=sqlite3.connect(':memory:')
  class Source:
   async def get(self,*args,**kwargs):return [{'Id':'new','Name':'NewPlayer'}]
  dashboard=SimpleNamespace(albion=SimpleNamespace(source=Source()),mass=SimpleNamespace(_store=lambda:SimpleNamespace(db=db)))
  with patch('guild_membership.fetch_public_history',return_value=('needs_login',[])) as provider:
   await MembershipTracker(dashboard).poll();provider.assert_called_once_with('NewPlayer')
  self.assertEqual(membership_report(db,'new')['source'],'site_observed')
  self.assertEqual(db.execute('SELECT history_status FROM guild_membership_tracking').fetchone()[0],'needs_login')
  db.close()

class MembershipTimelineTests(unittest.TestCase):
 def setUp(self):self.db=sqlite3.connect(':memory:')
 def tearDown(self):self.db.close()
 def kinds(self,member='one'):return [r[0] for r in self.db.execute('SELECT kind FROM guild_membership_events WHERE member=? ORDER BY at',(member,))]
 def test_leave_and_return_are_recorded_and_first_join_kept(self):
  from guild_membership import membership_timeline
  observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW-30*86400)
  observe_roster(self.db,[{'Id':'two','Name':'B'}],NOW-20*86400)
  self.assertEqual(observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW),['one'])
  self.assertEqual(self.kinds(),['join','leave','return'])
  report=membership_report(self.db,'one',NOW)
  self.assertEqual(report['source'],'site_observed');self.assertEqual(report['days'],30)
  self.assertEqual(report['returned_day'],'2026-11-16');self.assertEqual(report['leave_count'],1)
  self.assertEqual(self.db.execute("SELECT history_status FROM guild_membership_tracking WHERE member='one'").fetchone()[0],'pending')
  self.assertEqual(len(membership_timeline(self.db,'two')),1)
 def test_short_roster_gap_is_not_a_leave(self):
  observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW)
  observe_roster(self.db,[{'Id':'two','Name':'B'}],NOW+900)
  self.assertEqual(observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW+1800),[])
  self.assertEqual(self.kinds(),['join'])
  self.assertEqual(self.db.execute("SELECT current_join_at FROM guild_membership_tracking WHERE member='one'").fetchone()[0],NOW)
  self.assertIsNone(membership_report(self.db,'one',NOW+1800)['returned_day'])
 def test_albiondb_earliest_still_wins_after_return(self):
  observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW-10*86400)
  observe_roster(self.db,[{'Id':'two','Name':'B'}],NOW-5*86400)
  observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW)
  record_albiondb(self.db,'one','A',[{'guild':_T('⟦game⟧'),'first_seen_day':'2024-06-24'}],NOW)
  report=membership_report(self.db,'one',NOW)
  self.assertEqual(report['first_seen_day'],'2024-06-24');self.assertEqual(report['returned_day'],'2026-11-16')
 def test_weekly_full_recheck_queues_everyone_once_a_week(self):
  from guild_membership import queue_full_recheck
  observe_roster(self.db,[{'Id':'one','Name':'A'},{'Id':'two','Name':'B'}],NOW-30*86400)
  observe_roster(self.db,[{'Id':'two','Name':'B'}],NOW-20*86400)
  mark_checked(self.db,'one','needs_login',NOW-20*86400);mark_checked(self.db,'two','found',NOW-20*86400)
  self.assertTrue(queue_full_recheck(self.db,NOW))
  self.assertEqual({r[0] for r in self.db.execute("SELECT member FROM guild_membership_tracking WHERE history_status='pending'")},{'one','two'})
  mark_checked(self.db,'one','found',NOW+60)
  self.assertFalse(queue_full_recheck(self.db,NOW+6*86400))
  self.assertEqual(self.db.execute("SELECT history_status FROM guild_membership_tracking WHERE member='one'").fetchone()[0],'found')
  self.assertTrue(queue_full_recheck(self.db,NOW+7*86400))

class MembershipPollingWeekly(unittest.IsolatedAsyncioTestCase):
 async def test_poll_rechecks_members_who_have_left(self):
  db=sqlite3.connect(':memory:')
  observe_roster(db,[{'Id':'old','Name':'Gone'},{'Id':'cur','Name':'Here'}],NOW)
  observe_roster(db,[{'Id':'cur','Name':'Here'}],NOW+3*86400)
  mark_checked(db,'old','needs_login',NOW);mark_checked(db,'cur','found',NOW+3*86400)
  class Source:
   async def get(self,*args,**kwargs):return [{'Id':'cur','Name':'Here'}]
  dashboard=SimpleNamespace(albion=SimpleNamespace(source=Source()),mass=SimpleNamespace(_store=lambda:SimpleNamespace(db=db)))
  with patch('guild_membership.fetch_public_history',return_value=('found',[{'guild':_T('⟦game⟧'),'first_seen_day':'2025-01-02'}])) as provider:
   await MembershipTracker(dashboard).poll()
  self.assertEqual(sorted(c.args[0] for c in provider.call_args_list),['Gone','Here'])
  self.assertEqual(membership_report(db,'old')['first_seen_day'],'2025-01-02')
  db.close()

class MembershipEarliestSource(unittest.TestCase):
 def test_site_observation_wins_when_albiondb_saw_join_later(self):
  db=sqlite3.connect(':memory:')
  observe_roster(db,[{'Id':'one','Name':'A'}],NOW-12*86400)
  record_albiondb(db,'one','A',[{'guild':_T('⟦game⟧'),'first_seen_day':'2026-11-15'}],NOW)
  report=membership_report(db,'one',NOW)
  self.assertEqual(report['source'],'site_observed');self.assertEqual(report['first_seen_day'],'2026-11-04')
  record_albiondb(db,'one','A',[{'guild':_T('⟦game⟧'),'first_seen_day':'2024-06-24'}],NOW)
  self.assertEqual(membership_report(db,'one',NOW)['source'],'albiondb')
  db.close()
