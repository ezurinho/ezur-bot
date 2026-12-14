# Publish a release as ezurinho

Only `ezurinho` may publish a release. The Windows workflow uses
`${{ github.token }}`. GitHub treats that token as `github-actions[bot]`.
The workflow can upload files, but it must never create the release.

## Local flow

1. Check the account and the token scope.

```bash
gh auth login --hostname github.com --git-protocol https
gh auth status
gh api user --jq .login        # must print ezurinho
```

The classic token needs the `repo` scope. A fine-grained token needs
`Contents: Read and write` and `Metadata: Read`.

2. Set `.github/version` and commit the release changes on `main`.

3. Create the release as `ezurinho` with no assets. The tag points at `main`.

```bash
version=$(tr -d '\r\n' < .github/version)
gh release create "v$version" \
  --repo ezurinho/motor-ia-estrategias-btc \
  --target main \
  --title "Motor IA Registry $version (unsigned Windows preview)" \
  --notes "See the attached RELEASE_NOTES.txt."
```

4. Run the Windows workflow. It builds, tests, writes the checksums and
uploads the files. It stops if the release does not exist.

```bash
gh workflow run windows-release.yml \
  --repo ezurinho/motor-ia-estrategias-btc --ref main
```

5. Check the author and the hashes.

```bash
gh release view "v$version" \
  --repo ezurinho/motor-ia-estrategias-btc --json author,assets
gh release download "v$version" \
  --repo ezurinho/motor-ia-estrategias-btc --dir /tmp/motor-check
cd /tmp/motor-check && sha256sum -c SHA256SUMS.txt
```

The author must be `ezurinho`. Do not change or expose the workflow token.
