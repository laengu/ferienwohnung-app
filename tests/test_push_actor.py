"""Push route regression tests: booking author/canceller, guest and dates."""
import datetime
import os
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault('SESSION_SECRET', 'build-test-only-not-for-production-0000000000000000')
import app as app_module

BASE='https://booking.example.test'

class PushActorTest(unittest.TestCase):
    def setUp(self):
        self.client=app_module.app.test_client()
        with self.client.session_transaction(base_url=BASE) as sess:
            sess['csrf']='abc'

    def test_booking_passes_actual_creator_login_and_guest(self):
        u={'id':9,'username':'testuser','is_admin':False,'active':True}
        connection=MagicMock()
        connection.execute.return_value.fetchone.return_value={'id':101}
        with patch.object(app_module,'user',return_value=u), patch.object(app_module,'db') as db, patch.object(app_module,'enqueue_push') as enqueue:
            db.return_value.__enter__.return_value=connection
            res=self.client.post('/api/bookings',json={'arrival':'2028-02-18','departure':'2028-02-26','guest_name':'Familie Beispiel','cleaning':False},headers={'X-CSRF-Token':'abc'},base_url=BASE)
        self.assertEqual(res.status_code,201)
        enqueue.assert_called_once_with('Neue Buchung','Familie Beispiel','2028-02-18','2028-02-26','testuser')

    def test_cancellation_uses_guest_not_original_creator_and_admin_as_actor(self):
        u={'id':1,'username':'admin','is_admin':True,'active':True}
        connection=MagicMock()
        connection.execute.return_value.fetchone.return_value={
            'guest_name':'Familie Beispiel',
            'arrival':datetime.date(2028,2,18),'departure':datetime.date(2028,2,26)}
        with patch.object(app_module,'user',return_value=u), patch.object(app_module,'db') as db, patch.object(app_module,'enqueue_push') as enqueue:
            db.return_value.__enter__.return_value=connection
            res=self.client.delete('/api/bookings/101',headers={'X-CSRF-Token':'abc'},base_url=BASE)
        self.assertEqual(res.status_code,200)
        enqueue.assert_called_once_with('Stornierung','Familie Beispiel','2028-02-18','2028-02-26','admin')
        self.assertIn('RETURNING arrival,departure,guest_name',connection.execute.call_args.args[0])

if __name__=='__main__':
    unittest.main()
