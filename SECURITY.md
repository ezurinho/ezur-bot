# Security Policy

## Supported versions

The latest published release is supported. Security fixes ship in the newest
tag; older builds do not receive patches.

## Reporting a vulnerability

Use GitHub private vulnerability reporting on this repository:

1. Open the **Security** tab.
2. Choose **Report a vulnerability**.
3. Include the installed version (`ezur --version`), Windows version, the
   steps to reproduce, the impact and any log excerpt.

Do not open a public issue for a vulnerability. Do not attach a live account
token, broker key or a database with real fills.

## Scope

- The FastAPI server, the trading engine and the SQLite state.
- The desktop updater: release lookup, Ed25519 signature and SHA-256 verification, the file swap and the rollback watchdog.
- The release pipeline and the published assets.

A report that the updater accepts an asset whose digest does not match the
GitHub API or the signed `SHA256SUMS.txt` is in scope. A report that the
updater installs a release without a valid signature from the pinned public
key is in scope. A report that a locally modified `ezur.exe` behaves
differently is not.

## Out of scope

- Losses from a trading strategy. The app is paper-only by design.
- A user who runs the server on an untrusted network without a reverse proxy.
- Vulnerabilities in a dependency that is already fixed in the latest lockfile.
