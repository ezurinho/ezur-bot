# Brain Index

_Auto-generated. Last updated 2026-11-29T21:00:23.772Z._

- [afk-automation](pages/afk-automation.md) — category: decision | tags: [afk, automation, watchdog, paper] | - AFK significa **paper desatendido**.
- [alerts-canal-local](pages/alerts-canal-local.md) — category: decision | tags: [alerts, notifier, paper, okx] | - With active alerts, the local `data/alerts.jsonl` file always receives a JSON line and, on Windows, a balloon launched with PowerShell. No
- [app-electron-structure](pages/app-electron-estructura.md) — category: project | tags: [electron, architecture, security] | Ezuryseth is an Electron Windows optimization app. `main.js` (1441 lines) is the main process and records the entire IPC; `preload.j
- [app-gotchas](pages/app-gotchas.md) — category: reference | tags: [electron, gotchas, pack, updates] | - If Ezuryseth is open, `publish-local.js` cannot replace `Downloads/ezuryseth`: retry the rename and, if it is still blocked, fa
- [app-pack-local](pages/app-pack-local.md) — category: reference | tags: [electron, pack, deployment] | Any changes that affect the application (main.js, preload.js, src/**, renderer/**, assets/**, package.json) end up refreshing the copy
- [app-scripts](pages/app-scripts.md) — category: reference | tags: [electron, npm, scripts, build] | - `start`: `electron .
- [brain-installer-gotcha](pages/brain-installer-gotcha.md) — category: reference | tags: [brain, installation, gotcha] | `brain-install.js` writes its MANIFEST to the project root, and includes its own `package.json`, `LICENSE`, and `README.md`.
- [data-real-adr-0-2](pages/data-real-adr-0-2.md) — category: decision | tags: [data, adr] | # Decision
- [deadman-heartbeat](pages/deadman-heartbeat.md) — category: decision | tags: [alerts, deadman, watchdog, monitor] | - The heartbeat is sent by **the watchdog**, not the server: if the equipment, the network or the watchdog itself goes down, pings and the service stop arriving
- [lab-2025-complete](pages/lab-2025-completo.md) — category: decision | tags: [laboratory, backtest, 2025] | The complete 2025 backtest is not missing: `data/research/promotion/profile-15m-2025-spot-gates.json` covers 2025-01-01 → 2026-01-01, with 132 closures
- [lab-adr-0-3-t-testnet](pages/lab-adr-0-3-t-testnet.md) — category: decision | status: draft | tags: [execution, testnet, nautilus, adr] | # Decision
- [lab-h12-audit-v2](pages/lab-h12-audit-v2.md) — category: decision | tags: [h12, audit, data] | H12 v2.0 charter was frozen on 2026-11-29 in `docs/AUDIT-H12-DATOS-v2.md`, SHA-256 `116a7140786a5a3260c48d8afe4a09d08cdfd2cb8cd7b20f
- [lab-holdout-y-essays](pages/lab-holdout-y-ensayos.md) — category: decision | tags: [laboratory, holdout, dsr] | The holdout 2026-12-01/2027-05-31 is sealed: it is not opened for exploration, only for the final contrast already pre-registered. Every family prepares
- [lab-net-composite](pages/lab-neto-compuesto.md) — category: decision | tags: [laboratory, metrics, funding] | The net of a family is the compound daily capital curve: `(1 + daily).prod() - 1`, multiplied by 25,000 USD. The sum of legs (pre
- [paper-gate](pages/paper-gate.md) — category: decision | tags: [paper, okx, gate, evidence] | - The paper gate is different from the G5 promotion: it measures whether the paper sample already allows judging; it does not change the risk or authorize LIVE.
- [readiness-first-candle](pages/readiness-primera-vela.md) — category: decision | tags: [readiness, feed, watchdog, paper] | - `/api/ready` is only declared ready with a **live candle** post-boot. The initial backfill feeds indicators, but does not prove that
- [repo-attribution](pages/repo-attribution.md) — category: decision | tags: [git, github, attribution] | # Regla
- [ui-cabina-viva](pages/ui-cabina-viva.md) — category: decision | tags: [frontend, design, css, motion] | The basic mode interface lives in `frontend/src/styles.css` (functional base) and in layers `hud-live.css`, `neural.css` and `neural-graph.c
- [ui-layer-terminal](pages/ui-capa-terminal.md) — category: decision | status: archived | tags: [frontend, design, css] | The interface is flattened with a layer at the end of `frontend/src/styles.css`; no components were rewritten.
- [ui-cerebro-vista-basica](pages/ui-cerebro-vista-basica.md) — category: decision | tags: [frontend, basic, brain, decision] | - The basic view remounts `DecisionNetwork` after the three cards and before "Last Closings".
- [ui-ezuryseth-malva](pages/ui-ezuryseth-malva.md) — category: decision | tags: [frontend, design, ezuryseth, mauve] | Ezuryseth's visual layer lives on `renderer/mauve.css`, loaded after `theme.css`; the environmental network lives in `renderer/neural.js`.
- [ui-card-strategy-phases](pages/ui-tarjeta-estrategia-fases.md) — category: decision | tags: [ui, strategy, card, phases] | The `StrategyStatusCard` card is powered by `snapshot.strategy` for phases and metrics, and by `promotion`/`risk.edge` for the chip only.
- [watchdog-stops-start](pages/watchdog-paradas-arranque.md) — category: decision | tags: [watchdog, startup, alerts, paper] | - The motor exposes `startup_block` with `code` and `message` when the autostart does not leave it operational. Codes: `config_invalid`, `equity_mis
