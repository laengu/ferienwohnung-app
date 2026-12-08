"""Pin the setuptools version scanned in our Docker runtime."""
import unittest
from importlib.metadata import version


class SetuptoolsVersionTest(unittest.TestCase):
    def test_setuptools_version_is_patched(self):
        self.assertEqual(version('setuptools'), '84.2.1')


if __name__ == '__main__':
    unittest.main()
