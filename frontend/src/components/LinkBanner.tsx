import type { LinkBanner as LinkBannerInfo } from "../utils";

/**
 * Fixed banner while the link to the server is down. It goes outside the
 * `role="status"` of the toasts on purpose: it does not expire, and press «Retry»
 * reopen the websocket without reloading the page.
 */
export function LinkBanner({
  info,
  onRetry,
}: {
  info: LinkBannerInfo;
  onRetry: () => void;
}) {
  return (
    <div
      className={`link-banner link-${info.tone}`}
      role="status"
      aria-live="polite"
      data-link-tone={info.tone}
    >
      <span className={`led led-${info.tone === "bad" ? "stale" : "lag"}`} aria-hidden="true" />
      <p className="link-banner-text">
        <b>{info.title}.</b> {info.detail}
      </p>
      <button type="button" className="btn btn-ghost" onClick={onRetry}>
        Reintentar ahora
      </button>
    </div>
  );
}