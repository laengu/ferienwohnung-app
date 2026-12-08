# Deployment guide

## Requirements

- Docker Engine and Compose (or a compatible orchestrator)
- PostgreSQL reachable over the network (recommended: supported, patched version)
- HTTPS reverse proxy and a valid public hostname for MFA/PWA/Push functionality
- Python 3.13 if building/testing locally without Docker

The **same image** can serve several apartments. Use a separate container/hostname and **separate PostgreSQL database** per apartment; do not point multiple independent installations at one shared booking database.

## Database

Provision an empty PostgreSQL database and a dedicated application user. The schema initializes on startup and creates the `btree_gist` extension; install this extension in the database ahead of time if your application role lacks privileges for CREATE EXTENSION. The image does not contain or start PostgreSQL.

Back up the database **before** upgrading. Practice restoring your backups. Recreating the application container does not erase database records if PostgreSQL lives outside the container.

## Configuring the container

Use the provided `examples/compose.example.yml` as a template; it is deliberately **not** named `compose.yaml`, so unpacking this repository never overwrites your existing configuration. Replace placeholders and provide required variables through your own secret-management method. Do not commit your filled-in file.

To generate a high-entropy session secret on a computer with Python:

```sh
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

**The initial `ADMIN_PASSWORD` is used only when the user table is empty.** Updating the variable does not change an existing admin password. Change existing account passwords in the Admin user management screen. Keep the session secret stable; replacing it invalidates all signed-in sessions.

Web Push requires three valid matching values: `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` and `VAPID_SUBJECT` (`mailto:admin@example.com`, using your own address). Leave all three unset to disable the push worker.

`PASSWORD_MIN_LENGTH` controls minimum length for new passwords, default 14 characters. Existing passwords are not invalidated by changing this policy.

`APP_URL` is informational metadata currently; route only the expected domain through your reverse proxy and prevent unexpected Host routing at that layer.

## Networking and HTTPS

The example binds TCP 3000 only to loopback, suitable when the reverse proxy is on the same machine. If your proxy is another container/host, adapt Docker networks or private bindings and restrict public access with firewall rules. Never expose PostgreSQL directly to the internet.

Terminate HTTPS at the reverse proxy and forward traffic to Gunicorn on port 3000. Browser cookies are always `Secure`, therefore **direct HTTP logins are not supported**. Behind Cloudflare, use Full (strict) and a trustworthy origin certificate. Review proxy IP allowlists, headers, and rate limits according to your setup.

For iPhone PWA installation, use Safari's **Add to Home Screen**. Push requires permissions and supported OS/browser capabilities. For privacy, notify users that booking names may appear in notifications.

## Startup and diagnostics

The startup scripts first wait for PostgreSQL TCP connectivity, initialize schema migrations, then run Gunicorn. Example health check: `curl -fsS https://booking.example.com/health` (replace host).

A successful response looks like:

```json
{"ok":true,"version":"3.15.0"}
```

If a build fails during tests, inspect the complete traceback, not only the final `exit code: 1` line. Build in a clean source directory so untracked credentials cannot be copied into the image.

## Known security tradeoffs

See `SECURITY.md`. Security scans of OS and Python packages are required for each release. Backups, firewall restrictions, MFA and secure reverse-proxy configuration remain the responsibility of each operator.
