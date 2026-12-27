import { useEffect, useRef, useState } from "react";
import { ACCENT_PRESETS, THEMES, useTheme } from "../theme";

/**
 * Theme picker: swatches, one click, no modal.
 *
 * The swatch shows the theme's own surface and accent, so the choice is visual
 * before it is verbal. Below the themes, the operator can follow the system and
 * pick any accent; both are preferences, so both are remembered.
 * It closes on Escape, on outside click and after picking.
 */
export function ThemePicker() {
  const { theme, choice, setTheme, accent, setAccent, definition } = useTheme();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const currentAccent = accent ?? definition.swatch[1];

  return (
    <div className="theme-picker" ref={rootRef}>
      <button
        type="button"
        className="icon-btn"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-haspopup="true"
        aria-label={`Theme: ${definition.label}${choice === "auto" ? "(automatic)" : ""}`}
        title={`Theme: ${definition.label}${choice === "auto" ? "(automatic)" : ""}`}
        data-theme-toggle
      >
        <span className="theme-dot" style={{ background: currentAccent }} aria-hidden="true" />
        <span className="theme-dot" style={{ background: definition.swatch[2] }} aria-hidden="true" />
      </button>

      {open ? (
        <div className="theme-popover" role="menu" aria-label="Themes">
          <button
            type="button"
            role="menuitemradio"
            aria-checked={choice === "auto"}
            className={choice === "auto" ? "theme-option active" : "theme-option"}
            onClick={() => {
              setTheme("auto");
              setOpen(false);
            }}
            data-theme-option="auto"
          >
            <span className="theme-swatch" aria-hidden="true">
              <i style={{ background: "#050806" }} />
              <i style={{ background: "#f4f6fa" }} />
              <i style={{ background: currentAccent }} />
            </span>
            <span className="theme-text">
              <b>Automatic</b>
              <small>follows the system · light during the day, dark at night</small>
            </span>
            {choice === "auto" ? <span className="theme-check">✓</span> : null}
          </button>

          {THEMES.map((item) => (
            <button
              key={item.id}
              type="button"
              role="menuitemradio"
              aria-checked={item.id === choice}
              className={item.id === choice ? "theme-option active" : "theme-option"}
              onClick={() => {
                setTheme(item.id);
                setOpen(false);
              }}
              data-theme-option={item.id}
            >
              <span className="theme-swatch" aria-hidden="true">
                <i style={{ background: item.swatch[0] }} />
                <i style={{ background: item.swatch[1] }} />
                <i style={{ background: item.swatch[2] }} />
              </span>
              <svg className="theme-preview" viewBox="0 0 44 18" aria-hidden="true" data-theme-preview={item.id}>
                <rect x="0" y="0" width="44" height="18" rx="3" fill={item.swatch[0]} />
                <line x1="7" y1="13" x2="7" y2="6" stroke={item.swatch[2]} strokeWidth="1.2" />
                <rect x="5.5" y="8" width="3" height="4" fill={item.swatch[2]} />
                <line x1="17" y1="11" x2="17" y2="4" stroke={item.swatch[1]} strokeWidth="1.2" />
                <rect x="15.5" y="5" width="3" height="5" fill={item.swatch[1]} />
                <line x1="27" y1="14" x2="27" y2="8" stroke={item.swatch[2]} strokeWidth="1.2" />
                <rect x="25.5" y="9" width="3" height="4" fill={item.swatch[2]} />
                <polyline points="33,12 37,9 41,6" fill="none" stroke={item.swatch[1]} strokeWidth="1.4" />
              </svg>
              <span className="theme-text">
                <b>{item.label}</b>
                <small>{item.hint}</small>
              </span>
              {item.id === theme && item.id === choice ? <span className="theme-check">✓</span> : null}
            </button>
          ))}

          <div className="theme-accent" role="group" aria-label="Accent color">
            <div className="theme-accent-head">
              <span>Accent</span>
              <button
                type="button"
                className="chip"
                onClick={() => setAccent(null)}
                disabled={accent === null}
                data-accent-reset
              >
                reset
              </button>
            </div>
            <div className="theme-accent-row">
              {ACCENT_PRESETS.map((preset) => (
                <button
                  key={preset.value}
                  type="button"
                  className={accent === preset.value ? "accent-dot active" : "accent-dot"}
                  style={{ background: preset.value }}
                  aria-label={`Accent ${preset.label}`}
                  aria-pressed={accent === preset.value}
                  title={preset.label}
                  onClick={() => setAccent(preset.value)}
                  data-accent={preset.value}
                />
              ))}
              <label className="accent-custom" title="Any color">
                <input
                  type="color"
                  aria-label="Custom accent color"
                  value={currentAccent}
                  onChange={(event) => setAccent(event.target.value)}
                  data-accent-input
                />
                <span aria-hidden="true">+</span>
              </label>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}