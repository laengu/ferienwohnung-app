"""DB-free smoke tests. Real PostgreSQL and Web Push must be tested on deployment."""
import os
import unittest

os.environ.setdefault("SESSION_SECRET", "build-test-only-not-for-production-0000000000000000")

from app import app, APP_VERSION  # noqa: E402


class BasicAppSmokeTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_health(self):
        response = self.client.get("/health", base_url="https://booking.example.test")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"ok": True, "version": APP_VERSION})

    def test_html_and_static_assets(self):
        for path in ("/", "/app.js", "/style.css", "/manifest.webmanifest"):
            with self.subTest(path=path):
                response = self.client.get(path, base_url="https://booking.example.test")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers.get("X-App-Version"), APP_VERSION)

    def test_new_calendar_and_guest_input(self):
        response = self.client.get("/", base_url="https://booking.example.test")
        html = response.get_data(as_text=True)
        self.assertIn(f'name="app-version" content="{APP_VERSION}"', html)
        self.assertIn('id="guest"', html)
        self.assertIn('id="months"', html)
        self.assertIn('id="bookingDialog"', html)
        self.assertIn('id="accountToggle"', html)
        self.assertIn('id="accountMenu"', html)
        self.assertIn('id="annualReport"', html)
        self.assertIn('id="reportYear"', html)
        self.assertEqual(html.count('id="logout"'), 1)
        self.assertNotIn('id="bookings"', html)
        self.assertEqual(response.headers.get("Cache-Control"), "no-store")

    def test_annual_reports_are_protected_by_login_and_mfa(self):
        for path in ("/api/annual-reports", "/api/annual-reports/2026"):
            with self.subTest(path=path):
                response = self.client.get(path, base_url="https://booking.example.test")
                self.assertEqual(response.status_code, 401)

    def test_session_cookie_is_secure(self):
        response = self.client.get("/api/session", base_url="https://booking.example.test")
        self.assertEqual(response.status_code, 200)
        self.assertIn("csrf", response.get_json())
        self.assertTrue(any("Secure" in h for h in response.headers.getlist("Set-Cookie")))

    def test_post_without_csrf_is_rejected(self):
        response = self.client.post("/api/logout", base_url="https://booking.example.test")
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
