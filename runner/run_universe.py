"""Run one strategy across several perpetual futures, as one trade stream.

Why this exists. The trend line is not rejected for lack of profit factor: the 1d
ensemble has a net PF of 1.50 over 311 trades. It is rejected for lack of power,
t 1.66 against a hurdle of 3.0, and the minimum backtest length says 14.6 years are
needed while 6.8 exist. The only single-asset remedy is a decade of waiting. Extra
assets add observations that extra years cannot.

What it does NOT do. It does not claim independence. Crypto perps are strongly
correlated, so the aggregate t-stat is optimistic and the correlation is measured
and reported next to it. It also does not touch the single-asset engine: the same
`build_entries`, `run_trades`, `funding_in` and `metrics_block` run per symbol, and
the merge happens on exit timestamps as a single account would experience it.

    python runner/run_universe.py --spec runner/specs/btc-trend-1d-ensemble.json
    python runner/run_universe.py --spec ... --symbols BTCUSDT ETHUSDT
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import run_strategy as rs
from jsonio import write_json

ROOT = Path(__file__).resolve().parent.parent
MULTI = ROOT / "research" / "cache" / "multi"
OUT = Path(__file__).resolve().parent / "out-universe"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT"]
CHECKPOINT_VERSION = 1


def checkpoint_path(out: Path, spec: dict) -> Path:
    return out / f".{spec['id']}-universe.checkpoint.json"


def _jsonable(value):
    """A numpy scalar as a plain number; anything else is a real error."""
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def _frame_records(frame: pd.DataFrame) -> list[dict]:
    """The trades as JSON rows; timestamps keep their offset."""
    data = frame.copy()
    for column in ("exit_ts", "entry_ts"):
        if column in data:
            data[column] = pd.to_datetime(data[column]).map(lambda stamp: stamp.isoformat())
    return data.to_dict("records")


def _frame_from_records(records: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(records)
    for column in ("exit_ts", "entry_ts"):
        if column in frame:
            frame[column] = pd.to_datetime(frame[column])
    return frame


METRICS = ("pf_net", "pf_stress", "sharpe", "t_stat", "mdd", "exp_net_r", "win")


def saved_result(saved, sha256: str, symbol: str | None = None) -> bool:
    """A checkpoint entry is reused only when every part of it is readable."""
    return saved_problem(saved, sha256, symbol) is None


def saved_problem(saved, sha256: str, symbol: str | None = None) -> str | None:
    """Why a saved entry cannot be reused, or None when it can.

    The checkpoint is written in one step, but a hand-edited or damaged file
    can still hold a matching hash with a missing summary or a bad trade row.
    Reusing that entry writes an artifact with a null row or crashes while
    printing it. A broken entry is simply run again.
    """
    if not isinstance(saved, dict):
        return "the entry is not an object"
    if saved.get("sha256") != sha256:
        return "the cached data hash changed"
    trades = saved.get("trades")
    row = saved.get("row")
    if not isinstance(trades, list) or not isinstance(row, dict):
        return "the summary or the trade list is missing"
    if (not isinstance(row.get("n"), int) or isinstance(row.get("n"), bool)
            or row["n"] != len(trades)):
        return f"the summary says {row.get('n')!r} trades but the list has {len(trades)}"
    name = row.get("symbol")
    if not isinstance(name, str) or not name:
        return "the summary has no symbol"
    if symbol is not None and name != symbol:
        return f"the entry names {name}"
    # A readable trade list is not enough: a saved row with a text figure used
    # to be reused and then crash the run at its own print (`:.3f` on a str).
    # A symbol with no trades has only its name and a zero count.
    if row["n"] > 0:
        for key in METRICS:
            if key not in row:
                return f"the summary has no {key}"
            value = row[key]
            if value is not None and (not isinstance(value, (int, float))
                                      or isinstance(value, bool)):
                return f"the summary has a non-numeric {key}"
    for index, item in enumerate(trades):
        if not isinstance(item, dict) or "exit_ts" not in item or "entry_ts" not in item:
            return f"trade {index + 1} has no timestamps"
        # The merge groups by this column: a missing one crashed with KeyError
        # after the resume, and a trade naming another asset was merged into
        # the wrong symbol without a word.
        trade_symbol = item.get("symbol")
        if not isinstance(trade_symbol, str) or not trade_symbol:
            return f"trade {index + 1} has no symbol"
        if symbol is not None and trade_symbol != symbol:
            return f"trade {index + 1} names {trade_symbol}"
        # Only the timestamps used to be read. A text figure passed the check
        # and the merge then multiplied an object array of strings and crashed.
        for key in ("r_net", "r_stress"):
            value = item.get(key)
            if (not isinstance(value, (int, float)) or isinstance(value, bool)
                    or not math.isfinite(value)):
                return f"trade {index + 1} has no finite {key}"
    try:
        _frame_from_records(trades)
    except (TypeError, ValueError):
        return "the trade timestamps cannot be read"
    return None


def load_checkpoint(path: Path, spec_hash: str, symbols: list[str]) -> dict:
    """Finished symbols from a previous run of this same spec and list."""
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(state, dict) or state.get("version") != CHECKPOINT_VERSION:
        return {}
    if state.get("spec_hash") != spec_hash or state.get("symbols") != list(symbols):
        return {}
    done = state.get("done")
    return done if isinstance(done, dict) else {}


def save_checkpoint(path: Path, spec_hash: str, symbols: list[str], done: dict) -> None:
    # A symbol with no losing trade has an infinite profit factor. `json.dumps`
    # writes that as Infinity, which a strict reader rejects; null keeps the
    # checkpoint readable and `saved_result` does not depend on that metric.
    write_json(path, rs.json_safe({"version": CHECKPOINT_VERSION, "spec_hash": spec_hash,
                                   "symbols": list(symbols), "done": done}), default=_jsonable)


def load_symbol(symbol: str) -> tuple[pd.DataFrame, pd.DataFrame | None, dict]:
    kpath = MULTI / f"{symbol}_5m.pkl"
    if not kpath.exists():
        raise SystemExit(f"missing {kpath}; run research/load_multi.py")
    df = pd.read_pickle(kpath)
    fpath = MULTI / f"{symbol}_funding.pkl"
    fund = pd.read_pickle(fpath) if fpath.exists() else None
    step = df["ts"].diff().dropna()
    info = {
        "symbol": symbol,
        "bars": int(len(df)),
        "start": str(df["ts"].iloc[0]),
        "end": str(df["ts"].iloc[-1]),
        "gaps": int((step > pd.Timedelta(minutes=5)).sum()),
        "duplicates": int(df["ts"].duplicated().sum()),
        "sha256": hashlib.sha256(kpath.read_bytes()).hexdigest()[:16],
        "funding_events": int(len(fund)) if fund is not None else 0,
    }
    return df, fund, info


def run_symbol(spec: dict, symbol: str, df5: pd.DataFrame,
               fund: pd.DataFrame | None) -> tuple[pd.DataFrame, dict]:
    """Same engine as the single-asset runner, applied to one symbol."""
    bars, _ = rs.bars_for(df5, spec["timeframe_signal"])
    trades, weights = rs.run_portfolio(bars, spec, rs.run_trades, rs.build_entries)
    if trades.empty:
        return trades, {"symbol": symbol, "n": 0}

    fee_rt_bps = 2 * (spec["costs"]["fee_taker_bps"] + spec["costs"]["half_spread_bps"])
    fund_r = rs.funding_in(spec, trades, bars, fund)
    d = trades["stop_dist_frac"].to_numpy()
    r_gross = trades["r_gross"].to_numpy()
    fee_r = (fee_rt_bps * rs.BPS) / d
    stress_r = (fee_rt_bps * rs.STRESS_MULT * rs.BPS) / d
    r_net = (r_gross - fee_r - fund_r) * rs.vol_factors(bars, trades, spec)
    r_stress = (r_gross - stress_r - fund_r) * rs.vol_factors(bars, trades, spec)
    if weights is not None:
        r_net, r_stress = r_net * weights, r_stress * weights

    out = pd.DataFrame({
        "symbol": symbol,
        "exit_ts": bars["ts"].to_numpy()[trades["exit_i"].to_numpy()],
        "entry_ts": bars["ts"].to_numpy()[trades["entry_i"].to_numpy()],
        "r_gross": r_gross,
        "r_net": r_net,
        "r_stress": r_stress,
        "fee_r": fee_r,
        "fund_r": fund_r,
    })
    m = rs.metrics_block(trades, bars, r_net, r_stress, fee_r, fund_r,
                         seed=7, block=rs.BLOCK, reps=rs.REPS)
    return out, {
        "symbol": symbol,
        "n": int(len(trades)),
        "pf_net": m.get("pf_net"),
        "pf_stress": m.get("pf_stress"),
        "sharpe": m.get("sharpe"),
        "t_stat": m.get("t_stat"),
        "mdd": m.get("mdd"),
        "exp_net_r": m.get("exp_net_r"),
        "win": m.get("win"),
    }


def correlation_penalty(per_symbol: dict[str, pd.DataFrame],
                       price_daily: dict[str, pd.Series] | None = None) -> dict:
    """How much overlap there is between the symbols' return streams.

    Two numbers, because they answer different questions and only one of them is
    favourable. The correlation of the *strategy's* daily returns is low here, but
    largely because a breakout strategy is flat most days: two books that never
    trade on the same day are uncorrelated without being independent. The
    correlation of the *underlying* daily price returns is the dependence a critic
    would point at, so it is measured too and the conservative figure is the one
    used to discount the aggregate t-stat.

    The aggregate treats every trade as independent; effective power is roughly
    n / (1 + (k-1) * rho).
    """
    series = {}
    for sym, t in per_symbol.items():
        if t.empty:
            continue
        s = t.set_index("exit_ts")["r_net"].groupby(level=0).sum()
        series[sym] = s.resample("D").sum()
    if len(series) < 2:
        # The caller prints every one of these keys. A short dict used to turn
        # a one-symbol run into a KeyError after the artifact was written.
        return {"pairs": {}, "mean_rho": None, "mean_rho_market": None,
                "mean_rho_conditional": None, "market_pairs": None,
                "rho_used": 0.0, "effective_multiplier": 1.0,
                "effective_multiplier_conditional": None,
                "note": "one symbol: there is no pair to correlate"}

    def mean_offdiag(corr: pd.DataFrame) -> float | None:
        off = corr.to_numpy()[~np.eye(len(corr), dtype=bool)]
        finite = off[np.isfinite(off)]
        # A book that never moves has no correlation, not a zero one. The
        # caller treats None as "assume full overlap", the conservative side.
        return float(finite.mean()) if finite.size else None

    def pairs_of(corr: pd.DataFrame) -> dict:
        return {f"{a}~{b}": (round(float(corr.loc[a, b]), 3)
                             if np.isfinite(corr.loc[a, b]) else None)
                for i, a in enumerate(corr.columns) for b in list(corr.columns)[i + 1:]}

    strat = pd.DataFrame(series).fillna(0.0).corr()
    rho_strat = mean_offdiag(strat)
    k = len(series)

    # Third view: correlate only the days where both books were actually in the
    # market. This is the most generous reading and it is reported last on purpose.
    frame = pd.DataFrame(series).fillna(0.0)
    cond_vals = []
    for i, a in enumerate(frame.columns):
        for b in list(frame.columns)[i + 1:]:
            both = frame[(frame[a] != 0) & (frame[b] != 0)]
            if len(both) < 20:
                continue
            r = both[a].corr(both[b])
            if np.isfinite(r):
                cond_vals.append(float(r))
    rho_cond = float(np.mean(cond_vals)) if cond_vals else None

    market = None
    rho_market = None
    if price_daily and len(price_daily) >= 2:
        mframe = pd.DataFrame(price_daily).fillna(0.0)
        market = mframe.corr()
        rho_market = mean_offdiag(market)

    measured = [value for value in (rho_strat, rho_market) if value is not None]
    # No readable pair is assumed fully correlated: that is the reading that
    # discounts the t-stat the most, never the one that flatters it.
    used = max(measured) if measured else 1.0
    mult = 1.0 / (1.0 + (k - 1) * max(used, 0.0))
    mult_cond = (1.0 / (1.0 + (k - 1) * max(rho_cond, 0.0))) if rho_cond is not None else None
    return {
        "pairs": pairs_of(strat),
        "mean_rho": round(rho_strat, 3) if rho_strat is not None else None,
        "mean_rho_market": round(rho_market, 3) if rho_market is not None else None,
        "mean_rho_conditional": round(rho_cond, 3) if rho_cond is not None else None,
        "market_pairs": pairs_of(market) if market is not None else None,
        "rho_used": round(used, 3),
        "effective_multiplier": round(mult, 3),
        "effective_multiplier_conditional": round(mult_cond, 3) if mult_cond else None,
        "note": ("Three correlations: the strategy's (low because it does not trade every "
                 "day), the conditional one when both books are in, and the market "
                 "one. The t adjustment uses the largest, which is the market one."),
    }


def profit_factor(values) -> float | None:
    """The profit factor, or None when there is no losing side.

    A book of only losses has a real factor of 0.0. The old `if pf` check turned
    that zero into "unknown" in the artifact, which reads like a missing sample.
    """
    x = np.asarray(values, dtype=float)
    gp, gl = x[x > 0].sum(), -x[x < 0].sum()
    return float(gp / gl) if gl > 0 else None


def ex_top_pf(merged: pd.DataFrame, top_symbol: str | None, scale: float) -> float | None:
    """The split book's profit factor without the asset that carries it.

    The aggregate names the top contributor; this answers the next question,
    whether the rest of the book still makes money without it.
    """
    if not top_symbol or merged.empty:
        return None
    rest = merged[merged["symbol"] != top_symbol]
    if rest.empty:
        return None
    return profit_factor(rest["r_net"].to_numpy() * scale)


def read_spec(path: Path) -> dict:
    """The spec as JSON, with a sentence instead of a traceback."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SystemExit(f"cannot read spec: file not found: {path}") from None
    except IsADirectoryError:
        raise SystemExit(f"cannot read spec: is a directory: {path}") from None
    except OSError as exc:
        raise SystemExit(f"cannot read spec: {path}: {exc.strerror or exc}") from None
    try:
        spec = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"cannot read spec: {path}: line {exc.lineno} column {exc.colno}: {exc.msg}"
        ) from None
    if not isinstance(spec, dict):
        raise SystemExit(f"invalid spec: the root is not an object: {path}")
    return spec


def worst_contributor(summary: list[dict]) -> dict | None:
    """The asset that drags the split book, when one row is negative.

    The aggregate names the top contributor, and a universe can be carried by
    one asset while a second one gives most of it back. The losing asset is not
    removed, so the report has to keep naming it.
    """
    rows = [row for row in summary
            if isinstance(row.get("net_r"), (int, float))
            and not isinstance(row.get("net_r"), bool)]
    if not rows:
        return None
    low = min(rows, key=lambda row: row["net_r"])
    if low["net_r"] >= 0:
        return None
    return {"symbol": low["symbol"], "net_r": low["net_r"]}


def symbol_contributions(merged: pd.DataFrame, summary: list[dict],
                        scale: float = 1.0) -> dict | None:
    """Attach each symbol's net R to its row and name the largest contributor.

    The aggregate puts every trade in one book, so a universe where one asset
    carries the other three looks the same as one where the edge is shared.
    The totals use the same risk split as the aggregate, so the rows and the
    headline are directly comparable.
    """
    if merged.empty:
        return None
    totals = merged.groupby("symbol")["r_net"].sum() * scale
    for row in summary:
        # A symbol with no trades has no result, not a break-even zero. The
        # old fallback wrote 0.0 and the artifact read like a measured flat.
        total = totals.get(row["symbol"])
        row["net_r"] = round(float(total), 2) if total is not None else None
    top = max((row for row in summary
               if isinstance(row.get("net_r"), (int, float))
               and not isinstance(row["net_r"], bool)),
              key=lambda row: row["net_r"], default=None)
    if top is None or top["net_r"] <= 0:
        return None
    return {"symbol": top["symbol"], "net_r": top["net_r"]}


def untraded_symbols(symbols: list[str], merged: pd.DataFrame) -> list[str]:
    """The requested symbols that produced no trade at all.

    `assets_traded` counts them, but the artifact never said which ones. A
    missing cache or a spec that never fires on one asset stays invisible.
    """
    if merged.empty:
        return list(symbols)
    traded = set(merged["symbol"].unique())
    return [symbol for symbol in symbols if symbol not in traded]


def main() -> int:
    ap = argparse.ArgumentParser(description="Run one spec across several symbols")
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--symbols", nargs="*", default=DEFAULT_SYMBOLS)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--fresh", action="store_true",
                    help="ignore a saved checkpoint and run every symbol again")
    ap.add_argument("--strict-data", action="store_true",
                    help="refuse a symbol whose cache has duplicated timestamps")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--verify-checkpoint", action="store_true",
                    help="report whether the saved checkpoint can resume, then exit")
    args = ap.parse_args()

    # One row per symbol: the same name twice used to double the trade count,
    # the assets traded and the t-stat while the book was the same book.
    symbols = list(dict.fromkeys(args.symbols))
    if not symbols:
        ap.error("at least one symbol is needed")
    if len(symbols) != len(args.symbols):
        dropped = len(args.symbols) - len(symbols)
        print(f"note: {dropped} repeated symbol{'s' if dropped != 1 else ''} run once",
              file=sys.stderr)
    # A file here used to fail after every symbol had run, when the artifact
    # was written, and lose the whole computation.
    if args.out.exists() and not args.out.is_dir():
        ap.error(f"--out must be a directory, not a file: {args.out}")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    spec = read_spec(args.spec)
    if spec.get("portfolio"):
        label = spec["label"]
    else:
        label = spec.get("label") or args.spec.stem

    spec_hash = rs.canonical_hash(spec)
    checkpoint = checkpoint_path(args.out, spec)
    done = {} if args.fresh else load_checkpoint(checkpoint, spec_hash, symbols)

    if args.verify_checkpoint:
        if args.fresh:
            ap.error("--verify-checkpoint cannot be used with --fresh")
        if not checkpoint.exists():
            print(f"nothing to verify: {checkpoint} does not exist", file=sys.stderr)
            return 2
        bad = 0
        for sym in symbols:
            saved = done.get(sym)
            if saved is None:
                problem = "no saved result"
            elif not isinstance(saved, dict):
                problem = "the entry is not an object"
            else:
                # The entry hash is the data file's, not the spec's: this
                # command checks the shape without reading the cache.
                problem = saved_problem(saved, saved.get("sha256"), sym)
            if problem is None:
                print(f"ok   {sym}")
            else:
                bad += 1
                print(f"bad  {sym}: {problem}")
        print(f"{len(symbols) - bad}/{len(symbols)} entries can resume")
        return 2 if bad else 0

    per_symbol, summary, infos, frames = {}, [], [], []
    resumed_symbols: list[str] = []
    price_daily: dict[str, pd.Series] = {}
    for sym in symbols:
        df5, fund, info = load_symbol(sym)
        infos.append(info)
        if args.strict_data and info.get("duplicates"):
            raise SystemExit(
                f"{sym}: {info['duplicates']} duplicated bars in the cache; "
                "fix the file or drop --strict-data"
            )
        # The symbol's own data hash decides whether a saved result still
        # describes this file. A refetched cache is not the same run.
        saved = done.get(sym)
        resumed = False
        # A saved entry can be rejected for one reason; saying which one turns
        # a mysteriously slow rerun into something the operator can fix.
        ignored = (saved_problem(saved, info["sha256"], sym)
                   if saved is not None else None)
        if saved is not None and ignored is None:
            trades = _frame_from_records(saved["trades"])
            row = saved["row"]
            resumed = True
        else:
            if ignored is not None and not args.quiet:
                print(f"  {sym:9s} saved result ignored: {ignored}", file=sys.stderr)
            trades, row = run_symbol(spec, sym, df5, fund)
            done[sym] = {"sha256": info["sha256"], "info": info, "row": row,
                         "trades": _frame_records(trades)}
            save_checkpoint(checkpoint, spec_hash, symbols, done)
        per_symbol[sym] = trades
        summary.append(row)
        if resumed:
            resumed_symbols.append(sym)
        price_daily[sym] = (df5.set_index("ts")["close"].resample("D").last()
                            .ffill().pct_change().fillna(0.0))
        if not trades.empty:
            frames.append(trades)
        if not args.quiet:
            if resumed:
                print(f"  {sym:9s} resumed from the checkpoint")
            elif row["n"]:
                print(f"  {sym:9s} n={row['n']:5d}  PF {row['pf_net']:.3f}  "
                      f"SR {row['sharpe']:.2f}  t {row['t_stat']:.2f}  "
                      f"MDD {row['mdd']:.1%}")
            else:
                print(f"  {sym:9s} no trades")

    if not frames:
        raise SystemExit("no asset traded")

    merged = pd.concat(frames, ignore_index=True).sort_values(
        ["exit_ts", "symbol"], kind="stable").reset_index(drop=True)

    # Budget: the spec's risk is split across the symbols actually traded, so the
    # portfolio does not silently double its exposure by adding assets.
    k = len(frames)
    scale = 1.0 / k
    untraded = untraded_symbols(symbols, merged)
    r_net = merged["r_net"].to_numpy() * scale
    r_stress = merged["r_stress"].to_numpy() * scale

    exit_index = pd.DatetimeIndex(merged["exit_ts"])
    eq = (1 + rs.RISK * r_net)
    ser = pd.Series(eq.cumprod(), index=exit_index).sort_index()
    daily = ser.resample("D").last().ffill().pct_change().fillna(0.0)
    sd = daily.std(ddof=1)
    sharpe = float(daily.mean() / sd * math.sqrt(365)) if sd and sd > 0 else 0.0
    years = len(daily) / 365
    pf = profit_factor(r_net)
    gps, gls = r_stress[r_stress > 0].sum(), -r_stress[r_stress < 0].sum()
    corr = correlation_penalty(per_symbol, price_daily)
    top = symbol_contributions(merged, summary, scale)
    worst = worst_contributor(summary)

    agg = {
        "symbols": symbols,
        "assets_traded": k,
        "n": int(len(merged)),
        "pf_net": round(pf, 3) if pf is not None else None,
        "pf_stress": round(float(gps / gls), 3) if gls > 0 else None,
        "exp_net_r": round(float(r_net.mean()), 4),
        "win": round(float((r_net > 0).mean()), 3),
        "sharpe": round(sharpe, 2),
        "t_stat": round(float(sharpe * math.sqrt(years)), 2),
        "t_stat_adjusted": round(float(sharpe * math.sqrt(years) *
                                       math.sqrt(corr["effective_multiplier"])), 2),
        "t_stat_conditional": (round(float(sharpe * math.sqrt(years) *
                                          math.sqrt(corr["effective_multiplier_conditional"])), 2)
                               if corr.get("effective_multiplier_conditional") else None),
        "years": round(years, 2),
        "mdd": round(float((ser / ser.cummax() - 1).min()), 3),
        "risk_scale_per_asset": round(scale, 4),
        "untraded_symbols": untraded,
        "top_symbol": top["symbol"] if top else None,
        "top_symbol_net_r": top["net_r"] if top else None,
        "worst_symbol": worst["symbol"] if worst else None,
        "worst_symbol_net_r": worst["net_r"] if worst else None,
        "pf_net_ex_top": (round(value, 3) if (value := ex_top_pf(
            merged, top["symbol"] if top else None, scale)) is not None else None),
    }

    payload = {
        "spec_id": spec["id"],
        "version": spec["version"],
        "label": label,
        "generated_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "spec_hash": "sha256:" + rs.canonical_hash(spec),
        "universe": infos,
        "aggregate": agg,
        "by_symbol": summary,
        "resumed_from_checkpoint": resumed_symbols,
        "correlation": corr,
        "caveats": [
            "Aggregate t treats every trade as independent; assets are correlated. "
            "`t_stat_adjusted` discounts the mean correlation.",
            "Risk per trade is split across the assets that trade, so MDD is not "
            "multiplied by the number of assets.",
            "A losing asset is not removed: dropping the loser turns the universe "
            "into another selection.",
            "The benchmark is each asset's own; aggregate alpha requires comparing "
            "against an equal-weight portfolio of the same assets and is not computed here.",
        ],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{spec['id']}-v{spec['version']}-universe.json"
    write_json(path, rs.json_safe(payload), default=_jsonable)
    # The finished artifact replaces the progress file in one step.
    checkpoint.unlink(missing_ok=True)

    print()
    print(f"aggregate n={agg['n']}  PF {agg['pf_net']}  2x {agg['pf_stress']}  "
          f"SR {agg['sharpe']}  t {agg['t_stat']} (ajustado {agg['t_stat_adjusted']})  "
          f"MDD {agg['mdd']:.1%}")
    print(f"strategy correlation {corr['mean_rho']} · conditional "
          f"{corr['mean_rho_conditional']} · market {corr['mean_rho_market']}")
    print(f"t adjusted by the largest of them ({corr['rho_used']}): "
          f"{agg['t_stat_adjusted']}" +
          (f" · condicional {agg['t_stat_conditional']}" if agg["t_stat_conditional"] else ""))
    if top:
        print(f"top contributor {top['symbol']} {top['net_r']:+.1f} R of the split book")
    if worst:
        print(f"worst contributor {worst['symbol']} {worst['net_r']:+.1f} R of the split book")
    if untraded:
        print(f"no trades: {', '.join(untraded)}")
    print(f"\nresult  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
