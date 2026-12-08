"""DB-independent admin user-management regression tests.
The application routes use a mocked psycopg connection; no PostgreSQL needed.
"""
import os
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault('SESSION_SECRET','build-test-only-not-for-production-0000000000000000')
import app as app_module

ADMIN={'id':1,'is_admin':True,'active':True}
OTHER={'id':4,'is_admin':False,'active':True}
BASE='https://booking.example.test'

class UserManagementTests(unittest.TestCase):
 def setUp(self):
  self.client=app_module.app.test_client()
  with self.client.session_transaction(base_url=BASE) as session:
   session['csrf']='test-csrf'

 def call(self,path,method='POST',payload=None,token='test-csrf'):
  return self.client.open(path,method=method,base_url=BASE,headers={'X-CSRF-Token':token},json=payload)

 def test_password_policy_and_csrf(self):
  with patch.object(app_module,'user',return_value=ADMIN), patch.object(app_module,'PASSWORD_MIN_LENGTH',14):
   response=self.call('/api/users/2/password',payload={'password':'too-short'})
   self.assertEqual(response.status_code,400)
   self.assertIn('14',response.get_json()['error'])
   response=self.call('/api/users/2/password',payload={'password':'valid-password-1234'},token='wrong')
   self.assertEqual(response.status_code,403)

 def test_nonadmin_cannot_change_password_or_delete(self):
  with patch.object(app_module,'user',return_value=OTHER):
   self.assertEqual(self.call('/api/users/2/password',payload={'password':'valid-password-1234'}).status_code,403)
   self.assertEqual(self.call('/api/users/2',method='DELETE').status_code,403)

 def test_password_reset_replaces_hash_and_increments_sessions_without_resetting_mfa(self):
  connection=MagicMock()
  connection.execute.return_value.fetchone.return_value={'id':2,'active':True}
  with patch.object(app_module,'user',return_value=ADMIN), patch.object(app_module,'db') as pool, \
       patch.object(app_module,'ph',**{'hash.return_value':'test-argon2-hash'}):
   pool.return_value.__enter__.return_value=connection
   response=self.call('/api/users/2/password',payload={'password':'correct-horse-123'})
   self.assertEqual(response.status_code,200)
   self.assertFalse(response.get_json()['logout'])
  queries=[x.args[0] for x in connection.execute.call_args_list]
  self.assertIn('session_version=session_version+1',queries[-1])
  self.assertNotIn('totp_secret',queries[-1])
  self.assertEqual(connection.execute.call_args_list[-1].args[1],('test-argon2-hash',2))

 def test_password_reset_on_self_requires_relogin(self):
  connection=MagicMock();connection.execute.return_value.fetchone.return_value={'id':1,'active':True}
  with patch.object(app_module,'user',return_value=ADMIN),patch.object(app_module,'db') as pool,patch.object(app_module,'ph',**{'hash.return_value':'dummy-hash'}):
   pool.return_value.__enter__.return_value=connection
   response=self.call('/api/users/1/password',payload={'password':'correct-horse-123'})
   self.assertEqual(response.status_code,200)
   self.assertTrue(response.get_json()['logout'])

 def test_cannot_delete_own_account(self):
  with patch.object(app_module,'user',return_value=ADMIN):
   self.assertEqual(self.call('/api/users/1',method='DELETE').status_code,403)

 def deletion_connection(self,used,admin=False,active=True,count=2):
  connection=MagicMock()
  # advisory lock, SELECT target, optional COUNT admins, EXISTS bookings,
  # and UPDATE/DELETE follow. All fake: no production DB access.
  def execute(query,*params):
   res=MagicMock()
   if 'SELECT id,username,is_admin,active FROM users' in query:
    res.fetchone.return_value={'id':2,'username':'alice','is_admin':admin,'active':active}
   elif 'SELECT COUNT(*) AS n FROM users' in query:
    res.fetchone.return_value={'n':count}
   elif 'SELECT EXISTS(SELECT 1 FROM bookings' in query:
    res.fetchone.return_value={'used':used}
   return res
  connection.execute.side_effect=execute
  return connection

 def test_last_active_admin_cannot_be_deleted(self):
  connection=self.deletion_connection(used=False,admin=True,count=1)
  with patch.object(app_module,'user',return_value=ADMIN),patch.object(app_module,'db') as pool:
   pool.return_value.__enter__.return_value=connection
   response=self.call('/api/users/2',method='DELETE')
   self.assertEqual(response.status_code,409)
   self.assertIn('letzte',response.get_json()['error'])

 def test_delete_without_bookings_is_physical(self):
  connection=self.deletion_connection(used=False)
  with patch.object(app_module,'user',return_value=ADMIN),patch.object(app_module,'db') as pool:
   pool.return_value.__enter__.return_value=connection
   response=self.call('/api/users/2',method='DELETE')
   self.assertEqual(response.status_code,200)
   self.assertFalse(response.get_json()['preserved_bookings'])
  queries=[call.args[0] for call in connection.execute.call_args_list]
  self.assertIn('DELETE FROM users WHERE id=%s',queries)

 def test_delete_with_bookings_anonymises_and_revokes_push(self):
  connection=self.deletion_connection(used=True)
  with patch.object(app_module,'user',return_value=ADMIN),patch.object(app_module,'db') as pool,patch.object(app_module,'ph',**{'hash.return_value':'dummy-hash'}):
   pool.return_value.__enter__.return_value=connection
   response=self.call('/api/users/2',method='DELETE')
   self.assertEqual(response.status_code,200)
   self.assertTrue(response.get_json()['preserved_bookings'])
  queries=[call.args[0] for call in connection.execute.call_args_list]
  self.assertTrue(any('UPDATE users SET username=%s' in q for q in queries))
  self.assertTrue(any('DELETE FROM push_subscriptions' in q for q in queries))
  self.assertFalse(any(q.strip().startswith('DELETE FROM bookings') for q in queries))

 def test_previous_sessions_are_revoked_after_password_change(self):
  connection=MagicMock()
  connection.execute.return_value.fetchone.return_value={
   'id':2,'username':'alice','display_name':'Alice','is_admin':False,
   'active':True,'totp_enabled':True,'session_version':2}
  with patch.object(app_module,'db') as pool:
   pool.return_value.__enter__.return_value=connection
   with self.client.session_transaction(base_url=BASE) as session:
    session['uid']=2;session['mfa_ok']=True;session['session_version']=1
   response=self.client.get('/api/session',base_url=BASE)
   self.assertEqual(response.status_code,200)
   self.assertIsNone(response.get_json()['user'])
   self.assertEqual(response.get_json()['step'],'login')

 def test_schema_migration_fields_are_present(self):
  from pathlib import Path
  source=(Path(__file__).parent.parent/'schema.sql').read_text(encoding='utf-8')
  self.assertIn('ADD COLUMN IF NOT EXISTS deleted_at',source)
  self.assertIn('ADD COLUMN IF NOT EXISTS session_version',source)

if __name__=='__main__': unittest.main()
