# Publish a release as ezurinho

The Windows workflow uses `${{ github.token }}`. GitHub treats that token as
`github-actions[bot]`. The bot can upload `pares.exe`, but it cannot own the
release as `ezurinho`.

Do this to publish as `ezurinho`:

```bash
gh auth login --hostname github.com --git-protocol https
gh auth status
gh api user --jq .login        # must print ezurinho
```

The classic token needs the `repo` scope. A fine-grained token needs
`Contents: Read and write` and `Metadata: Read`.

Create the release from `master`. This command creates the tag too:

```bash
gh release create v0.2.43 \
  --repo ezurinho/pares \
  --target master \
  --title "pares 0.2.43" \
  --notes-file RELEASE_NOTES.txt \
  pares.exe Pares-0.2.43-windows-x64.zip LICENSE SHA256SUMS.txt
```

Check the author and the hashes:

```bash
gh release view v0.2.43 --repo ezurinho/pares --json author,assets
gh release download v0.2.43 --repo ezurinho/pares --dir /tmp/pares-check
cd /tmp/pares-check && sha256sum -c SHA256SUMS.txt
```

Trading stays paper. `live_enabled` stays `false`. Do not change the workflow
token.

## Release ownership

Only `ezurinho` creates a release. Run this step from a local shell with the
owner token. A workflow may build files and attach them to a release that
already exists. A workflow must not create a release with `GITHUB_TOKEN`,
because that author is `github-actions[bot]`.

```bash
gh release create vX.Y.Z --verify-tag --title "PRODUCT X.Y.Z" \
  --notes-file RELEASE_NOTES.txt
```

Then upload the checked assets with `gh release upload`. Verify the author and
every file before you announce the release.
