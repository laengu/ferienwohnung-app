# Ferienwohnung App 🏡

**Self-hosted holiday apartment booking calendar** · Python / Flask / PostgreSQL / PWA

A small, independently deployable booking calendar for one apartment per installation. The same Docker image can serve multiple apartments **when each installation has its own isolated PostgreSQL database and configuration**.

> **Status:** Public-release candidate based on the privately deployed v3.14.4. Review the [release checklist](docs/RELEASE_CHECKLIST.md), copyright ownership and current security scan before publishing a stable image.

## Features

- Public calendar displaying occupied days as **Gebucht**; private guest and user details require login.
- Desktop mouse, touch, and two-click date selection across month/year boundaries.
- Exclusive checkout date: one booking may depart on the day another arrives.
- Guest name and external-cleaning checkbox; booking creator and date recorded.
- Accounts with mandatory TOTP MFA and Argon2 password hashes; admin can reset passwords and deactivate/delete accounts.
- Web Push for subscribed users (optional), year-end report (December 31, 23:59 Europe/Zurich).
- Responsive PWA with installable home-screen icon. User interface is currently in German.

## Quick start

1. Create an **empty, separate PostgreSQL database** and a dedicated database user. Initial setup runs `CREATE EXTENSION IF NOT EXISTS btree_gist`; ensure the database administrator grants the necessary privileges or installs the extension first.
2. Configure the environment variables listed below. Run behind an HTTPS reverse proxy (secure cookies and browser Push require HTTPS).
3. Copy [`examples/compose.example.yml`](examples/compose.example.yml) to your own `compose.yaml` and configure it. **Never commit your working Compose file or any secrets.** The example binds to `127.0.0.1:3000` for a proxy on the same host; adapt networking for your setup.
4. Set `DOCKER_IMAGE` to a published image you trust, or build locally: `docker build -t ferienwohnung:local .`.
5. Run `docker compose up -d`. Open the configured HTTPS address; log in with `ADMIN_USERNAME` and `ADMIN_PASSWORD`, then enroll TOTP MFA.
6. Change/remove the first-boot `ADMIN_PASSWORD` after initial setup. Rotate secrets immediately if exposed.

See [deployment & security guide](docs/DEPLOYMENT.md) for a detailed explanation.

### Required environment variables

| Name | Purpose |
|---|---|
| `SESSION_SECRET` | Random stable secret, **minimum 32 characters**; changing it signs users out |
| `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Dedicated PostgreSQL connection |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | **First boot only**, to create initial admin account |
| `APP_NAME` | Display name of this installation, e.g. *Alpenblick* |
| `APP_URL` | Canonical HTTPS URL (for deployment documentation) |

Common optional variables: `DB_PORT=5432`, `DB_SSLMODE=prefer` (use `verify-full` with trusted certificates where practical), `PASSWORD_MIN_LENGTH=14` (allowed: 8–128), `DB_POOL_MAX=3`, `WEB_THREADS=4`, `DB_WAIT_TIMEOUT=180`, `DB_READY_TIMEOUT=180`, `DB_WAIT_INTERVAL=3`, `TZ=Europe/Zurich`, `PUSH_POLL_INTERVAL=5`, `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` and `VAPID_SUBJECT` (all three needed for Web Push).

> **Important:** `APP_NAME` changes the visible app name; the image remains generic. `APP_URL` is currently configuration metadata, not an enforcement mechanism for request origins.

## Development and testing

```sh
python -m pip install -r requirements.txt
SESSION_SECRET=build-test-only-not-for-production-0000000000000000 python -m unittest discover -s tests -v
for f in tests/*_check.js; do node "$f"; done
python scripts/check_public_release.py
```

Python 3.13 and Node.js are used for the checks. The Dockerfile also runs the Python tests during an image build. Integration tests against a real PostgreSQL instance and real browser Push must be performed before production release.

## Publishing

GitHub Actions workflows in [`.github/workflows/`](.github/workflows/) run tests and can publish to Docker Hub **only for pushed `v*.*.*` tags** after validation. Configure repository variable `DOCKERHUB_USERNAME` and Actions secret `DOCKERHUB_TOKEN`. See [release checklist](docs/RELEASE_CHECKLIST.md); do not tag until the security and licensing review is complete.

## Licensing

MIT License — see [LICENSE](LICENSE). The listed copyright holder must be confirmed by the person or organization with the rights to the code and artwork before the first public release. Third-party Python dependencies retain their own licenses.

Security issues: see [SECURITY.md](SECURITY.md). Contributions: see [CONTRIBUTING.md](CONTRIBUTING.md).
