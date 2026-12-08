# Contributing

Thanks for helping improve this holiday booking app.

- Open an issue for major proposed changes first. Keep pull requests focused.
- Do not include real booking names, personal details, credentials, database exports, or production Compose files in commits or screenshots.
- Run the Python and JavaScript tests from the README. For changes to the API, add tests verifying **authorization**, **CSRF** and **exclusive departure dates**.
- Test public/anonymous responses to ensure guest names and user information never leak.
- Avoid relaxing MFA, session-cookie protection or SQL-overlap constraints.
- Treat failures in CI or security scans as release blockers until reviewed.
- New contributions are submitted under the project's MIT License; confirm you have rights to the work you contribute.
