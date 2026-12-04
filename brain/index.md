# Brain Index

_Auto-generated. Last updated 2026-11-29T21:00:23.772Z._

- [afk-automation](pages/afk-automation.md) — category: decision | tags: [afk, automation, watchdog, paper] | - AFK significa **paper desatendido**.
- [alerts-canal-local](pages/alerts-canal-local.md) — category: decision | tags: [alertas, notifier, paper, okx] | - Con alertas activas, el archivo local `data/alerts.jsonl` recibe siempre una línea JSON y, en Windows, un globo lanzado con PowerShell. No
- [app-electron-estructura](pages/app-electron-estructura.md) — category: project | tags: [electron, arquitectura, seguridad] | Ezuryseth es una app Electron de optimizacion de Windows. `main.js` (1441 lineas) es el proceso principal y registra todo el IPC; `preload.j
- [app-gotchas](pages/app-gotchas.md) — category: reference | tags: [electron, gotchas, pack, updates] | - Si Ezuryseth esta abierto, `publish-local.js` no puede reemplazar `Downloads/ezuryseth`: reintenta el renombrado y, si sigue bloqueado, fa
- [app-pack-local](pages/app-pack-local.md) — category: reference | tags: [electron, pack, despliegue] | Cualquier cambio que afecte a la aplicación (main.js, preload.js, src/**, renderer/**, assets/**, package.json) termina refrescando la copia
- [app-scripts](pages/app-scripts.md) — category: reference | tags: [electron, npm, scripts, build] | - `start`: `electron .
- [brain-installer-gotcha](pages/brain-installer-gotcha.md) — category: reference | tags: [brain, instalacion, gotcha] | `brain-install.js` escribe su MANIFEST en la raíz del proyecto, e incluye su propio `package.json`, `LICENSE` y `README.md`.
- [data-real-adr-0-2](pages/data-real-adr-0-2.md) — category: decision | tags: [data, adr] | # Decisión
- [deadman-heartbeat](pages/deadman-heartbeat.md) — category: decision | tags: [alertas, deadman, watchdog, monitor] | - El latido lo envía **el watchdog**, no el servidor: si se cae el equipo, la red o el propio vigilante, dejan de llegar pings y el servicio
- [lab-2025-completo](pages/lab-2025-completo.md) — category: decision | tags: [laboratorio, backtest, 2025] | El backtest 2025 completo no falta: `data/research/promotion/profile-15m-2025-spot-gates.json` cubre 2025-01-01 → 2026-01-01, con 132 cierre
- [lab-adr-0-3-t-testnet](pages/lab-adr-0-3-t-testnet.md) — category: decision | status: draft | tags: [ejecucion, testnet, nautilus, adr] | # Decisión
- [lab-h12-audit-v2](pages/lab-h12-audit-v2.md) — category: decision | tags: [h12, auditoria, datos] | El charter H12 v2.0 quedó congelado el 2026-11-29 en `docs/AUDIT-H12-DATOS-v2.md`, SHA-256 `116a7140786a5a3260c48d8afe4a09d08cdfd2cb8cd7b20f
- [lab-holdout-y-ensayos](pages/lab-holdout-y-ensayos.md) — category: decision | tags: [laboratorio, holdout, dsr] | El holdout 2026-12-01/2027-05-31 está sellado: no se abre para explorar, sólo para el contraste final ya pre-registrado. Toda familia se pre
- [lab-neto-compuesto](pages/lab-neto-compuesto.md) — category: decision | tags: [laboratorio, metricas, funding] | El neto de una familia es la curva de capital diaria compuesta: `(1 + daily).prod() - 1`, multiplicada por 25.000 USD. La suma de patas (pre
- [paper-gate](pages/paper-gate.md) — category: decision | tags: [paper, okx, gate, evidencia] | - La puerta paper es distinta de la promoción G5: mide si la muestra del paper ya permite juzgar; no cambia el riesgo ni autoriza LIVE.
- [readiness-primera-vela](pages/readiness-primera-vela.md) — category: decision | tags: [readiness, feed, watchdog, paper] | - `/api/ready` solo se declara listo con una **vela viva** posterior al arranque. El backfill inicial alimenta indicadores, pero no prueba q
- [repo-attribution](pages/repo-attribution.md) — category: decision | tags: [git, github, attribution] | # Regla
- [ui-cabina-viva](pages/ui-cabina-viva.md) — category: decision | tags: [frontend, diseno, css, motion] | La interfaz del modo básico vive en `frontend/src/styles.css` (base funcional) y en las capas `hud-live.css`, `neural.css` y `neural-graph.c
- [ui-capa-terminal](pages/ui-capa-terminal.md) — category: decision | status: archived | tags: [frontend, diseno, css] | La interfaz se aplana con una capa al final de `frontend/src/styles.css`; no se reescribieron componentes.
- [ui-cerebro-vista-basica](pages/ui-cerebro-vista-basica.md) — category: decision | tags: [frontend, basico, brain, decision] | - La vista básica vuelve a montar `DecisionNetwork` después de las tres tarjetas y antes de «Últimos cierres».
- [ui-ezuryseth-malva](pages/ui-ezuryseth-malva.md) — category: decision | tags: [frontend, diseno, ezuryseth, malva] | La capa visual de Ezuryseth vive en `renderer/mauve.css`, cargada después de `theme.css`; la red ambiental vive en `renderer/neural.js`.
- [ui-tarjeta-estrategia-fases](pages/ui-tarjeta-estrategia-fases.md) — category: decision | tags: [ui, estrategia, tarjeta, fases] | La tarjeta `StrategyStatusCard` se alimenta de `snapshot.strategy` para las fases y métricas, y de `promotion`/`risk.edge` solo para el chip
- [watchdog-paradas-arranque](pages/watchdog-paradas-arranque.md) — category: decision | tags: [watchdog, arranque, alertas, paper] | - El motor expone `startup_block` con `code` y `message` cuando el autoarranque no lo deja operativo. Códigos: `config_invalid`, `equity_mis
