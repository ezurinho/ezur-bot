"""Deterministic synthetic 5m fixture for a clean-checkout plumbing run.

It is a seeded random walk, not BTC and not a market observation. The engine
may prove that it runs; its numbers may not be quoted as evidence.
"""

from __future__ import annotations

import hashlib
import math

import numpy as np
import pandas as pd

SAMPLE_BARS = 120_000
SAMPLE_SEED = 7


def load_sample_data(n: int = SAMPLE_BARS) -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(SAMPLE_SEED)
    ts = pd.date_range("2024-01-01", periods=n, freq="5min", tz="UTC")
    phase = np.arange(n)
    drift = 0.00004 + 0.00012 * np.sin(2 * math.pi * phase / 14_000)
    log_returns = drift + rng.normal(0.0, 0.0009, n)
    close = 50_000.0 * np.exp(np.cumsum(log_returns))
    open_ = np.concatenate(([close[0]], close[:-1]))
    wick = np.abs(rng.normal(0.0, 0.0005, n)) * close
    high = np.maximum(open_, close) + wick
    low = np.minimum(open_, close) - wick
    volume = rng.lognormal(mean=1.0, sigma=0.5, size=n)
    df = pd.DataFrame({
        "ts": ts, "open": open_, "high": high, "low": low, "close": close,
        "volume": volume, "quote_volume": volume * close,
        "count": np.full(n, 100), "taker_buy_volume": volume * 0.5,
    })
    prev = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"],
                    (df["high"] - prev).abs(),
                    (df["low"] - prev).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(14).mean()

    digest = hashlib.sha256()
    for stamp, value in zip(ts, close):
        digest.update(f"{stamp.value}:{value:.8f};".encode("ascii"))
    info = {
        "instrument": "SYNTH_BTCUSDT_PERP",
        "source": "deterministic synthetic fixture, not market data",
        "synthetic": True,
        "bars": int(n),
        "start": str(ts[0]),
        "end": str(ts[-1]),
        "timezone": "UTC",
        "sha256": digest.hexdigest(),
        "integrity": {"gaps": 0, "duplicates": 0, "monotonic": True,
                      "unexplained_gaps": 0},
    }
    return df, info


