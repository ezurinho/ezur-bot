import { useState } from "react";

const KEY = "ezur.ui.onboarding";

/**
 * Three sentences for someone who has never seen this screen.
 *
 * It appears only in basic mode, once, and disappears for good when dismissed:
 * a tutorial that comes back every reload is an apology, not a feature.
 */
export function Onboarding() {
  const [visible, setVisible] = useState(() => {
    try {
      return window.localStorage.getItem(KEY) !== "dismissed";
    } catch {
      return true;
    }
  });

  if (!visible) return null;

  const dismiss = () => {
    setVisible(false);
    try {
      window.localStorage.setItem(KEY, "dismissed");
    } catch {
      /* if storage is blocked the card simply shows again next time */
    }
  };

  return (
    <section className="onboarding" aria-label="How it works">
      <div className="onboarding-steps">
        <div>
          <span className="onboarding-num">1</span>
          <b>Alone, without you</b>
          <p>When you resume it, it trades on paper with real prices. It doesn't move your money.</p>
        </div>
        <div>
          <span className="onboarding-num">2</span>
          <b>With limits</b>
          <p>If you lose the most for the day, you stop opening trades. You decide that maximum in Settings.</p>
        </div>
        <div>
          <span className="onboarding-num">3</span>
          <b>Smokeless</b>
          <p>
            The included strategy is not validated: you may lose. The real result is in the
            account card; the detail, in Statistics.
          </p>
        </div>
      </div>
      <button type="button" className="btn btn-ghost onboarding-close" onClick={dismiss}>
        Entendido
      </button>
    </section>
  );
}