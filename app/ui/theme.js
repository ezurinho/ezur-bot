/* Theme: follow the system, or force dark. */

/* ------------------------------------------------------------------- theme */
// "auto" follows the OS; "dark" forces it. Only dark needs forcing, so there is
// no light override to get out of sync with the prefers-color-scheme blocks.
const THEME_KEY = "btcquant.theme";

function applyTheme(mode) {
  const osDark = matchMedia("(prefers-color-scheme: dark)").matches;
  // `forced` decides the attribute; `dark` is the resulting appearance, which is
  // what the button must report even when the OS is the one making it dark.
  const forced = mode === "dark";
  const dark = forced || osDark;
  if (forced) document.documentElement.dataset.theme = "dark";
  else delete document.documentElement.dataset.theme;
  const btn = $("#theme-btn");
  if (btn) {
    const label = !dark ? "Dark" : forced ? "Dark active" : "Dark system";
    btn.setAttribute("aria-pressed", String(dark));
    btn.title = forced ? "Follow the system topic again" : "Force dark theme";
    btn.querySelector(".tl").textContent = label;
  }
}

function toggleTheme() {
  const nowDark = document.documentElement.dataset.theme === "dark";
  const next = nowDark ? "auto" : "dark";
  try { localStorage.setItem(THEME_KEY, next); } catch { /* private mode */ }
  applyTheme(next);
}

function initTheme() {
  let saved = null;
  try { saved = localStorage.getItem(THEME_KEY); } catch { /* private mode */ }
  const mode = saved === "dark" ? "dark" : "auto";
  applyTheme(mode);
  if (mode === "auto") {
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => applyTheme("auto"));
  }
}

