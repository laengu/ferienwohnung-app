"""Ensure the public image has no owner-specific database host fallback."""
import os
import subprocess
import sys
import unittest
from pathlib import Path


class PublicConfigTest(unittest.TestCase):
    def test_missing_database_host_fails_without_network_attempt(self):
        env = dict(os.environ)
        env.pop('DB_HOST', None)
        script = Path(__file__).resolve().parents[1] / 'wait_for_db.py'
        result = subprocess.run(
            [sys.executable, str(script)], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            timeout=4, check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn('DB_HOST', result.stderr)
        self.assertNotIn('192.168.', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
