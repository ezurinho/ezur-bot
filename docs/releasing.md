# Publish a release as ezurinho

The Windows workflow uses `${{ github.token }}`. GitHub treats that token as
`github-actions[bot]`. The bot can upload `ezur.exe`, but it cannot own the
release as `ezurinho`.

Do this to publish as `ezurinho`:

```bash
gh auth login --hostname github.com --git-protocol https
gh auth status
gh api user --jq .login        # must print ezurinho
```

The classic token needs the `repo` scope. A fine-grained token needs
`Contents: Read and write` and `Metadata: Read`.

Build `dist/ezur.exe`, `dist/RELEASE_NOTES.txt` and `dist/SHA256SUMS.txt` first.
Create the release from `master`. This command creates the tag too:

```bash
gh release create v0.1.57 \
  --repo ezurinho/ezur-bot \
  --target master \
  --title "ezur bot 0.1.57 (unsigned Windows preview)" \
  --notes-file dist/RELEASE_NOTES.txt \
  dist/ezur.exe dist/SHA256SUMS.txt LICENSE
```

Check the author and the one executable:

```bash
gh release view v0.1.57 --repo ezurinho/ezur-bot --json author,assets
gh release download v0.1.57 --repo ezurinho/ezur-bot --pattern "ezur.exe" --pattern "SHA256SUMS.txt" --dir /tmp/ezur-check
cd /tmp/ezur-check && sha256sum -c SHA256SUMS.txt
```

Keep one `ezur.exe` in the release. Do not add a second executable. Do not
change the workflow token.
