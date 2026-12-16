# round 61 — dashboard origin and reproducible backtest export

## dashboard

- Live server on `http://127.0.0.1:8765` (paper profile `okx`, real market data, no real money), started headless through `scripts/watchdog.py`; the watchdog checks `/api/ready` every 5 s and relaunches `run.py` if it stops answering.
- HTTP `/api/status` with `Origin: http://127.0.0.1:8765` and `Origin: http://localhost:8765`: `200`. With `Origin: https://evil.example` or `Origin: null`: `403 origin not allowed`.
- WebSocket `/api/ws` accepts both local origins and rejects foreign origins with 403.
- Headless Chromium opened `http://127.0.0.1:8765/`: title `ezur bot · trading terminal`, state `running · PAPER`, version chip `v0.1.77`, zero console errors, no `origin not allowed` text. Screenshot: `docs/renders/dashboard-live-1440.png`.

## reproducible backtest export

```bash
python -m server.backtest --config profiles/okx/config.json --dataset data.csv --strategy reference --reproducible-out run.json
```

`run.json` is canonical JSON with `export_sha256`; the dataset path is not part of it (`dataset_id` hashes the content). Same inputs -> same bytes; renamed copy -> same bytes; different data -> different hash. Tests: `tests/test_backtest_report.py -k reproducible`.
