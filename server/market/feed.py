"""Market feeds.

A feed yields ``Tick`` objects whose ``bars`` mapping is keyed by every enabled
instrument. Nothing here knows which symbols exist: they arrive as a list.
"""

from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from ..config import MIN_TICK_SIZE
from ..models import Bar, Tick
from . import synthetic


class MarketFeed:
    name = "base"

    def iter_ticks(self) -> Iterator[Tick]:  # pragma: no cover - interface
        raise NotImplementedError


class SimulatedFeed(MarketFeed):
    name = "simulated"

    def __init__(
        self,
        seed_date: str,
        instruments: list[str],
        *,
        bars: int = 390,
        interval_minutes: int = 1,
        tick_size: float = 0.25,
        tick_sizes: dict[str, float] | None = None,
        reference_prices: dict[str, float] | None = None,
        start: datetime | None = None,
    ) -> None:
        tick_metadata = [("tick_size", tick_size)] + [
            (f"tick_sizes[{symbol}]", value) for symbol, value in (tick_sizes or {}).items()
        ]
        for label, value in tick_metadata:
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < MIN_TICK_SIZE
            ):
                raise ValueError(f"{label} must be a finite number >= {MIN_TICK_SIZE}")
        for symbol, value in (reference_prices or {}).items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(f"reference_prices[{symbol}] must be positive and finite")
        self.seed_date = seed_date
        self.instruments = list(instruments)
        self.bars_count = bars
        self.interval_minutes = interval_minutes
        self.tick_size = tick_size
        self.tick_sizes = dict(tick_sizes or {})
        self.reference_prices = dict(reference_prices or {})
        self.start = start

    def iter_ticks(self) -> Iterator[Tick]:
        start = self.start or synthetic.session_start(self.seed_date)
        series = {
            symbol: synthetic.generate_session(
                self.seed_date,
                symbol,
                start=start,
                bars=self.bars_count,
                interval_minutes=self.interval_minutes,
                tick_size=self.tick_sizes.get(symbol, self.tick_size),
                reference_price=self.reference_prices.get(symbol),
            )
            for symbol in self.instruments
        }
        step = timedelta(minutes=self.interval_minutes)
        for index in range(self.bars_count):
            stamps = [series[symbol][index].t for symbol in self.instruments]
            yield Tick(
                ts=stamps[0] + step,
                bars={symbol: series[symbol][index] for symbol in self.instruments},
            )


class CSVFeed(MarketFeed):
    name = "csv"

    def __init__(
        self,
        path: str | Path,
        instruments: list[str],
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> None:
        self.path = Path(path)
        self.instruments = list(instruments)
        # Optional window [start, end) to measure a section without copying the CSV.
        self.start = start
        self.end = end

    def iter_ticks(self) -> Iterator[Tick]:
        """Reads sail by sail, without loading the entire dataset into memory.

        The format saves the candles ordered by time and intersperses the
        symbols, so a cube is enough: when the `ts` changes the
        above if all the instruments are there. An unordered file
        rejects rather than emitting out-of-order ticks that the engine would discard."""
        if not self.path.exists():
            raise FileNotFoundError(self.path)
        current_stamp: datetime | None = None
        current: dict[str, Bar] = {}
        step: timedelta | None = None
        with self.path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                symbol = row["symbol"]
                if symbol not in self.instruments:
                    continue
                stamp = _parse_ts(row["ts"])
                if self.start is not None and stamp < self.start:
                    continue
                if self.end is not None and stamp >= self.end:
                    break
                if current_stamp is not None and stamp < current_stamp:
                    raise ValueError(
                        f"dataset not sorted by ts:{stamp.isoformat()} "
                        f"after{current_stamp.isoformat()}"
                    )
                if current_stamp is not None and stamp != current_stamp:
                    gap = stamp - current_stamp
                    if step is None or gap < step:
                        step = gap
                    if len(current) == len(self.instruments):
                        yield Tick(
                            ts=current_stamp + (step or timedelta(0)),
                            bars={name: current[name] for name in self.instruments},
                        )
                    current = {}
                current_stamp = stamp
                current[symbol] = Bar(
                    t=stamp,
                    o=float(row["o"]),
                    h=float(row["h"]),
                    l=float(row["l"]),
                    c=float(row["c"]),
                    v=float(row.get("v") or 0.0),
                )
        if current_stamp is not None and len(current) == len(self.instruments):
            yield Tick(
                ts=current_stamp + (step or timedelta(0)),
                bars={name: current[name] for name in self.instruments},
            )


class LiveFeed(MarketFeed):
    name = "live"

    def iter_ticks(self) -> Iterator[Tick]:
        raise NotImplementedError(
            "LiveFeed has no adapter: configure one before enabling LIVE"
        )


def _parse_ts(value: str) -> datetime:
    text = value.strip().replace("Z", "+00:00")
    stamp = datetime.fromisoformat(text)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp
