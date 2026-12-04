# H12 — Hyperliquid L4: acceso, tamaño, cobertura y muestra mínima

**Fecha:** 2026-11-29
**Estado:** verificación de datos y propuesta. **No se compró nada, no se usó
L2 ni se calculó P&L.**
**Objeto:** comprobar si el L4 gratuito de Hyperliquid y sus liquidaciones
sirven para calibrar el modelo de fills de H12, y proponer la muestra mínima.

---

## 0. Veredicto corto

- **Acceso:** sí. El release L4 de Zenodo (DOI `10.5281/zenodo.18184441`) es
  abierto, CC BY 4.0, sin API key, con HTTP 200 y descarga por rangos (206).
- **Tamaño:** **195,32 GB** en 15 ficheros. El núcleo L4 de BTC+ETH (órdenes
  aceptadas + book diffs) son **80,94 GB**; el resto son rechazos, SOL y trades.
- **Cobertura:** órdenes y book diffs de **diciembre 2025**, 744 ficheros
  horarios por archivo, **sin huecos**, BTC/ETH/SOL. Trades de octubre 2025 a
  enero 2026 con algunos huecos; diciembre está completo.
- **Liquidaciones:** **no hay stream explícito**. Se identifican por
  `tifId=5` (`LiquidationMarket`) y `statusId=16` (`liquidatedCanceled`) en las
  órdenes, y se unen a los trades por `oid`. En la primera hora de BTC hay
  **2.081 registros `tifId=5`**, con **621 en el minuto 4**.
- **Problema duro:** el L4 de Zenodo son **diffs puros, sin snapshot inicial**.
  No permite validar la cola absoluta de un modelo de fills desde cero. La
  muestra mínima debe separar un pre-test barato (mecánica, cola acotada) de
  una validación limpia con un nodo propio.

## 1. Acceso verificado

### 1.1 Zenodo (L4 gratuito)

- Registro: `https://zenodo.org/api/records/18184441`.
- Licencia CC BY 4.0; `access_right: open`; 15 ficheros.
- `curl` devuelve 200 y `content-length` correcto; las peticiones `Range`
  devuelven 206 y permiten leer cabeceras y primeras líneas sin bajar 50 GB.
- Descargados y verificados: `README.md`, `SCHEMA.md`, `read_data.py`,
  `mapdir.tar.xz`, la primera hora de BTC (`btc_00.data.gz`, 7.882.598
  registros, gzip íntegro) y los primeros 4 MB del tar de book diffs.
- El lector oficial `read_data.py` decodifica el binario de 54 bytes; el
  registro de la primera hora se parsea sin errores.

### 1.2 S3 oficial de Hyperliquid

- `s3://hyperliquid-archive` contiene **solo L2** (`market_data/.../l2Book`) y
  `asset_ctxs`; **no hay L4 ni liquidaciones**.
- `s3://hl-mainnet-node-data` contiene `node_fills_by_block`, `node_fills`,
  `node_trades`, `replica_cmds`, `explorer_blocks` y `misc_events_by_block`;
  **no contiene raw book diffs ni order statuses**.
- Ambos buckets son **requester-pays**. Sin credenciales AWS, la petición
  anónima devuelve **403**: `Anonymous users cannot invoke requests against
  Requester Pays buckets. Please authenticate.`
- En esta máquina no hay AWS CLI ni credenciales, así que **no se listó ni se
  descargó nada del S3 oficial**. Los tamaños de fills que se citan abajo son
  el inventario publicado por Dwellir, no una medición propia.

### 1.3 Alternativas

- **Dwellir** tiene `node_raw_book_diffs_by_block` y
  `node_order_statuses_by_block` desde 2026-01-22, más snapshots desde
  2026-04-14, pero es un archivo **de pago** y no se usó.
- **Hydromancer Reservoir** es requester-pays y ofrece fills y L2, no L4.
- **API de Hyperliquid**: solo da libros actuales y fills por wallet (máximo
  10.000 recientes). No es una fuente histórica L4.

## 2. Tamaño

| Fichero | GB |
|---|---:|
| `btc_orders_202512.tar.xz` (órdenes aceptadas BTC) | 19,27 |
| `eth_orders_202512.tar.xz` (órdenes aceptadas ETH) | 12,12 |
| `book_diffs_202512.tar` (diffs BTC/ETH/SOL) | 49,56 |
| `btc_rejected_202512.tar.xz` | 46,04 |
| `eth_rejected_202512.tar.xz` | 24,09 |
| `sol_orders_202512.tar.xz` | 6,27 |
| `sol_rejected_202512.tar.xz` | 8,53 |
| `trades_2025_10.tar` | 10,05 |
| `trades_2025_11.tar` | 8,85 |
| `trades_2025_12.tar` | 6,69 |
| `trades_2026_01.tar` | 3,85 |
| `mapdir.tar.xz` + docs | 0,01 |
| **Total** | **195,32** |

Tamaños por hora verificados en el tar:

- BTC órdenes: **71,7 MB** comprimidos por hora.
- ETH órdenes: **47,2 MB** por hora.
- Book diffs: **76,1 MB** el primer fichero; **94,7 MB** el segundo.
- Trades: **19,4 MB** la primera hora.

No hace falta descargar los 195 GB: para el modelo de fills bastan las órdenes
aceptadas y los book diffs de BTC/ETH (80,94 GB), y de ahí solo las ventanas.

## 3. Cobertura

| Stream | Cobertura | Huecos |
|---|---|---|
| Order statuses | 2025-12-01/2025-12-31, BTC/ETH/SOL, 744 ficheros/horarios por archivo | Ninguno |
| Book diffs | 2025-12-01/2025-12-31, BTC/ETH/SOL, 744 ficheros/horarios | Ninguno |
| Trades | 2025-10-01/2026-01-31, 250+ perpetuos | Oct 2 h, Nov 10 h, Dic 0, Ene 1 |

Consecuencia: **el 10-oct-2025 no tiene L4** en este release; solo trades. El
L4 disponible es diciembre 2025. El piloto debe abandonar la idea de
reconstruir el 10-oct con L4 y elegir una cascada de diciembre.

## 4. Liquidaciones

### 4.1 Qué hay y qué no

- No hay un fichero `liquidations`. El release no incluye el stream de fills.
- Las órdenes de liquidación sí están marcadas:
  - `tifId = 5` → `LiquidationMarket` (orden de mercado del motor de
    liquidación).
  - `statusId = 16` → `liquidatedCanceled` (orden cancelada por liquidación).
- El fill explícito de una liquidación solo está en el formato de fill de la
  API: campo `liquidation` con `liquidatedUser`, `markPx` y `method`
  (`market`/`backstop`). Ese formato es el de `node_fills_by_block`.
- Para el release gratuito, la vía es: localizar `tifId=5` por `oid`, unir con
  `trades.side_info[].oid` y obtener precio/tamaño ejecutados.

### 4.2 Verificación en la primera hora de BTC

Fichero `20251201/btc_00.data.gz`:

- 7.882.598 registros, de 2025-11-30 23:59:59.867 a 2025-12-01 00:59:59.775.
- **2.081 registros con `tifId=5`**; 0 con `statusId=16`.
- Reparto por minuto: **621 en el minuto 4**, 159 en el 33, 139 en el 6, 125
  en el 8, 106 en el 32, 50 en el 51.
- Es decir: la primera hora ya contiene un clúster de liquidación claro y un
  segundo pulso independiente a 47 minutos (00:04 y 00:51), suficiente para
  empezar a seleccionar eventos sin escanear todo el mes.

## 5. El problema del snapshot

El release son **diffs**, no un libro inicial:

- En los primeros 4 MB del primer fichero de book diffs hay 124.201 `new`,
  124.516 `remove` y 4.482 `update`: es un diff, no un snapshot.
- Los registros de book diff **no tienen timestamp**: solo `user`, `oid`,
  `coin`, `side`, `px` y `raw_book_diff`. El tiempo hay que recuperarlo
  cruzando `oid` con órdenes y trades.
- El primer fichero del tar es `20251201/ex22.gz` y el segundo `ex4.gz`: el
  tar **no está en orden horario**. Para extraer una hora concreta hace falta
  un índice de cabeceras por rangos (el tar no está comprimido, así que es
  posible sin bajar 50 GB).
- El stream de órdenes empieza con eventos, no con una foto del libro. Un
  `oid` del primer book diff (`254938217710`, BTC) **no aparece** en la hora 0
  de órdenes de BTC, lo que confirma que el primer fichero no es la hora 0.

Sin snapshot, la cola que había delante de una orden al empezar la ventana es
desconocida. Reconstruir desde cero y usar las primeras horas introduce un
sesgo: se subestima la cola y se sobreestima la tasa de fill. El proyecto
`KimSoo7261/hyperliquid_microstructure` reconstruye el mes completo desde los
mismos streams, recupera timestamps y resetea el libro en gaps >5 s, pero no
publica el snapshot inicial; sirve como referencia de implementación, no como
solución al dato que falta.

**Conclusión:** el L4 gratuito sirve para un pre-test de mecánica y para una
cola **acotada**, no para certificar la probabilidad absoluta de fill.

## 6. Muestra mínima P0 — pre-test gratis

**Objetivo:** falsificar la mecánica del modelo (fill/no-fill, parciales,
latencia, markout) con el menor volumen de datos posible. No certifica cola
absoluta.

**Diseño:**

- Símbolos: BTC y ETH.
- Día: 2025-12-01, primeras 6 horas UTC.
- Eventos: 3 clústeres de liquidación con ≥30 min de separación, elegidos por
  `tifId=5` (≥20 registros/min) y notional; el primero es el de 00:04 (621
  registros) y el segundo el de 00:51. Si en 6 horas no hay tres, extender a
  12 horas (coste lineal).
- Controles: 2 ventanas de 40 min sin burst de `tifId=5`, mismo símbolo y
  franja horaria.
- Ventana por evento: −5 a +15 min (20 min); la sonda de fills se cancela a
  60 s, el markout se mide a 1/5/30 min.
- Ficheros: órdenes de las 6 horas (BTC 6×71,7 MB + ETH 6×47,2 MB ≈ 713 MB),
  book diffs de las 5 ventanas (5×~85 MB ≈ 425 MB) y trades de esas horas
  (5×~19 MB ≈ 97 MB). **Total ≈ 1,2 GB comprimidos**, extraídos por rango del
  tar y por streaming del `.tar.xz`.
- Sin snapshot: la cola se calcula desde el primer `new` de cada orden y se
  publica una banda con 0 %, 50 % y 100 % de la cola visible previa. No se
  reporta una probabilidad puntual sin esa banda.

**Métricas:** tasa de fill por offset (0/2,5/5/10 pb), tiempo hasta fill,
parciales, notional llenado, error de precio mediano/p95, markout 1/5/30 min,
sensibilidad a latencia ×2 y cola ×2.

**Regla de decisión:** si el modelo no clasifica fills ni markouts dentro de
las tolerancias del charter (§4.3: tasa ≤10 pp, precio mediano ≤1 tick, p95
≤2 ticks, tamaño ≤20 %, cero sobrefills) ni con la cola acotada, **parar**.
No tiene sentido gastar infraestructura en P1.

## 7. Muestra limpia P1 — nodo propio, 0 coste de datos

**Objetivo:** validar la cola absoluta y la liquidación real. Es la única vía
sin comprar datos que resuelve el snapshot.

- Ejecutar un nodo no validador de Hyperliquid con
  `--write-fills --write-order-statuses --write-raw-book-diffs` durante
  **24-48 h** (mínimo 24 h; 48 h si no salen 3 clústeres).
- Capturar un **snapshot L4** al inicio desde el estado ABCI y aplicar los
  diffs posteriores.
- Universo: BTC y ETH; 3 clústeres de liquidación + 2 controles, misma
  geometría que P0.
- Los fills del nodo traen `liquidation.liquidatedUser`, `markPx` y `method`;
  esa es la etiqueta de liquidación sin ambigüedad.
- Coste: infraestructura y ancho de banda, **no compra de datos**. El nodo
  escribe del orden de 70-100 GB/día de logs (estimación a partir del
  inventario de Dwellir: 18,56 TB de order statuses en ~250 días ≈ 74 GB/día,
  más book diffs y fills); filtrado a BTC/ETH y comprimido, el piloto cabe en
  ~20-30 GB (estimación). Disco temporal ~200 GB.

**Regla de decisión:** si P1 calibra el modelo (mismas tolerancias), el modelo
se puede usar en un pre-registro con plan de calibración. Si no, se declara no
calibrado y H12 no se pre-registra.

## 8. Límites de esta verificación

- No se descargó el release completo; se verificaron acceso, tamaños, formato
  y una hora completa de BTC.
- El S3 oficial no se pudo listar: requiere AWS y es requester-pays. Los
  tamaños de `node_fills_by_block` (~294,58 GB y ~26 GB/mes hasta 2026-09-28)
  son inventario de terceros, no medición propia.
- El release L4 no tiene snapshot ni fill de liquidación explícito; P0 lo
  acota, P1 lo resuelve.
- No se toca el holdout 2026-12-01/2027-05-31, no se usa L2 y no se calcula
  P&L.

## 9. Referencias

- Zenodo: `https://zenodo.org/records/18184441` (CC BY 4.0).
- Esquema de nodo: `https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/nodes/l1-data-schemas`.
- Histórico oficial: `https://hyperliquid.gitbook.io/hyperliquid-docs/historical-data`.
- Fills con liquidación: `https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions`.
- Reconstrucción de referencia: `https://github.com/KimSoo7261/hyperliquid_microstructure`.
