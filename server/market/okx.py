"""OKX public market data feed (spot, keys never needed).

Why OKX: it is the exchange whose public REST endpoints answered from the
machine this was built on (Binance and Bybit return 451/403 by region), it
serves 1-minute candles with no key and no signing, and its payload is small
enough to parse with the standard library.

Two things this feed does that the replay feeds do not:

* **Backfill first.** The strategy needs warmup bars; without them the first
  signals would be computed on an empty history and the chart would start
  mid-air.
* **Never block the event loop.** Fetching happens in a worker thread through
  ``asyncio.to_thread`` and the loop awaits the poll interval, so the websocket
  keeps publishing snapshots while the HTTP call is in flight.

The engine only sees ``Tick`` objects, exactly like with the synthetic feed: the
adapter is the only place that knows the exchange exists.
"""

from __future__ import annotations

import asyncio
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Iterator

from ..models import Bar, Quote, Tick
from .feed import MarketFeed

BASE_URL = "https://www.okx.com"
CANDLES_PATH = "/api/v5/market/candles"
TICKER_PATH = "/api/v5/market/ticker"
MAX_LIMIT = 300
# Techo de seguridad: más que esto multiplica peticiones sin que ninguna
# estrategia lo necesite (23 velas de 15m son 345 minutos de 1m).
MAX_BACKFILL = 1500


class FeedError(RuntimeError):
    """The venue answered something we cannot use."""


def parse_candles(payload: dict[str, Any]) -> list[Bar]:
    """Convert an OKX candle payload into bars, oldest first.

    OKX returns newest first as ``[ts, o, h, l, c, vol, volCcy, volCcyQuote,
    confirm]`` with millisecond timestamps as strings.
    """
    if payload.get("code") not in (None, "0"):
        raise FeedError(f"OKX error {payload.get('code')}: {payload.get('msg')}")
    rows = payload.get("data") or []
    bars: list[Bar] = []
    for row in rows:
        if len(row) < 6:
            continue
        # La última vela llega en curso (`confirm = "0"`): su cierre todavía
        # cambia. Colarla como cerrada fija un cierre parcial y, como la vela
        # definitiva trae el mismo `t`, el motor ya no la procesa.
        if len(row) > 8 and str(row[8]) == "0":
            continue
        try:
            stamp = datetime.fromtimestamp(int(row[0]) / 1000, tz=timezone.utc)
            bars.append(
                Bar(
                    t=stamp,
                    o=float(row[1]),
                    h=float(row[2]),
                    l=float(row[3]),
                    c=float(row[4]),
                    v=float(row[5]),
                )
            )
        except (TypeError, ValueError) as error:
            raise FeedError(f"vela inválida de OKX: {row!r}") from error
    bars.sort(key=lambda bar: bar.t)
    return bars


def parse_ticker(payload: dict[str, Any]) -> Quote:
    """Bid/ask reales del ticker de OKX, con su timestamp.

    El endpoint devuelve ``bidPx``/``askPx`` como strings; un instrumento sin
    libro puede traerlos vacíos o en cero y no sirve para medir el coste.
    """
    if payload.get("code") not in (None, "0"):
        raise FeedError(f"OKX error {payload.get('code')}: {payload.get('msg')}")
    rows = payload.get("data") or []
    if not rows:
        raise FeedError("OKX no devolvió ticker")
    row = rows[0]
    try:
        stamp_raw = row.get("ts")
        stamp = (
            datetime.fromtimestamp(int(stamp_raw) / 1000, tz=timezone.utc)
            if stamp_raw
            else None
        )
        last = float(row["last"]) if row.get("last") not in (None, "") else None
        return Quote(bid=float(row["bidPx"]), ask=float(row["askPx"]), last=last, ts=stamp)
    except (KeyError, TypeError, ValueError) as error:
        raise FeedError(f"ticker inválido de OKX: {row!r}") from error


def aligned_ticks(
    series: dict[str, list[Bar]], *, live: bool = True
) -> Iterator[Tick]:
    """Yield ticks only where every instrument has a bar for that minute.

    A context symbol with holes would otherwise produce a tick with a missing
    bar and silently drop the primary's candle. ``live=False`` marks the
    startup history so readiness does not mistake it for the first live bar.
    """
    if not series:
        return
    indexed = {symbol: {bar.t: bar for bar in bars} for symbol, bars in series.items()}
    common = set.intersection(*(set(bars) for bars in indexed.values())) if indexed else set()
    for stamp in sorted(common):
        yield Tick(
            ts=stamp,
            bars={symbol: indexed[symbol][stamp] for symbol in indexed},
            live=live,
        )


class OKXFeed(MarketFeed):
    name = "okx"

    def __init__(
        self,
        symbol_map: dict[str, str],
        *,
        bars: int = 240,
        poll_interval_s: float = 5.0,
        timeout_s: float = 10.0,
        max_ticks: int | None = None,
        base_url: str = BASE_URL,
    ) -> None:
        if not symbol_map:
            raise ValueError("symbol_map no puede estar vacío")
        self.symbol_map = dict(symbol_map)
        self.bars = max(2, min(int(bars), MAX_BACKFILL))
        self.poll_interval_s = max(0.0, poll_interval_s)
        self.timeout_s = timeout_s
        self.max_ticks = max_ticks
        self.base_url = base_url.rstrip("/")
        self.last_error: str | None = None
        self.polls = 0
        self.failures = 0
        self.quote_polls = 0
        self.quote_failures = 0
        self.last_quote_error: str | None = None
        self._last_ts: datetime | None = None

    # --- HTTP -------------------------------------------------------------
    def _get(self, path: str, query: dict[str, str]) -> dict[str, Any]:
        url = f"{self.base_url}{path}?{urllib.parse.urlencode(query)}"
        request = urllib.request.Request(url, headers={"User-Agent": "ezur/0.1"})
        with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
            return json.loads(response.read().decode("utf-8"))

    def _request(self, inst_id: str, limit: int, after: str | None = None) -> dict[str, Any]:
        query = {"instId": inst_id, "bar": "1m", "limit": str(min(limit, MAX_LIMIT))}
        if after:
            query["after"] = after
        return self._get(CANDLES_PATH, query)

    def _ticker_request(self, inst_id: str) -> dict[str, Any]:
        return self._get(TICKER_PATH, {"instId": inst_id})

    def fetch(self, limit: int, after: str | None = None) -> dict[str, list[Bar]]:
        """One HTTP round trip per instrument; returns bars oldest first."""
        result: dict[str, list[Bar]] = {}
        for internal, inst_id in self.symbol_map.items():
            payload = self._request(inst_id, limit, after)
            result[internal] = parse_candles(payload)
        return result

    def fetch_deep(self, limit: int) -> dict[str, list[Bar]]:
        """Backfill de varias páginas cuando el calentamiento no cabe en una.

        El endpoint devuelve como mucho ``MAX_LIMIT`` velas por petición. Una
        estrategia de 15m con 23 velas de calentamiento necesita 345 minutos;
        con una sola página el motor arrancaba en ``warmup`` y no evaluaba
        señales hasta que el reloj completaba el histórico. Si el límite cabe
        en una página se mantiene el camino de siempre, una sola petición.
        """
        if limit <= MAX_LIMIT:
            return self.fetch(limit)
        result: dict[str, list[Bar]] = {}
        for internal, inst_id in self.symbol_map.items():
            collected: list[Bar] = []
            cursor: str | None = None
            while len(collected) < limit:
                page = parse_candles(
                    self._request(
                        inst_id, min(MAX_LIMIT, limit - len(collected)), cursor
                    )
                )
                if not page:
                    break
                collected = page + collected
                # OKX pagina hacia atrás: `after` pide velas anteriores a ese
                # timestamp. Se retrocede un milisegundo para no repetir la
                # más vieja de la página anterior.
                next_cursor = str(int(page[0].t.timestamp() * 1000) - 1)
                if next_cursor == cursor:
                    break
                cursor = next_cursor
            unique = {bar.t: bar for bar in collected}
            result[internal] = sorted(unique.values(), key=lambda bar: bar.t)[-limit:]
        return result

    def fetch_quotes(self) -> dict[str, Quote]:
        """Una quote por instrumento; es una petición extra por sondeo."""
        return {
            internal: parse_ticker(self._ticker_request(inst_id))
            for internal, inst_id in self.symbol_map.items()
        }

    def _safe_quotes(self) -> dict[str, Quote]:
        """Un ticker caído no puede tumbar las velas: se cae al spread fijo."""
        try:
            quotes = self.fetch_quotes()
        except Exception as error:  # noqa: BLE001 - degradar es el contrato del feed
            self.quote_failures += 1
            self.last_quote_error = str(error)
            return {}
        self.quote_polls += 1
        self.last_quote_error = None
        return quotes

    # --- sync interface (kept for parity with the other feeds) ------------
    def iter_ticks(self) -> Iterator[Tick]:  # pragma: no cover - async is the real path
        raise NotImplementedError("OKXFeed is async: use iter_ticks_async() from the engine")

    async def iter_ticks_async(self) -> AsyncIterator[Tick]:
        emitted = 0
        try:
            backfill = await asyncio.to_thread(self.fetch_deep, self.bars)
        except Exception as error:  # noqa: BLE001 - surfacing it as a stale feed is the point
            self.failures += 1
            self.last_error = str(error)
            raise FeedError(f"backfill de OKX falló: {error}") from error

        # La quote es actual, no histórica: solo acompaña a la última vela del
        # backfill, que es la más reciente. Las anteriores se reproducen sin
        # quote y el motor cobra el spread configurado.
        backfill_ticks = list(aligned_ticks(backfill, live=False))
        quotes = await asyncio.to_thread(self._safe_quotes)
        if backfill_ticks and quotes:
            backfill_ticks[-1] = backfill_ticks[-1].model_copy(update={"quotes": quotes})

        for tick in backfill_ticks:
            self._last_ts = tick.ts
            emitted += 1
            yield tick
            if self.max_ticks is not None and emitted >= self.max_ticks:
                return

        while True:
            await asyncio.sleep(self.poll_interval_s)
            # Tras un fallo puede haber un hueco mayor que la ventana de 5
            # velas: se pide el backfill entero para no perder minutos.
            recovering = self.last_error is not None
            try:
                batch = await asyncio.to_thread(
                    self.fetch, self.bars if recovering else 5
                )
                self.polls += 1
                self.last_error = None
            except Exception as error:  # noqa: BLE001 - a dead venue must degrade, not crash
                self.failures += 1
                self.last_error = str(error)
                # Back off without stopping: the engine decides when it is too stale.
                await asyncio.sleep(min(30.0, self.poll_interval_s * self.failures))
                continue
            fresh = {
                symbol: [bar for bar in bars if self._last_ts is None or bar.t > self._last_ts]
                for symbol, bars in batch.items()
            }
            # Un parón del proceso (no del HTTP) también deja huecos: si la
            # ventana nueva empieza más de dos velas después de la última
            # emitida, se pide el backfill para rellenarlos.
            if not recovering and self._last_ts is not None:
                oldest = min((bars[0].t for bars in batch.values() if bars), default=None)
                if oldest is not None and (oldest - self._last_ts).total_seconds() > 120:
                    batch = await asyncio.to_thread(self.fetch_deep, self.bars)
                    fresh = {
                        symbol: [
                            bar for bar in bars if bar.t > self._last_ts
                        ]
                        for symbol, bars in batch.items()
                    }
            if not all(fresh.values()):
                continue
            fresh_ticks = list(aligned_ticks(fresh))
            quotes = await asyncio.to_thread(self._safe_quotes)
            if fresh_ticks and quotes:
                # Solo la última vela del lote es la actual; las anteriores son
                # recuperación histórica y no deben heredar el spread de ahora.
                fresh_ticks[-1] = fresh_ticks[-1].model_copy(update={"quotes": quotes})
            for tick in fresh_ticks:
                self._last_ts = tick.ts
                emitted += 1
                yield tick
                if self.max_ticks is not None and emitted >= self.max_ticks:
                    return
