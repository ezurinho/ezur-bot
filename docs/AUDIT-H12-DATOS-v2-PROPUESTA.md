# Propuesta de charter v2.0 — H12

**Fecha:** 2026-11-29
**Estado:** **PROPUESTA, no congelada.** No es un pre-registro, no asigna número
de ensayo y no modifica el charter v1.0 (`docs/AUDIT-H12-DATOS.md`). No toca
`docs/TRIALS.md`.
**Revisión 2026-11-29:** cierra la aritmética de fills de G6-E (§5.1); se
elimina el tramo de 5-9 eventos y el GO CONDICIONAL.
**Familia:** H12 — liquidez pasiva en cascadas de liquidación forzada.
**Holdout:** 2026-12-01/2027-05-31, sellado. Esta propuesta no lo usa.

---

## 0. Qué propone

Separar dos preguntas que el v1.0 mezcla en la misma muestra:

1. **Frecuencia (10 M):** ¿hay suficientes cascadas independientes para medir?
2. **Economía (25 M):** ¿la cascada grande paga el edge después de costes?

El v1.0 cuenta los clusters con el suelo de 10 M y, con esa misma muestra,
estima capacidad, coste y markout. Eso permite dos errores opuestos:

- que un sample frecuente a 10 M haga parecer medible una economía que solo
  existe, si existe, en las cascadas de 25 M;
- que exigir 30 clusters a 25 M mate la familia por frecuencia aunque los pocos
  eventos de 25 M sean económicamente viables.

La v2.0 propuesta separa las puertas: **G4-F** decide si hay muestra;
**G6-E** decide si la economía de los eventos ≥25 M paga. Ninguna sustituye a
la otra.

## 1. Por qué separar: la evidencia de 30 días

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

## 2. Definición de 10 M y 25 M en esta propuesta

- **10 M:** notional liquidado en la ventana de 5 minutos, el mismo suelo del
  trigger del v1.0. Es la unidad de **frecuencia**.
- **25 M:** notional liquidado en la ventana de 5 minutos, un subconjunto del
  anterior. Es la unidad de **economía**.
- La sonda sigue siendo de **3.125 USD**; el bruto del laboratorio sigue siendo
  **25.000 USD**. **25 M no es el tamaño de nuestra orden ni el bruto del
  laboratorio.**
- Si lo que se quiere es una puerta de capacidad a **25 M de posición**, esta
  propuesta no sirve: la sonda de 3.125 USD no puede testear 25 M sin un modelo
  de impacto distinto. Eso sería otro charter.

## 3. Qué no cambia respecto al v1.0

El v1.0 sigue siendo la versión congelada. La v2.0 propuesta hereda, sin
tocarlas:

- venue Bybit USDT perpetual, BTCUSDT y ETHUSDT;
- ventana de 12 meses, sin holdout;
- trigger de 1 min ≥5 M, 5 min ≥10 M, ≥5 registros y separación de 30 min;
- sonda de 4 órdenes post-only de 3.125 USD a 0/2,5/5/10 pb, cancelación a 60 s;
- modelo de fills conservador del §4.2 del v1.0;
- G0 (alcance), G1 (procedencia), G2 (liquidaciones), G3 (libro), G5 (fills),
  G7 (fuga) y G8 (presupuesto ≤250 EUR y ≤40 h);
- el checkpoint barato de solo liquidaciones antes de comprar L2.

Lo único que cambia es la separación de **G4** y **G6** en **G4-F** y **G6-E**,
y la supresión del pase condicional: la v2.0 solo admite GO o NO GO. No se
relaja ningún otro gate.

| Pregunta | v1.0 | v2.0 propuesta |
|---|---|---|
| ¿Hay muestra suficiente? | G4, contada a 10 M | **G4-F**, contada a 10 M |
| ¿La economía paga? | G6, sobre la muestra completa y con bruto de 25 k | **G6-E**, sobre el subconjunto ≥25 M |
| ¿Una puerta compensa la otra? | No explícito | **Prohibido**: matriz 2×2 |
| ¿Cabe un pase parcial? | GO CONDICIONAL en G4/G6 | **No**: sin GO CONDICIONAL; cada puerta pasa o no |

## 4. G4-F — Puerta de frecuencia (10 M)

**Pregunta:** ¿hay suficientes clusters independientes a 10 M para medir?

**Definición de cluster:** la del v1.0 §3.1. Un cluster de 10 M es un evento con
5 min ≥10 M, ≥5 registros, separación mínima de 30 min respecto del anterior y
deduplicación por semana y dirección. Los eventos de 25 M **no** se cuentan otra
vez como clusters de 10 M: son el mismo cluster con una etiqueta mayor.

**Criterios de pase (sin cambios respecto a G4 del v1.0):**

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

**Qué autoriza:** solo el paso al siguiente tramo de datos (L2 de las ventanas
de evento) y la evaluación económica. **No autoriza GO.**
**Qué no hace:** no mide capacidad, coste, markout ni P&L; no dice que la
estrategia sea buena; no autoriza L2 si falla.

## 5. G6-E — Puerta económica (25 M)

**Pregunta:** en las cascadas grandes, ¿la sonda pasiva gana después de costes
y aguanta el escenario adverso?

**Definición de evento de 25 M:** subconjunto de los clusters de 10 M cuyo
notional liquidado en 5 min es ≥25 M. Se aplican la misma separación de 30 min
y la misma deduplicación; un evento de 25 M no se cuenta dos veces. Se usan
**todos** los eventos de 25 M de la ventana, no el mejor.

### 5.1 Evidencia mínima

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

- **≥2 fills por evento de media**, es decir, ≥20 fills con 10 eventos. Es la
  misma tasa del 50 % con la que el v1.0 llega a 100 fills con 200 órdenes.
- **≥1 fill en al menos la mitad de los eventos**, para que el total no dependa
  de una sola cascada.
- **No hay tramo de 5-9 eventos ni GO CONDICIONAL.** Menos de 10 eventos o
  menos de 20 fills es **NO EVALUABLE → NO GO**, no un pase parcial.

Los 100 fills de G5 se siguen midiendo sobre la muestra completa de 10 M.

### 5.2 Criterios económicos

Se evalúan **solo** sobre el subconjunto de 25 M, con la sonda de 3.125 USD y el
modelo conservador del v1.0:

| Criterio | Umbral |
|---|---:|
| Profundidad a 10 pb en el lado pasivo | p25 ≥2× 25 k; mediana ≥5× 25 k |
| Volumen agresor del evento | p25 ≥1× 25 k |
| Coste all-in | ≤25 % del movimiento absoluto mediano a 5 min y ≤0,25 R |
| Markout neto mediano a 1 min | >0 después de costes |
| Markout adverso p95 a 1/5/30 min | ≤1 R |
| Modelo de fills | calibrado según §4.3; latencia ×2 y cola ×2 no convierten la mediana en negativa; cero sobrefills |

La capacidad se sigue midiendo contra el bruto del laboratorio (25 k), no contra
los 25 M del evento. Los 25 M seleccionan las cascadas grandes; no cambian el
tamaño de la sonda.

**El markout que decide es el de 1 minuto**, que es la vida real de la sonda
(§4.1 del v1.0). Los markouts a 5/30/60 min son diagnóstico y no rescatan la
puerta: un evento con 146,7 pb a 60 min y −3,3 pb a 1 min no pasa G6-E.

**Qué autoriza:** solo el juicio de que la economía de los eventos ≥25 M es
viable con el modelo conservador. **No autoriza GO por sí sola.**
**Qué no hace:** no cuenta eventos de 25 M como frecuencia adicional; no baja el
suelo de 10 M; no usa el mejor evento; no autoriza capital.

## 6. Matriz de decisión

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

## 7. Cómo se mide

- El catálogo de eventos lleva dos banderas: `cluster_10m` y `event_25m`.
  `event_25m` es un subconjunto, nunca un cluster nuevo.
- Los conteos se publican separados: cuántos clusters de 10 M y cuántos eventos
  de 25 M, con sus fechas, direcciones y notionals.
- La ventana de 12 meses es obligatoria para G6-E. El checkpoint de 30 días solo
  da un conteo preliminar; no puede cerrar G6-E.
- El source bake-off y G2 siguen aplicando. Si a la fuente primaria le faltan
  liquidaciones en los eventos de 25 M, G6-E es **NO EVALUABLE**, no un pase.
- No se compra L2 antes de que G4-F pase. No se compra L2 para "encontrar"
  eventos de 25 M: la detección es solo con liquidaciones.
- La sonda sigue en 3.125 USD. Los 25 M son notional del evento, no tamaño de la
  orden.
- Sin P&L, sin paper, sin live y sin holdout.

## 8. Qué no hace esta propuesta

- No edita el v1.0: `docs/AUDIT-H12-DATOS.md` sigue congelado y con su hash.
- No pre-registra H12, no asigna número de ensayo y no modifica `TRIALS.md`.
- No compra datos, no usa L2 y no calcula P&L.
- No usa el holdout 2026-12-01/2027-05-31.
- No decide entrada, salida, stop, tamaño ni horario de una estrategia.
- No convierte un GO del audit en un pre-registro: eso sería un documento
  separado y posterior.

## 9. Puntos a cerrar antes de congelar

Esta es una propuesta, no una v2.0 congelada. Antes de crear el fichero v2.0
definitivo hay que confirmar:

1. **Qué significa 25 M.** La propuesta asume notional liquidado a 5 min. Si se
   quiere 25 M de posición, hay que cambiar la sonda y el modelo de impacto; no
   es esta propuesta.
2. **Mínimos de G6-E.** 10 eventos, ≥20 fills (2 por evento de media) y ≥2
   eventos por dirección. No hay tramo de 5-9 eventos ni GO CONDICIONAL. Si se
   prefieren otros mínimos, se fijan antes de medir.
3. **Calibración.** Si G6-E usa el modelo calibrado en la muestra de 10 M o
   exige una calibración propia en los eventos de 25 M. La opción conservadora
   es usar el modelo de 10 M y declarar la extrapolación.

**Cerrado en esta revisión:** el mínimo absoluto de 30 fills y el tramo de 5-9
eventos. Con 4 órdenes por evento, 5 eventos producen como máximo 20 órdenes
(30 fills es imposible) y 9 producen 36 (30 fills exigiría un 83 % de fill,
frente al 50 % conservador). El suelo pasa a ≥20 fills con 10 eventos y G6-E no
concede pase condicional.

## 10. Procedimiento de congelación

Si la propuesta se aprueba:

1. Se crea un fichero separado, `docs/AUDIT-H12-DATOS-v2.md`, con el texto
   completo de la v2.0.
2. Se calcula su SHA-256 y se publica en el commit, igual que el v1.0.
3. El v1.0 **no se edita**. Queda como la versión histórica congelada.
4. Solo después de que el audit pase G4-F y G6-E se escribe un pre-registro
   separado. Ese pre-registro sí tocaría `TRIALS.md`; esta propuesta no.

## 11. Referencias

- `docs/AUDIT-H12-DATOS.md` — charter v1.0 congelado.
- `docs/H12-ESTUDIO-REVERSION.md` — 5 clusters a 10 M, 1 a 25 M; reversión
  descriptiva.
- `docs/H12-CROSSCHECK-TARDIS.md` — cross-check del colector; 10 M sí, 25 M no
  en el día solapado.
- `docs/PLAN-2027.md` — regla 10 y presupuesto.
- `docs/TRIALS.md` — registro de ensayos; no se modifica.
