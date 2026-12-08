# Changelog

## 3.15.0 — Public source preparation (release candidate)

- Project prepared for GitHub and Docker Hub, with MIT license, public documentation and release-only CI/CD.
- Removed the installation-specific PostgreSQL IP fallback and replaced personalized test data with synthetic names.
- Included a non-overwriting example (`examples/compose.example.yml`) and security/release checklists.
- Set Gunicorn's unnecessary control socket to disabled by default.
- Preserved booking, admin, MFA, push and calendar data structures and behavior from v3.14.4.

## 3.14.4

- Fixed stale public-calendar and PWA asset tests in the Docker build.

## 3.14.3

- Preserved date selection across month/year navigation; added drag support into following month.

## 3.14.2

- Push message formatting now includes app name, user, guest name and Swiss-style dates.

## 3.14.0–3.14.1

- Centered month navigation, consistent arrow positions and year selector below the calendar.

## 3.13.2

- Displayed an unobtrusive pale checkout-date indicator without blocking same-day arrival.

## 3.13.0–3.13.1

- Added admin password reset/account deletion and a targeted setuptools security update.

Earlier history is available in the privately distributed archives. This public repository begins with a clean source tree, without importing any private Git history.
