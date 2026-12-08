"""Keep release identifiers in sync without a live database."""
import os
import unittest
from pathlib import Path

os.environ.setdefault("SESSION_SECRET", "build-test-only-not-for-production-0000000000000000")
from app import APP_VERSION, app

class ReleaseConsistencyTest(unittest.TestCase):
    def test_health_headers_and_web_version_match(self):
        c = app.test_client()
        health = c.get('/health', base_url='https://booking.example.test')
        page = c.get('/', base_url='https://booking.example.test')
        self.assertEqual(health.get_json()['version'], APP_VERSION)
        self.assertEqual(page.headers.get('X-App-Version'), APP_VERSION)
        self.assertIn(f'name="app-version" content="{APP_VERSION}"', page.get_data(as_text=True))
        page.close()

    def test_asset_cache_versions_match_release(self):
        root = Path(__file__).resolve().parents[1]
        for file in ('static/index.html', 'static/app.js', 'static/sw.js'):
            content = (root / file).read_text(encoding='utf-8')
            self.assertNotIn('v=3.12.2', content, file)
            self.assertNotIn('v=3.13.1', content, file)
            self.assertNotIn('v=3.12.1', content, file)
            self.assertIn(f'v={APP_VERSION}', content, file)

if __name__ == '__main__':
    unittest.main()
