import type { ConnectionState } from "../api";
import type { SnapshotData } from "../types";
import { Logo } from "./Logo";
import { useClock } from "./Sparkline";
import {
  marketFreshness,
  phaseLabel,
  qualityLabel,
  sessionWindow,
  snapshotAgeLabel,
  statusLabel,
} from "../utils";
import { useUiMode } from "../mode";
import { ThemePicker } from "./ThemePicker";
import { VersionBadge } from "./VersionBadge";
import { AnimatedNumber } from "./AnimatedNumber";
import { usePrevious } from "../motion";

interface Props {
  snapshot: SnapshotData | null;
  connection: ConnectionState;
  lastUpdateMs?: number | null;
  onOpenPalette: () => void;
  onHome?: () => void;
}

function money(value: number, signed = false): string {
  const sign = signed && value > 0 ? "+" : "";
  return `${sign}${value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

/** The HUD rounds to whole dollars; the tooltip keeps the cents. */
function exactMoney(value: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

/** The primary quote, flashing on change so a tick is visible without reading. */
function PriceFlash({ price }: { price: number | undefined }) {
  const previous = usePrevious(price);
  if (price === undefined) return null;
  const direction =
    previous === undefined || previous === price ? "" : price > previous ? "up" : "down";
  return (
    <div className="hud-group price-flash" data-price-flash>
      <span className="hud-label">price</span>
      <span key={price} className={`hud-value hud-price ${direction ? `flash-${direction}` : ""}`}>
        {price.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
      </span>
    </div>
  );
}

export function TopBar({ snapshot, connection, lastUpdateMs = null, onOpenPalette, onHome }: Props) {
  // Before the first state it is not known if the engine is running or what mode it is in:
  // "stopped" and "paper" would be two made-up statements, just below a
  // connection that still says “connecting.”
  const loaded = snapshot !== null;
  const status = snapshot?.status ?? "stopped";
  const mode = snapshot?.mode ?? "paper";
  const session = snapshot?.session;
  const sessionHours = session ? sessionWindow(session.open_ts, session.close_ts) : null;
  const quality = snapshot?.data.quality ?? "unknown";
  // Before the first snapshot there is no equity to show: a 0.00 on the HUD is
  // It reads as “the account is at zero,” not as “I don't know yet.”
  const equity = snapshot?.risk.equity ?? null;
  const dailyPnl = snapshot?.risk.daily_pnl ?? null;
  const now = useClock();
  const fresh = marketFreshness(snapshot?.data.last_bar_ts ?? null, now.getTime(), snapshot?.strategy?.timeframe);
  const silent = snapshotAgeLabel(connection, lastUpdateMs, now.getTime());
  // A frozen snapshot is not "running": with the link closed or the socket
  // silent the header says offline, and the Live chip never shows on old data.
  const stale = connection === "closed" || silent !== null;
  const { isSimple, setMode } = useUiMode();
  const primary = snapshot?.instruments.find((item) => item.role === "primary")?.symbol;
  const price = primary ? (snapshot?.quotes[primary]?.last ?? undefined) : undefined;

  const brand = (
    <>
      <span className="brand-mark">
        <Logo size={30} />
      </span>
      <span className="brand-text">
        <span className="brand-name">ezur bot</span>
        <span className="brand-sub">paper ledger</span>
      </span>
    </>
  );

  return (
    <header className="top-bar">
      <h1 className="sr-only">ezur bot trading terminal</h1>
      <div className="top-bar-left">
        {onHome ? (
          <button type="button" className="brand brand-btn" onClick={onHome} title="Go to Start">
            {brand}
          </button>
        ) : (
          <div className="brand">{brand}</div>
        )}

        <div className="hud-group status-group" title={loaded ? undefined : "Waiting for the first state of the engine"}>
          <span className={`led${loaded && !stale ? ` led-${status}` : stale ? " led-stopped" : ""}`} aria-hidden="true" />
          <span className="hud-value" data-engine-status={loaded ? (stale ? "offline" : status) : "loading"}>
            {loaded ? (stale ? "offline" : statusLabel(status)) : "—"}
          </span>
        </div>

        <span className="badge badge-mode" title={loaded ? `mode ${mode}` : "Waiting for the first state of the engine"}>
          {loaded ? mode : "—"}
        </span>
        <span
          className="stamp-badge top-stamp"
          data-paper-stamp
          title="Paper money only: no real order is placed"
        >
          Paper only
        </span>
        <span className="hud-sep" aria-hidden="true" />
        <div className="hud-group equity-group">
          <span className="hud-label">equity</span>
          {equity === null ? (
            <span className="hud-value hud-value-lg" title="Waiting for the first state of the engine">
              —
            </span>
          ) : (
            <AnimatedNumber
              value={equity}
              format={(value) => money(value)}
              title={exactMoney(equity)}
              className={`hud-value hud-value-lg ${dailyPnl !== null && dailyPnl > 0 ? "tone-good" : dailyPnl !== null && dailyPnl < 0 ? "tone-bad" : ""}`}
            />
          )}
        </div>
        <div className="hud-group pnl-group">
          <span className="hud-label">p&l day</span>
          {dailyPnl === null ? (
            <span className="hud-value hud-value-lg" title="Waiting for the first state of the engine">
              —
            </span>
          ) : (
            <AnimatedNumber
              value={dailyPnl}
              format={(value) => money(value, true)}
              title={exactMoney(dailyPnl)}
              className={`hud-value hud-value-lg ${dailyPnl > 0 ? "tone-good" : dailyPnl < 0 ? "tone-bad" : ""}`}
            />
          )}
        </div>
        <PriceFlash price={price} />
      </div>

      <div className="top-bar-right">
        <div className="mode-switch" role="group" aria-label="Detail level">
          <span className="mode-thumb" data-mode={isSimple ? "simple" : "advanced"} aria-hidden="true" />
          <button
            type="button"
            className={isSimple ? "mode-option active" : "mode-option"}
            onClick={() => setMode("simple")}
            aria-pressed={isSimple}
            data-mode-option="simple"
          >
            Simple
          </button>
          <button
            type="button"
            className={!isSimple ? "mode-option active" : "mode-option"}
            onClick={() => setMode("advanced")}
            aria-pressed={!isSimple}
            data-mode-option="advanced"
          >
            Advanced
          </button>
        </div>
        <span className="hud-sep" aria-hidden="true" />
        <div
          className="hud-group session-group"
          title={
            session && sessionHours
              ? `${session.label}: ${sessionHours.local} (${sessionHours.utc} UTC)`
              : undefined
          }
        >
          <span className="hud-label">session</span>
          <span className="hud-value">
            {!loaded ? "—" : session ? `${session.label} · ${phaseLabel(session.phase)}` : "No Session"}
          </span>
        </div>
        {!isSimple || stale || fresh.tone !== "live" ? (
          <div className="feed-group">
            {!isSimple && snapshot ? (
              <span
                className="badge"
                title="Market data provider"
                data-provider={snapshot.data.provider}
              >
                {snapshot.data.provider}
              </span>
            ) : null}
            {!isSimple ? (
              <span className={`badge badge-quality-${quality}`} title={`feed quality: ${quality}`}>
                {qualityLabel(quality)}
              </span>
            ) : null}
            {/* Simple mode hides the detail, but a feed with no candle must stay
                visible: "online" only says the socket is open. */}
            {stale || !isSimple || fresh.tone !== "live" ? (
              <span
                className={`fresh-chip fresh-${stale ? "stale" : fresh.tone}`}
                title={stale ? "No data is arriving: these figures are frozen" : "Age of the last candle received from the market"}
                data-freshness={stale ? "offline" : fresh.tone}
              >
                {stale ? "offline" : fresh.label}
              </span>
            ) : null}
          </div>
        ) : null}
        <span className={`badge badge-connection-${connection}`} data-connection={connection}>
          <span
            className={`led led-${connection === "open" ? "running" : connection === "closed" ? "stopped" : "paused"}`}
            aria-hidden="true"
          />
          {connection === "open" ? "online" : connection === "closed" ? "offline" : "connecting"}
        </span>
        {silent ? (
          <span
            className="fresh-chip fresh-stale"
            title="No snapshot has arrived on the open socket"
            data-snapshot-age
          >
            {silent}
          </span>
        ) : null}
        <VersionBadge />
        {!isSimple ? (
          <>
            <span className="hud-sep" aria-hidden="true" />
            <span className="hud-clock" aria-label="local time">
              {now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
            </span>
            <button
              type="button"
              className="icon-btn palette-trigger"
              onClick={onOpenPalette}
              aria-label="Open command palette"
              title="Command palette (Ctrl+K)"
              data-palette-trigger
            >
              <kbd>⌘</kbd>
              <kbd>K</kbd>
            </button>
            <ThemePicker />
          </>
        ) : null}
      </div>
    </header>
  );
}