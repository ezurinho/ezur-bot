# Changelog

## 0.1.2 - 2026-12-07

- The Windows build installs the hashed requirements with a Windows marker for
  uvloop, fails the step when pip fails, and no longer copies a CSV that is not
  in the repository.
- The packaged desktop app runs its self-test before the release is published.

## 0.1.1 - 2026-12-07

- The desktop app publishes a tested Windows onedir build as a zip with its
  dependencies, release notes and SHA256SUMS. The build runs `--self-test`
  before upload.
- The API and readiness errors are in English.

## 0.1.0 - 2026-12-05

- The daily cap can be switched off: the snapshot drops the stale reason and
  the paper day line says `sin tope`.
- Research settings are built before the profile, and the duplicated cost
  defaults are gone from the profile seam.
- The cap-off and profile seams have tests; the backend keeps its 85% coverage
  floor.
