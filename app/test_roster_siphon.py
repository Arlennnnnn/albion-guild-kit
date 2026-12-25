import json,unittest
from types import SimpleNamespace
from albion import Albion
from dashboard import Dashboard
class RosterSiphon(unittest.IsolatedAsyncioTestCase):
 async def test_current_history_negative_exempt_exact_identity(self):
  async def deny(message):return False
  async def send(request):raise AssertionError('No messages allowed')
  engine=Albion(None,deny,':memory:',send=send)
  try:
   engine.accounts.import_members([{'Id':'one','Name':'ExactOne'},{'Id':'two','Name':'PastMember'},{'Id':'three','Name':'ExactOnf'}])
   engine.db.execute("UPDATE roster SET active=0 WHERE id='two'");engine.db.commit()
   engine.siphon.adjust('exactone',-123,'QA','QA','roster-siphon-1')
   engine.siphon.adjust('PastMember',456,'QA','QA','roster-siphon-2')
   engine.siphon.set_exempt('exactone',True,'QA')
   d=SimpleNamespace(albion=engine,store=engine.accounts)
   response=await Dashboard.state(d,SimpleNamespace(query={}))
   rows={m['id']:m for m in json.loads(response.text)['members']}
   self.assertEqual(rows['one']['siphon'],{'balance':-123,'exempt':True})
   self.assertEqual(rows['two']['siphon'],{'balance':456,'exempt':False})
   self.assertFalse(rows['two']['active'])
   self.assertEqual(rows['three']['siphon']['balance'],0)
   self.assertEqual(rows['one']['balances']['coin'],0)
  finally:await engine.close()
