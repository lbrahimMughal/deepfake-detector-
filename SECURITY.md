# Security policy

## Supported versions

Only the latest version on the `main` branch receives fixes.

## Reporting a problem

Do **not** open a public issue for active security vulnerabilities.

Use GitHub private vulnerability reporting on this repository: go to the **Security** tab and select **Report a vulnerability**. If that is not available, contact the maintainer **lbrahimMughal** through GitHub.

Include:

- A clear description of the problem and its impact.
- Steps to reproduce it.
- Affected files or endpoints, if known.
- Any proof-of-concept input that uses non-private test data.

Please give us time to review and fix the problem before public disclosure.

## Security scope and known limits

This project is a local single-user prototype. These are known limits, not vulnerabilities:

- There is no authentication or user accounts.
- The API and UI bind to loopback only. Do not expose them to a public network.
- Uploaded media, face crops, reports and SQLite records are stored unencrypted and are kept until you delete them manually.
- There is no automatic retention or chain-of-custody support.

Reports about missing production features are welcome as feature requests. Reports about path traversal, unsafe file handling, code execution, report injection, unsafe dependency behavior or data leaks are security reports.
