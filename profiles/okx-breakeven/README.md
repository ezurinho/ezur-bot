# OKX break-even 1R paper profile (BTC 4h)

Separate paper-only profile from the 0.2.65 research round. Same BTC 4h channel_trend
settings as `profiles/okx/config.json` plus `risk.breakeven_at_r: 1.0` (stop moves to entry
at +1R). It uses `feed.provider: public` and shares the market cache and account folder
with the exe when started with the shared profile helper.

Run it without touching the main profile:

```
python run.py --profile profiles/okx-breakeven --port 8766 --open
```

Paper only: `live.live_enabled` stays false. Do not put real money on it.
