import os, io, base64, secrets, hashlib, hmac, logging, datetime, json, time, threading
from functools import wraps
from urllib.parse import urlparse
from flask import Flask, request, jsonify, session, abort, Response
from markupsafe import escape
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import psycopg
from psycopg import errors
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
import pyotp, qrcode
from pywebpush import webpush, WebPushException
from psycopg.types.json import Jsonb
from annual_report import due_report_years, year_bounds, calculate_annual_report, push_payload

APP_VERSION='3.15.0'
app=Flask(__name__,static_folder='static',static_url_path='')
secret=os.environ.get('SESSION_SECRET','')
if len(secret)<32 or secret.startswith('BITTE_'): raise RuntimeError('SESSION_SECRET konfigurieren (mindestens 32 Zeichen)')
app.secret_key=secret
app.config.update(SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',PERMANENT_SESSION_LIFETIME=datetime.timedelta(days=7),MAX_CONTENT_LENGTH=65536)
limiter=Limiter(get_remote_address,app=app,default_limits=['300 per hour'],storage_uri='memory://')
_pool = None
_pool_lock = threading.Lock()
_push_started = False
_push_lock = threading.Lock()
ph=PasswordHasher()
logging.basicConfig(level=logging.INFO)

def configured_password_min_length():
 # A site-wide policy, configurable per installation using Docker Compose.
 # Do not allow dangerously low settings or unbounded configuration values.
 raw=os.environ.get('PASSWORD_MIN_LENGTH','14')
 try:
  value=int(raw)
 except (TypeError,ValueError):
  raise RuntimeError('PASSWORD_MIN_LENGTH muss eine ganze Zahl zwischen 8 und 128 sein') from None
 if not 8<=value<=128:
  raise RuntimeError('PASSWORD_MIN_LENGTH muss zwischen 8 und 128 liegen')
 return value

PASSWORD_MIN_LENGTH=configured_password_min_length()

def app_name():
 # Branding is per installation, not per Docker image.
 return (os.environ.get('APP_NAME') or 'Ferienwohnung').strip() or 'Ferienwohnung'

def connection_kwargs():
 # Keep startup and runtime connections configured identically.
 return dict(host=os.environ['DB_HOST'],port=os.environ.get('DB_PORT','5432'),
  dbname=os.environ['DB_NAME'],user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'],
  sslmode=os.environ.get('DB_SSLMODE','prefer'),row_factory=dict_row,
  connect_timeout=5)


def db():
 global _pool
 if _pool is None:
  with _pool_lock:
   if _pool is None:
    _pool = ConnectionPool(
     conninfo='', kwargs=connection_kwargs(),
     min_size=0,max_size=int(os.environ.get('DB_POOL_MAX','3')),
     max_idle=30,timeout=10,open=True)
 return _pool.connection()


def init():
 # startup.py runs in its own short-lived process before Gunicorn.
 # Do NOT create a ConnectionPool here: its background workers can be stuck
 # connecting on shutdown and produce four "couldn't stop thread" warnings.
 # psycopg.connect() creates one connection, and commits/closes on exit.
 with psycopg.connect(**connection_kwargs()) as c:
  with c.cursor() as cur:
   with open('schema.sql',encoding='utf-8') as sql: cur.execute(sql.read())
   cur.execute('SELECT id FROM users LIMIT 1')
   if not cur.fetchone():
    name=os.environ.get('ADMIN_USERNAME','admin'); password=os.environ.get('ADMIN_PASSWORD','')
    if len(password)<PASSWORD_MIN_LENGTH or password.startswith('BITTE_'): raise RuntimeError(f'ADMIN_PASSWORD (mindestens {PASSWORD_MIN_LENGTH} Zeichen) setzen für Erststart')
    cur.execute('INSERT INTO users(username,display_name,password_hash,is_admin) VALUES(%s,%s,%s,true)',(name,'Administrator',ph.hash(password)))


def fail(message,status=400): return jsonify(error=message),status

def user():
 uid=session.get('uid')
 if not uid or not session.get('mfa_ok'): return None
 with db() as c:
  account=c.execute('SELECT id,username,display_name,is_admin,active,totp_enabled,session_version FROM users WHERE id=%s AND deleted_at IS NULL',(uid,)).fetchone()
 # Password resets revoke sessions on every device, including previously
 # issued sessions which predate the session_version field.
 if not account or account['session_version'] != session.get('session_version',0): return None
 return account

def require_auth(fn):
 @wraps(fn)
 def inner(*a,**kw):
  u=user()
  if not u or not u['active']: return fail('Nicht angemeldet',401)
  return fn(u,*a,**kw)
 return inner

def csrf_check():
 if request.method in ('POST','PUT','DELETE','PATCH'):
  if request.headers.get('X-CSRF-Token')!=session.get('csrf') or not session.get('csrf'): abort(403)
@app.before_request
def protect():
 if request.path.startswith('/api/') and request.method not in ('GET','HEAD','OPTIONS'): csrf_check()

@app.after_request
def headers(resp):
 resp.headers['X-Content-Type-Options']='nosniff'
 resp.headers['X-App-Version']=APP_VERSION
 resp.headers['Referrer-Policy']='no-referrer'
 resp.headers['X-Frame-Options']='DENY'
 resp.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
 if request.path.startswith('/api/') or request.path in ('/','/sw.js','/index.html','/app.js','/style.css','/manifest.webmanifest','/apple-touch-icon.png','/icon-192.png','/icon-512.png'): resp.headers['Cache-Control']='no-store'
 return resp

@app.get('/')
@app.get('/index.html')
def home():
 # Render the branding before JS loads; HTML escaping prevents stored markup.
 with open(os.path.join(app.static_folder, 'index.html'), encoding='utf-8') as f:
  html=f.read()
 return Response(html.replace('__APP_NAME_HTML__', str(escape(app_name()))), mimetype='text/html')

@app.get('/sw.js')
def service_worker():
 # The worker has no access to the app session; give it the correct tenant name
 # when it is installed/updated. This also covers payloads without a title.
 with open(os.path.join(app.static_folder, 'sw.js'), encoding='utf-8') as f:
  js=f.read()
 return Response(js.replace("'__APP_NAME_JSON__'", json.dumps(app_name(), ensure_ascii=False)), mimetype='application/javascript')
@app.get('/health')
def health(): return jsonify(ok=True,version=APP_VERSION)

@app.get('/manifest.webmanifest')
def manifest():
 # The application name is supplied explicitly via APP_NAME; Docker does not
 # expose the Compose container_name to applications automatically.
 name=app_name()
 return jsonify(name=name,short_name=name[:20],start_url='/',display='standalone',
  background_color='#f9f8f5',theme_color='#f9f8f5',icons=[
   {'src':'/icon-192.png?v=3.15.0','sizes':'192x192','type':'image/png'},
   {'src':'/icon-512.png?v=3.15.0','sizes':'512x512','type':'image/png'}])

@app.get('/api/session')
def current():
 if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(32)
 u=user()
 if session.get('uid') and session.get('mfa_ok') and not u:
  # Session revoked or user deleted: return clean login state.
  session.clear();session['csrf']=secrets.token_urlsafe(32)
 return jsonify(csrf=session['csrf'],user=u,app_name=app_name(),password_min_length=PASSWORD_MIN_LENGTH,step=('ready' if u else 'mfa' if session.get('uid') else 'login'))

@app.post('/api/login')
@limiter.limit('8 per minute')
def login():
 data=request.get_json(silent=True) or {}; name=str(data.get('username',''))[:120]; pw=str(data.get('password',''))
 # PostgreSQL-backed rate limiting survives container restarts.
 # Use a per-account bucket; prevents unlimited password guessing across IPs.
 bucket=hashlib.sha256(name.lower().encode()).hexdigest()
 with db() as c:
  attempts=c.execute('''INSERT INTO login_attempts(bucket,attempts,window_start)
   VALUES(%s,1,now()) ON CONFLICT(bucket) DO UPDATE SET
   attempts=CASE WHEN login_attempts.window_start < now()-interval '15 minutes'
    THEN 1 ELSE login_attempts.attempts+1 END,
   window_start=CASE WHEN login_attempts.window_start < now()-interval '15 minutes'
    THEN now() ELSE login_attempts.window_start END
   RETURNING attempts''',(bucket,)).fetchone()['attempts']
  if attempts>12: return fail('Zu viele Anmeldeversuche, bitte später erneut versuchen',429)
  row=c.execute('SELECT * FROM users WHERE username=%s AND active=true',(name,)).fetchone()
 try:
  if not row: ph.verify(ph.hash('dummy-password'),pw)
  else: ph.verify(row['password_hash'],pw)
 except (VerifyMismatchError,VerificationError): return fail('Ungültige Zugangsdaten',401)
 if not row: return fail('Ungültige Zugangsdaten',401)
 with db() as c: c.execute('DELETE FROM login_attempts WHERE bucket=%s',(bucket,))
 session.clear();session['uid']=row['id'];session['session_version']=row['session_version'];session['csrf']=secrets.token_urlsafe(32);session.permanent=True
 return jsonify(step='mfa',csrf=session['csrf'],setup=not row['totp_enabled'])

@app.get('/api/mfa/setup')
def mfa_setup():
 uid=session.get('uid')
 if not uid or session.get('mfa_ok'): return fail('Nicht erlaubt',403)
 with db() as c:
  row=c.execute('SELECT username,totp_secret,totp_enabled,active,session_version FROM users WHERE id=%s AND deleted_at IS NULL',(uid,)).fetchone()
  if not row or not row['active'] or row['session_version']!=session.get('session_version',0) or row['totp_enabled']: return fail('Nicht erlaubt',403)
  secret=row['totp_secret'] or pyotp.random_base32()
  if not row['totp_secret']: c.execute('UPDATE users SET totp_secret=%s WHERE id=%s',(secret,uid))
 uri=pyotp.TOTP(secret).provisioning_uri(name=row['username'],issuer_name=app_name())
 im=qrcode.make(uri); out=io.BytesIO(); im.save(out,format='PNG')
 return jsonify(qr='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode(),secret=secret)

@app.post('/api/mfa/verify')
@limiter.limit('10 per minute')
def mfa_verify():
 uid=session.get('uid')
 if not uid: return fail('Nicht angemeldet',401)
 data=request.get_json(silent=True) or {}; code=str(data.get('code','')).replace(' ','').strip()
 with db() as c:
  row=c.execute('SELECT totp_secret,totp_enabled,recovery_hashes,session_version FROM users WHERE id=%s AND active=true AND deleted_at IS NULL',(uid,)).fetchone()
  if not row or row['session_version']!=session.get('session_version',0): return fail('Anmeldung abgelaufen. Bitte erneut anmelden',401)
  if not row['totp_secret']: return fail('MFA muss eingerichtet werden',400)
  valid=pyotp.TOTP(row['totp_secret']).verify(code,valid_window=1)
  recovery=False
  if not valid and row['totp_enabled']:
   digest=hashlib.sha256(code.encode()).hexdigest()
   if digest in row['recovery_hashes']:
    valid=True;recovery=True
    c.execute('UPDATE users SET recovery_hashes=array_remove(recovery_hashes,%s) WHERE id=%s',(digest,uid))
  if not valid: return fail('Ungültiger MFA-Code',401)
  codes=[]
  if not row['totp_enabled']:
   codes=[secrets.token_hex(5) for _ in range(8)]
   hashes=[hashlib.sha256(x.encode()).hexdigest() for x in codes]
   c.execute('UPDATE users SET totp_enabled=true,recovery_hashes=%s WHERE id=%s',(hashes,uid))
 session['mfa_ok']=True
 return jsonify(ok=True,recovery_codes=codes)

@app.post('/api/logout')
def logout(): session.clear();return jsonify(ok=True)

@app.get('/api/availability')
@limiter.limit('120 per minute')
def public_availability():
 # Public data deliberately exposes no user IDs, booking IDs, guest names,
 # creator information, cleaning status or creation timestamps.
 start=request.args.get('start'); end=request.args.get('end')
 try: a=datetime.date.fromisoformat(start);b=datetime.date.fromisoformat(end)
 except (ValueError,TypeError): return fail('Datumsformat ungültig')
 if b<=a or (b-a).days>370: return fail('Ungültiger Zeitraum')
 with db() as c:
  rows=c.execute('''SELECT arrival,departure FROM bookings
   WHERE cancelled_at IS NULL AND arrival<%s AND departure>%s
   ORDER BY arrival,departure''',(b,a)).fetchall()
 # Merge adjacent and overlapping intervals: visitors see occupancy only,
 # not the number or boundaries of individual reservations.
 ranges=[]
 for r in rows:
  arrival=max(a,r['arrival']);departure=min(b,r['departure'])
  if ranges and arrival<=ranges[-1][1]: ranges[-1]=(ranges[-1][0],max(ranges[-1][1],departure))
  else: ranges.append((arrival,departure))
 return jsonify(occupied=[{'arrival':x.isoformat(),'departure':y.isoformat()} for x,y in ranges])

@app.get('/api/bookings')
@require_auth
def bookings(u):
 start=request.args.get('start');end=request.args.get('end')
 try: a=datetime.date.fromisoformat(start);b=datetime.date.fromisoformat(end)
 except (ValueError,TypeError): return fail('Datumsformat ungültig')
 if b<=a or (b-a).days>370: return fail('Ungültiger Zeitraum')
 with db() as c:
  rows=c.execute('''SELECT b.id,b.arrival,b.departure,b.user_id,b.guest_name,b.cleaning,b.created_at,u.display_name AS booker,u.username AS created_by
  FROM bookings b JOIN users u ON u.id=b.user_id WHERE b.cancelled_at IS NULL AND b.arrival<%s AND b.departure>%s ORDER BY b.arrival''',(b,a)).fetchall()
 return jsonify(bookings=[dict(x,arrival=x['arrival'].isoformat(),departure=x['departure'].isoformat(),created_at=x['created_at'].isoformat()) for x in rows])

def format_push_date(iso_date):
 # Convert the internal ISO value only for human-facing push messages.
 # date.fromisoformat avoids locale/timezone ambiguities.
 return datetime.date.fromisoformat(iso_date).strftime('%d.%m.%Y')

def enqueue_push(kind,guest,arrival,departure,actor_username):
 # Durable outbox: the booking response does not wait for external push services.
 # The sender is the authenticated login which performed this action; the
 # guest/family is the actual person or group staying in the apartment.
 if not all(os.environ.get(k) for k in ('VAPID_PUBLIC_KEY','VAPID_PRIVATE_KEY','VAPID_SUBJECT')): return
 dates=f'{format_push_date(arrival)} – {format_push_date(departure)}'
 body=f'{guest}: {dates}'
 if kind=='Stornierung':
  body=f'{guest}: {dates} (storniert)'
 payload=json.dumps({'title':f'{app_name()}: {actor_username}', 'body':body,'url':'/'},ensure_ascii=False)
 with db() as c:
  c.execute('INSERT INTO push_outbox(payload) VALUES(%s)',(payload,))

def build_annual_report(c, year):
 # Snapshot: occupied nights are clipped to this calendar year, while the
 # average uses each overlapping booking's full duration. The leaderboard
 # counts *non-cancelled* reservations created in this year (Swiss time).
 start, end, timestamp_start, timestamp_end = year_bounds(year)
 stays = c.execute('''SELECT arrival,departure FROM bookings
  WHERE cancelled_at IS NULL AND arrival < %s AND departure > %s''',
  (end, start)).fetchall()
 users = c.execute('''SELECT u.username,u.display_name,
  COUNT(b.id)::int AS reservations FROM users u
  LEFT JOIN bookings b ON b.user_id=u.id AND b.cancelled_at IS NULL
  AND b.created_at >= %s AND b.created_at < %s
  GROUP BY u.id,u.username,u.display_name
  ORDER BY reservations DESC,u.username''',
  (timestamp_start,timestamp_end)).fetchall()
 return calculate_annual_report(year,stays,users)


def process_due_annual_reports(now=None):
 # Executed by the existing Gunicorn background worker (~once per minute).
 # Report and push event are in the SAME DB transaction: no half-published
 # report if the container crashes. Unique year prevents duplicate events.
 for year in due_report_years(now):
  with db() as c:
   if c.execute('SELECT year FROM annual_reports WHERE year=%s',(year,)).fetchone():
    continue
   report = build_annual_report(c,year)
   inserted=c.execute('''INSERT INTO annual_reports(year,report)
    VALUES(%s,%s) ON CONFLICT(year) DO NOTHING RETURNING year''',
    (year,Jsonb(report))).fetchone()
   if not inserted: continue
   c.execute('INSERT INTO push_outbox(payload) VALUES(%s)',
    (json.dumps(push_payload(report,app_name()),ensure_ascii=False),))
   logging.info('Jahresrueckblick %s gespeichert und Push eingereiht',year)


@app.get('/api/annual-reports')
@require_auth
def annual_reports(u):
 with db() as c:
  rows=c.execute('SELECT year FROM annual_reports ORDER BY year DESC').fetchall()
 return jsonify(years=[r['year'] for r in rows])


@app.get('/api/annual-reports/<int:year>')
@require_auth
def annual_report_details(u,year):
 if year<2026 or year>9998: return fail('Berichtsjahr ungültig')
 with db() as c:
  row=c.execute('SELECT report,created_at FROM annual_reports WHERE year=%s',(year,)).fetchone()
 if not row: return fail('Für dieses Jahr liegt noch kein Bericht vor',404)
 return jsonify(report=row['report'],created_at=row['created_at'].isoformat())


def process_push_queue():
 # One worker per deployment (Gunicorn is configured with exactly one worker).
 if not all(os.environ.get(k) for k in ('VAPID_PUBLIC_KEY','VAPID_PRIVATE_KEY','VAPID_SUBJECT')):
  return  # Keep queued events until Push is configured.
 with db() as c:
  events=c.execute('''UPDATE push_outbox SET claimed_at=now(),attempts=attempts+1
   WHERE id IN (SELECT id FROM push_outbox WHERE
    (claimed_at IS NULL OR claimed_at < now()-interval '3 minutes') AND attempts<5
    ORDER BY id LIMIT 10 FOR UPDATE SKIP LOCKED)
   RETURNING id,payload''').fetchall()
 for event in events:
  try:
   with db() as c: subscriptions=c.execute('''SELECT s.id,s.endpoint,s.p256dh,s.auth FROM push_subscriptions s
    JOIN users u ON u.id=s.user_id WHERE u.active=true''').fetchall()
   for sub in subscriptions:
    try:
     webpush(subscription_info={'endpoint':sub['endpoint'],'keys':{'p256dh':sub['p256dh'],'auth':sub['auth']}},
      data=event['payload'],vapid_private_key=os.environ['VAPID_PRIVATE_KEY'],
      vapid_claims={'sub':os.environ['VAPID_SUBJECT']},ttl=3600,timeout=8)
    except WebPushException as ex:
     logging.warning('Push fehlgeschlagen: %s',ex)
     if ex.response is not None and ex.response.status_code in (404,410):
      with db() as c: c.execute('DELETE FROM push_subscriptions WHERE id=%s',(sub['id'],))
    except Exception: logging.exception('Push-Fehler für Abonnement %s',sub['id'])
   with db() as c: c.execute('DELETE FROM push_outbox WHERE id=%s',(event['id'],))
  except Exception:
   logging.exception('Push-Outbox Verarbeitung fehlgeschlagen')

def push_loop():
 next_annual_check=0
 while True:
  try:
   if time.monotonic() >= next_annual_check:
    next_annual_check=time.monotonic()+60
    process_due_annual_reports()
   process_push_queue()
  except Exception: logging.exception('Push-Worker Fehler')
  time.sleep(max(2,int(os.environ.get('PUSH_POLL_INTERVAL','5'))))

def start_background_tasks():
 global _push_started
 with _push_lock:
  if not _push_started:
   threading.Thread(target=push_loop,name='push-outbox',daemon=True).start()
   _push_started=True


@app.post('/api/bookings')
@require_auth
def create_booking(u):
 data=request.get_json(silent=True) or {}
 try:a=datetime.date.fromisoformat(data.get('arrival',''));b=datetime.date.fromisoformat(data.get('departure',''))
 except (TypeError,ValueError):return fail('Ungültiges Datum')
 guest=str(data.get('guest_name','')).strip(); cleaning=data.get('cleaning',False)
 if not (1<=len(guest)<=100):return fail('Gastname erforderlich (maximal 100 Zeichen)')
 if not isinstance(cleaning,bool):return fail('Reinigung ungültig')
 if a<datetime.date.today() or b<=a or (b-a).days>365:return fail('Ungültiger Buchungszeitraum')
 try:
  with db() as c:
   row=c.execute('INSERT INTO bookings(user_id,arrival,departure,guest_name,cleaning) VALUES(%s,%s,%s,%s,%s) RETURNING id',(u['id'],a,b,guest,cleaning)).fetchone()
 except errors.ExclusionViolation:return fail('Zeitraum bereits belegt',409)
 enqueue_push('Neue Buchung',guest,a.isoformat(),b.isoformat(),u['username'])
 return jsonify(id=row['id']),201

@app.delete('/api/bookings/<int:booking_id>')
@require_auth
def cancel_booking(u,booking_id):
 with db() as c:
  row=c.execute('''UPDATE bookings SET cancelled_at=now() WHERE id=%s AND cancelled_at IS NULL AND (user_id=%s OR %s) RETURNING arrival,departure,guest_name''',(booking_id,u['id'],u['is_admin'])).fetchone()
  if not row:return fail('Buchung nicht gefunden oder keine Berechtigung',404)
 enqueue_push('Stornierung',row['guest_name'],row['arrival'].isoformat(),row['departure'].isoformat(),u['username'])
 return jsonify(ok=True)

@app.patch('/api/bookings/<int:booking_id>')
@require_auth
def update_booking(u,booking_id):
 data=request.get_json(silent=True) or {}
 if set(data)!={'cleaning'} or not isinstance(data['cleaning'],bool):return fail('Nur Reinigung kann geändert werden')
 with db() as c:
  row=c.execute('UPDATE bookings SET cleaning=%s WHERE id=%s AND cancelled_at IS NULL AND user_id=%s RETURNING id',(data['cleaning'],booking_id,u['id'])).fetchone()
  if not row:return fail('Buchung nicht gefunden oder keine Berechtigung',404)
 return jsonify(ok=True)

@app.get('/api/users')
@require_auth
def users(u):
 if not u['is_admin']:return fail('Nicht erlaubt',403)
 with db() as c: rows=c.execute('SELECT id,username,display_name,is_admin,active,totp_enabled FROM users WHERE deleted_at IS NULL ORDER BY username').fetchall()
 return jsonify(users=rows)

@app.post('/api/users')
@require_auth
def add_user(u):
 if not u['is_admin']:return fail('Nicht erlaubt',403)
 data=request.get_json(silent=True) or {};name=str(data.get('username','')).strip();display=str(data.get('display_name','')).strip();pw=str(data.get('password',''))
 if not (3<=len(name)<=60 and name.replace('_','').replace('-','').isalnum()) or not (1<=len(display)<=80) or len(pw)<PASSWORD_MIN_LENGTH:return fail(f'Benutzername, Anzeigename oder Passwort ungültig (Passwort mindestens {PASSWORD_MIN_LENGTH} Zeichen)')
 try:
  with db() as c: c.execute('INSERT INTO users(username,display_name,password_hash) VALUES(%s,%s,%s)',(name,display,ph.hash(pw)))
 except errors.UniqueViolation:return fail('Benutzer existiert bereits',409)
 return jsonify(ok=True),201

@app.post('/api/users/<int:uid>/password')
@require_auth
def admin_reset_password(u,uid):
 if not u['is_admin']: return fail('Nicht erlaubt',403)
 data=request.get_json(silent=True) or {}
 pw=data.get('password')
 if not isinstance(pw,str) or not PASSWORD_MIN_LENGTH<=len(pw)<=1024:
  return fail(f'Passwort muss zwischen {PASSWORD_MIN_LENGTH} und 1024 Zeichen lang sein')
 # Do not put plaintext passwords in logs or the database. Existing MFA is
 # deliberately retained; password changes revoke all old sessions.
 hashed=ph.hash(pw)
 with db() as c:
  account=c.execute('SELECT id,active FROM users WHERE id=%s AND deleted_at IS NULL FOR UPDATE',(uid,)).fetchone()
  if not account or not account['active']: return fail('Aktiver Benutzer nicht gefunden',404)
  c.execute('UPDATE users SET password_hash=%s,session_version=session_version+1 WHERE id=%s',(hashed,uid))
 logging.info('Passwort eines Benutzerkontos durch Admin %s aktualisiert (Benutzer %s)',u['id'],uid)
 return jsonify(ok=True,logout=(uid==u['id']))

@app.delete('/api/users/<int:uid>')
@require_auth
def admin_delete_user(u,uid):
 if not u['is_admin'] or uid==u['id']: return fail('Nicht erlaubt',403)
 with db() as c:
  # Serialise concurrent admin deletions so the final administrator cannot
  # accidentally be deleted by two overlapping requests.
  c.execute('SELECT pg_advisory_xact_lock(9731541)')
  target=c.execute('SELECT id,username,is_admin,active FROM users WHERE id=%s AND deleted_at IS NULL FOR UPDATE',(uid,)).fetchone()
  if not target: return fail('Benutzer nicht gefunden',404)
  if target['is_admin'] and target['active']:
   admins=c.execute('SELECT COUNT(*) AS n FROM users WHERE is_admin=true AND active=true AND deleted_at IS NULL').fetchone()['n']
   if admins<=1: return fail('Der letzte aktive Administrator kann nicht gelöscht werden',409)
  has_bookings=c.execute('SELECT EXISTS(SELECT 1 FROM bookings WHERE user_id=%s) AS used',(uid,)).fetchone()['used']
  if has_bookings:
   # Bookings have a non-null user_id FK; preserve their history but scrub
   # this account's login and MFA details, and invalidate all sessions.
   tombstone=f'__geloescht__{uid}__{secrets.token_hex(8)}'
   c.execute("""UPDATE users SET username=%s,display_name='Gelöschter Benutzer',
    password_hash=%s,active=false,is_admin=false,totp_secret=NULL,
    totp_enabled=false,recovery_hashes='{}',deleted_at=now(),
    session_version=session_version+1 WHERE id=%s""",
    (tombstone,ph.hash(secrets.token_urlsafe(40)),uid))
   c.execute('DELETE FROM push_subscriptions WHERE user_id=%s',(uid,))
  else:
   # No booking references: remove the row and all related push subscriptions.
   c.execute('DELETE FROM users WHERE id=%s',(uid,))
  bucket=hashlib.sha256(target['username'].lower().encode()).hexdigest()
  c.execute('DELETE FROM login_attempts WHERE bucket=%s',(bucket,))
 logging.info('Benutzerkonto %s durch Admin %s gelöscht/anonymisiert',uid,u['id'])
 return jsonify(ok=True,preserved_bookings=bool(has_bookings))

@app.post('/api/users/<int:uid>/disable')
@require_auth
def disable_user(u,uid):
 if not u['is_admin'] or uid==u['id']:return fail('Nicht erlaubt',403)
 with db() as c: c.execute('UPDATE users SET active=false WHERE id=%s',(uid,))
 return jsonify(ok=True)

@app.get('/api/push/key')
@require_auth
def push_key(u):return jsonify(publicKey=os.environ.get('VAPID_PUBLIC_KEY',''))
@app.post('/api/push/subscribe')
@require_auth
def subscribe(u):
 data=request.get_json(silent=True) or {};endpoint=data.get('endpoint','');keys=data.get('keys') or {}
 if not isinstance(endpoint,str) or len(endpoint)>2048 or not endpoint.startswith('https://') or not keys.get('p256dh') or not keys.get('auth'):return fail('Ungültiges Push-Abonnement')
 with db() as c:c.execute('''INSERT INTO push_subscriptions(user_id,endpoint,p256dh,auth) VALUES(%s,%s,%s,%s)
 ON CONFLICT(endpoint) DO UPDATE SET user_id=EXCLUDED.user_id,p256dh=EXCLUDED.p256dh,auth=EXCLUDED.auth''',(u['id'],endpoint,keys['p256dh'],keys['auth']))
 return jsonify(ok=True)
@app.post('/api/push/unsubscribe')
@require_auth
def unsubscribe(u):
 endpoint=(request.get_json(silent=True) or {}).get('endpoint','')
 with db() as c:c.execute('DELETE FROM push_subscriptions WHERE user_id=%s AND endpoint=%s',(u['id'],endpoint))
 return jsonify(ok=True)
