# Operación

Procedimientos para quien opera la terminal. El motor y la cuenta son locales;
las alertas pueden salir a un webhook o a un dead-man externo.

## Arrancar

```powershell
python run.py                                        # perfil por defecto
$env:EZUR_PROFILE_DIR="profiles/demo"; python run.py     # perfil de ejemplo
```

Queda en `http://127.0.0.1:8765`. Con el `auto_start` por defecto (`true` en
`config.json`) el motor ya está `running` al abrir: consume el feed y evalúa la
estrategia sin que nadie pulse nada. Para que espere órdenes explícitas,
`"auto_start": false` en el perfil.

La interfaz tiene dos densidades —**Básico** y **Avanzado**— descritas en
`docs/UI.md`; no cambian el comportamiento del motor, solo cuánto se enseña.

## Los cuatro controles

| Control | Efecto | Estado persistido |
|---|---|---|
| Iniciar | vuelve a evaluar y a consumir el feed (con `auto_start` ya viene dado) | `running` |
| Pausar | deja de evaluar; la posición y la orden pendiente siguen vivas | `paused` |
| Detener | motor detenido; misma idea que pausa, distinto nombre de estado | `stopped` |
| Emergencia | cancela órdenes pendientes y bloquea entradas nuevas | `paused` + `emergency` |

La emergencia **no** cierra una posición abierta: eso lo decide el operador con
«Cerrar posición». Bloquear la salida junto con la entrada es cómo se pierde
dinero por no poder salir.

## Rutina diaria

1. `GET /api/health` y mirar la barra superior: sesión, calidad del dato, modo.
2. Si la calidad dice `degraded` o `stale`, revisar el feed antes de operar. La
   frescura se mide entre ticks, no contra el reloj: un replay de ayer no es
   «viejo», un feed parado sí.
3. Iniciar y leer el panel de estrategia: fases, métricas y motivo de bloqueo.
4. Al cerrar: Detener. Las posiciones abiertas se cierran solas a la hora
   configurada si `close_at_session_end` está activo.

## Puerta paper (no es la promoción)

La promoción G5 decide si una estrategia puede arrancar a riesgo completo. La
puerta paper responde otra pregunta: si la muestra ya alcanza para juzgar el
paper. Se lee sin arrancar el servidor y sin tocar la base:

```pwsh
python -m server.paper --profile profiles/okx
python -m server.paper --profile profiles/okx --gate
python -m server.paper --profile profiles/okx --json
```

La puerta exige **100 operaciones cerradas o 12 semanas**, factor de beneficio
> 1,10, esperanza > 0,05 R, drawdown máximo ≤ 2,5 % y peor día ≥ -1 %. Si a las
12 semanas hay menos de 100 operaciones, el estado es `muestra_insuficiente`:
no se aprueba por haber esperado. `--gate` sale con código 1 mientras el estado
no sea `pasa`, para poder usarlo en una tarea programada. No cambia el riesgo ni
autoriza LIVE.

El informe añade la posición viva (nocional y veces el capital), el coste medio
y máximo en R, los puntos básicos por lado y la puerta. El límite de coste sale
de `risk.max_cost_r` del perfil; si se supera, la línea lo marca como
`SUPERADO`. El `--json` publica los mismos datos en `paper_gate`, `costs` y
`open_position`.

## Replay en bucle

Con `feed.loop_sessions: true` (el perfil demo lo trae activo) el replay vuelve a
empezar la sesión al terminarla: se reconstruyen las velas y el historial sigue
acumulando. Por eso el demo muestra operaciones repetidas con la misma hora —
son pasadas distintas de la misma sesión sintética, no duplicados. Con
`loop_sessions: false` el motor termina en `stopped` y el operador decide cuándo
volver a empezar.

## Diagnóstico

```powershell
python -m server.diagnostics --profile profiles/demo             # solo lectura; usa su terminal.db
python -m server.funnel                                        # embudo de evaluación
python -m server.experiments                                     # ledger de experimentos
curl http://127.0.0.1:8765/api/stats                              # estadísticas vivas
```

| Síntoma | Dónde mirar |
|---|---|
| No entra en ninguna operación | panel de riesgo: `block_reason` y `block_count` |
| El gráfico está vacío tras cambiar instrumentos | el feed se reconstruye y el replay reinicia; esperar unos segundos |
| `quality: stale` | el feed dejó de emitir; revisar proveedor o CSV |
| Consola llena de un solo mensaje | los rechazos repetidos se agrupan cada 120 s a propósito |
| El veredicto no cambia | es correcto: la estrategia no tiene edge |

## Reset operativo

```powershell
python -m server.reset --dry-run     # qué se borraría
python -m server.reset --yes         # archiva y limpia
```

Archiva la base de datos en `backups/` antes de tocar nada y deja `trades`,
`events`, `equity` y `kv` vacíos. Los backtests se conservan salvo que se pida
lo contrario (`POST /api/stats/reset` con `include_backtests: true`).

## Cambiar de estrategia en caliente

```powershell
curl -X PUT http://127.0.0.1:8765/api/config -H "Content-Type: application/json" `
  -d '{"patch": {"strategy": {"id": "donchian", "params": {"channel": 20}}}}'
```

El plugin se reconstruye, el feed se rehace y el replay reinicia desde el
principio de la sesión. Unos parámetros inválidos devuelven `422` y el motor
sigue con la estrategia anterior: nunca se queda a medias.

## Copias de seguridad

| Qué | Dónde | Frecuencia |
|---|---|---|
| Base de datos | `profiles/<perfil>/terminal.db` | diaria |
| Configuración | `profiles/<perfil>/config.json` | al cambiarla |
| Ledger de experimentos | `reports/experiments.jsonl` | nunca se borra |
| Reportes de simulación | `reports/backtest/` | por corrida |

El ledger es append-only: es la única prueba de qué se probó y con qué veredicto.
Perderlo convierte el historial de investigación en opiniones.

## Mercado real (OKX, solo datos)

Perfil `profiles/okx`: velas de 1 minuto de BTC-USDT desde la API pública de OKX.
No hay claves, no hay broker: es **paper** con precios reales.

```pwsh
$env:EZUR_PROFILE_DIR = "profiles/okx"
python run.py
```

Qué hace el feed:

| Paso | Comportamiento |
|---|---|
| Backfill | Pide 240 velas de 1m (4 h) para que la estrategia tenga warmup real |
| Poll | Cada `feed.poll_interval_s` (5 s) pide las últimas velas y solo emite las nuevas |
| Alineado | Solo emite un tick cuando **todos** los instrumentos tienen esa vela |
| Fallo | Cuenta `failures`, guarda `last_error` y reintenta con espera creciente; la calidad pasa a `stale` |
| Bloqueo | Ninguno: el `GET` corre en un hilo (`asyncio.to_thread`), el websocket sigue publicando |

### Readiness: la primera vela viva manda

El backfill sirve para calentar indicadores, pero no demuestra que el feed esté
entregando datos. `/api/ready` exige una vela posterior al arranque marcada como
viva por el adaptador:

- Durante los primeros **120 s** devuelve `503` con `waiting_first_bar` y
  `startup.in_grace=true`. El watchdog no lo cuenta como caída.
- Pasada la gracia sin ninguna vela viva devuelve `503` con `feed_no_data` y un
  `message` que dice cuánto se esperó. El watchdog empieza a contar fallos y
  reinicia tras tres comprobaciones, como con un feed viejo.
- Con la primera vela viva, la comprobación vuelve al límite normal de frescura
  (`feed_stale` si la última vela supera 30 min).

Así un reinicio no se declara operativo solo porque el backfill trajo historia
reciente; hace falta que el sondeo haya entregado al menos una vela nueva.

Por qué OKX y no Binance: Binance devuelve **451** y Bybit **403** por región
desde esta máquina; OKX responde sin clave. El adaptador es genérico: cualquier
venue con velas REST entra por `server/market/` sin tocar el motor.

Límites reales a tener en cuenta: OKX permite 20 peticiones/2 s por IP para
endpoints públicos; con 2 instrumentos cada 5 s se usa el 4 %. No subir
`poll_interval_s` por debajo de 2 s sin mirar la cuota.

**Lo que este perfil no demuestra:** que la estrategia gane. La referencia es un
cruce de medias sin validar y en 1m los costes se comen el movimiento. Es un
banco de pruebas con precios de verdad, no una recomendación.

## Alertas fuera de banda

Si el bot corre de noche o en otra ventana, la pantalla no avisa. El notifier
escribe el archivo local y, si hay webhook, entrega además por ese canal; ninguno
bloquea el motor:

- **Archivo local, siempre**: cada alerta se agrega a `data/alerts.jsonl` como
  una línea JSON y, en Windows, aparece un aviso flotante del sistema. No usa
  servicios externos ni credenciales y no depende de que el webhook responda.
- **Webhook adicional, si hay URL**: un POST con el mismo JSON a la URL
  configurada. Un fallo del webhook no borra ni impide la línea local.

`alerts.channel` solo decide si se añade el webhook: `auto` y `webhook` lo usan
cuando hay URL; `file` lo suprime aunque haya una URL configurada. El archivo se
cambia con `alerts.file_path` y el aviso de Windows con `alerts.desktop_toast`.
El watchdog lee el mismo bloque `alerts` del perfil y resuelve `file_path`
relativo a la raíz del proyecto: una tarea programada no escribe las alertas en
otra carpeta.

Cada evento de nivel `warn` o `error` se entrega según `min_level` (parada de
emergencia, límite de pérdida, rechazo repetido, caída de entrega). Además se envían siempre estos avisos operativos, sin depender de `min_level`:

- **Apertura y cierre de posición**, con símbolo, lado, unidades, precio, stop,
  objetivo, motivo de salida y P&L neto.
- **Resumen diario**, al cambiar de sesión (00:00 UTC en el perfil `okx`), con
  operaciones cerradas, ganadoras, perdedoras, P&L, equity, posición abierta y
  el siguiente paso.
- **Transiciones del feed** (`category="feed"`): `degraded` y `stale` avisan una
  vez por cambio, y la vuelta a `ok` avisa de la recuperación **solo si antes se
  avisó del problema**. Una línea base degradada al arrancar no genera un aviso
  falso de recuperación. No se repite el mismo estado en cada vuelta del
  watchdog.
- **Rechazo por datos viejos en el backfill**: una vela anterior al arranque
  sigue bloqueando y contando la señal, pero se registra como `info` y no se
  envía al canal de alertas. Un `stale_data` con una vela posterior al arranque
  sí avisa como `warn`.
- **Watchdog del proceso** (`category="system"`): primer fallo de `/api/ready`,
  reinicio, recuperación, fallo tras el reinicio y posible crash loop. El
  watchdog usa el mismo canal local; si las alertas están apagadas, solo queda
  `data/watchdog.log`.
- **Paradas de arranque** (`category="system"`): si el motor no arranca por
  configuración inválida, equity descuadrada, promoción bloqueada o fallo de
  autoarranque, `/api/ready` publica `startup_block` y el watchdog avisa una
  vez con `motor parado sin reiniciar`. No lo relanza: un reinicio no corrige
  ninguna de esas causas. Si el perfil está corrupto, el watchdog usa el
  archivo local `data/alerts.jsonl` como canal de emergencia para que el aviso
  no dependa de la configuración rota.

Las aperturas/cierres y el resumen diario se apagan por separado con
`alerts.position_events=false` y `alerts.daily_summary=false`. El resumen se
marca en la base por sesión, así que un reinicio no lo repite. Un backfill que
cruza la medianoche puede entregar velas fuera de orden; el resumen solo sale
cuando la sesión anterior ya cerró, así que un reinicio no adelanta el de la
sesión en curso.

```pwsh
# Canal local: no necesita URL ni cuenta
$env:EZUR_PROFILE_DIR = "profiles/okx"
python run.py

# Webhook adicional: el archivo local sigue recibiendo con channel="auto"
$env:EZUR_ALERT_WEBHOOK_URL = "https://hooks.example.com/term"
```

Reglas que aplica el notificador:

| Regla | Comportamiento |
|---|---|
| Canal | El archivo local siempre; `auto`/`webhook` añaden webhook si hay URL; `file` lo suprime |
| Archivo local | `data/alerts.jsonl`; una línea JSON por alerta, rotada a `.1` al llegar a 2 MB |
| Aviso Windows | Un globo del sistema por alerta con `desktop_toast=true`; si el sistema lo bloquea, la alerta igual queda en el archivo |
| Nivel mínimo | `warn` por defecto; `error` para recibir solo lo grave. Las aperturas/cierres y el resumen diario son explícitos y no se filtran |
| Posiciones | `position_events=true` por defecto: un aviso al abrir y otro al cerrar |
| Resumen diario | `daily_summary=true` por defecto: una vez por sesión, al pasar a la siguiente |
| Duplicados | El mismo mensaje se envía una vez cada 60 s; `system`/`feed` están exentos para no perder transiciones |
| Cola | 256 alertas; si se llena, se descartan y se cuentan |
| Fallos | 3 intentos con espera creciente; una entrega parcial suma `failed` y el contador del canal que falló, y deja un evento en la consola |
| Bloqueo | Nunca: el envío ocurre en un hilo aparte |

Comprobar que funciona sin esperar a un desastre:

```pwsh
curl -s http://127.0.0.1:8765/api/alerts
curl -s -X POST http://127.0.0.1:8765/api/alerts/test
Get-Content data/alerts.jsonl -Tail 3
```

`/api/alerts` debe decir `enabled:true`, `channel:"file"` o `"dual"` y el archivo debe
terminar con la alerta de prueba (`category:"test"`). En Windows también
aparece el globo; si no aparece, revisa Asistencia de concentración, pero la
línea del archivo es la prueba de que la entrega ocurrió.

### Dead-man externo

El notifier avisa cuando ocurre un evento. El dead-man avisa cuando **no ocurre
nada**: si el equipo, la red o el propio watchdog se caen, dejan de llegar
pings y el servicio externo alerta. No es un uptime check que entre desde
fuera; es el watchdog quien hace un `GET` saliente, sin abrir puertos.

El latido se configura en el bloque `alerts` del perfil que opera:

```json
"alerts": {
  "deadman_url": "https://hc-ping.com/<uuid-del-check>",
  "deadman_interval_s": 60
}
```

- `deadman_url` es la URL única del check. Vacía o ausente significa apagado:
  no se hace ninguna petición.
- `deadman_interval_s` admite de 5 s a 24 h; 60 s es el valor recomendado.
  El servicio externo debe tener un periodo de 1 minuto y una gracia mayor que
  los 5 minutos del keepalive del watchdog; 10 minutos evita falsos positivos
  mientras el keepalive relanza al vigilante.
- Es independiente de `alerts.enabled` y del webhook: se puede tener solo el
  dead-man, sin alertas locales.
- En una prueba manual se puede usar `EZUR_DEADMAN_URL` y
  `EZUR_DEADMAN_INTERVAL_S`, que tienen prioridad sobre el perfil. Para el
  arranque automático conviene dejar la URL en el perfil: las tareas de SYSTEM
  no heredan las variables de la sesión del usuario.
- Cambiar estos valores exige reiniciar el watchdog; los lee una sola vez al
  arrancar.

El envío es un `GET`; cualquier respuesta `2xx` cuenta como entregado. Los
fallos no se reintentan en bucle (el siguiente latido es el reintento) y no
bloquean el watchdog. El primer fallo y la recuperación quedan en
`data/watchdog.log`; la URL completa nunca se registra. Healthchecks.io es una
opción gratuita y directa, pero sirve cualquier endpoint dead-man que acepte
`GET` y alerte por silencio.

## Racha de pérdidas: pausa o parada

`no_trade_after_consecutive_losses` (N) bloquea nuevas entradas al llegar a N
pérdidas seguidas. Qué pasa después lo decide `loss_streak_cooldown_min`:

| Valor | Comportamiento |
|---|---|
| `0` | el bloqueo dura hasta la próxima sesión (00:00 UTC del perfil) |
| `> 0` | el bloqueo se levanta solo pasados esos minutos desde la última salida; cada pérdida nueva reinicia la pausa |

El perfil `okx` usa `N=3` y 45 minutos: la serie de anoche acumuló 6 stops
seguidos y con `0` el bot habría pasado el resto del día mirando la pared. La
frase de la interfaz sale del mismo dato: si la pausa existe, dice cuántos
minutos; si no, dice que dura hasta la próxima sesión.

## Configurar alertas desde la interfaz

Configuración → avanzado → **Alertas externas**: activar, URL opcional y nivel
mínimo. Con la URL vacía se usa solo el archivo local; al escribir una URL se
entrega también por webhook, sin dejar de escribir el archivo. Al guardar, el
servidor reconstruye el notifier en caliente: no hace falta reiniciar. El botón
**Enviar alerta de prueba** entrega una alerta de verdad e informa si llegó a
algún canal o si la entrega fue parcial; un «encolada» no es una prueba.

La URL también se puede fijar con `EZUR_ALERT_WEBHOOK_URL`, que tiene prioridad
sobre el archivo. Sin URL no hay nada que configurar: el perfil `okx` ya deja
las alertas activas en el canal local.

El dead-man no se edita desde esa tarjeta: va en `alerts.deadman_url` del
perfil, porque lo envía el watchdog y no el servidor web.

## Variables de entorno

El prefijo es `EZUR_`. Los nombres antiguos `TERMINAL_*` siguen funcionando para
no romper scripts anteriores; si ambos están definidos, gana `EZUR_*`.

| Variable | Para qué |
|---|---|
| `EZUR_PROFILE_DIR` | Carpeta con `config.json` y `terminal.db` (perfil) |
| `EZUR_CONFIG_PATH` / `EZUR_DB_PATH` | Rutas sueltas, si no se usa perfil |
| `EZUR_HOST` / `EZUR_PORT` | Dónde escucha `run.py` (por defecto `127.0.0.1:8765`) |
| `EZUR_OPEN` | `1` abre el navegador al arrancar |
| `EZUR_EXPERIMENT_LEDGER` | Ruta del ledger JSONL de experimentos |
| `EZUR_ALERT_WEBHOOK_URL` | Webhook de alertas; definirlo ya las activa |
| `EZUR_DEADMAN_URL` / `EZUR_DEADMAN_INTERVAL_S` | URL y periodo del latido dead-man; prevalecen sobre el perfil |

## Lo que no hace

- No envía órdenes a un broker: no hay adaptador y LIVE está bloqueado por diseño.
- No promete rentabilidad. La puerta G5 rechaza todo lo que no tenga expectativa
  positiva, y hoy rechaza las tres estrategias incluidas.
- No autoajusta parámetros: cualquier cambio es explícito y queda registrado.
