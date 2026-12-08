"""Push date/payload checks independent of a live push service or DB."""
import json
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SESSION_SECRET', 'build-test-only-not-for-production-0000000000000000')
from app import format_push_date, enqueue_push


class PushFormatTest(unittest.TestCase):
    def test_cancellation_identifies_action_and_sender(self):
        with patch.dict(os.environ, {'APP_NAME':'Alpenblick', 'VAPID_PUBLIC_KEY':'test-public', 'VAPID_PRIVATE_KEY':'test-private', 'VAPID_SUBJECT':'mailto:test@example.invalid'}):
            with patch('app.db') as db_mock:
                enqueue_push('Stornierung','Familie Beispiel','2028-02-18','2028-02-26','admin')
                args=db_mock.return_value.__enter__.return_value.execute.call_args.args
                payload=json.loads(args[1][0])
                self.assertEqual(payload['title'],'Alpenblick: admin')
                self.assertEqual(payload['body'],'Familie Beispiel: 18.02.2028 – 26.02.2028 (storniert)')

    def test_swiss_date_format(self):
        self.assertEqual(format_push_date('2026-11-16'), '16.11.2026')
        self.assertEqual(format_push_date('2027-01-02'), '02.01.2027')
        self.assertEqual(format_push_date('2028-12-31'), '31.12.2028')

    def test_notification_payload_uses_swiss_dates(self):
        with patch.dict(os.environ, {'APP_NAME':'Alpenblick', 'VAPID_PUBLIC_KEY':'test-public', 'VAPID_PRIVATE_KEY':'test-private', 'VAPID_SUBJECT':'mailto:test@example.invalid'}):
            with patch('app.db') as db_mock:
                enqueue_push('Neue Buchung','Familie Beispiel','2026-11-16','2026-11-21','testuser')
                args = db_mock.return_value.__enter__.return_value.execute.call_args.args
                payload = json.loads(args[1][0])
                self.assertEqual(payload['title'], 'Alpenblick: testuser')
                self.assertEqual(payload['body'], 'Familie Beispiel: 16.11.2026 – 21.11.2026')

if __name__=='__main__':
    unittest.main()
