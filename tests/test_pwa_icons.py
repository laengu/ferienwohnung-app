"""PWA icon regression checks; only Python stdlib + app dependencies."""
import os
import struct
import unittest

os.environ.setdefault('SESSION_SECRET', 'build-test-only-not-for-production-0000000000000000')
from app import app, APP_VERSION


class PwaIconTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_all_icons_have_valid_dimensions(self):
        for name, size in [('icon-192.png', 192), ('icon-512.png', 512), ('apple-touch-icon.png', 180)]:
            with self.subTest(name=name):
                resp = self.client.get('/' + name)
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.mimetype, 'image/png')
                image = resp.data
                self.assertEqual(image[:8], b'\x89PNG\r\n\x1a\n')
                self.assertEqual(struct.unpack('>II', image[16:24]), (size, size))

    def test_ios_link_manifest_and_notification(self):
        html = self.client.get('/').get_data(as_text=True)
        self.assertIn(f'/apple-touch-icon.png?v={APP_VERSION}', html)
        self.assertIn(f'/icon-192.png?v={APP_VERSION}', html)
        manifest = self.client.get('/manifest.webmanifest').get_json()
        self.assertEqual([i['src'] for i in manifest['icons']],
                         [f'/icon-192.png?v={APP_VERSION}', f'/icon-512.png?v={APP_VERSION}'])
        worker = self.client.get('/sw.js').get_data(as_text=True)
        self.assertIn(f'/icon-192.png?v={APP_VERSION}', worker)


if __name__ == '__main__':
    unittest.main()
