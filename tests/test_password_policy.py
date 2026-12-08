"""PASSWORD_MIN_LENGTH integration tests; do not require a real database."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SESSION_SECRET','build-test-only-not-for-production-0000000000000000')
import app as app_module


class PasswordPolicyTest(unittest.TestCase):
 def setUp(self):
  self.client=app_module.app.test_client()

 def test_default_and_custom_values(self):
  with patch.dict(os.environ, {}, clear=False):
   os.environ.pop('PASSWORD_MIN_LENGTH',None)
   self.assertEqual(app_module.configured_password_min_length(),14)
  for value in ('8','12','14','32','128'):
   with self.subTest(value=value), patch.dict(os.environ, {'PASSWORD_MIN_LENGTH':value}):
    self.assertEqual(app_module.configured_password_min_length(),int(value))

 def test_invalid_policy_fails_closed(self):
  for value in ('0','7','129','-1','none','12.5',''):
   with self.subTest(value=value), patch.dict(os.environ, {'PASSWORD_MIN_LENGTH':value}):
    with self.assertRaisesRegex(RuntimeError,'PASSWORD_MIN_LENGTH'):
     app_module.configured_password_min_length()

 def test_policy_exposed_for_browser(self):
  with patch.object(app_module,'PASSWORD_MIN_LENGTH',12):
   response=self.client.get('/api/session',base_url='https://example.test')
   self.assertEqual(response.status_code,200)
   self.assertEqual(response.get_json()['password_min_length'],12)

 def test_html_and_js_support_dynamic_minimum(self):
  html=self.client.get('/',base_url='https://example.test').get_data(as_text=True)
  self.assertIn('id="passwordMinHelp"',html)
  js=self.client.get('/app.js',base_url='https://example.test').get_data(as_text=True)
  self.assertIn('s.password_min_length',js)
  self.assertIn('.minLength=passwordMin',js)

 def test_new_users_are_checked_server_side(self):
  with patch.object(app_module,'PASSWORD_MIN_LENGTH',12), \
       patch.object(app_module,'user', return_value={'id':1,'is_admin':True,'active':True}), \
       patch.object(app_module,'db') as db_mock, \
       patch.object(app_module, 'ph', **{'hash.return_value': 'test-hash'}):
   with self.client.session_transaction(base_url='https://example.test') as sess: sess['csrf']='test-token'
   def add(pw):
    return self.client.post('/api/users', json={'username':'alice','display_name':'Alice','password':pw},
      headers={'X-CSRF-Token':'test-token'},base_url='https://example.test')
   too_short=add('A'*11)
   self.assertEqual(too_short.status_code,400)
   self.assertIn('mindestens 12 Zeichen',too_short.get_json()['error'])
   accepted=add('A'*12)
   self.assertEqual(accepted.status_code,201)
   self.assertEqual(db_mock.return_value.__enter__.return_value.execute.call_count,1)

 def test_admin_first_boot_uses_same_minimum(self):
  with patch.object(app_module,'PASSWORD_MIN_LENGTH',12), \
       patch.dict(os.environ, {'ADMIN_USERNAME':'admin','ADMIN_PASSWORD':'A'*11, 'DB_HOST':'127.0.0.1', 'DB_NAME':'test_only', 'DB_USER':'test_only', 'DB_PASSWORD':'not_a_real_password'}), \
       patch.object(app_module.psycopg,'connect') as conn_mock:
   cursor=conn_mock.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
   cursor.fetchone.return_value=None
   with self.assertRaisesRegex(RuntimeError,'mindestens 12 Zeichen'):
    app_module.init()
   self.assertEqual(cursor.execute.call_count,2)
  with patch.object(app_module,'PASSWORD_MIN_LENGTH',12), \
       patch.dict(os.environ, {'ADMIN_USERNAME':'admin','ADMIN_PASSWORD':'A'*12, 'DB_HOST':'127.0.0.1', 'DB_NAME':'test_only', 'DB_USER':'test_only', 'DB_PASSWORD':'not_a_real_password'}), \
       patch.object(app_module.psycopg,'connect') as conn_mock, \
       patch.object(app_module, 'ph', **{'hash.return_value': 'test-hash'}):
   cursor=conn_mock.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
   cursor.fetchone.return_value=None
   app_module.init()
   self.assertEqual(cursor.execute.call_count,3)

if __name__=='__main__': unittest.main()
