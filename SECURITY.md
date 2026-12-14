# Security policy

## Supported versions

The latest tagged release is supported. Fixes land on the default branch and in
the next patch release; older tags are kept for reference only.

## Reporting a vulnerability

Report privately through GitHub Security Advisories on
`https://github.com/ezurinho/pares/security/advisories/new`. Do not open a public
issue for a vulnerability.

Include the affected version, the steps to reproduce, and the impact you
observed. A maintainer will acknowledge the report and agree on a disclosure
date before any public write-up.

## Scope

Pares is a local, paper-only research tool. The dashboard binds to loopback by
default and has no authentication; exposing it with `--allow-remote` is outside
the supported setup. Never commit `config/prod.env`, exchange credentials or a
`.env` file. The update check reads a public release feed with no token and
stores only the release tag, the release URL and the check time.
