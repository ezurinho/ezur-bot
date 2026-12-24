import type { EngineBannerInfo } from "../engineNotice";

/**
 * Fixed bar while the engine is stopped, paused or in error. It states the
 * condition on every page and ends when the engine runs again; the button
 * opens Start, where the state and the controls live.
 */
export function EngineBanner({
  info,
  onOpen,
}: {
  info: EngineBannerInfo;
  onOpen: () => void;
}) {
  return (
    <div
      className={`engine-banner engine-${info.tone}`}
      role="status"
      aria-live="polite"
      data-engine-banner={info.tone}
    >
      <span className={`led led-${info.tone === "bad" ? "stale" : "paused"}`} aria-hidden="true" />
      <p className="engine-banner-text">
        <b>{info.title}.</b> {info.detail}
      </p>
      <button type="button" className="btn btn-ghost" data-engine-banner-open onClick={onOpen}>
        {info.action}
      </button>
    </div>
  );
}
