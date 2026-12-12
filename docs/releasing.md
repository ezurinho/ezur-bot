# Publish a release as ezurinho

Only `ezurinho` creates a release. A workflow uses the repository token, and
GitHub records that token as `github-actions[bot]`. The workflow may attach
files to a release that already exists. It must not create the release.

## Steps

1. Bump the version in `pyproject.toml`, `src/pares/__init__.py` and
   `uv.lock`. Update `README.md` and `CHANGELOG.md`.
2. Run the tests and commit. Author and committer must be `ezurinho`.
3. Push the commit and the tag.

```bash
git push origin master
git tag vX.Y.Z
git push origin vX.Y.Z
```

4. Create the release from a local shell with the owner token. The release
   starts with no assets.

```bash
gh release create vX.Y.Z --repo ezurinho/pares --verify-tag \
  --title "Pares X.Y.Z (unsigned Windows preview)" \
  --notes "Unsigned Windows preview build for Pares X.Y.Z."
```

5. Run the Windows workflow. It builds the files and attaches them to the
   release. It does not create a release.

```bash
gh workflow run windows-release.yml --repo ezurinho/pares --ref master
```

6. Check the author and every file.

```bash
gh release view vX.Y.Z --repo ezurinho/pares --json author,assets
gh release download vX.Y.Z --repo ezurinho/pares --dir /tmp/pares-check
cd /tmp/pares-check && sha256sum -c SHA256SUMS.txt
```

Trading stays paper. `live_enabled` stays `false`. Do not change the workflow
token.
