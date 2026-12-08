# Source review notes — first public release candidate

The baseline source was the tested v3.14.4 release. These notes are not a penetration-test report.

## Findings addressed in v3.15.0

1. Removed the hard-coded private PostgreSQL hostname fallback from `wait_for_db.py`: deployment must specify `DB_HOST`.
2. Replaced deployment-related names appearing in test data with synthetic, generic examples.
3. Added `.gitignore` and tightened `.dockerignore` to avoid packaging local keys, Compose configs, SQL dumps and reports. The installed application now also includes a copy of the MIT LICENSE.
4. Added a static source-release hygiene check and scheduled tests/critical-CVE scanning for Docker images in GitHub Actions.
5. Disabled the unused Gunicorn control socket by default for non-root execution.

## Security controls already present in the baseline

- Secure, HttpOnly, SameSite=Lax session cookies; CSRF required for mutating API requests.
- TOTP MFA enrollment/verification and Argon2 password hashing.
- PostgreSQL parameter binding and exclusion constraint for overlapping bookings.
- Authenticated private booking API; public calendar exposes only combined occupied date ranges.
- User permission checks on cleaning updates, cancellations and admin operations.
- HTTP security headers and no-store caching for sensitive endpoints.

## Open issues / validation required before publication

- Historical scan on 2026-11-17 showed **215 scanner entries, including 72 high, 0 critical** in that specific Docker image. This number is **not** a current scan of the new release. Run Trivy or equivalent on the built v3.15.0 image.
- A full third-party dependency license audit, CVE reachability analysis, and independent penetration test have **not** been performed.
- Push subscription URLs are user-controlled HTTPS endpoints; SSRF/egress controls need review before opening registrations to untrusted users (registration is admin-controlled in the current app).
- Flask-Limiter's in-memory per-IP controls may see the reverse proxy's IP rather than a distinct visitor. Configure safe trusted proxy handling and edge controls appropriately.
- Public occupancy data intentionally reveals empty/occupied date ranges. Assess household safety and privacy implications.
- The application database account performs `CREATE EXTENSION`/schema creation on startup, which may require higher privileges than ideal long term. For hardened production, provision/migrate schemas separately and restrict runtime DB rights.
- Authenticated push notifications include guest names. Confirm end-user privacy expectations and handling requirements.
- There is no lockfile with cryptographic hashes for indirect dependencies; package downloads and Debian packages can change between builds. Consider reproducible dependency locking before wide distribution.

## Checks performed in the preparation environment

- Source hygiene scan; no embedded production secrets found by this limited checker.
- Python compilation; JavaScript syntax and calendar regression tests; standalone annual-report tests.
- ZIP content and private-configuration exclusion verification.
- Full Python unit test suite and Docker build **not executable** in this environment owing to unavailable package downloads and Docker daemon. GitHub CI is configured to run them before publishing.

**Publishing gate:** Complete `docs/RELEASE_CHECKLIST.md`; do not claim the project or Docker image is CVE-free.
