---
id: repo-attribution
title: "Commits without attribution to Codebuff"
category: decision
status: active
tags: [git, github, attribution]
created: "2026-11-27T17:18:50"
updated: "2026-11-30T19:47:30"
---

<!-- compiled_truth -->
# Regla

No commit of this project has `Co-Authored-By: Codebuff` or the line
«Generated with Codebuff». The user requested that no repo list to the
tool as a contributor and the only way is that there is no commit of yours left
in the default branch. Only the author of the article must appear on GitHub.
repositorio.

# Lo que se hizo (2026-11-27)

- Rewrote the message for all commits in five repos: `ezur-bot`,
  `combat-wraith`, `discord-quest-completer`, `motor-ia-estrategias-btc` y
  `ezuryseth-releases`. En los tres restantes (`ezurinho`, `chess-wraith`,
  `nitro-wraith`) there was no trace, so they were not touched.
- Content trees did not change (same tree hash in branch per
  defect before and after); only the commit SHAs changed.
- Protection of `master` in `ezur-bot` (force-push prohibited, admins
  included) was removed, pushed and restored as is.
- Backups of previous history: `%TEMP%\ezur-rewrite-backups\*.bundle`.

# Alcance historico (2026-12-01)

On that date, the default branch of the 12 repos that existed were cleaned
then the tags and the contributors API, which no longer lists the deleted account.
In `ezur-bot` there are two anonymous identities of their own machines, without a user account.
GitHub asociada.

# Alcance (2026-12-06)

`ezurinho` and `ezuryseth-releases` repositories removed; the check
left with 10 repos. This document is kept as a history of the cleaning of
attribution, not as a list of active repositories.

There are two residuals that can only be removed by rewriting history or with support from
GitHub:

- Commits prior to 2026-12-01 retain the old version of this
  file with the name of the account.
- `refs/pull/15/head` of `ezur-bot` points to the previous tree. The PR is closed
  and merged, the branch no longer exists, and the ref does not count for the graph
  contributors or for any active branch.

# Consecuencias

- Any previous clone diverges: there must be `fetch` and `reset --hard`.
- Reopening or merging those PRs would reintroduce attribution on the branch for
  defecto.


## Timeline

- time: 2026-11-27T17:18:50
  kind: decision
  summary: "Created this page: Commits without attribution to Codebuff"
  source: created via brain create-page
  affects: [repo-attribution]

- time: 2026-11-27T17:18:50
  kind: decision
  summary: "Commits do not have Codebuff Co-Authored-By trailer; external attribution was removed by rewriting five repos on 2026-11-27."
  source: "session 2026-11-27"
  affects: [repo-attribution]

- time: 2026-11-27T17:51:16
  kind: decision
  summary: "The rule is enforced with .githooks/commit-msg and the CI attribution job; they both share scripts/check_attribution.py and the hook is triggered with git config core.hooksPath .githooks."
  source: "session 2026-11-27"
  affects: [repo-attribution]

- time: 2026-11-28T00:52:56
  kind: decision
  summary: Verify that the API only lists ezurinho and closes the gap in the footer Generated with Codebuff in the guard and its tests
  source: "User request: Always remove Codebuff on GitHub; API 2026-11-28"
  affects: [repo-attribution]

- time: 2026-11-30T19:25:21
  kind: decision
  summary: Write the tool account and verify tags and PR refs in the 12 repos
  source: "User request 2026-12-01"
  affects: [repo-attribution]

- time: 2026-11-30T19:40:12
  kind: decision
  summary: "Corrects the scope: the default branch is cleaned and previous commits retain the name; records the manual writing of a timeline entry"
  source: "Audit 2026-12-01"
  affects: [repo-attribution]

- time: 2026-11-30T19:43:59
  kind: decision
  summary: "Fix verification: PR 15 ref and previous commits keep the old tree; the rest of the surfaces are clean"
  source: "Audit 2026-12-01 (pass 2)"
  affects: [repo-attribution]

- time: 2026-11-30T19:47:30
  kind: decision
  summary: "Requires the contributors API: the deleted account does not appear, although ezur-bot retains anonymous identities of its own machines"
  source: "Audit 2026-12-01 (pass 3)"
  affects: [repo-attribution]
