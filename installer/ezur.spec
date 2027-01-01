# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller one-file build for ezur.

The result is a single ``ezur.exe``. PyInstaller's bootstrap extracts the
read-only payload to a temporary folder for each start; ``server.paths`` copies
the UI, gates contract and default profiles to ``%LOCALAPPDATA%\\ezur`` the
first time it runs, so settings and the paper database survive an upgrade.

What is embedded:
* ``desktop.py`` as the entry point (window + local server).
* ``frontend/dist`` - the compiled dashboard.
* ``config/gates.json`` - the validation contract, data rather than code.
* ``profiles/{demo,okx}/config.json`` - default profiles, seeded as
  ``config.default.json`` so an existing user config is never overwritten.
* ``data/BTC_1m.csv`` and the demo profile as the default data config.

Trading logic is untouched: the same modules run from source and from the exe.
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent  # installer/ -> repository root

DATAS = [
    (str(ROOT / "frontend" / "dist"), "frontend/dist"),
    # The update chip reads the note for the running version from this file
    # when the release body is empty or the check is offline.
    (str(ROOT / "CHANGELOG.md"), "."),
    # The repo agent row reads the committed memory in the packaged app.
    (str(ROOT / ".agent"), ".agent"),
    # The research lab card reads the newest round report bundled with the app.
    (str(ROOT / "docs" / "research" / "round-0.3.6-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.3.7-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.3.8-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.3.9-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.4.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.5.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.6.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.8.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.9.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.10.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.11.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.12.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.13.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.14.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.15.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.16.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.17.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.18.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.19.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.20.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.21.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.22.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.23.0-report.json"), "docs/research"),
    (str(ROOT / "docs" / "research" / "round-0.24.0-report.json"), "docs/research"),
    # Macro and flow series for the strategy filters (SPX, DXY, stablecoins,
    # ETF flows, BTC open interest, VIX, 10-year yield, gold, BTC basis, taker
    # flow, top trader ratio, DVOL, yield curve, credit, copper/gold, WTI oil,
    # AUD/JPY carry, the 3-month VIX, the MOVE and SKEW indices, the Russell
    # 2000, ARKK, EEM, WGMI, the 9-day VIX and VVIX).
    (str(ROOT / "data" / "macro" / "SPX_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "DXY_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "STABLES_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "ETF_FLOW_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "BTC_OI_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VIX_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "TNX_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "GOLD_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "BTC_BASIS_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "TAKER_RATIO_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "TOP_TRADER_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "DVOL_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "YIELD_CURVE_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "CREDIT_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "COPPER_GOLD_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "OIL_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "CARRY_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VIX3M_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "MOVE_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "SKEW_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "RUT_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "ARKK_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "EEM_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "WGMI_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VIX9D_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VVIX_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "TLT_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "HYG_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "SLV_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "SMH_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "USDJPY_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VXN_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "SOXX_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "ITB_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XRT_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "EWZ_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "MARA_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "IBIT_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VNQ_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLB_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLC_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLI_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "KRE_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "QQQ_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VTV_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VUG_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XBI_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "AUDJPY_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "COIN_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "DBC_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "EWG_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "EWJ_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "FXI_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "GDX_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "GVZ_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "IWM_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "JNK_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "LQD_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "MSTR_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "TIP_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "UNG_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "USDCAD_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "VGK_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLE_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLF_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLK_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLP_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLU_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLV_1d.csv"), "data/macro"),
    (str(ROOT / "data" / "macro" / "XLY_1d.csv"), "data/macro"),
    (str(ROOT / "config" / "gates.json"), "config"),
    # Out-of-sample walk-forward result: the baseline OOS profit factor the gate reads.
    (str(ROOT / "config" / "walk-forward.json"), "config"),
    # Unseen-coin holdout result: the gate shows the holdout block in the packaged app.
    (str(ROOT / "config" / "walk-forward-holdout.json"), "config"),
    # Nested walk-forward result: the gate shows the nested block in the packaged app.
    (str(ROOT / "config" / "walk-forward-nested.json"), "config"),
    (str(ROOT / "data" / "BTC_1m.csv"), "data"),
    # The annual backtest reads the swap 4h history bundled with the app: BTC
    # plus the alt coins that pass the research bar, their manifests, the OKX
    # contract specs and the Binance funding history used by the funding filter.
    (str(ROOT / "data" / "okx" / "BTC-USDT-SWAP_4h.csv"), "data/okx"),
    (str(ROOT / "data" / "okx" / "BTC-USDT-SWAP_4h.csv.manifest.json"), "data/okx"),
    (str(ROOT / "data" / "okx" / "contract_specs.json"), "data/okx"),
    # Yearly coin list from closed trades only: the engine reads it when the
    # profile sets portfolio.selection to walk_forward.
    (str(ROOT / "data" / "okx" / "walk_forward.json"), "data/okx"),
    (str(ROOT / "data" / "funding" / "BTCUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "ETHUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "SOLUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "XRPUSDT_funding_binance.csv"), "data/funding"),
    # Real Binance funding for the 9 unseen holdout coins.
    (str(ROOT / "data" / "funding" / "ADAUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "AVAXUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "BNBUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "DOGEUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "DOTUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "ETCUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "LINKUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "LTCUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "data" / "funding" / "NEARUSDT_funding_binance.csv"), "data/funding"),
    (str(ROOT / "profiles" / "demo" / "config.json"), "seed_profiles/demo"),
    (str(ROOT / "profiles" / "okx" / "config.json"), "seed_profiles/okx"),
]
for _symbol in (
    "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT",
    "ETC", "NEAR", "FIL",
):
    _csv = ROOT / "data" / "okx" / f"{_symbol}_4h.csv"
    if _csv.is_file():
        DATAS.append((str(_csv), "data/okx"))
        _manifest = _csv.with_suffix(_csv.suffix + ".manifest.json")
        if _manifest.is_file():
            DATAS.append((str(_manifest), "data/okx"))

HIDDEN = [
    "server.main",
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.protocols.websockets.wsproto_impl",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "clr_loader",
    "pythonnet",
]

# Other pywebview backends pull in Qt even when WebView2 is used, and these
# modules belong to development only. None of them is imported at runtime.
EXCLUDES = [
    "tkinter",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "cefpython3",
    "gi",
    "matplotlib",
    "pytest",
    "_pytest",
    "httpx",
    "httpcore",
]

# pydantic v2 compiles its core in a native extension (pydantic_core._pydantic_core).
# On some CI toolchains PyInstaller's automatic hook misses that binary and the
# frozen app dies at startup with "No module named 'pydantic_core._pydantic_core'".
# Collect both packages explicitly so the exe always carries the extension.
BINARIES = []
for _pkg in ("pydantic_core", "pydantic"):
    _datas, _bins, _hidden = collect_all(_pkg)
    DATAS += _datas
    BINARIES += _bins
    HIDDEN += _hidden
HIDDEN.append("pydantic_core._pydantic_core")

a = Analysis(
    [str(ROOT / "desktop.py")],
    pathex=[str(ROOT)],
    binaries=BINARIES,
    datas=DATAS,
    hiddenimports=HIDDEN,
    hookspath=[],
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ezur",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "installer" / "ezur.ico"),
)
