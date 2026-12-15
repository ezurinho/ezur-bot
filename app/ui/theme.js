/* Theme: dark by default, one switch to light that survives a reload. */

/* ------------------------------------------------------------------- theme */
// Dark is the product default. Light only wins when the user picked it; the OS
// is not consulted, so a system light theme cannot repaint the dashboard.
const THEME_KEY = "btcquant.theme";

function applyTheme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  const btn = $("#theme-btn");
  if (btn) {
    btn.setAttribute("aria-pressed", String(dark));
    btn.title = dark ? "Switch to the light theme" : "Switch to the dark theme";
    const label = btn.querySelector(".tl");
    // The label names the theme the button switches to, not the current one.
    if (label) label.textContent = dark ? "light" : "dark";
  }
}

function toggleTheme() {
  const nowDark = document.documentElement.dataset.theme === "dark";
  const next = nowDark ? "light" : "dark";
  try { localStorage.setItem(THEME_KEY, next); } catch { /* private mode */ }
  applyTheme(!nowDark);
}

function initTheme() {
  let saved = null;
  try { saved = localStorage.getItem(THEME_KEY); } catch { /* private mode */ }
  applyTheme(saved === "light" ? false : true);
}
