import { useEffect, useState } from "react";
import { usePrevious } from "../motion";
import { api } from "../api";
import { DispatchButton } from "../components/Controls";
import { useClock } from "../components/Sparkline";
import { AnimatedNumber } from "../components/AnimatedNumber";
import { DecisionNetwork } from "../components/DecisionNetwork";
import { buildReasoning } from "../reasoning";
import { plainReason, unblockHint } from "../reasons";
import { useUiMode } from "../mode";
import { useStore } from "../store";
import { formatDateTime, formatValue, marketFreshness, sideLabel, toFinite } from "../utils";

type Trade = Record<string, unknown>;

const EXIT_WORD: Record<string, string> = {
  stop: "the stop went off",
  target: "reached the target",
  manual: "cerrada a mano",
  session_close: "closed at the end of the day",
  cancel: "cancelada",
};

export interface Recap {
  total: number;
  wins: number;
  losses: number;
  /** Operaciones sin pnl_net medido: no suman a favor ni en contra. */
  unmeasured: number;
  worst: number;
  best: number;
  mainReason: string | null;
  fees: number;
  gross: number;
}

/** Resumen en palabras de lo que pasó hoy. Exportado para poder probarlo. */
export function summarize(trades: Trade[]): Recap {
  // Un pnl_net ausente no es un empate: se cuenta aparte en vez de sumar 0 y
  // hacer que la operación parezca medida.
  const pnls = trades
    .map((trade) => toFinite(trade.pnl_net))
    .filter((value): value is number => value !== null);
  const reasons = trades.map((trade) => String(trade.exit_reason ?? ""));
  const counts = reasons.reduce<Record<string, number>>((acc, reason) => {
    acc[reason] = (acc[reason] ?? 0) + 1;
    return acc;
  }, {});
  const mainReason =
    Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
  // Una comisión ausente o rota no puede convertir el total en NaN: se salta.
  const fees = trades.reduce((sum, trade) => {
    const value = toFinite(trade.fees);
    return value === null ? sum : sum + Math.abs(value);
  }, 0);
  return {
    total: trades.length,
    unmeasured: trades.length - pnls.length,
    wins: pnls.filter((value) => value > 0).length,
    losses: pnls.filter((value) => value < 0).length,
    worst: pnls.length ? Math.min(...pnls) : 0,
    best: pnls.length ? Math.max(...pnls) : 0,
    mainReason,
    fees,
    // Lo que habría dado el día antes de comisiones: separar los dos números es
    // lo que permite ver si el problema es la regla o el coste.
    gross: pnls.reduce((sum, value) => sum + value, 0) + fees,
  };
}

/**
 * Solo las operaciones cerradas dentro de la session actual.
 *
 * La lista de abajo pide las últimas 200 operaciones de toda la historia; si
 * el resumen se hiciera sobre esa lista, «Hoy: 38 operaciones» sería falso en
 * cuanto hubiera días anteriores. Sin fecha de apertura de session no se puede
 * afirmar «hoy», ayes que se devuelve una lista vacía en lugar de exagerar.
 */
export function tradesSince(trades: Trade[], sinceIso: string | null | undefined): Trade[] {
  const since = sinceIso ? Date.parse(sinceIso) : NaN;
  if (Number.isNaN(since)) return [];
  return trades.filter((trade) => {
    const ts = Date.parse(String(trade.closed_ts ?? ""));
    return Number.isFinite(ts) && ts >= since;
  });
}

function money(value: number): string {
  return value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/** El KPI y el historial solo cuentan cierres; la posición abierta va aparte. */
export function closedTodayLabel(count: number): string {
  return `${count} ${count === 1 ? "operación cerrada" : "operaciones cerradas"} hoy`;
}

/** Una sola frase, sin nombres de indicadores: qué falta para volver a operar. */
export function nextOperationLabel({
  hasPosition,
  hasPending,
}: {
  hasPosition: boolean;
  hasPending: boolean;
}): string {
  if (hasPosition) return "You need to close the open position.";
  if (hasPending) return "The next candle is missing to execute the entry.";
  return "There is a crossing left for the next entry.";
}

/**
 * Qué pasa si la operación toca el stop o el objetivo.
 *
 * `open_risk` sale de la distancia entrada→stop por el valor del tick: es
 * dinero bruto. Decir «pierde 61.04» sin más se lee como neto, ayes que la
 * frase cierra aclarando que las dos cifras van antes de comisiones.
 */
export function positionOutlook(openRisk: number, rewardRatio: number | null): string {
  const stop = `Si toca el stop pierde ${money(openRisk)}.`;
  const target =
    rewardRatio !== null
      ? ` Si toca el objetivo, gana ${money(openRisk * rewardRatio)} (el objetivo está a ${
          rewardRatio >= 10 ? Math.round(rewardRatio) : rewardRatio.toFixed(1)
        } R).`
      : "";
  return `${stop}${target} Las dos cifras van antes de comisiones.`;
}

/** The price, breathing: it flashes green or red on every change. */
function LivePrice({ price }: { price: number }) {
  const previous = usePrevious(price);
  const direction = previous === undefined || previous === price ? "" : price > previous ? "up" : "down";
  return (
    <span key={price} className={`live-price ${direction ? `flash-${direction}` : ""}`.trim()}>
      {direction ? (direction === "up" ? "▲ " : "▼ ") : ""}
      {formatValue(price, "price")}
    </span>
  );
}

/**
 * The beginner view.
 *
 * One sentence that says what the bot is doing, three numbers that matter and
 * the last few results. Everything else (phases, ATR, gates, funnel) lives one
 * click away in Pro; here it would only be noise.
 */
export function SimpleDashboard() {
  const { snapshot } = useStore();
  const { setMode } = useUiMode();
  const [trades, setTrades] = useState<Trade[]>([]);
  const [tradesLoaded, setTradesLoaded] = useState(false);
  const [tradesError, setTradesError] = useState(false);
  const now = useClock(15_000);

  useEffect(() => {
    let alive = true;
    api
      .trades({ limit: 200 })
      .then((rows) => {
        if (!alive) return;
        setTrades(rows as Trade[]);
        setTradesLoaded(true);
        setTradesError(false);
      })
      .catch(() => {
        if (alive) setTradesError(true);
      });
    return () => {
      alive = false;
    };
  }, [snapshot?.risk.daily_trades]);

  if (!snapshot) {
    return (
      <div className="page" aria-busy="true" aria-label="Loading engine status">
        <div className="simple-hero skeleton-block" />
        <div className="simple-cards">
          {[0, 1, 2].map((index) => (
            <div key={index} className="simple-card skeleton-card">
              <span className="skeleton skeleton-line short" />
              <span className="skeleton skeleton-line tall" />
              <span className="skeleton skeleton-line" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  const { risk, position, quotes, session, status } = snapshot;
  const pending = snapshot.orders.some((order) => order.status === "pending");
  const nextStep = nextOperationLabel({ hasPosition: Boolean(position), hasPending: pending });
  const dayTrades = tradesSince(trades, session.open_ts);
  const capital = risk.equity - risk.daily_pnl || risk.equity;
  const dailyPct = capital ? (risk.daily_pnl / capital) * 100 : 0;
  const primarySymbol = snapshot.instruments.find((item) => item.role === "primary")?.symbol;
  const price = primarySymbol ? (quotes[primarySymbol]?.last ?? null) : null;

  // Un bot «trabajando» con un feed parado no está trabajando: la frescura de
  // la última vela se dice al lado del titular, no escondida en la consola.
  const fresh = marketFreshness(snapshot.data.last_bar_ts, now.getTime());
  const live = status === "running" && fresh.tone === "live";
  const lastBarLabel = snapshot.data.last_bar_ts
    ? new Date(snapshot.data.last_bar_ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : "sin vela";
  const blocked = Boolean(risk.blocked || risk.block_reason);
  // «Bloqueado» por tener una posición abierta no es esperar: es gestionarla.
  // Con el stop y el objetivo puestos, el bot sigue trabajando en esa venta.
  const managing = status === "running" && Boolean(position) && risk.block_reason === "position_open";
  const state = status === "running" ? (blocked && !managing ? "waiting" : "working") : status;
  // «Trabajando» con el feed parado es una mentira piadosa: sin velas nuevas
  // no hay decision posible, y el operador merece saberlo en el titular.
  const blind = status === "running" && (fresh.tone === "stale" || fresh.tone === "none");

  const headline = blind
    ? "ezur is not seeing the market"
    : state === "working"
      ? "ezur is working alone"
      : state === "waiting"
        ? "ezur is waiting"
        : state === "paused"
          ? "ezur is on pause"
          : state === "error"
            ? "ezur has stopped due to an error"
            : "ezur is detained";

  const explanation = blind
    ? `No llegan velas nuevas del mercado (${fresh.label}). No data frescos no puede decidir; en cuanto vuelva el feed, sigue sola.`
    : state === "working"
      ? position
        ? `Tiene una ${sideLabel(position.side)} abierta en ${position.symbol}. No tienes que hacer nada.`
        : "She looks for an entrance and enters alone when she finds it. You don't have to do anything."
      : state === "waiting"
        ? "You cannot open new trades right now. Below I tell you why, in normal words."
        : state === "paused"
          ? "He is on pause: he does not look at the market. Press Resume and continue alone."
          : "She is detained. Press Resume to let it operate on its own again.";

  const reasonContext = {
    lossStreakCooldownMin: risk.limits.loss_streak_cooldown_min ?? 0,
  };
  // El servidor ya descarta un «posición abierta» que el propio snapshot
  // desmiente; aquí solo se traduce el motivo a palabras. Gestionando la
  // posición abierta no hay nada que explicar que no diga el titular.
  const reason = risk.block_reason && !managing ? plainReason(risk.block_reason, reasonContext) : null;
  const unlock = risk.block_reason && !managing ? unblockHint(risk.block_reason, reasonContext) : null;
  const initialCapital = risk.limits.initial_capital ?? null;
  // El muro sale del capital inicial (lo que hace el motor); la equidad del
  // día solo es el último respaldo si el snapshot no trae ninguna de las dos.
  // Sin ninguna de las dos cifras no hay muro que enseñar: un 3 % de fábrica
  // sería una política que nadie ha configurado.
  const lossBase = initialCapital ?? capital;
  const dailyLossLimit =
    typeof risk.limits.daily_loss_limit === "number"
      ? risk.limits.daily_loss_limit
      : typeof risk.limits.max_daily_loss_pct === "number" && lossBase > 0
        ? (lossBase * risk.limits.max_daily_loss_pct) / 100
        : null;
  // Un día verde no borra un mes rojo: se dice cuánto lleva desde el arranque
  // contra el capital con el que empezó, no contra la equity de hoy.
  const sinceStart =
    initialCapital && initialCapital > 0 ? risk.equity - initialCapital : null;
  const sinceStartPct =
    sinceStart !== null && initialCapital ? (sinceStart / initialCapital) * 100 : null;
  // La misma traza determinista que usa la vista avanzada, dibujada sobre el
  // cerebro. No añade data nuevos: solo hace visible el orden de la decision.
  const reasoning = buildReasoning(snapshot);

  return (
    <div className="page simple">
      <section
        className={`simple-hero state-${blind ? "waiting" : state}`}
        data-simple-hero
        data-live={live ? "true" : "false"}
      >
        <span className="simple-led" aria-hidden="true" />
        <div className="hero-copy">
          <span
            className={`fresh-chip fresh-${fresh.tone}`}
            title="Age of the last candle received from the market"
            data-freshness={fresh.tone}
          >
            {fresh.label}
          </span>
          <h2>{headline}</h2>
          <p>{explanation}</p>
          {reason ? <p className="simple-reason">{reason}</p> : null}
          {unlock ? <p className="simple-unlock">{unlock}</p> : null}
          <div className="simple-hint">
            {primarySymbol ?? "—"} · {price !== null ? <LivePrice price={price} /> : "priceless"} ·{" "}
            última vela {lastBarLabel}
          </div>
          {state === "working" && !blind ? (
            <p className="simple-hint" data-next-step>
              <b>Próxima operación:</b> {nextStep}
            </p>
          ) : null}
          <div className="simple-hero-actions">
            {status === "running" ? null : <DispatchButton action="start" label="Resume" />}
            <DispatchButton action="stop" label="Arrest" />
          </div>
        </div>
      </section>

      <div className="simple-cards">
        <article className="simple-card">
          <span className="simple-card-index" aria-hidden="true">01</span>
          <span className="simple-label">Hoy</span>
          <strong className={`simple-big ${risk.daily_pnl > 0 ? "tone-good" : risk.daily_pnl < 0 ? "tone-bad" : ""}`}>
            <AnimatedNumber value={risk.daily_pnl} format={(value) => `${value > 0 ? "+" : ""}${money(value)}`} />
          </strong>
          <span className="simple-foot">
            {dailyPct > 0 ? "+" : ""}
            {dailyPct.toFixed(2)} % del dinero de la cuenta
          </span>
          <span className="simple-hint">
            {dailyLossLimit !== null
              ? `Puede perder como mucho ${money(dailyLossLimit)} al día${
                  risk.limits.soft_brake_at
                    ? `; al llegar a ${money(risk.limits.soft_brake_at)} reduce el tamaño a la mitad`
                    : ""
                }.`
              : "The server did not send the daily loss limit: without that data it cannot be said how much you can lose today."}
          </span>
        </article>

        <article className="simple-card">
          <span className="simple-card-index" aria-hidden="true">02</span>
          <span className="simple-label">Dinero en la cuenta</span>
          <strong className="simple-big">
            <AnimatedNumber value={risk.equity} format={money} />
          </strong>
          {sinceStart !== null ? (
            <span
              className={`simple-foot ${
                sinceStart > 0 ? "tone-good" : sinceStart < 0 ? "tone-bad" : ""
              }`}
              data-since-start
            >
              Desde el inicio: {sinceStart > 0 ? "+" : ""}
              {money(sinceStart)}
              {sinceStartPct !== null
                ? ` (${sinceStartPct > 0 ? "+" : ""}${sinceStartPct.toFixed(2)} %)`
                : ""}
            </span>
          ) : null}
          <span className="simple-hint">
            {position
              ? "Only closed operations: the open one does not change this figure yet."
              : ""}
            {closedTodayLabel(risk.daily_trades)}
            {position ? " · 1 en curso" : ""} ·{" "}
            {price !== null ? <>price ahora <LivePrice price={price} /></> : "priceless"}
          </span>
        </article>

        <article className="simple-card">
          <span className="simple-card-index" aria-hidden="true">03</span>
          <span className="simple-label">Operación abierta</span>
          {position ? (
            <>
              <strong className="simple-big">
                {sideLabel(position.side)} {position.units} u
              </strong>
              <span className={`simple-foot ${position.unrealized && position.unrealized > 0 ? "tone-good" : position.unrealized && position.unrealized < 0 ? "tone-bad" : ""}`}>
                {position.unrealized === null
                  ? `Entró a ${formatValue(position.entry_price, "price")}`
                  : position.unrealized === 0
                    ? "Right now it is at par: neither wins nor loses."
                    : `${position.unrealized > 0 ? "ganando" : "perdiendo"} ${money(Math.abs(position.unrealized))} ahora mismo`}
              </span>
              <span className="simple-hint">
                Entró a {formatValue(position.entry_price, "price")} · stop{" "}
                {formatValue(position.stop_price, "price")}
                {position.target_price !== null
                  ? ` · objetivo ${formatValue(position.target_price, "price")}`
                  : ""}
              </span>
            </>
          ) : (
            <>
              <strong className="simple-big muted-big">ninguna</strong>
              <span className="simple-foot">No hay dinero en risk ahora mismo</span>
              <span className="simple-hint">Cuando abra una, aparecerá aquí con su stop y su objetivo.</span>
            </>
          )}
        </article>
      </div>

      <DecisionNetwork reasoning={reasoning} live={live} />

      <section className="card simple-history">
        <header className="card-header">
          <h3>Últimos cierres</h3>
          <span className="badge">{session.label}</span>
        </header>
        {tradesError ? (
          <p className="empty tone-warn">
            No se pudo cargar el historial de operaciones. Lo que ves arriba en «Hoy» sigue
            siendo el dato del motor.
          </p>
        ) : trades.length === 0 ? (
          <p className="empty">
            {tradesLoaded ? "Todavía no cerró ninguna operación." : "Reading the latest closings…"}
          </p>
        ) : (
          <ul className="simple-list">
            {trades.slice(0, 5).map((trade) => {
              const pnl = toFinite(trade.pnl_net);
              const measured = pnl !== null;
              const side =
                trade.side === null || trade.side === undefined
                  ? "—"
                  : sideLabel(String(trade.side));
              const reason =
                trade.exit_reason === null || trade.exit_reason === undefined || trade.exit_reason === ""
                  ? "—"
                  : EXIT_WORD[String(trade.exit_reason)] ?? String(trade.exit_reason);
              return (
                <li key={String(trade.id ?? `${trade.side}-${trade.closed_ts}-${trade.pnl_net}`)}>
                  <span className="simple-list-side">{side}</span>
                  <span className="simple-list-when">{formatDateTime(String(trade.closed_ts))}</span>
                  <span className="simple-list-why">{reason}</span>
                  <strong
                    className={
                      measured ? (pnl > 0 ? "tone-good" : pnl < 0 ? "tone-bad" : "") : "muted"
                    }
                  >
                    {pnl === null ? "—" : `${pnl > 0 ? "+" : ""}${money(pnl)}`}
                  </strong>
                </li>
              );
            })}
          </ul>
        )}
        {trades.length > 0 ? (
          dayTrades.length > 0 ? (
            <RecapLine recap={summarize(dayTrades)} />
          ) : (
            <p className="simple-recap" data-recap-today>
              Hoy todavía no ha cerrado ninguna operación.
            </p>
          )
        ) : null}
        <footer className="simple-footer">
          <button type="button" className="btn btn-ghost" onClick={() => setMode("advanced")}>
            Ver todo (modo avanzado)
          </button>
          <span className="muted small">
            Aquí solo ves el resultado y por qué cerró. El bot opera en papel cuando lo
            reanudas.
          </span>
        </footer>
      </section>
    </div>
  );
}

export function RecapLine({ recap }: { recap: Recap }) {
  const reason = recap.mainReason ? EXIT_WORD[recap.mainReason] ?? recap.mainReason : null;
  return (
    <p className="simple-recap" data-recap>
      Hoy: <b>{recap.total}</b> {recap.total === 1 ? "operación" : "operaciones"} ·{" "}
      {/* Un cero en verde se lee como ganancia y un cero en rojo como pérdida. */}
      <b className={recap.wins > 0 ? "tone-good" : undefined}>{recap.wins}</b> a favor ·{" "}
      <b className={recap.losses > 0 ? "tone-bad" : undefined}>{recap.losses}</b> en contra.
      {recap.unmeasured > 0 ? (
        <>
          {" "}
          <b>{recap.unmeasured}</b> sin resultado medido.
        </>
      ) : null}
      {recap.losses > 0 ? <> La peor: <b className="tone-bad">{money(recap.worst)}</b>.</> : null}
      {reason ? <> Lo más habitual: {reason}.</> : null}
      {recap.fees > 0 ? (
        <>
          {" "}
          Las comisiones se llevaron <b className="tone-cost">{money(recap.fees)}</b>; sin ellas el día
          iría en{" "}
          <b className={recap.gross > 0 ? "tone-good" : recap.gross < 0 ? "tone-bad" : ""}>
            {recap.gross > 0 ? "+" : ""}
            {money(recap.gross)}
          </b>
          .
        </>
      ) : null}
    </p>
  );
}