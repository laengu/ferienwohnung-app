"""Initialize PostgreSQL with retries, then start Gunicorn."""
import os, time, logging
from app import init, start_background_tasks

logging.basicConfig(level=logging.INFO)
timeout=int(os.environ.get('DB_READY_TIMEOUT','180'))
interval=max(1,int(os.environ.get('DB_WAIT_INTERVAL','3')))
start=time.monotonic()
while True:
 try:
  init()
  print('PostgreSQL SQL-Verbindung und Schema bereit',flush=True)
  break
 except Exception as exc:
  if time.monotonic()-start>=timeout: raise
  logging.warning('PostgreSQL noch nicht SQL-bereit: %s',exc)
  time.sleep(interval)
