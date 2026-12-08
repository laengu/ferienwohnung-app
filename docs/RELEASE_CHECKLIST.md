# Public release checklist

This source package is a **candidate**, not proof of a production-audited application. Complete every applicable item **before** publishing a tag or Docker Hub image.

- [ ] Confirm you are authorized to publish all application code and generated/reused icons under MIT; set the correct copyright holder in `LICENSE`.
- [ ] Verify no personal/production data, local IPs, domains, real sample booking names, Docker configs, credentials or private keys remain in the source or Git history.
- [ ] Enable GitHub push protection, secret scanning and private vulnerability reporting where available.
- [ ] Run `python scripts/check_public_release.py` and a proper secret scanner (e.g., Gitleaks) on the complete Git history.
- [ ] Confirm current dependency CVEs, transitive dependencies and Debian security fixes; run an image scan (e.g., Trivy). Review *high* findings even without fixed versions.
- [ ] Review all third-party dependency licenses and attribution obligations; the MIT LICENSE in this repo does not replace them.
- [ ] Test in Docker on **amd64** and **arm64** (if publishing multi-platform), plus unit/API/browser tests.
- [ ] Use a disposable PostgreSQL database and verify first boot, new admin + TOTP, login, guest calendar, adjacent bookings, cross-month bookings, push subscribe/unsubscribe, annual report and admin user-management behavior.
- [ ] Check rate limiting and Web Push subscription endpoint safety; arrange egress restrictions or improved allowlist before untrusted deployments.
- [ ] Review screenshots, issue templates and public documentation for identifying data.
- [ ] Create an empty public GitHub repository and push **only this clean tree**, not historical backup ZIPs.
- [ ] Configure repository Actions variable `DOCKERHUB_USERNAME` and **secret** `DOCKERHUB_TOKEN` (Docker Hub access token with narrowly scoped write rights). Never add it to the repository.
- [ ] Create or verify the matching Docker Hub repository `DOCKERHUB_USERNAME/ferienwohnung`.
- [ ] Push a semantic version tag `v3.15.0` only **after** validation. The Docker workflow pushes tags `3.15.0` and `latest` for stable tags.
- [ ] Publish release notes and image digest; verify `docker pull` and start the published image using fresh credentials.

## GitHub / Docker Hub release sequence

1. `git init`, `git add .`, `git commit -m "Initial public release candidate"` in the **cleanly extracted** repository folder.
2. Connect the repository to GitHub as instructed by GitHub; push your initial `main` branch. CI runs but does **not** publish a Docker image.
3. Fix all CI failures and review security scan output, then approve copyright/licensing requirements.
4. Set Docker Hub credentials in GitHub repository Settings > Secrets and variables > Actions.
5. Use `git tag v3.15.0` and `git push origin v3.15.0` **only when ready**. The publishing workflow runs tests and builds a multi-platform image for Docker Hub.

If the source code has changed since the tag, create another version/tag; never silently overwrite a released tag.
