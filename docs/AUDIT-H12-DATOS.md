# Charter de auditoría de datos — H12

**Versión:** 1.0
**Fecha:** 2026-11-29
**Estado:** **CONGELADO antes de descargar un solo dato de H12.**
**Familia:** H12 — liquidez pasiva en cascadas de liquidación forzada.
**Ensayo:** ninguno. Este documento no asigna número de ensayo ni modifica
`docs/TRIALS.md`.
**Holdout:** 2026-12-01/2027-05-31 sellado. Este audit no lo usa, no lo mira y
no lo descarga.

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
(§8).

---

## 1. Hipótesis que se audita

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

Si cualquiera de las cuatro falla, H12 no se pre-registra.

---

## 2. Alcance, venue y fuentes

### 2.1 Universo mínimo

- **Un venue:** Bybit USDT perpetual (linear).
- **Dos símbolos:** `BTCUSDT` y `ETHUSDT`.
- **Sin alts en este audit.** Si el mecanismo solo existe en alts, es otro
  audit, con otro presupuesto y otro charter. No se añaden símbolos después de
  ver que faltan eventos.

### 2.2 Ventana

La intersección real entre cobertura L2, cobertura de trades y cobertura de
liquidaciones, con estos límites:

- **Mínimo:** 12 meses continuos.
- **Máximo:** 2023-04-05/2026-10-31.
- **Prohibido:** cualquier dato desde 2026-12-01. El holdout de H11 no se usa
  ni como calentamiento ni como control.

Si el proveedor elegido solo cubre 2025-06 en adelante, se acepta, pero el
informe debe declararlo y el gate de régimen (§6, G4) sigue aplicando.

### 2.3 Fuente primaria

Una sola fuente primaria para L2, trades y liquidaciones, con:

- timestamps de exchange y de recepción;
- números de secuencia en el libro;
- liquidaciones con timestamp, lado, precio y tamaño;
- esquema documentado, checksums y licencia/ToS;
- cobertura verificable por día y símbolo.

Candidatos actuales, a verificar en la ejecución:

| Fuente | Uso potencial | Límite |
|---|---|---|
| Tardis.dev | L2, trades y liquidaciones de Bybit; L2 top-500 desde 2023-04-05; liquidaciones desde 2020-12-18 | Suscripción de pago; verificar plan y ventana |
| CryptoStruct | L2, trades y liquidaciones de Bybit; liquidaciones desde 2025-06; €1/instrument-day | Cobertura corta; verificar calidad |
| Bybit nativo | L2/trades de archivo público | No garantiza historia completa de liquidaciones |
| CoinGlass | Agregados de liquidación | **Solo contraste**; 4 h no sirve para cronometrar una cascada |

**Source bake-off obligatorio:** comparar al menos dos candidatos en 5 días de
evento sobre esquema, timestamps, huecos de secuencia, recall de liquidaciones y
coste. Se elige **una** fuente primaria; las demás solo contrastan. No se mezclan
timestamps de vendors distintos sin alineación documentada.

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

### 3.2 Trigger primario

Un evento existe cuando, en t0:

1. El notional liquidado en el **último minuto** es **≥ 5 M USD**.
2. El notional liquidado en los **últimos 5 minutos** es
   **≥ max(10 M USD, 0,5 × profundidad a 10 pb en t0)**.
3. Hay **≥ 5 registros de liquidación** en la ventana de 5 minutos.

El evento termina tras **15 minutos sin un registro ≥ 1 M USD**. La ventana de
5 minutos y el cierre por calma son reglas de catalogación; no se usan para
decidir el fill, que solo puede usar información disponible en t0.

### 3.3 Selección en dos etapas

**Etapa A — solo liquidaciones (barata):**

- Candidatos con 1 min ≥ 5 M y 5 min ≥ 10 M.
- Al menos 5 registros.
- De-duplicación por 30 minutos.
- Esta etapa no usa libro ni precio posterior.

**Etapa B — con L2 (después de descargar ventanas):**

- Aplicar el filtro de profundidad `5 min ≥ 0,5 × profundidad a 10 pb`.
- El catálogo final es el de la etapa B.
- El catálogo se congela **antes** de mirar la reversión o el markout.

Si la etapa A da menos de 30 clusters, el audit se detiene antes de comprar L2.
Si la etapa B deja menos de 30 clusters, se detiene después de L2. No se baja
el umbral para llegar a 30.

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
(§6, G5) exige **≥100 fills conservadores**, no un porcentaje aislado.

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
- **Profundidad a 10 pb:** p25 ≥ 2× el bruto previsto (50.000 USD); mediana
  ≥ 5× (125.000 USD).
- **Volumen agresor del evento:** p25 ≥ 1× el bruto previsto (25.000 USD).
- **Concentración:** cada orden de la sonda ≤5 % del tamaño visible de su nivel
  en t0.
- Si H12 se va a escalar por encima de 25.000 USD, el gate se recalcula al AUM
  objetivo: 10× en el percentil 25, no 2×.

Un GO condicional de laboratorio puede aceptar p25 ≥1× y mediana ≥3×, pero
queda limitado a 25.000 USD y no autoriza escalado.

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
detiene el audit.

### G0. Alcance

- Un venue, dos símbolos, ventana declarada, sin holdout, sin paper/live.
- Charter congelado antes de la primera descarga.
- **Stop:** se usa otro universo, se añade un símbolo después de ver eventos o
  se toca el holdout.

### G1. Procedencia e integridad

- Manifiesto con fuente, licencia/ToS, fecha, SHA-256, esquema y zona horaria.
- 100 % de los ficheros verificados por hash.
- Duplicados de `(timestamp, secuencia)` < 0,01 %.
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

### G4. Muestra e independencia

- ≥50 clusters brutos y ≥30 clusters efectivos.
- ≥10 clusters por año; ≥3 trimestres distintos.
- Ambas direcciones: ≥25 % de eventos de liquidación de longs y ≥25 % de shorts.
- Top-5 clusters ≤50 % del notional total para GO; >50 % obliga a GO
  CONDICIONAL con ventana adicional.
- ≥200 órdenes potenciales (4 por evento); los fills reales se gatean en G5.
- 20 ventanas de control sin evento.
- **Stop:** <30 clusters brutos, <30 efectivos, o todos los eventos en un
trimestre o una sola dirección.
- **Condicional:** 30-49 clusters brutos, o top-5 >50 % del notional; se permite
  pre-registro solo con ventana más larga o símbolos agrupados y cálculo de
  potencia.

### G5. Modelo de fills

- Modelo documentado, determinista y conservador (§4.2).
- **≥100 fills conservadores** en la muestra del audit.
- p25 del notional llenado por evento ≥1× el tamaño de la orden (3.125 USD).
- Curva de fill por offset publicada; no se elige el mejor offset después.
- Sensibilidad: latencia ×2 y cola ×2 no bajan la tasa de fill más de 10 pp.
- Calibración: si hay fills reales, los errores de §4.3; si no, se declara no
  calibrado y el pre-registro debe incluir plan de calibración.
- **Stop:** <100 fills conservadores, p25 de notional llenado <1× la orden,
  tasa de fill <10 % en todos los offsets, o el modelo solo funciona con cola
  perfecta.

### G6. Capacidad, coste y riesgo

- Capacidad: p25 de profundidad a 10 pb ≥2× bruto y mediana ≥5×; p25 de volumen
  agresor ≥1× bruto.
- Concentración: orden ≤5 % del nivel.
- Coste all-in ≤25 % del movimiento mediano a 5 min y ≤0,25 R por operación.
- Markout adverso p95 ≤1 R.
- **Condicional:** capacidad p25 1-2× bruto o mediana 3-5×; solo laboratorio a
  25.000 USD, sin escalado.
- **Stop:** capacidad p25 <1× bruto, coste ≥ movimiento típico, o riesgo de
  auto-liquidación.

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
- ≤250 EUR de datos.
- Primer checkpoint: solo liquidaciones, 4-6 h.
- **Stop:** se supera el presupuesto o se compra L2 antes de saber si la etapa A
  da al menos 30 clusters.

---

## 7. Criterio de stop/go

| Decisión | Condición |
|---|---|
| **STOP** | Falla cualquier gate duro G0-G3, G5-G8; hay <30 clusters brutos o <30 efectivos; solo hay agregados de 4 h; apareció look-ahead; o el presupuesto se agota. H12 se archiva como “no auditable con los datos actuales” y **no se pre-registra**. |
| **GO CONDICIONAL** | Pasan todos los gates duros, pero hay 30-49 clusters brutos, 100-199 fills, capacidad p25 1-2× (solo laboratorio), top-5 >50 % del notional o el modelo no está calibrado. Se permite escribir el pre-registro solo con ventana más larga o símbolos agrupados, cálculo de potencia que garantice ≥100 fills y el modelo conservador congelado. No se baja el umbral de eventos. |
| **GO** | ≥50 clusters brutos y ≥30 efectivos, ≥200 órdenes potenciales, ≥100 fills conservadores (≈50 % de las 200 órdenes), sensibilidad ≤10 pp, capacidad p25 ≥2× y mediana ≥5×, coste ≤25 % del movimiento típico, cero fugas. Entonces se autoriza escribir el pre-registro de H12. |

**GO no es el pre-registro.** El pre-registro sería un documento separado y
congelaría estrategia, ventana de evaluación, puertas y número de ensayo. Este
charter no toca `TRIALS.md` ni el denominador del DSR.

---

## 8. Presupuesto y artefactos

### 8.1 Presupuesto

| Bloque | Horas | Comentario |
|---|---:|---|
| Source bake-off y manifiesto | 3-4 | 5 días de evento, dos candidatos |
| Checkpoint de liquidaciones (etapa A) | 4-5 | Solo historia de liquidaciones |
| Catálogo de eventos | 5-7 | Deduplicación, clusters, controles |
| Descarga y calidad de L2/trades | 7-9 | Solo ventanas de evento + 20 controles |
| Modelo de fills y calibración | 8-10 | Sonda fija, cola, markout |
| Capacidad, coste y memo | 4-5 | Gates y decisión |
| **Total** | **≤40** | **≤250 EUR de datos** |

No se descarga la historia completa de L2. Se descargan ventanas de −10/+60
minutos alrededor de cada evento más 20 controles de 70 minutos. Si el proveedor
solo vende por instrumento-día, el presupuesto se calcula por días distintos, no
por ventanas.

### 8.2 Artefactos previstos

- `data/h12/audit/manifest.json` — fuentes, hashes, cobertura y esquema.
- `data/h12/audit/event_catalog.parquet` — eventos, clusters y controles.
- `data/h12/audit/book_quality.json` — huecos, cruces, profundidad y latencia.
- `data/h12/audit/fill_model.json` — sonda, cola, fills, calibración y markout.
- `data/h12/audit/capacity.json` — profundidad, volumen y coste.
- `docs/AUDIT-H12-RESULTADO.md` — memo de una página con STOP / GO CONDICIONAL
  / GO y la evidencia por gate.

Ninguno de estos artefactos se genera en este charter. La ejecución empieza solo
con autorización separada.

---

## 9. Control de cambios y sello

- **v1.0 — 2026-11-29.** Versión congelada antes de la primera descarga.
- El SHA-256 de este fichero se publica en el commit y en el informe de
  ejecución. Es el sello de la versión.
- Cualquier cambio en definiciones, umbrales, sonda, gates o presupuesto crea
  una **v2.0** con hash nuevo. No se edita la v1.0.
- No se cambia un umbral después de ver el conteo de eventos, el libro o el
  markout. Si un gate resulta imposible, se declara **NO GO**; no se relaja.
- Si se detecta un error después de empezar la descarga, se detiene el audit y
  se escribe la enmienda antes de continuar. Los datos ya vistos no se usan para
  elegir la regla nueva.

---

## 10. Lo que este charter no hace

- No descarga datos.
- No ejecuta backtest ni calcula P&L, PF, DSR o PBO.
- No elige entrada, salida, stop, tamaño ni horario de una estrategia.
- No usa el holdout 2026-12-01/2027-05-31.
- No ejecuta paper ni live.
- No pre-registra H12 ni le asigna número de ensayo.
- No sustituye la regla 10: cuando H12 se pre-registre, deberá declarar su bruto
  mínimo por posición y pasarlo antes de cualquier backtest.
