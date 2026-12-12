# Publish a release as ezurinho

The Windows workflow uses `${{ github.token }}`. GitHub treats that token as
`github-actions[bot]`. The bot can upload `MotorIA-Registry.exe`, but it cannot
own the release as `ezurinho`.

Do this to publish as `ezurinho`:

```bash
gh auth login --hostname github.com --git-protocol https
gh auth status
gh api user --jq .login        # must print ezurinho
```

The classic token needs the `repo` scope. A fine-grained token needs
`Contents: Read and write` and `Metadata: Read`.

Set `.github/version` and create the release from `main`. This command creates
the tag too:

```bash
gh release create v1.0.36 \
  --repo ezurinho/motor-ia-estrategias-btc \
  --target main \
  --title "Motor IA Registry 1.0.36 (unsigned Windows preview)" \
  --notes-file dist/RELEASE_NOTES.txt \
  dist/MotorIA-Registry.exe \
  "dist/MotorIA-1.0.36-windows-x64.zip" \
  LICENSE SHA256SUMS.txt
```

Check the author and the hashes:

```bash
gh release view v1.0.36 --repo ezurinho/motor-ia-estrategias-btc --json author,assets
gh release download v1.0.36 --repo ezurinho/motor-ia-estrategias-btc --dir /tmp/motor-check
cd /tmp/motor-check && sha256sum -c SHA256SUMS.txt
```

Do not change the workflow token.
