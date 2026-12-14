# Security policy

## Supported versions

Security fixes are applied to the latest release on `main`. Older releases are
not supported.

## Reporting a vulnerability

Do not open a public issue for a vulnerability. Use GitHub's private
vulnerability reporting:

https://github.com/ezurinho/motor-ia-estrategias-btc/security/advisories/new

Include the affected version, the steps to reproduce, and the impact you
observed. A maintainer will acknowledge the report and coordinate a fix and a
release.

## Scope

The registry is a local research tool. It starts on `127.0.0.1` and has no
authentication; `--allow-remote` exposes it to a network and is the operator's
choice. Reports about the local server, the dashboard, the update check and the
packaged executable are in scope. The project does not run live orders and has
no broker credentials to protect.
