# OKX break-even 1R paper profile (BTC 4h)

Paper-only profile from the 0.2.65 research round. The break-even 1R rule
(`risk.breakeven_at_r: 1.0`, the stop moves to entry at +1R) passed the
pre-registered 0.2.68 validation and is now part of the default
`profiles/okx/config.json`, so this folder keeps the same BTC 4h settings as a
ready-made separate paper profile for a side-by-side forward book. It uses
`feed.provider: public` and shares the market cache and account folder with
the exe when started with the shared profile helper.

Run it without touching the main profile:

```
python run.py --profile profiles/okx-breakeven --port 8766 --open
```

Paper only: `live.live_enabled` stays false. Do not put real money on it.
