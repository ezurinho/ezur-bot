// Headless render of the dashboard at 1920x1080, 1440x900 and 390x844.
// Starts a throwaway server (temp profile + temp db), opens headless Chrome with
// its own temp profile, screenshots the simple home page (brain panel visible)
// and writes docs/renders/dashboard-<size>.png. No visible window opens.
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1")), "..");
const OUT = path.join(ROOT, "docs", "renders");
const require = createRequire(import.meta.url);
let playwright;
try {
  playwright = require(path.join(ROOT, "..", "_nitro-wraith-round1", "node_modules", "playwright"));
} catch {
  playwright = require("playwright");
}
const PORT = 18790;
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ezur-render-"));
const profile = path.join(tmp, "profile");
fs.mkdirSync(profile, { recursive: true });
fs.writeFileSync(
  path.join(profile, "config.json"),
  JSON.stringify({
    auto_start: false,
    feed: { provider: "simulated", loop_sessions: true, replay_speed: 200 },
  }),
);

const server = spawn(
  "python",
  ["run.py", "--port", String(PORT), "--profile", profile],
  { cwd: ROOT, env: { ...process.env, EZUR_RESTART_SUPERVISOR: "0", EZUR_AUTOSTART: "0" }, stdio: "ignore" },
);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitUp() {
  for (let i = 0; i < 120; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}/api/health`);
      if (res.ok) return true;
    } catch {
      /* not up yet */
    }
    await sleep(500);
  }
  return false;
}

async function main() {
  const ok = await waitUp();
  if (!ok) throw new Error("server did not start");
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await playwright.chromium.launch({ headless: true });
  try {
    const sizes = [
      [1920, 1080],
      [1440, 900],
      [390, 844],
    ];
    for (const [width, height] of sizes) {
      const ctx = await browser.newContext({ viewport: { width, height } });
      const page = await ctx.newPage();
      await page.goto(`http://127.0.0.1:${PORT}/`, { waitUntil: "networkidle" });
      await page.waitForSelector("[data-brain]", { timeout: 15000 });
      await page.waitForFunction(() => {
        const s = document.querySelector("[data-brain-sentence]");
        return s && !/Reading the brain/.test(s.textContent || "");
      }, { timeout: 15000 });
      await page.waitForTimeout(600);
      const file = path.join(OUT, `dashboard-${width}x${height}.png`);
      await page.screenshot({ path: file });
      const metrics = await page.evaluate(() => ({
        overflowX: document.documentElement.scrollWidth > window.innerWidth,
        sentence: document.querySelector("[data-brain-sentence]")?.textContent,
        updateChip: document.querySelector(".update-chip")?.textContent,
      }));
      console.log(`${width}x${height}`, JSON.stringify(metrics));
      await ctx.close();
    }
    // Advanced mode: the same Start page with the Brain panel on top.
    for (const [width, height] of sizes) {
      const ctx = await browser.newContext({ viewport: { width, height } });
      await ctx.addInitScript(() => window.localStorage.setItem("ezur.ui.mode", "advanced"));
      const page = await ctx.newPage();
      await page.goto(`http://127.0.0.1:${PORT}/`, { waitUntil: "networkidle" });
      await page.waitForSelector("[data-brain]", { timeout: 15000 });
      await page.waitForFunction(() => {
        const s = document.querySelector("[data-brain-sentence]");
        return s && !/Reading the brain/.test(s.textContent || "");
      }, { timeout: 15000 });
      await page.waitForTimeout(600);
      const file = path.join(OUT, `dashboard-advanced-${width}x${height}.png`);
      await page.screenshot({ path: file });
      const metrics = await page.evaluate(() => ({
        overflowX: document.documentElement.scrollWidth > window.innerWidth,
        brain: Boolean(document.querySelector("[data-brain]")),
        sentence: document.querySelector("[data-brain-sentence]")?.textContent,
        title: document.querySelector(".page-title")?.textContent,
      }));
      console.log(`advanced ${width}x${height}`, JSON.stringify(metrics));
      await ctx.close();
    }
  } finally {
    await browser.close();
  }
}

main()
  .catch((error) => {
    console.error("render failed:", error.message);
    process.exitCode = 1;
  })
  .finally(async () => {
    try {
      server.kill();
    } catch {
      /* already gone */
    }
    await sleep(300);
    fs.rmSync(tmp, { recursive: true, force: true });
  });
