# Publish a release as ezurinho

The Windows workflow builds `ezur.exe` and uploads the files. It does not create
the release. A workflow release would show `github-actions[bot]`. The release
must exist first and must be created by the `ezurinho` account.

## Steps

1. Check the account. The login must print `ezurinho`.

```bash
gh auth status
gh api user --jq .login
```

2. Push the commit and the tag.

```bash
git push origin master
git tag vX.Y.Z
git push origin vX.Y.Z
```

3. Create a draft release as `ezurinho`. Use the real version and notes.

```bash
gh release create vX.Y.Z \
  --repo ezurinho/ezur-bot \
  --draft \
  --target vX.Y.Z \
  --title "ezur bot X.Y.Z (unsigned Windows preview)" \
  --notes-file dist/RELEASE_NOTES.txt
```

4. Build and upload with the workflow. The workflow only attaches files.

```bash
gh workflow run windows-release.yml --repo ezurinho/ezur-bot --ref vX.Y.Z
gh run watch --repo ezurinho/ezur-bot
```

5. Check the author and the files. Publish the draft only when the checks pass.

```bash
gh release view vX.Y.Z --repo ezurinho/ezur-bot --json author,assets,isDraft
gh release edit vX.Y.Z --repo ezurinho/ezur-bot --draft=false
```

The release must have one `ezur.exe`, `LICENSE`, `RELEASE_NOTES.txt` and
`SHA256SUMS.txt`. Download the files and run `sha256sum -c SHA256SUMS.txt`.

Do not let a workflow create a release. Do not add a second executable.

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
