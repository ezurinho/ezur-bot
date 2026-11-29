# Charter de auditoría de datos — H12 (v2.0)

**Versión:** 2.0
**Fecha:** 2026-11-29
**Estado:** **CONGELADO.** Sustituye al charter v1.0
(`docs/AUDIT-H12-DATOS.md`), que no se edita y queda como versión histórica.
**Familia:** H12 — liquidez pasiva en cascadas de liquidación forzada.
**Ensayo:** ninguno. Este documento no asigna número de ensayo ni modifica
`docs/TRIALS.md`.
**Holdout:** 2026-12-01/2027-05-31, sellado. Este charter no lo usa, no lo mira
y no lo descarga.
**Pre-flight:** 2026-11-29, sobre los 30 días ya existentes. Hashes en §10.

**Decisiones congeladas en esta versión:**

| Decisión | v2.0 |
|---|---|
| Venue | **Binance USDⓈ-M perpetual (linear)** |
| Símbolos | `BTCUSDT` y `ETHUSDT` |
| Ventana | **2025-11-01/2026-10-31 UTC**, 12 meses continuos |
| Presupuesto | **≤500 EUR de datos** y ≤40 h de trabajo |
| Frecuencia | **G4-F** a 10 M: ≥50 clusters brutos y ≥30 efectivos |
| Economía | **G6-E** a 25 M: ≥10 eventos y ≥20 fills conservadores |
| Pase parcial | **No existe** GO CONDICIONAL; solo GO o NO GO |
| Evento de 25 M | Observación **no confirmada**; no se usa como ancla |

---

## 0. Qué decide este charter, y qué no

Decide **si los datos disponibles permiten medir H12 sin inventar el libro, las
liquidaciones ni los fills**. No decide si H12 gana.

No es un pre-registro. No contiene reglas de entrada/salida de una estrategia,
no calcula P&L, PF, DSR ni PBO, no ejecuta paper ni live y no pone capital.

Un veredicto **GO** solo autoriza a escribir un pre-registro separado. Ese
pre-registro, si se escribe, congelará la estrategia, la ventana de evaluación,
las puertas y el número de ensayo. Nada de eso se hace aquí.

**Este documento no inicia ninguna descarga.** La ejecución del audit requiere
una autorización separada y empieza por el checkpoint barato de liquidaciones
(§2.4 y §8).

---

## 1. Hipótesis y por qué existe la v2.0

Las cascadas de liquidación forzada generan un flujo agresor grande y poco
elástico. Una orden límite pasiva, colocada en el lado contrario a ese flujo
antes o durante la cascada, puede llenarse a un precio mejor que el mid
posterior y capturar parte del impacto y de la reversión. El pagador es el
liquidado y el motor de liquidación; el edge no es predecir la cascada, es
proveer liquidez.

El audit comprueba cuatro precondiciones:

1. Las liquidaciones se pueden identificar con timestamp, lado, precio y tamaño.
2. El libro L2 se puede reconstruir en la ventana del evento.
3. Un modelo de fills conservador produce fills verificables, no imaginarios.
4. Hay suficientes episodios independientes, capacidad y régimen para que un
   pre-registro futuro no repita H2/H8.

El v1.0 contaba los clusters con el suelo de 10 M y, con esa misma muestra,
estimaba capacidad, coste y markout. Eso mezcla dos preguntas:

1. **Frecuencia (10 M):** ¿hay suficientes cascadas independientes para medir?
2. **Economía (25 M):** ¿la cascada grande paga el edge después de costes?

La v2.0 separa las puertas: **G4-F** decide si hay muestra; **G6-E** decide si
la economía de los eventos ≥25 M paga. Ninguna sustituye a la otra y no hay
compensación entre ellas.

### 1.1 Evidencia de 30 días

En la muestra descriptiva de 30 días (`docs/H12-ESTUDIO-REVERSION.md`), con el
trigger del v1.0 y separación de 30 minutos:

| Suelo de 5 min | Minutos-disparo | Clusters |
|---|---:|---:|
| 10 M | 8 | 5 |
| 25 M | 1 | 1 |
| 50 M | 0 | 0 |

Los 5 clusters de 10 M tienen una reversión mediana de **1,1 pb a 1 minuto**,
19,4 pb a 5 min, 58,3 pb a 30 min y 99,99 pb a 60 min; **0/5** llegan a 100 pb
en el horizonte de la sonda. El único evento de 25 M (26,78 M a 5 min) es el
mejor a 60 min (146,7 pb), pero su reversión a 1 min es **−3,3 pb** y a 5 min
19,4 pb.

Eso no demuestra que la economía de 25 M falle: es una sola observación y no es
un backtest. Lo que sí demuestra es que **el conteo de 10 M no informa sobre la
economía de 25 M**. La v2.0 no puede usar los 5 clusters de 10 M como prueba de
que los eventos grandes pagan, ni puede exigir 30 clusters de 25 M para
empezar a mirar.

### 1.2 Pre-flight 2026-11-29

Se ejecutaron tres checks sobre el CSV de 30 días. El detalle está en
`docs/H12-CHECKS-GRATIS.md`.

**Paridad de venue.** Solo Binance cruza el suelo de 10 M:

| Venue | Minutos-disparo | Clusters brutos | Efectivos | 25 M | Máximo 5 min |
|---|---:|---:|---:|---:|---:|
| **Binance** | **8** | **5** | **4** | **1** | **26,78 M** |
| Bybit | 0 | 0 | 0 | 0 | 8,40 M |
| OKX | 0 | 0 | 0 | 0 | 4,43 M |

El venue del v1.0, Bybit, tiene **cero** eventos en la muestra. La v2.0 no
hereda «venue Bybit»: el único venue con eventos es Binance. Binance señal más
Bybit ejecución sería otra hipótesis (H13), con lead-lag y basis propios, y no
se mezcla con este charter.

**25 M ajustado.** El único evento de la muestra es Binance ETH 2026-07-15
12:53 UTC: 26,78 M en bruto. Con los ratios del cross-check (0,807 ETH; 0,855
total; 0,949 ventana) queda en **21,61-25,41 M**:

| Corrección | Factor | Notional ajustado |
|---|---:|---:|
| ETH, ratio diario | 0,807 | **21,61 M** |
| Total del día | 0,855 | 22,90 M |
| Ventana del evento | 0,949 | **25,41 M** |

A 20 M hay 1 evento; a 25 M, 1; a 30 M, 0. No hay otro evento distinto del de
26,78 M entre 20 y 30 M. **Sin confirmación, el conteo de 25 M de la muestra no
es 0: queda indeterminado entre 0 y 1. Solo es 0 si se aplica la corrección
diaria de ETH (0,807 → 21,61 M); con el ratio total o el de la ventana sigue
siendo 1.** Por eso el evento no se usa como ancla de calibración (§9).

**Gates 10/20.** Con 1 evento cada 30 días (12,17/año), P(≥10 eventos)=0,772.
Con 10 eventos y 50 % de fill, P(≥20 fills)=0,563; la mediana es 20 y el
percentil 5 es **15**. La probabilidad conjunta es **0,686** con fill del 50 %,
0,468 con 40 % y 0,173 con 30 %. El gate de 20 fills es la mediana, no un suelo
conservador: un modelo correcto lo falla el 43,7 % de las veces. Se mantiene 20
y se declara el riesgo de falso negativo; no se presenta como una puerta neutra.

**Presupuesto.** CryptoStruct cobra 1 EUR/instrument-day y el crédito incluye
L2, trades y liquidaciones. 250 EUR = 375 días-instrumento; BTC 12 m = 365;
BTC+ETH 12 m = 730 = **500 EUR**. El único evento de 25 M es ETH; BTC-only no
tiene prior de 25 M. El mínimo viable para la v2.0 son **500 EUR**; 250 EUR solo
cubre BTC 12 m o BTC+ETH 6 m, y ambos probablemente fallan.

**Consecuencia:** la v2.0 se congela con Binance primario, 500 EUR para BTC+ETH
12 m y el evento de 25 M como observación no confirmada. No se compra nada
hasta que el audit tenga autorización de ejecución separada.

---

## 2. Alcance, venue, ventana y fuentes

### 2.1 Universo

- **Un venue:** Binance USDⓈ-M perpetual (linear).
- **Dos símbolos:** `BTCUSDT` y `ETHUSDT`.
- **Sin alts, sin spot, sin COIN-M y sin un segundo venue.** Si el mecanismo
  solo existe en alts, es otro audit, con otro presupuesto y otro charter. No se
  añaden símbolos después de ver que faltan eventos.
- **Sin Binance señal + Bybit ejecución.** Esa combinación es H13 y exige un
  estudio de lead-lag y basis; no se mezcla con H12.

### 2.2 Ventana

La ventana congelada es **2025-11-01 00:00 UTC a 2026-10-31 23:59:59 UTC**:
los 12 meses completos anteriores a la congelación, dentro del máximo permitido.

- **Mínimo:** 12 meses continuos.
- **Máximo permitido:** 2023-04-05/2026-10-31.
- **Prohibido:** cualquier dato desde 2026-12-01. El holdout no se usa ni como
  calentamiento ni como control.
- La ventana se fija **antes** de contar eventos de 12 meses. Si el proveedor
  primario no cubre esa ventana completa, el audit se detiene antes de comprar
  o cambia de fuente dentro del presupuesto; **no se acorta la ventana después
  de ver el conteo**.

### 2.3 Fuentes

**Fuente primaria candidata:** CryptoStruct, 1 EUR/instrument-day, con L2,
trades y liquidaciones. El pack de 500 EUR da 750 días-instrumento; se consumen
730 (BTC+ETH × 365) y quedan 20 de reserva.

**Condición bloqueante:** antes de pagar, el source bake-off debe verificar que
CryptoStruct cubre Binance para la ventana completa, con los campos y la
calidad que exige G2. Si no la cubre, el audit se detiene; Tardis Academic
(958 EUR) queda fuera del presupuesto de 500 EUR y no se usa sin una decisión
nueva.

**Contraste:** Tardis.dev para L2/trades/liquidaciones y CoinGlass solo para
agregados. CoinGlass no sirve para cronometrar una cascada: sus agregados de
4 h no tienen la resolución del trigger.

**Source bake-off obligatorio:** comparar al menos dos candidatos en 5 días de
evento sobre esquema, timestamps, huecos de secuencia, recall de liquidaciones y
coste. Se elige **una** fuente primaria; las demás solo contrastan. No se
mezclan timestamps de vendors distintos sin alineación documentada.

La fuente primaria debe tener:

- timestamps de exchange y de recepción;
- números de secuencia en el libro;
- liquidaciones con timestamp, lado, precio y tamaño;
- esquema documentado, checksums y licencia/ToS;
- cobertura verificable por día y símbolo.

### 2.4 Presupuesto y checkpoint barato

- **≤500 EUR de datos.** 730 días-instrumento para BTC+ETH 12 m; 20 de reserva.
- **≤40 horas de trabajo.**
- **Primer checkpoint (etapa A):** solo liquidaciones, 4-6 h.
- **No se compra L2** hasta que la etapa A pase G4-F: ≥50 clusters brutos,
  ≥30 efectivos, ≥10/año, ≥3 trimestres, ≥25 % por dirección y top-5 ≤50 %.
  No hay pase condicional por 30-49 clusters.
- **Stop:** se supera el presupuesto o se compra L2 antes de saber si la etapa A
  pasa G4-F.

---

## 3. Definición congelada de cascada

### 3.1 Términos

- **t0:** primer minuto en que se cruza el trigger.
- **Registro de liquidación:** fila de la fuente con timestamp, símbolo, lado
  (posición liquidada), precio y tamaño/notional.
- **Flujo forzado:** si se liquidan longs, el flujo es de venta; si se liquidan
  shorts, el flujo es de compra.
- **Lado pasivo:** el contrario al flujo forzado. Con liquidación de longs, el
  lado pasivo es compra; con liquidación de shorts, es venta.
- **Profundidad a 10 pb:** para compra pasiva, suma de bids desde el mejor bid
  hasta 10 pb por debajo del mid; para venta pasiva, suma de asks desde el mejor
  ask hasta 10 pb por encima del mid. Se mide en USD y en t0.
- **Cluster bruto:** evento con separación mínima de 30 minutos respecto del
  anterior. Dos símbolos que caen dentro de 30 minutos forman **un cluster
  temporal**, no dos observaciones independientes.
- **Cluster efectivo:** colapsar los clusters brutos de la misma semana
  calendario y la misma dirección de liquidación en uno solo. Es la unidad
  conservadora para el gate de muestra.
- **Evento de 25 M:** subconjunto de los clusters de 10 M cuyo notional
  liquidado en 5 min es ≥25 M. No es un cluster nuevo ni se cuenta dos veces.

### 3.2 Trigger primario

Un evento existe cuando, en t0:

1. El notional liquidado en el **último minuto** es **≥5 M USD**.
2. El notional liquidado en los **últimos 5 minutos** es
   **≥max(10 M USD, 0,5 × profundidad a 10 pb en t0)**.
3. Hay **≥5 registros de liquidación** en la ventana de 5 minutos.

El evento termina tras **15 minutos sin un registro ≥1 M USD**. La ventana de
5 minutos y el cierre por calma son reglas de catalogación; no se usan para
decidir el fill, que solo puede usar información disponible en t0.

### 3.3 Selección en dos etapas

**Etapa A — solo liquidaciones (barata):**

- Candidatos con 1 min ≥5 M y 5 min ≥10 M.
- Al menos 5 registros.
- De-duplicación por 30 minutos.
- Esta etapa no usa libro ni precio posterior.

**Etapa B — con L2 (después de descargar ventanas):**

- Aplicar el filtro de profundidad `5 min ≥0,5 × profundidad a 10 pb`.
- El catálogo final es el de la etapa B.
- El catálogo se congela **antes** de mirar la reversión o el markout.

**Regla de parada:** si la etapa A no alcanza 50 clusters brutos o 30 efectivos,
o no cumple el resto de G4-F, el audit se detiene antes de comprar L2. Si la
etapa B deja menos de 50 brutos o menos de 30 efectivos, se detiene después de
L2. No se baja el umbral para llegar a 30.

El catálogo lleva dos banderas: `cluster_10m` y `event_25m`. `event_25m` es un
subconjunto, nunca un cluster nuevo. Los conteos se publican separados, con
fechas, direcciones y notionals.

### 3.4 Sensibilidad declarada, no rescatable

Se reportan los conteos y la calidad para:

| Parámetro | Primario | Sensibilidad |
|---|---:|---|
| Trigger de 1 minuto | 5 M USD | 2,5 / 5 / 10 M |
| Suelo de 5 minutos | 10 M USD | 10 / 25 / 50 M |
| Ratio de profundidad | 0,5× | 0,25 / 0,5 / 1,0× |
| Separación entre eventos | 30 min | 15 / 30 / 60 min |
| Bin de confirmación | 5 min | 1 / 5 / 15 min |

La sensibilidad se publica para entender el régimen, **no para elegir después
el umbral que da más eventos o mejor markout**. El primario es el de la tabla y
se congela con este charter.

---

## 4. Sonda de fills

La sonda es un instrumento de medida, no una estrategia. Una sola regla para
todos los eventos, sin búsqueda de parámetros.

### 4.1 Colocación

En t0, en el lado pasivo:

| Offset desde el mejor precio | Precio de la orden |
|---:|---|
| 0 pb | Mejor bid (compra) o mejor ask (venta) |
| 2,5 pb | 2,5 pb por debajo del bid o por encima del ask |
| 5 pb | 5 pb por debajo del bid o por encima del ask |
| 10 pb | 10 pb por debajo del bid o por encima del ask |

- Cuatro órdenes post-only por evento, **3.125 USD cada una**.
- Precios redondeados al tick; nunca cruzar el spread.
- Cancelar a los **60 segundos** o al cierre del evento, lo que ocurra antes.
- Sin re-cotizar, sin perseguir el precio, sin aumentar tamaño, sin cambiar el
  offset después de ver el resultado.

Con 50 clusters y 4 órdenes por evento hay 200 órdenes potenciales. Con una
tasa de fill del 50 % se llega a 100 fills; con 30 % solo a 60. El gate de fills
(G5) exige **≥100 fills conservadores** en la muestra completa de 10 M, no un
porcentaje aislado.

### 4.2 Modelo conservador

- **Cola:** nuestra orden va detrás de todo el tamaño visible en su nivel en t0.
- **Consumo:** un trade solo consume cola si se ejecuta a nuestro precio o peor.
- **Sin fills imaginarios:** no se asume fill por cancelaciones, hidden
  liquidity, órdenes iceberg ni prioridad de cola.
- **Parciales:** proporcionales al volumen que consume la cola; se permiten
  fills parciales, pero el gate de capacidad exige al menos un fill completo por
  evento en el percentil 25.
- **Latencia:** la orden llega con la latencia p95 medida en el audit o, si no
  se puede medir, 500 ms. No se llena antes de llegar.
- **Fees:** maker fee del nivel publicado; salida a taker o pasiva a los 60 s.
- **Precio:** el fill se ejecuta a nuestro límite, nunca a un precio mejor.

### 4.3 Calibración

Si existe una muestra de fills reales de un piloto posterior:

- ≥100 fills para calibrar.
- Error de tasa de fill ≤10 pp.
- Error absoluto mediano de precio ≤1 tick; p95 ≤2 ticks.
- Error de tamaño ≤20 %; cero sobrefills.
- Markout adverso p95 a 1/5/30 min ≤1 R.

Si no existe esa muestra, el modelo se declara **no calibrado**. Un modelo no
calibrado puede servir para un pre-registro con cota inferior conservadora, pero
**no autoriza promoción a capital**. El pre-registro deberá incluir un plan de
calibración explícito.

**Decisión v2.0:** G6-E usa el mismo modelo conservador del §4.2, calibrado —si
hay muestra real— sobre la muestra completa de 10 M. No se recalibra en los
eventos de 25 M: son demasiado pocos y la extrapolación se declara. Si no hay
muestra real, G6-E solo puede producir una cota inferior conservadora y no
autoriza capital.

### 4.4 Métricas que se publican

- Tasa de fill por offset y por tamaño.
- Cola visible por delante y tiempo hasta el fill.
- Notional llenado por evento (p25, mediana, p75).
- Sensibilidad a latencia ×2 y cola ×2.
- Markout a 1/5/30 min.
- Fills por cluster y fills totales.

---

## 5. Capacidad, coste y riesgo

### 5.1 Capacidad

La capacidad no se mide con la sonda de 3.125 USD: se estima con la profundidad
y el volumen agresor del evento.

- **Bruto previsto del laboratorio:** 25.000 USD.
- **Profundidad a 10 pb:** p25 ≥2× el bruto previsto (50.000 USD); mediana
  ≥5× (125.000 USD).
- **Volumen agresor del evento:** p25 ≥1× el bruto previsto (25.000 USD).
- **Concentración:** cada orden de la sonda ≤5 % del tamaño visible de su nivel
  en t0.
- Si H12 se va a escalar por encima de 25.000 USD, el gate se recalcula al AUM
  objetivo: 10× en el percentil 25, no 2×.

La capacidad se mide contra el bruto del laboratorio (25 k), no contra los 25 M
del evento. Los 25 M seleccionan las cascadas grandes; no cambian el tamaño de
la sonda.

### 5.2 Coste

- Coste all-in = maker fee + fee de salida + funding + slippage.
- Debe ser **≤25 % del movimiento absoluto mediano a 5 minutos** durante los
  eventos.
- Y **≤0,25 R por operación** (R = 250 USD).
- Si el coste se come el movimiento típico, no hay estrategia que auditar.

### 5.3 Riesgo

- Markout adverso p95 ≤1 R a 1/5/30 min.
- Margen y apalancamiento compatibles con no auto-liquidarse durante el evento.
- Si el escenario adverso p95 supera 1 R, se reduce tamaño o se para.

---

## 6. Gates

Cada gate es **pasa/no pasa**. No hay compensación entre gates: un fallo duro
detiene el audit. No existe GO CONDICIONAL.

### G0. Alcance

- Un venue (Binance USDⓈ-M), dos símbolos, ventana declarada, sin holdout, sin
  paper/live.
- Charter congelado antes de la primera descarga.
- **Stop:** se usa otro universo, se añade un símbolo después de ver eventos o
  se toca el holdout.

### G1. Procedencia e integridad

- Manifiesto con fuente, licencia/ToS, fecha, SHA-256, esquema y zona horaria.
- 100 % de los ficheros verificados por hash.
- Duplicados de `(timestamp, secuencia)` <0,01 %.
- ≥95 % de los días presentes.
- Ningún hueco >5 minutos dentro de una ventana de evento.
- **Stop:** transformaciones no documentadas, fuente sin checksums, huecos >5 %
  o mezcla de fuentes sin alineación.

### G2. Liquidaciones

- Fuente primaria con timestamp, lado, precio y tamaño; no solo agregado diario.
- Contraste independiente en ≥30 días:
  - recall de eventos ≥90 %;
  - notional capturado ≥80 %;
  - offset de timestamp mediano ≤1 s y p95 ≤5 s;
  - lado/precio/tamaño presentes en ≥99 % de los registros.
- Linkage con trades: en ≥80 % de los eventos, el notional liquidado cae entre
  0,5× y 2× el volumen agresor del mismo lado en la ventana.
- Mapeo de lado verificado a mano en 10 eventos: cero errores.
- **Stop:** solo hay agregados de 4 h, recall <80 %, falta lado/tamaño o linkage
  <50 %.

### G3. Libro

- ≥99 % de las ventanas de evento se reconstruyen sin huecos de secuencia.
- ≤0,01 % de actualizaciones cruzadas tras 100 ms de gracia.
- ≥95 % de las ventanas tienen profundidad no nula a 10 pb.
- Tamaño del mejor bid/ask presente en el 100 % de los snapshots.
- Intervalo mediano de actualización ≤100 ms; p99 ≤1 s.
- Reconstrucción determinista desde snapshot + deltas; resnapshot obligatorio
  si hay hueco.
- **Stop:** >1 % de ventanas con huecos, >0,1 % de libros cruzados o falta la
  cola visible del mejor nivel.

### G4-F. Frecuencia (10 M)

**Pregunta:** ¿hay suficientes clusters independientes a 10 M para medir?

**Definición de cluster:** la del §3.1. Un cluster de 10 M es un evento con 5 min
≥10 M, ≥5 registros, separación mínima de 30 min respecto del anterior y
deduplicación por semana y dirección. Los eventos de 25 M **no** se cuentan otra
vez como clusters de 10 M: son el mismo cluster con una etiqueta mayor.

**Criterios de pase:**

| Criterio | Umbral |
|---|---:|
| Clusters brutos | ≥50 |
| Clusters efectivos | ≥30 |
| Clusters por año | ≥10 |
| Trimestres distintos | ≥3 |
| Dirección larga / corta | ≥25 % cada una |
| Top-5 sobre notional total | ≤50 % |
| Órdenes potenciales | ≥200 (4 por cluster bruto; 50 × 4) |
| Ventanas de control | 20 |

**El conteo es del venue elegido.** En la muestra de 30 días, Binance tiene 8
minutos-disparo, 5 clusters brutos y 4 efectivos; Bybit y OKX tienen 0. G4-F no
se puede evaluar «en general»: se evalúa sobre Binance, el venue congelado.

**Qué autoriza:** solo el paso al siguiente tramo de datos (L2 de las ventanas
de evento) y la evaluación económica. **No autoriza GO.**
**Qué no hace:** no mide capacidad, coste, markout ni P&L; no dice que la
estrategia sea buena; no autoriza L2 si falla.

### G5. Modelo de fills

- Modelo documentado, determinista y conservador (§4.2).
- **≥100 fills conservadores** en la muestra completa de 10 M.
- p25 del notional llenado por evento ≥1× el tamaño de la orden (3.125 USD).
- Curva de fill por offset publicada; no se elige el mejor offset después.
- Sensibilidad: latencia ×2 y cola ×2 no bajan la tasa de fill más de 10 pp.
- Calibración: si hay fills reales, los errores de §4.3; si no, se declara no
  calibrado y el pre-registro debe incluir plan de calibración.
- **Stop:** <100 fills conservadores, p25 de notional llenado <1× la orden,
  tasa de fill <10 % en todos los offsets, o el modelo solo funciona con cola
  perfecta.

### G6-E. Economía (25 M)

**Pregunta:** en las cascadas grandes, ¿la sonda pasiva gana después de costes
y aguanta el escenario adverso?

**Definición de evento de 25 M:** subconjunto de los clusters de 10 M cuyo
notional liquidado en 5 min es ≥25 M. Se aplican la misma separación de 30 min
y la misma deduplicación; un evento de 25 M no se cuenta dos veces. Se usan
**todos** los eventos de 25 M de la ventana, no el mejor.

**Evidencia mínima:**

| Condición | Umbral | Si no se cumple |
|---|---:|---|
| Eventos independientes de 25 M | ≥10 | <10: **NO EVALUABLE → NO GO** |
| Fills conservadores en el subconjunto 25 M | ≥20, con ≥1 fill en la mitad de los eventos | **NO EVALUABLE → NO GO** |
| Direcciones | ≥2 eventos por dirección | **NO GO**; se reporta |
| Concentración | top-1 ≤50 % del notional 25 M | **NO GO**; se reporta |

El mínimo de 10 eventos no es una puerta de frecuencia global: la frecuencia
global se juzga en G4-F a 10 M. Es el mínimo para que la economía de 25 M no se
decida con una sola cascada.

**Regla de fills (explícita).** La sonda lanza 4 órdenes por evento, así que el
máximo de fills de un tramo es `4 × eventos`. Con 5 eventos el máximo son 20
órdenes y **30 fills es imposible**; con 9, el máximo son 36 órdenes y 30 fills
exigiría un **83 % de fill**, muy por encima del 50 % que asume el modelo
conservador. Por eso el suelo se expresa por evento y no como un absoluto:

- **≥20 fills en total**; con 10 eventos equivale a 2 fills por evento de
  media. Es la misma tasa del 50 % con la que el v1.0 llega a 100 fills con 200
  órdenes.
- **≥1 fill en al menos la mitad de los eventos**, para que el total no dependa
  de una sola cascada.
- **No hay tramo de 5-9 eventos ni GO CONDICIONAL.** Menos de 10 eventos o
  menos de 20 fills es **NO EVALUABLE → NO GO**, no un pase parcial.

**Riesgo de falso negativo.** Con la tasa observada y fill del 50 %, la
probabilidad conjunta de pasar 10 eventos y 20 fills es **0,686**; con fill del
40 %, 0,468; con 30 %, 0,173. El 20 es la mediana de Binomial(40; 0,5), no un
percentil conservador; el percentil 5 es **15**. Mantener 20 exige declarar ese
riesgo: la puerta puede fallar por muestreo aunque la premisa sea cierta.

**Criterios económicos** (solo sobre el subconjunto de 25 M, con la sonda de
3.125 USD y el modelo conservador):

| Criterio | Umbral |
|---|---:|
| Profundidad a 10 pb en el lado pasivo | p25 ≥2× 25 k; mediana ≥5× 25 k |
| Volumen agresor del evento | p25 ≥1× 25 k |
| Coste all-in | ≤25 % del movimiento absoluto mediano a 5 min y ≤0,25 R |
| Markout neto mediano a 1 min | >0 después de costes |
| Markout adverso p95 a 1/5/30 min | ≤1 R |
| Modelo de fills | §4.2/§4.3: calibrado si hay muestra real; si no, no calibrado con cota inferior; latencia ×2 y cola ×2 no convierten la mediana en negativa; cero sobrefills |

**El markout que decide es el de 1 minuto**, que es la vida real de la sonda
(§4.1). Los markouts a 5/30/60 min son diagnóstico y no rescatan la puerta: un
evento con 146,7 pb a 60 min y −3,3 pb a 1 min no pasa G6-E.

**Qué autoriza:** solo el juicio de que la economía de los eventos ≥25 M es
viable con el modelo conservador. **No autoriza GO por sí sola.**
**Qué no hace:** no cuenta eventos de 25 M como frecuencia adicional; no baja el
suelo de 10 M; no usa el mejor evento; no autoriza capital.

### G7. Fuga y reproducibilidad

- La detección del evento usa solo datos hasta t0; el fill usa el libro en la
  llegada de la orden.
- Prueba de futuro envenenado: desplazar datos posteriores +1 s no cambia el
  catálogo ni las decisiones de fill.
- Dos ejecuciones producen el mismo resultado.
- Hashes de datos, catálogo, configuración y modelo.
- **Stop:** cualquier look-ahead, resultado no determinista o ajuste manual no
  documentado.

### G8. Presupuesto

- ≤40 horas de trabajo.
- **≤500 EUR de datos.**
- Primer checkpoint: solo liquidaciones, 4-6 h.
- **Stop:** se supera el presupuesto o se compra L2 antes de saber si la etapa A
  pasa G4-F.

---

## 7. Matriz de decisión

| G4-F (frecuencia 10 M) | G6-E (economía 25 M) | Decisión |
|---|---|---|
| PASA | PASA | **GO**, sujeto a G0-G3, G5, G7 y G8 |
| PASA | FALLA | **STOP**: hay frecuencia, pero la cascada grande no paga |
| PASA | NO EVALUABLE (<10 eventos o <20 fills) | **NO GO**: no se puede concluir; no se promociona |
| FALLA | PASA | **STOP**: pocos eventos no se compensan con unos pocos 25 M |
| FALLA | FALLA / NO EVALUABLE | **STOP** |

Reglas de la matriz:

1. **No hay compensación.** Un pase en G4-F no tapa un fallo en G6-E; un pase en
   G6-E no tapa un fallo en G4-F.
2. **No hay rebaja de umbral después de ver el conteo.** Si no hay 10 eventos de
   25 M, no se baja a 20 M para llegar; se declara NO GO.
3. **No hay GO CONDICIONAL.** Cada puerta pasa o no; la matriz solo devuelve GO
   cuando G4-F y G6-E pasan. No existe un pase parcial por 5-9 eventos ni por
   capacidad, fills o concentración.
4. **Ampliación de ventana** solo se declara antes de mirar los resultados de
   25 M; si se decide después, es look-ahead y la familia se archiva. Una
   ventana ampliada no rebaja los mínimos: si sigue habiendo <10 eventos o <20
   fills, es NO GO.

---

## 8. Cómo se mide y artefactos

- El catálogo de eventos lleva dos banderas: `cluster_10m` y `event_25m`.
  `event_25m` es un subconjunto, nunca un cluster nuevo.
- Los conteos se publican separados: cuántos clusters de 10 M y cuántos eventos
  de 25 M, con sus fechas, direcciones y notionals.
- La ventana de 12 meses es obligatoria para G6-E. El checkpoint de 30 días solo
  da un conteo preliminar; no puede cerrar G6-E.
- El source bake-off y G2 siguen aplicando. Si a la fuente primaria le faltan
  liquidaciones en los eventos de 25 M, G6-E es **NO EVALUABLE**, no un pase.
- No se compra L2 antes de que G4-F pase. No se compra L2 para «encontrar»
  eventos de 25 M: la detección es solo con liquidaciones.
- La sonda sigue en 3.125 USD. Los 25 M son notional del evento, no tamaño de la
  orden.
- Sin P&L, sin paper, sin live y sin holdout.

Artefactos previstos (ninguno se genera en este charter):

- `data/h12/audit/manifest.json` — fuentes, hashes, cobertura y esquema.
- `data/h12/audit/event_catalog.parquet` — eventos, clusters y controles.
- `data/h12/audit/book_quality.json` — huecos, cruces, profundidad y latencia.
- `data/h12/audit/fill_model.json` — sonda, cola, fills, calibración y markout.
- `data/h12/audit/capacity.json` — profundidad, volumen y coste.
- `docs/AUDIT-H12-RESULTADO.md` — memo de una página con **STOP / NO GO / GO**
  y la evidencia por gate.

---

## 9. El evento de 25 M en esta versión

El evento de Binance ETH 2026-07-15 12:53 UTC es una **observación del
pre-flight**, no un ancla del charter:

- 26,78 M en bruto; **21,61-25,41 M** tras el ajuste de sesgo.
- Sin confirmación, el conteo de la muestra de 30 días es **indeterminado entre
  0 y 1**. Solo es 0 si se aplica la corrección diaria de ETH (0,807 → 21,61 M);
  con el ratio total (0,855 → 22,90 M) o el de la ventana (0,949 → 25,41 M)
  sigue siendo 1.
- **No se usa como ancla de calibración** ni para fijar el prior de frecuencia
  de 12 meses. La tasa de 1/30 días es una sensibilidad, no una promesa.
- Antes de citarlo como ancla hace falta una tercera fuente independiente para
  2026-07-15. Tardis gratis solo cubre el primer día de cada mes y no sirve para
  ese día.
- En la ventana de 12 meses, el conteo **no hereda** el 0-1 del pre-flight: se
  cuenta con el notional de la fuente primaria y la calidad de G2. La corrección
  de sesgo del colector se reporta como sensibilidad, no como valor oficial.
- Si la fuente primaria no reproduce el evento o no pasa G2, no se cuenta y no
  se usa para calibrar. Si el conteo de 12 meses queda por debajo de 10 eventos,
  G6-E es NO EVALUABLE → NO GO; no se rellena con esta observación.

---

## 10. Congelación, sello y control de cambios

**Congelado el 2026-11-29.** Esta es la versión 2.0. El v1.0
(`docs/AUDIT-H12-DATOS.md`) **no se edita** y queda como la versión histórica
congelada. Cualquier cambio en definiciones, umbrales, sonda, gates o
presupuesto crea una **v2.1 o v3.0** con hash nuevo.

**Hashes de los artefactos citados:**

| Artefacto | SHA-256 |
|---|---|
| `docs/H12-CHECKS-GRATIS.md` (pre-flight) | `1ce5ed739d9c448f79b0a2098824d2640d501247cd47d9364c58f8c39dc49b35` |
| `scripts/h12_free_checks.py` | `b17c66c5c25d73ab3661df0b78d26d4585aa9b33214b56c58efd8c388b0ef256` |
| `data/h12/audit/liquidations_full_20260807.csv` | `c07351b498ea8cbe6e3255cff25f9d5bafd1b48c54019bd67ddeda7d2dc853c8` |
| `docs/AUDIT-H12-DATOS.md` (v1.0) | `bfc54b073d347b7f85abc96bf1dd2b8c8aa68a44ebb9ad0ec9bfe174e80edb20` |

**Sello de este fichero:** el SHA-256 de `docs/AUDIT-H12-DATOS-v2.md` se calcula
tras la escritura y se publica en el commit de congelación y en el informe de
ejecución, igual que el v1.0. No se inserta en el cuerpo para no invalidar el
sello.

**Control de cambios:**

- No se cambia un umbral después de ver el conteo de eventos, el libro o el
  markout. Si un gate resulta imposible, se declara **NO GO**; no se relaja.
- Si se detecta un error después de empezar la descarga, se detiene el audit y
  se escribe la enmienda antes de continuar. Los datos ya vistos no se usan para
  elegir la regla nueva.
- El pre-flight y el script citados quedan congelados por sus hashes. Si se
  reejecutan y cambian, el charter no cambia: se reporta la nueva salida como
  análisis separado.

---

## 11. Lo que este charter no hace

- No descarga ni compra datos. La ejecución requiere autorización separada.
- No usa L2, no calcula P&L, PF, DSR ni PBO.
- No usa el holdout 2026-12-01/2027-05-31.
- No pre-registra H12, no le asigna número de ensayo y no modifica
  `docs/TRIALS.md`.
- No elige entrada, salida, stop, tamaño ni horario de una estrategia.
- No convierte un GO del audit en un pre-registro: eso sería un documento
  separado y posterior.
- No sustituye la regla 10: cuando H12 se pre-registre, deberá declarar su bruto
  mínimo por posición y pasarlo antes de cualquier backtest.
- No autoriza capital, paper ni live.

---

## 12. Referencias

- `docs/AUDIT-H12-DATOS.md` — charter v1.0 congelado; no se edita.
- `docs/H12-CHECKS-GRATIS.md` — pre-flight del 2026-11-29; paridad de venue,
  25 M ajustado y gates 10/20.
- `scripts/h12_free_checks.py` — script reproducible del pre-flight.
- `docs/H12-ESTUDIO-REVERSION.md` — 5 clusters a 10 M, 1 a 25 M; reversión
  descriptiva.
- `docs/H12-CROSSCHECK-TARDIS.md` — cross-check del colector; 10 M sí, 25 M no
  en el día solapado.
- `docs/PLAN-2027.md` — regla 10 y presupuesto.
- `docs/TRIALS.md` — registro de ensayos; no se modifica.
