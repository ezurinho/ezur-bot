# API

> El motor arranca solo cuando `config.auto_start` es `true` (por defecto). Con
> `false`, `POST /api/bot/start` es el único camino a `running`.

Base: `http://127.0.0.1:8765/api`. Sin autenticación: la terminal es local y de
un solo operador. Todos los cuerpos son JSON.

## Estado

| Método | Ruta | Devuelve |
|---|---|---|
| GET | `/health` | `{status, version}` y, si hay motor, `engine` con estado, modo, feed, edad de la última vela y sesión |
| GET | `/ready` | readiness operativa; `200` solo con una vela viva reciente |
| GET | `/status` | snapshot completo del contrato v1 |
| GET | `/validation` | veredicto de puertas + detalle por puerta |
| GET | `/holdout/status` | estado derivado del ledger del holdout; no autoriza ni consume |

`/api/ready` devuelve `503` mientras el motor no esté `running`, falte el
heartbeat o el feed no haya entregado una **vela viva**. El backfill inicial no
cuenta: durante los primeros `120 s` de arranque la respuesta es
`waiting_first_bar` y el watchdog no reinicia el proceso. Pasada la gracia, la
ausencia se declara `feed_no_data`, con un `message` explícito que también usa
la alerta del watchdog. El payload incluye `startup` con `in_grace`,
`remaining_s` y `first_live_bar`, además de `limits_s`.

Si el autoarranque se niega a operar, el payload añade `startup_block` con
`code` y `message`, y la razón `startup_blocked`. Los códigos son
`config_invalid`, `equity_mismatch`, `promotion_blocked` y
`auto_start_failed`. El watchdog trata estos casos como una parada deliberada:
avisa una vez y **no reinicia** el proceso.

## Motor

| Método | Ruta | Efecto |
|---|---|---|
| POST | `/bot/start` | arranca el motor y el replay del feed |
| POST | `/bot/pause` | deja de evaluar, mantiene posición y estado |
| POST | `/bot/stop` | detiene el motor |
| POST | `/emergency` | parada de emergencia persistente |
| DELETE | `/emergency` | desactiva la emergencia |

`POST /api/bot/{acción}` con una acción desconocida devuelve `404`.

## Posición y órdenes

| Método | Ruta | Efecto |
|---|---|---|
| GET | `/orders` | órdenes conocidas con su estado y brackets |
| POST | `/position/close` | cierra a mercado con el último precio conocido |
| POST | `/orders/cancel` | cancela las órdenes pendientes |

Cerrar posición durante una emergencia está permitido por diseño: la parada
bloquea entradas, no salidas.

## Configuración

| Método | Ruta | Efecto |
|---|---|---|
| GET | `/config` | configuración viva validada |
| PUT | `/config` | aplica un patch parcial; `422` si es inválido |
| POST | `/config/reset` | vuelve a los defaults |
| GET | `/strategy/schema` | lista de estrategias + esquema de parámetros del plugin |

`PUT /config` acepta `{"patch": {"risk": {"max_trades_per_day": 4}}}`. Cambiar
`strategy.id` reconstruye el plugin en caliente; unos parámetros inválidos para
ese plugin devuelven `422` y el motor sigue con la estrategia anterior. Un cambio
de instrumentos reconstruye el feed y reinicia el replay para que el símbolo
nuevo tenga datos; el histórico de velas en memoria se descarta.

## Historial

| Método | Ruta | Parámetros |
|---|---|---|
| GET | `/trades` | `limit`, `offset`, `mode`, `side`, `start`, `end` |
| GET | `/trades/export.csv` | los mismos filtros que `/trades` |
| GET | `/events` | `limit`, `level` |
| GET | `/stats` | — |
| GET | `/stats/reset/preview` | — |
| POST | `/stats/reset` | `{include_backtests: bool}` |

`/stats` devuelve `closed`, `by_hour`, `by_weekday`, `by_month`, `by_side`,
`by_day`, `equity` y `equity_marks`. `equity` son los cierres auditados;
`equity_marks` son marcas intradía y viajan como serie aparte, sin sumarse a la
curva. Los desgloses usan la zona horaria de la sesión, y `closed` incluye
`r_median` y `r_distribution` con buckets fijos de R.

## Datos y backtesting

| Método | Ruta | Efecto |
|---|---|---|
| GET | `/datasets` | CSV disponibles en el directorio de datos |
| POST | `/data/validate` | valida alineación, huecos y símbolos; rechaza el tramo del holdout |
| POST | `/backtest/run` | ejecuta un backtest, guarda resultado y registra experimento; `stress` comparte un solo permiso de holdout |
| GET | `/backtest/runs` | listado con cursor (`has_more`, `next_cursor`) |
| GET | `/experiments` | ledger de experimentos + resumen por veredicto |
| GET | `/funnel` | embudo de evaluación: etapas, tasa de supervivencia y desglose |

`POST /backtest/run` devuelve `run_id`, `metrics`, `trades`, `dataset_id`,
`verdict`, `validation` (informe completo de puertas) y `experiment_id`.

Por defecto (`"stress": true`) re-ejecuta el backtest dos veces más para medir
G8 (costes ×2) y G2 (determinismo). Con `"save": true` guarda el resultado.

Si el tramo solicitado solapa el holdout, hace falta `EZUR_HOLDOUT_UNSEAL=1`,
un pre-registro válido y un sello reproducible. La corrida abre un único permiso
y lo consume al terminar; la segunda corrida devuelve `409` con `code`
`HO-005`. La respuesta incluye `holdout` con la atestación y
`diagnostics.holdout`. Comparar estrategias sobre el holdout se rechaza siempre
con `HO-009`, y `/data/validate` no devuelve el tramo sellado.

## Gráfico

| Método | Ruta | Parámetros |
|---|---|---|
| GET | `/chart/history` | `tf` en `1m,5m,15m,30m`, `limit` |

## Tiempo real

`WS /api/ws`

- Al conectar envía un `{"type": "snapshot", ...}` inmediato.
- Después reenvía cada snapshot emitido por el motor.
- Una cola por cliente: un cliente lento no bloquea al motor ni a los demás.

## Alertas

`GET /api/alerts` — estado del notificador fuera de banda.

```json
{"enabled": true, "channel": "dual", "min_level": "warn",
 "local_configured": true, "url_configured": true,
 "dedupe_window_s": 60.0, "queued": 1, "sent": 1, "failed": 0,
 "local_sent": 1, "local_failed": 0, "webhook_sent": 1,
 "webhook_failed": 0, "dropped": 0, "deduped": 0, "filtered": 12}
```

Apagado devuelve `{"enabled": false, "reason": "alertas desactivadas",
"config_enabled": false}`: apagado no es un error, pero el motivo es explícito.
Con alertas activas el archivo local siempre recibe la alerta; si hay webhook,
se entrega además a ese destino. `sent` cuenta la alerta si llegó al menos a un
canal y `failed` si al menos uno falló; ambos pueden subir en una entrega
parcial, y `local_failed`/`webhook_failed` dicen cuál falló. Las transiciones
`system` y `feed` no pasan por la ventana de duplicados: un mismo texto tras una
recuperación vuelve a entregarse.

## Errores

| Código | Cuándo |
|---|---|
| `404` | acción de motor o estrategia inexistente |
| `409` | arranque rechazado (emergencia activa, LIVE sin adaptador) o holdout sellado/consumido |
| `422` | payload o configuración inválida |

## Laboratorio

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/datasets` | CSV disponibles (`data/` o `EZUR_DATA_DIR`) |
| GET | `/api/backtest/strategies` | plugins con versión y parámetros por defecto |
| POST | `/api/backtest/run` | una corrida; `stress` mide G8 y G2 con dos corridas extra |
| POST | `/api/backtest/compare` | mismo dataset, N estrategias, un veredicto por fila; nunca sobre el holdout |
| GET | `/api/backtest/runs` | últimas corridas guardadas (resumen, no el payload entero) |
| POST | `/api/alerts/test` | entrega una alerta y responde `sent` o el motivo |

`run_id` identifica **la ejecución** (uuid), `dataset_id` es el hash del CSV y
`config_hash` el de los settings efectivos. `run_group` agrupa comparaciones.
