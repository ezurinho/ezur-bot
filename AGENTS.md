# Project rules

## Commits

- The author and committer must be `ezurinho <300234059+ezurinho@users.noreply.github.com>`.
- Do not add trailers. Do not add `Co-Authored-By` or an agent footer.
- Write the subject in English. Use one short sentence that says why.
- Make one logical change per commit. Stage the files by name.
- Work against `origin/master`. Do not rewrite history.

## Checks

Run these before a release:

```bash
python -m pytest tests -q
python -m ruff check .
cd frontend && npm test && npm run build
```

The browser test needs Chromium:

```bash
python -m pytest tests/test_ui_browser.py -q
```

## Operation

- This is a paper trading project. Keep `live_enabled` at `false`.
- Do not invent a result. Every number comes from a command or a stored file.
- Do not lower a test, a threshold or a coverage floor to make a check pass.
- Keep the UI flat. Do not add gradients or shadows.
- Use whole numbers in the UI.

## Releases

- One `ezur.exe` per release.
- Create the release as `ezurinho`.
- Upload `ezur.exe`, `LICENSE`, `RELEASE_NOTES.txt` and `SHA256SUMS.txt`.
- Download the files and run `sha256sum -c SHA256SUMS.txt`.
- Read `docs/releasing.md` for the exact steps.
