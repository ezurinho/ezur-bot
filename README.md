# ezur bot

[![Install ezur-setup-0.2.77.exe](https://img.shields.io/badge/Install-ezur--setup--0.2.77.exe-2ea44f?style=for-the-badge&logo=github)](https://github.com/ezurinho/ezur-bot/releases/latest/download/ezur-setup-0.2.77.exe)
[![Download ezur.exe](https://img.shields.io/badge/Download-ezur.exe-1f6feb?style=for-the-badge&logo=github)](https://github.com/ezurinho/ezur-bot/releases/latest/download/ezur.exe)

ezur bot is a local **paper-trading** terminal. It runs a deterministic engine on public crypto candles, shows the result in a browser dashboard, and never places a real order.

Release 0.2.77 is the honest coin list and the real multi-symbol engine: the engine now trades a whole portfolio on one shared account (BTC, ETH, FIL and XRP from the 2026 walk-forward list, 5 open trades at most, 6% open risk, 1% risk per trade, volatility target 30%); the coin list is chosen with past closed trades only, never the year it trades; a new Simple home with big cards ("Money made this year", "Today", "Account balance", "Open position", "Is it safe?", "Real money") and just Start and Stop; a two-step "Use real money" switch that writes the live profile and restarts the app; and a new research round on 28 coins with the walk-forward coin list, the construction variants, the real engine against the replay and Monte Carlo.

## Research status

This is a research lab, not a proven bot. No strategy here has shown a large enough edge to trust with real money.

- **Round 0.2.77 (2024-01-01 to 2026-12-01, OKX spot 4h files, 28 coins, 5 bps, 1 tick, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP, sealed holdout untouched)**: the honest coin list and the real multi-symbol engine. The coin list is chosen every January from closed trades only (prior trades >= 100, PF >= 1.5, net > 0, drawdown <= 25% of 25,000). What survived:
  - **Honest rule `year_pf15_n100`**: 504 trades, PF 1.40, +26,617 USDT (+106.5%), max drawdown 19.51% of the peak, average year +8,872 USDT, CAGR 27.34%, losing 2025 (-3,538 USDT); 2024 +16,458, 2026 +13,697. Lists: 2024-01 AVAX, BTC, ETC, ETH, SOL, XRP; 2025-01 BTC, ETC, ETH, FIL, NEAR, XRP; 2026-01 **BTC, ETH, FIL, XRP**. The 2026 list is the forward list in the shipped profile.
  - **Chosen construction `year_pf13_n50_vol30`** (5 slots, 6% open risk, 1% risk, volatility target 30%): 504 trades, PF 1.91, +29,431 USDT (+117.7%), max drawdown 9.88% of the peak on closed trades (36.33% marked to market), average year +9,810 USDT, CAGR 29.61%, no losing year (2024 +13,131, 2025 +196, 2026 +16,104). Capital for 24,000 USDT a year: 61,161 USDT. Passing variants: vol30 (Calmar 3.00, chosen), slots3 (1.64) and momentum (1.69); vol20, slots8, r05, r15, short07, corr and btc_core do not pass.
  - **Real engine against the replay**: 2026 only with the 2026 list: replay 125 trades / +10,599 USDT against the engine 123 trades / +10,576 USDT (net 0.21%, trades 1.60%, within 5%). 2024-2026 with the fixed 2026 list (in-sample list): replay 385 / +32,134 against the engine 373 / +29,518 (net 8.14%, trades 3.12%; engine years 2024 +11,077, 2025 +2,159, 2026 +16,281, no losing year). Walk-forward list, one run per period: replay 504 / +23,709 against the engine 499 / +19,317 (net 18.53%, trades 0.99%). The gap is explained: the engine takes live signals, so when the 5-slot cap skips a coin it can take a later signal the single-symbol run never saw (in 2024 the cap skipped ETH on 2024-11-06, ETH took the 2024-11-11 signal and that slot blocked XRP's 34.8R trade on 2024-11-12; 2025 and 2026 match closely).
  - **Monte Carlo** (2,000 draws of one year): honest rule 168 trades a year, median +30.35% (p5 -11.9%, p95 +127.14%), median max drawdown 13.12% (p95 23.97%), 14.6% chance of a losing year, 0% ruin; 2026 list 125 trades a year, median +39.2% (p5 +4.28%, p95 +120.76%), median max drawdown 5.75% (p95 10.44%), 2.5% chance of a losing year, 0% ruin.
  - **Capital for 24,000 USDT a year** at the honest rule's average year: 67,625 USDT.
  - **Limits**: the coin list uses past closed trades only, but the rules and the construction were picked on the same 2024-2026 window, so this is still in-sample research. 2025 is weak (+196 USDT for the chosen construction, -3,538 USDT for the honest default). The marked-to-market drawdown of the chosen construction is 36.33% of the peak, much deeper than the 9.88% closed-trade drawdown. Only BTC, ETH, SOL and XRP have a real funding file; FIL charges no funding. The engine trades the 2026 list fixed in the profile; it does not rebalance the list by itself. Paper only; the real OKX mode has not been tested with real money. The sealed holdout from 2026-12-01 is still untouched.
- **Previous strategy round (2020-01-01 to 2026-12-01, OKX spot 4h files, 28 coins, 5 bps, 1 tick, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP, sealed holdout untouched)**: the strategy round on more coins, a portfolio, sizing and exits. What survived:
  - **Volatility target** (`sizing="vol_target"`, `target_vol_annual`): the risk budget is equity x risk percent x clamp(target / realized 30-day volatility, 0.25, 2.0). On BTC with the balanced rules, vol 30% made 214 trades, PF 2.88, +48,527 USDT (+194.1%), max drawdown 2,649 USDT (10.6%), average year +6,932 USDT, CAGR 16.7%, losing 2022 and 2025; vol 20% made +27,781 USDT (PF 3.01, drawdown 5.3%, losing 2022 only). The fixed 1% balanced run made +43,331 USDT (PF 2.10, drawdown 13.1%, losing 2025). New preset **BTC vol target 30%**: capital for 24,000 USDT a year 86,550 USDT against 96,929 for the balanced preset.
  - **More coins**: 8 of 28 coins pass the bar (PF >= 1.3, 100+ trades, positive, drawdown <= 25%): BTC, ETH, XRP, ETC, SOL, NEAR, AVAX, FIL. The new passing coins are ETC (+13,493 USDT, PF 1.39, 225 trades, drawdown 23.4%), NEAR (+9,410 USDT, PF 1.39, 192 trades, drawdown 12.6%) and FIL (+6,042 USDT, PF 2.92, 187 trades, drawdown 2.5%). ETH +27,867 USDT (PF 1.91, 199 trades, drawdown 13.0%, no losing year), SOL +10,433 USDT (PF 1.39, 212 trades, drawdown 13.8%), XRP +19,108 USDT (PF 1.52, 221 trades, drawdown 22.4%). The other 14 new coins fail (XLM PF 1.28, UNI 1.17, ALGO 1.20, TRX 1.08, HBAR 1.11, DOT 1.13, ADA 1.13, APT 1.14, ICP 1.15, SHIB 0.00, OP 0.86, LTC 0.97, SUI 0.79, LDO 0.55, ARB 0.79, AAVE 0.84, LINK 0.75, ATOM 0.70).
  - **Portfolio replay** (one shared 25,000 USDT account, each trade risks 1% of the shared equity, closes before opens at the same time): the 8 passing coins with 5 open trades at most made +412,368 USDT (PF 1.33, average year +58,910, CAGR 50.5%, peak drawdown 32.3%, losing 2025); with the volatility target at 20% the same trades made +87,664 USDT (PF 1.77, average year +12,523, CAGR 24.0%, peak drawdown 11.5%, no losing year); BTC alone made +44,717 USDT (PF 2.14, average year +6,388, CAGR 15.8%, peak drawdown 7.3%, losing 2025). The passing list is chosen with the full window, so those lines are in-sample; the walk-forward coin list (prior years only) made +22,671 USDT over 2024-2026 (+90.7% over three years, 24.0% a year) and the 11 coins of the earlier round with no selection made +43,295 USDT, the same as BTC alone with a deeper drawdown. The engine still trades one symbol at a time: the portfolio is a replay of the closed books.
  - **What did not help**: Kelly sizing (1/8, 1/4 and 1/2 Kelly made +7,089, +9,283 and +15,119 USDT with deeper drawdowns; the drawdown brake stops the engine after 66-68 trades), the short risk factor (shorts at 70% and 85% pass the Calmar rule by a small margin: +39,672 and +41,779 USDT with a 12.0% drawdown against 13.1%, but the net is 4-8% lower), the exit changes (channel 20 +51,209 USDT with a 15.2% drawdown, 2.1 points deeper; stop 2.5 ATR +60,749 with 21.4%; partial exits, time stops, re-entry, break-even changes and the rr target all lower the net), the channel/stop/trail grid (walk-forward +21,793 USDT, 5 of 5 years positive, but the balanced parameters made +35,254 USDT over the same 2022-2026 years), the 1-day timeframe (BTC +7,275 USDT against +43,331 on 4h) and the 3 bps funding filter on SOL and XRP (it cut their net by 19% and 29%; BTC and ETH keep it).
  - **Costs stress**: the balanced run stays positive at 10 bps per side and 2 ticks (+36,139 USDT, PF 1.95) and at 15 bps and 3 ticks (+29,978 USDT, PF 1.82). The 5-slot portfolio stays positive with an extra 5 bps per side (+325,319 USDT, PF 1.29) and an extra 10 bps (+255,538 USDT, PF 1.26).
  - **Monte Carlo** (2,000 draws of one year from the per-trade return on equity): BTC balanced median +12.29%, p5 -6.90%, p95 +58.02%, 19% chance of a losing year, 0% chance of a 20% drawdown; the 5-slot portfolio median +54.85%, p5 -2.99%, p95 +173.13%, 6.5% chance of a losing year, 10.3% chance of a 20% drawdown; the 5-slot portfolio with vol 20% median +21.70%, p5 +0.61%, p95 +68.47%, 4.2% chance of a losing year, 0% chance of a 20% drawdown.
  - **Capital for 24,000 USDT a year** at the measured average year: conservative 480,092; trailing 362,295; balanced 96,929; aggressive 51,804; BTC vol target 30% 86,550; ETH 150,715; SOL 402,579; XRP 219,808; ETC 311,281; NEAR 382,568; FIL 595,841; DCA 1,544,203. With 25,000 USDT the average year is 1,250 to 14,009 USDT, not 24,000.
- **Earlier strategy round (2020-01-01 to 2026-12-01, OKX spot 4h files, 5 bps, 1 tick, real OKX contract sizes, real Binance BTC funding, sealed holdout untouched)**: the default profile (`channel_trend`, 0.5% risk, break-even 1R, funding filter 3 bps) made 115 trades, win rate 28.7%, PF 2.06, net +8,748 USDT (+35.0%), max drawdown 1,104 USDT (4.4%), average year +1,250 USDT, CAGR 4.4%; 2022 was the only losing year. The alt numbers of this round charged BTC funding by mistake; the new round corrects them with each coin's own funding file. What raised the annual profit:
  - **Trailing stop (4 ATR, no fixed target) at the same 0.5% risk**: 214 trades, PF 1.99, +11,593 USDT (+46.4%), max drawdown 880 USDT (3.5%), average year +1,656 USDT, CAGR 5.6%, no losing year. That is +2,845 USDT (+32.5%) more than the default with a smaller drawdown.
  - **More risk with one pyramid add at 1R**: at 1% risk, 214 trades, PF 2.10, +43,331 USDT (+173.3%), max drawdown 3,285 USDT (13.1%), average year +6,190 USDT, CAGR 15.4%, 2025 the only losing year. At 1.5% risk: +81,075 USDT (+324.3%), max drawdown 7,229 USDT (28.9%), average year +11,582 USDT, CAGR 22.9%. At 2% risk: +98,063 USDT (+392.2%), max drawdown 10,993 USDT (44.0%), average year +14,009 USDT, CAGR 25.6%. More risk means a deeper drawdown.
  - **Compounding**: the 1% risk run compounds to +43,331 USDT against +27,300 USDT with a fixed $250 risk per trade (+16,031 USDT, +58.7%).
  - **Funding**: real Binance BTC funding cost 4,629 USDT on the 1% balanced run (+44,419 without funding, +39,790 paying all). A filter that skips entries when the 8h funding is above 3 bps recovers most of it: +43,331 USDT (filter 3) and +43,360 USDT (filter 5).
  - **More coins** (balanced rules, 1% risk, real contract sizes): ETH +30,998 USDT (PF 1.97, 202 trades, max drawdown 13.6%, no losing year), SOL +13,178 USDT (PF 1.49, 204 trades, max drawdown 11.2%, losing 2020, 2024, 2025), XRP +17,114 USDT (PF 1.54, 209 trades, max drawdown 20.7%, losing 2025). BTC +43,331 USDT (PF 2.10, 214 trades, max drawdown 13.1%, losing 2025). BNB, DOGE, AVAX, LINK, LTC, ADA and DOT fail the bar (PF >= 1.3, 100+ trades, positive, max drawdown <= 25%).
  - **Walk-forward** (fit 2 years, test the next year, no refit): 4 of 5 test years positive, +15,863 USDT over 5 years; 2025 lost -863 USDT.
  - **Monte Carlo** (2,000 draws of one year from the balanced run's per-trade returns): median +12.29%, p5 -6.90%, p95 +58.02%; median max drawdown 5.38%, p95 10.38%; 19% chance of a losing year, 0% chance of a 20% drawdown or ruin.
  - **What did not help**: the 200-day trend filter (92 trades, PF 1.93, +6,240 USDT, worse than the default), grid strategies (all negative after costs: -784 to -4,141 USDT) and DCA (positive but small: +2,720 USDT at 1% risk, average year +389 USDT, CAGR 1.5%, losing 2022, 2025 and 2026).
  - **Capital for 24,000 USDT a year** at the measured average year: conservative 480,092; trailing 362,295; balanced 96,929; aggressive 51,804; ETH 135,494; SOL 318,718; XRP 245,408; DCA 1,544,203. With 25,000 USDT the average year is 1,250 to 14,009 USDT, not 24,000.
- **Earlier rounds (the 2024-2026 validation and the forward quarter, before the real contract sizes and funding)**:
- **Default 4h BTC profile** (`channel_trend` plus break-even 1R): full out-of-sample validation 2024-01-01 to 2026-12-01 (OKX data, 5 bps) PF 2.30 over 60 trades, +6,395 USDT. It stays positive at +600 USDT without the 5 best trades. At double fees PF 2.00 over 58 trades, +3,937 USDT, and -611 USDT without the 5 best trades.
- **Forward paper quarter (2026-09-01 to 2026-12-01)**: the newest closed quarter before the sealed holdout. This is still historical data, not a live forward book (0 live trades on the new rule). On BTC the break-even profile made PF 2.35 over 7 trades, +1,175 USDT, max drawdown 870, -870 USDT without the 5 best trades, against PF 0.00 over 1 trade, -170 USDT for the profile without break-even. At double fees BTC made PF 1.06 over 7 trades, +35 USDT (baseline PF 1.80, +300). ETH made PF 1.15 over 6 trades, +18 USDT (baseline PF 1.52, +48). The 11-symbol pool made PF 2.24 over 58 trades, +1,238 USDT (baseline PF 0.57, -122; double fees PF 1.24, +165). The corrected 7-symbol pool (real OKX contract sizes for ADA and DOT) made PF 1.71 over 30 trades, +924 USDT and -1,303 USDT without the 5 best trades (baseline PF 0.28, -603); at double fees it lost -119 USDT.
- **Break-even 1R is in the default preset** (`risk.breakeven_at_r: 1.0`, the stop moves to entry at +1R). It beat the old preset out of sample on OKX BTC (PF 1.67 over 44 trades) and on an independent Binance 4h BTC check (PF 2.22 over 62 trades, +6,117 USDT, +421 USDT without the 5 best trades). The pooled 11-symbol OKX universe went from PF 1.49 over 475 trades to PF 2.00 over 694 trades.
- **Real OKX contract sizes for the six new alts** (`data/okx/contract_specs.json`, OKX public instruments API, fetched 2026-12-22): DOGE 1,000 DOGE, ADA 100 ADA, AVAX, LINK, LTC and DOT 1 coin per contract. With those sizes over the full out-of-sample 2024-01-01 to 2026-12-01 window, **ADA** (PF 1.62, +2,280 USDT; double fees PF 1.63, +2,064) and **DOT** (PF 1.33, +323 USDT; double fees PF 1.25, +245) keep an edge and stay in the corrected pool. **DOGE** (PF 1.05), **AVAX** (PF 1.09), **LINK** (PF 0.99, -24) and **LTC** (PF 0.61, -1,424) show no edge after the size fix and are dropped, even though DOGE, AVAX and LTC had a good last quarter.
- **Annual backtest card of the default profile (2020-01-01 to 2026-12-01, OKX BTC-USDT-SWAP 4h, 5 bps fee, 1 tick slippage, 0.5% risk, break-even 1R, real contract size, funding CSV with a 3 bps filter)**: 117 trades, win rate 29.1%, profit factor 1.93, net +7,745 USDT (+31.0%), max drawdown 1,672 USDT (6.69%). Average year +1,106 USDT, CAGR +3.93%; 2022 and 2025 were losing years. The research round above uses the OKX spot 4h files (`data/okx/{coin}_4h.csv`), which is why its BTC numbers differ a little (115 trades, PF 2.06, +8,748 USDT). This is a full-history backtest, not out of sample; the sealed holdout from 2026-12-01 stays untouched. Run it from the Annual backtest card or with `python -m server.annual`.
- **What did not help**: SMA slope filters, ATR volatility caps, time stops, opposite-signal exit, R-based trailing stops, partial exits and the earlier 4R / no-Monday / structural-stop plan. The earlier strategy round added the 200-day trend filter, grid and DCA to the list of things that do not raise the annual profit.
- **Limits**: the strategy round numbers are one historical window (2020-2026), in-sample research, not a live forward record. The passing-coin portfolio is chosen with the full window; the walk-forward coin list is the honest check and its 2025 and 2026 years are weak (+3,451 and +2,211 USDT). Only BTC, ETH, SOL and XRP have a real funding file; the other coins charge no funding. 2025 is a losing year for the balanced rules (-1,724 USDT) and for the walk-forward test (-863 USDT). The 2% risk run has a 44.0% max drawdown and 1.5% has 28.9%. The quarter sample in the earlier round is tiny (7 BTC trades, 1 in the baseline; bootstrap p 0.47 on BTC R) and paper only. The sealed holdout from 2026-12-01 is still untouched.

Read the full note in `docs/research/round-0.2.77.md` with the pre-registration in `docs/research/round-0.2.77-preregistration.md` and the raw report in `docs/research/round-0.2.77-report.json`; the earlier strategy round is in `docs/research/round-0.2.76.md` with its pre-registration in `docs/research/round-0.2.76-preregistration.md` and the raw report in `docs/research/round-0.2.76-report.json`; the round before is in `docs/research/round-0.2.75.md` with its pre-registration and raw report in the same folder. The earlier 2024-2026 validation and Binance check are in `docs/research/round-0.2.68.md`; the forward quarter and the real OKX contract sizes are in `docs/research/round-0.2.69.md` with the pre-registration in `docs/research/round-0.2.69-preregistration.md`. The reference strategy is unvalidated: `docs/ESTRATEGIA_REFERENCIA.md`.

## Install

- **Windows setup (recommended)**: download `ezur-setup-0.2.77.exe` and run it. It installs per user in `%LOCALAPPDATA%\Programs\ezur` and adds Start Menu and desktop shortcuts. Settings, logs and the shared paper book stay in `%LOCALAPPDATA%\ezur`.
- **Single file**: download `ezur.exe` and run it directly. The app is unsigned, so SmartScreen may warn.
- **Source**: `python -m pip install -r requirements.txt`, then `cd frontend && npm install && npm run build && cd ..`.

The release page also carries `SHA256SUMS.txt` and `SHA256SUMS.txt.sig`. Check a download with `sha256sum -c SHA256SUMS.txt` (Git Bash) or `Get-FileHash ezur.exe -Algorithm SHA256` (PowerShell). The app checks the signature with the public key in `server/update.py` before it installs anything.

## Use

```bash
python run.py --shared --open
```

For the double-click launcher, run `start.bat` once first (it sets up `pythonw`), then double-click `start_paper.vbs`. It starts hidden and opens no browser; use `start.bat` for the visible window and logs.

`--shared` uses the same account folder as the exe: `%LOCALAPPDATA%\ezur\profiles\okx` (`EZUR_HOME` moves the root). The first start copies `config.json` (and a `terminal.db` if one exists in `profiles/okx` or the old exe folder) into the shared folder; a new folder starts with an empty paper book. The dashboard opens at `http://127.0.0.1:8765`; the **Auto Trading** page is **Simple** by default: two big buttons (**Start** and **Stop**) and six cards with plain words: **Money made this year**, **Today**, **Account balance**, **Open position** (with the list of open coins when the portfolio holds more than one), **Is it safe?** (the most it can lose on one trade and in one day) and **Real money** (a two-step switch: "Use real money" then "Yes, use real money"; it needs the OKX keys and writes the live profile, then restarts the app; "Back to play money" turns it off). The **Advanced** toggle shows every number, the equity curve, recent trades and the change history. Both the exe and a source run read the same candles from `%LOCALAPPDATA%\ezur\market` (override with `EZUR_MARKET_DIR`).

The risk card switches between 24h, 7d and all history, and the alerts card sets drawdown alert percentages. **Check my setup** compares the installed version with the latest release and lists open risk, the session clock and feed health.

### Fresh public data

- `feed.provider: "public"` polls closed candles at the strategy timeframe from OKX first, then Binance Vision (`data-api.binance.vision`), Kraken and Coinbase. No key and no account are needed.
- The last fetched bars are merged into `BTC_4h.csv` and `BTC_4h.meta.json` in the shared market folder; the metadata records source, fetch time, rows and SHA-256.
- If every source fails, the bot replays the saved cache. The engine then treats old cached bars as stale and blocks new entries. A 4h candle is fresh until 3 minutes after the next close, delayed until 15 minutes after, and stale after that.
- On upgrade, an existing profile still using the old OKX one-minute feed on a timeframe above 1m is switched to the public feed once, with a `.before-public-feed.bak` backup next to `config.json`. Strategy, risk and execution settings are not changed.
- **Real-data test (2026-12-22)**: started the server on a temporary profile with `EZUR_HOME` and `EZUR_MARKET_DIR` in a temp folder. Binance Vision returned 240 closed BTC 4h bars, `BTC_4h.csv` (18,043 bytes) and its metadata were written, `/api/brain` answered `feed ok · last candle 51 min ago` with the last closed candle at 08:00 UTC, and the real API served it. The engine stale-entry block and timeframe freshness limits were covered by tests with fixed clocks. Offline cache fallback was tested with a fake failing fetcher. Kraken, Coinbase and OKX parsers were checked against real endpoint shapes; full end-to-end server runs used Binance Vision only. On 2026-12-23 the OKX public candles endpoint answered from the same machine with closed BTC 4h bars (last close 2026-12-22 20:00 UTC, 48,034.8), so the first source in the list is the one the research data uses.

### The default profile: the 2026 coin list on one shared account (4h)

Since round 0.2.77 the default paper profile (`profiles/okx/config.json`) trades the 2026 walk-forward list: BTC (primary), ETH, FIL and XRP, all on the CRYPTO24 session with their real OKX USDT-SWAP contract sizes. `portfolio.enabled` is true: the engine runs one strategy per coin on one shared account (5 open trades at most, 6% open risk, 1% risk per trade, volatility target 30%, trailing stop 4 ATR, one pyramid add at 1R, break-even at 1R, real Binance funding for BTC, ETH and XRP with a 3 bps filter on BTC and ETH). `auto_start` is true, so the bot starts trading by itself when the app opens. The profile keeps `portfolio.selection: "fixed"`: the coin list is the 2026 list from the research and the engine does not rebalance it. `profiles/okx-breakeven/config.json` keeps the older single-coin BTC settings as a ready-made side-by-side paper profile with its own book:

```bash
python run.py --profile profiles/okx-breakeven --port 8766 --open
```

The 2024-2026 validation, the 11-symbol OKX report and the Binance 4h re-check are in `docs/research/round-0.2.68.md`; the forward quarter (2026-09-01 to 2026-12-01) and the real OKX contract sizes for the six new alts are in `docs/research/round-0.2.69.md`; earlier candidates (the user's plan with 4R target / no-Monday / fixed $2,500 risk / 40-unit cap / 856 sessions, 1h and 1d data, partial exits, pyramiding, re-entries, walk-forward) are in `docs/research/round-0.2.65.md`.

### Alt contract sizes (paper research pool)

The six new alt files (DOGE, AVAX, LINK, LTC, ADA, DOT) use their real OKX USDT-SWAP contract value, tick size and lot size from `data/okx/contract_specs.json`, not the copied BTC contract. In the research pool, only ADA and DOT keep an out-of-sample edge with those sizes; DOGE, AVAX, LINK and LTC are dropped. The shipped default profile stays BTC-only. Contract table and per-symbol numbers: `docs/research/round-0.2.69.md`.

### Daily preset instead of 4h

For a new paper profile on daily bars:

```bash
mkdir -p profiles/daily-1d && cp config/okx-daily.json profiles/daily-1d/config.json
python run.py --profile profiles/daily-1d --port 8767
```

### Presets in the Lab

The Lab page has a Presets card with twelve one-click presets. Each row shows the measured numbers from `docs/research/round-0.2.76.md` and the capital needed for 24,000 USDT a year at that average year. Apply copies the strategy, risk, funding and (for the coin presets) the instrument into the saved profile through the normal config validation.

| Preset | Risk | Net USDT | Avg year | CAGR % | Max DD % | Losing years | Capital for 24,000 a year |
|---|---:|---:|---:|---:|---:|---|---:|
| Conservative | 0.5% | +8,748 | +1,250 | 4.4 | 4.4 | 2022 | 480,092 |
| Trailing stop | 0.5% | +11,593 | +1,656 | 5.6 | 3.5 | none | 362,295 |
| Balanced | 1% | +43,331 | +6,190 | 15.4 | 13.1 | 2025 | 96,929 |
| Aggressive | 1.5% | +81,075 | +11,582 | 22.9 | 28.9 | 2025 | 51,804 |
| BTC vol target 30% | 1% | +48,527 | +6,932 | 16.7 | 10.6 | 2022, 2025 | 86,550 |
| ETH balanced | 1% | +27,867 | +3,981 | 11.3 | 13.0 | none | 150,715 |
| SOL balanced | 1% | +10,433 | +1,490 | 5.1 | 13.8 | 2020, 2024, 2025 | 402,579 |
| XRP balanced | 1% | +19,108 | +2,730 | 8.5 | 22.4 | 2025 | 219,808 |
| ETC balanced | 1% | +13,493 | +1,928 | 6.4 | 23.4 | 2020, 2023, 2025 | 311,281 |
| NEAR balanced | 1% | +9,410 | +1,568 | 5.5 | 12.6 | 2024, 2025 | 382,568 |
| FIL balanced | 1% | +6,042 | +1,007 | 3.7 | 2.5 | 2023, 2025, 2026 | 595,841 |
| DCA | 1% | +2,720 | +389 | 1.5 | 12.3 | 2022, 2025, 2026 | 1,544,203 |

## Features

- **Channel breakout with confirmation** (`channel_trend`): Donchian breakout, SMA trend filter, optional SMA slope (`filter_slope_bars`), ATR floor/cap (`atr_pct_min`, `atr_pct_max`), RSI, ADX and volume filters, ATR stop, optional 4R target and Monday skip (`excluded_weekdays: [0]`).
- **More strategies**: `channel_trend` with a fixed target or a 4 ATR trailing stop (`target_mode: "trailing"`, `trail_atr_k`), a 200-day trend filter (`filter_days`), `grid` (buy the dips in a range with a take profit and a stop) and `dca` (buy every N days, take profit and stop in percent). Grid and DCA are optional and not mixed into the default profile.
- **Presets in the Lab**: twelve one-click presets (conservative, trailing, balanced, aggressive, BTC vol target 30%, ETH, SOL, XRP, ETC, NEAR, FIL, DCA) with the measured trades, PF, net, drawdown, average year, CAGR, losing years and the capital needed for 24,000 USDT a year. Applying a preset goes through the same validated config path as the form.
- **More coins**: the bundled 4h history covers 28 coins (BTC, ETH, SOL, BNB, XRP, DOGE, AVAX, LINK, LTC, ADA, DOT, TRX, XLM, ETC, ATOM, NEAR, FIL, AAVE, UNI, ALGO, HBAR, ICP, SHIB, APT, OP, LDO, ARB and SUI) with their real OKX USDT-SWAP contract sizes (`data/okx/contract_specs.json`). The ETH, SOL, XRP, ETC, NEAR and FIL presets switch the profile to that coin in one click.
- **Risk tools**: fixed-percent or fixed-dollar risk (`fixed_risk_amount`), volatility target sizing (`sizing: "vol_target"`, `target_vol_annual`, `vol_lookback_days`), Kelly sizing (`sizing: "kelly"`, `kelly_fraction`, `kelly_min_trades`), a short risk factor (`short_risk_factor`), a gross leverage cap (`max_gross_leverage`), unit cap (`max_units_per_trade`), break-even at R, R trailing stop, partial exit at R (`partial_exit_at_r`, `partial_exit_fraction`), pyramiding (`pyramid_at_r`, `pyramid_add_fraction`, `max_pyramid_adds`), re-entry after a stop on reclaim (`reentry_after_stop`, `reentry_window_bars`) and opposite-signal exit.
- **Auto Trading**: Simple and Advanced views; feed state with last-candle clock and age; Auto is opt-in (a fresh profile starts in Manual and keeps its own base risk; turn Full auto on to let it tune risk from closed trades); progress bars for preset sample and forward bar; today's paper result; equity sparkline; recent forward trades; change history.
- **Record and Statistics**: trade journal with notes and tags, monthly P&L calendar, week/month review, Monte Carlo, walk-forward lab, streak and behaviour stats, CSV exports.
- **Trade replay**: pick a trade in History and press **replay** in the journal editor. The card draws the candles while the trade was open plus a few on each side, with entry, stop and target lines, and steps through them with prev, play, next or a slider. Each step shows the close move in R and the best and worst move inside the trade. Trades without candles are named, never guessed.
- **Risk sizing**: Statistics · Performance shows the Kelly fraction from the closed R multiples (full, half and quarter Kelly), the payoff ratio and a risk-of-ruin table at 0.25%, 0.5%, 1%, 2% and 5% risk per trade: ruin chance, loss chance, median final multiple, worst 5% and median drawdown. The current risk row is marked. It is a stress map, not a forecast.
- **Review tab**: trade excursions (best and worst move while each trade was open, share of the move kept on winners, stopped trades that were up first), cost stress (net result at 1x, 1.5x, 2x and 3x fees, break-even fee multiple, extra slippage of 1, 5 and 10 bp per side) and a buy-and-hold comparison with return and max drawdown.
- **Alerts and safety**: local alerts, drawdown alerts, heartbeat and stale-feed alerts, startup checks, `127.0.0.1` binding. Telegram (bot token + chat id) and Discord (webhook) alerts on position open and close: set them in the Config form or with `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` / `DISCORD_WEBHOOK_URL` (the `EZUR_` prefix also works).
- **Real OKX mode with safety limits**: `--live` starts the engine with the OKX private adapter (`live.broker = "okx"`, `live_enabled`, `live_confirmation`, `adapter_implemented` and the OKX keys in `OKX_API_KEY` / `OKX_SECRET_KEY` / `OKX_PASSPHRASE`). Dry run is on by default: orders are written to `data/live_orders.jsonl` and never sent until `live.dry_run` is turned off. Safety limits: max order notional 100 USD, max position notional 250 USD, max daily loss 50 USD, max 10 orders a day, allowed symbols list, leverage 1-10, isolated margin, optional TP/SL attach, and a kill switch file (`data/LIVE_KILL`) that the Live tab turns on and off. The Live tab shows the mode, dry run, keys present, kill switch and limits.
- **Funding in the backtest**: real Binance funding history for BTC, ETH, SOL and XRP (`data/funding/{BTC,ETH,SOL,XRP}USDT_funding_binance.csv`) is charged on runs of that coin, and `risk.max_funding_bps_8h` skips entries when the 8h funding is above the limit (3 bps in the default profile and the BTC and ETH presets). The Live tab shows the current funding rate, the next funding time and the filter limit.
- **Portfolio replay**: the Lab Portfolio card replays the passing coins on one shared 25,000 USDT account (1% risk per trade, 5 open trades at most) with the measured variants, the passing coins and the walk-forward coin list.
- **Real multi-symbol engine** (`server/portfolio_engine.py`): when `portfolio.enabled` is true and the profile has more than one coin, the engine runs one strategy per coin on one shared account. Every coin sees the same equity, day stats, open risk and open trade count; the `max_concurrent` gate caps the open trades of the whole portfolio (5 in the default profile) and the `max_open_risk_pct` gate caps the total open risk (6% in the default profile). Each coin keeps its own position, orders, trailing stop and signal keys. `GET /api/snapshot` carries `positions` (one row per open coin) and `portfolio` (symbols, open trades, max concurrent, open risk, max open risk percent, unrealized and one row per coin); `POST /api/position/close` closes every open coin and returns `closed_count`; `GET /api/orders` lists the orders of every coin.
- **Honest coin list**: `portfolio.selection` is `fixed` (the list in the profile) or `walk_forward` (the list is chosen from closed trades only: `min_trades`, `min_pf`, `max_dd_pct`, rebalanced `yearly` or `quarterly`). The shipped profile uses the 2026 list from the round 0.2.77 research: BTC, ETH, FIL, XRP.
- **Real money switch**: the Simple home has a **Real money** card. "Use real money" asks once more ("Yes, use real money"); `POST /api/live/arm` checks the OKX keys and the kill switch file, writes `live.broker: "okx"`, `live_enabled: true`, `dry_run: false`, `auto_start: true` into the profile, sets the live mode and asks the app to restart. `POST /api/live/disarm` ("Back to play money") writes `live_enabled: false` and `dry_run: true` and restarts back in paper mode. The safety limits and the kill switch stay in front of every order.
- **Simple home**: big numbers, soft colors and small animations: **Money made this year** (this year's net, return, trades, wins and losses), **Today**, **Account balance**, **Open position**, **Is it safe?** (the most it can lose on one trade and in one day, the max drawdown, the open trade limit and whether the money is real) and **Real money**. Start and Stop are the only two buttons on the hero.
- **Automatic updates**: the server checks GitHub for a new release 45 seconds after start and every 6 hours after that. It downloads `ezur.exe`, checks the Ed25519 signature of `SHA256SUMS.txt`, the SHA-256 digest and the size, then swaps the exe and restarts. A watchdog restores the old exe and marks the version bad if the new build does not answer `/api/health`. Updates older than the highest installed version are refused. `GET /api/update` shows the check result, the release notes, the asset SHA-256 and the automatic updater state. `EZUR_AUTO_UPDATE=0` turns the automatic install off (the version chip still installs by hand); `EZUR_UPDATE_CHECK=0` turns the check off; `EZUR_UPDATE_INTERVAL_S` and `EZUR_UPDATE_FIRST_DELAY_S` change the timing; `EZUR_UPDATE_URL` points to another manifest.

## Quickstart from source

```bash
python -m pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
python run.py --profile profiles/demo --port 8765
```

## Docker

```bash
docker compose build
docker compose up
# dashboard at http://127.0.0.1:8765, data in the ezur-data volume
```

The image publishes the port on `127.0.0.1` only; the terminal has no login.

## Command-line options

`python run.py`:

- `--host ADDRESS` binds one address (default `127.0.0.1`).
- `--allow-remote` allows a non-loopback bind. The dashboard has no authentication.
- `--port PORT` sets the dashboard port (default `8765`).
- `--profile DIR` selects a profile folder.
- `--shared` uses the shared paper profile that the exe uses.
- `--open` opens the dashboard in a browser.
- `--live` starts the engine in live OKX mode (needs the live fields in the profile and the OKX keys in the environment; dry run is on by default).
- `--version` prints the version.
- `--help` prints the options.

`ezur.exe`:

- `--port PORT` sets a fixed port (`0` picks a free port).
- `--self-test` starts the app, checks the API and exits.
- `--no-window` runs the server without a window.
- `--check-update` checks for a newer release and exits (exit 1 if the check cannot run).
- `--updated` starts the new exe after an in-app update and removes the old one.
- `--debug` writes debug details to the log.
- `--help` prints the options.

## What it does not do

- It is paper by default. The real OKX mode is off unless you start it with `--live`, set the live fields in the profile and put the API keys in the environment, or press **Use real money** in the Simple home (two steps, needs the OKX keys in `OKX_API_KEY` / `OKX_SECRET_KEY` / `OKX_PASSPHRASE` with the `EZUR_` prefix); dry run is on by default and the safety limits and kill switch stay in front of every order. It has not been tested against a real OKX account with real money.
- The portfolio engine trades the coin list fixed in the profile (the 2026 walk-forward list: BTC, ETH, FIL, XRP). It does not rebalance the list by itself. FIL has no funding file, so it charges no funding.
- The default strategy is a research candidate, not a promise of profit.
- The dashboard has no authentication. Keep it on `127.0.0.1`.
- Free public candle sources can be blocked or late; the feed then falls back to the saved cache and blocks new entries while it is stale.
- To remove it, close the app, delete `ezur.exe`, then delete `%LOCALAPPDATA%\ezur` (back up the folder first if the paper history matters).

MIT license. Research notes and sources are listed in `docs/README.md`. A green backtest is not a promise about future returns.
