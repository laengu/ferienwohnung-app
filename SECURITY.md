# Security policy

This project is community-maintained and provided without any warranty.

## Reporting vulnerabilities

Please use **GitHub > Security > Advisories > Report a vulnerability** in the project repository, if enabled, to disclose a security issue privately. **Do not publish working exploits or secrets in a public issue.** If private reporting is unavailable, contact the repository maintainer through a private channel and ask them to enable private vulnerability reporting.

## Supported versions

Only the most recent maintained release is expected to receive fixes. Earlier versions may still contain known vulnerabilities. The README and release checklist must be updated with the actual supported release policy by maintainers.

## Deployment safeguards

- Use HTTPS all the way to the reverse proxy; browser authentication relies on Secure session cookies.
- Restrict PostgreSQL to trusted network hosts; use a dedicated DB and user. Prefer authenticated encrypted PostgreSQL transport (`DB_SSLMODE=verify-full`) when suitable certificates are available.
- Set strong `SESSION_SECRET`, first-boot credentials and VAPID keys; **never** commit real deployment configs.
- Limit HTTP request rates at the edge; database login-attempt tracking is supplemental.
- Keep PostgreSQL and the container image patched, monitor security scanners, and back up/restore-test databases.
- Web Push sends selected booking information to all subscribed users; only enable it if this matches your privacy expectations.
- Public availability reveals which date ranges are occupied, but never guest names or creator details. Consider privacy implications before enabling the public calendar.

## Known limitations that need further review

- Runtime dependency and Debian CVEs were not fully resolved or retested in this preparation environment. Do not treat a clean source scan as proof that a built image is free of CVEs.
- Push subscription endpoints must be HTTPS, but they are supplied by logged-in users and are not currently restricted to a list of push-provider hostnames. Deploy behind egress restrictions if that is a concern; a future release should enforce a robust allowlist or outbound SSRF guard.
- Existing rate-limit middleware uses in-memory state and the direct peer address, which may be a reverse proxy. Protect the public endpoint and login at the edge; do not blindly trust arbitrary forwarded-IP headers.
- Session and MFA behavior should receive an external security review before widespread deployments.
