"""Wait for database TCP reachability before starting the application."""
import os
import socket
import sys
import time

host = (os.environ.get('DB_HOST') or '').strip()
if not host:
    print('DB_HOST muss konfiguriert sein', file=sys.stderr, flush=True)
    sys.exit(2)
port = int(os.environ.get('DB_PORT', '5432'))
timeout = int(os.environ.get('DB_WAIT_TIMEOUT', '180'))
interval = max(1, int(os.environ.get('DB_WAIT_INTERVAL', '3')))
start = time.monotonic()

print(f'Warte auf PostgreSQL TCP {host}:{port} (max. {timeout}s)', flush=True)
while True:
    try:
        with socket.create_connection((host, port), timeout=3):
            print(f'PostgreSQL TCP {host}:{port} erreichbar', flush=True)
            sys.exit(0)
    except (OSError, TimeoutError) as exc:
        elapsed = time.monotonic() - start
        if elapsed >= timeout:
            print(f'PostgreSQL nach {timeout}s nicht erreichbar: {exc}', file=sys.stderr, flush=True)
            sys.exit(1)
        print(f'Noch keine TCP-Verbindung zu {host}:{port} ({int(elapsed)}s): {exc}', flush=True)
        time.sleep(min(interval, max(0, timeout - elapsed)))
