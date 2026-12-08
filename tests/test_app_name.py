"""Multi-installation branding checks; no real database or push service needed."""
import json
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SESSION_SECRET', 'build-test-only-not-for-production-0000000000000000')
from app import app, enqueue_push
from annual_report import push_payload


class AppNameTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_visible_name_manifest_and_sw(self):
        for name in ('Alpenblick', 'Seeblick', 'Müllers Ferienhaus'):
            with self.subTest(name=name), patch.dict(os.environ, {'APP_NAME': name}):
                html = self.client.get('/', base_url='https://example.test').get_data(as_text=True)
                self.assertIn(f'<title>{name}</title>', html)
                self.assertIn(f'id="appBrand">{name}</span>', html)
                self.assertNotIn('__APP_NAME_HTML__', html)
                index = self.client.get('/index.html', base_url='https://example.test')
                self.assertIn(name, index.get_data(as_text=True))
                manifest = self.client.get('/manifest.webmanifest', base_url='https://example.test')
                self.assertEqual(manifest.get_json()['name'], name)
                self.assertEqual(manifest.get_json()['short_name'], name[:20])
                self.assertEqual(self.client.get('/api/session', base_url='https://example.test').get_json()['app_name'], name)
                worker = self.client.get('/sw.js', base_url='https://example.test')
                self.assertEqual(worker.status_code, 200)
                self.assertIn(json.dumps(name, ensure_ascii=False), worker.get_data(as_text=True))
                self.assertNotIn('__APP_NAME_JSON__', worker.get_data(as_text=True))
                self.assertEqual(worker.headers.get('Cache-Control'), 'no-store')

    def test_html_name_is_escaped(self):
        with patch.dict(os.environ, {'APP_NAME': '<img src=x onerror=alert(1)>'}):
            html = self.client.get('/', base_url='https://example.test').get_data(as_text=True)
            self.assertNotIn('<img src=x', html)
            self.assertIn('&lt;img', html)

    def test_push_booking_title(self):
        with patch.dict(os.environ, {'APP_NAME':'Alpenblick',
                'VAPID_PUBLIC_KEY':'test', 'VAPID_PRIVATE_KEY':'test',
                'VAPID_SUBJECT':'mailto:test@example.invalid'}):
            with patch('app.db') as db_mock:
                enqueue_push('Neue Buchung','Familie Beispiel','2026-11-16','2026-11-20','testuser')
                args = db_mock.return_value.__enter__.return_value.execute.call_args.args
                payload = json.loads(args[1][0])
                self.assertEqual(payload['title'], 'Alpenblick: testuser')
                self.assertIn('16.11.2026', payload['body'])

    def test_annual_report_title(self):
        payload = push_payload({'year': 2026, 'average_stay_nights': 4.5,
                                'occupied_nights': 31}, 'Alpenblick')
        self.assertEqual(payload['title'], 'Alpenblick – Jahresrückblick 2026')
        with patch.dict(os.environ, {'APP_NAME':'Seeblick'}):
            self.assertEqual(push_payload({'year':2026, 'average_stay_nights':4.5, 'occupied_nights':31})['title'],
                             'Seeblick – Jahresrückblick 2026')


if __name__ == '__main__':
    unittest.main()
