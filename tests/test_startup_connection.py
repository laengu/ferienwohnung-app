"""Verify database initialization opens one direct connection, not pool threads."""
import os
import unittest
from unittest.mock import MagicMock, patch
os.environ.setdefault('SESSION_SECRET','build-test-only-not-for-production-0000000000000000')
from app import init

class InitConnectionTests(unittest.TestCase):
    def test_init_uses_single_direct_connection(self):
        defaults={'DB_HOST':'127.0.0.1','DB_NAME':'dummy','DB_USER':'dummy','DB_PASSWORD':'dummy'}
        with patch.dict(os.environ,defaults), patch('app.psycopg.connect') as connect, patch('app.ConnectionPool') as pool:
            conn=MagicMock()
            conn.cursor.return_value.__enter__.return_value.fetchone.return_value={'id':1}
            connect.return_value.__enter__.return_value=conn
            init()
            self.assertEqual(connect.call_count,1)
            pool.assert_not_called()
            self.assertTrue(conn.cursor.called)

if __name__=='__main__':unittest.main()
