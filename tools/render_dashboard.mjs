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
  { cwd: ROOT, env: { ...process.env, EZUR_RESTART_SUPERVISOR: "0", EZUR_AUTOSTART: "0" }, stdio: "ignore", windowsHide: true },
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
      await page.waitForSelector("[data-simple-hero]", { timeout: 15000 });
      await page.waitForTimeout(700);
      const file = path.join(OUT, `dashboard-${width}x${height}.png`);
      await page.screenshot({ path: file, fullPage: width < 500 });
      const metrics = await page.evaluate(() => ({
        overflowX: document.documentElement.scrollWidth > window.innerWidth,
        sentence: document.querySelector("[data-brain-sentence]")?.textContent,
        updateChip: document.querySelector(".update-chip")?.textContent,
      }));
      console.log(`${width}x${height}`, JSON.stringify(metrics));
      if (width === 1440) {
        // Essential home with the folded details open, and the Settings view.
        await page.locator("[data-simple-more] > summary").click();
        await page.waitForSelector("[data-brain] [data-brain-sentence]", { timeout: 15000 });
        await page.waitForTimeout(500);
        await page.screenshot({ path: path.join(OUT, "dashboard-more-1440x900.png"), fullPage: true });
        await page.locator("[data-simple-more] > summary").click();
        await page.getByRole("button", { name: "Settings" }).first().click();
        await page.waitForSelector("[data-simple-input]", { timeout: 15000 });
        await page.waitForTimeout(400);
        await page.screenshot({ path: path.join(OUT, "settings-essential-1440x900.png"), fullPage: true });
      }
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
    // Brain charts (0.2.13) driven by a closed book: the equity, drawdown and
    // risk series are computed from the same fixture trades as Record, so the
    // chart drawing is exercised even on a fresh paper profile. The normal
    // captures above keep the real (empty) engine state.
    {
      const baseBrain = await (await fetch(`http://127.0.0.1:${PORT}/api/brain`)).json();
      const book = [
        ["2026-12-12T16:26:00+00:00", 187.1],
        ["2026-12-13T11:02:00+00:00", -60.2],
        ["2026-12-15T18:40:00+00:00", 92.4],
        ["2026-12-16T09:15:00+00:00", -44.8],
        ["2026-12-17T21:05:00+00:00", 131.9],
        ["2026-12-18T16:26:00+00:00", 46.3],
      ];
      const initial = Number(baseBrain?.preset?.initial_capital || 0) || 25000;
      let equityValue = initial;
      let peak = initial;
      const equity = [];
      const drawdown = [];
      for (const [ts, pnl] of book) {
        equityValue = Math.round((equityValue + pnl) * 100) / 100;
        peak = Math.max(peak, equityValue);
        equity.push([ts, equityValue]);
        drawdown.push([ts, Math.round(((peak - equityValue) / peak) * 100 * 1000) / 1000]);
      }
      const risk = [
        ["2026-12-14T09:00:00+00:00", 1.0],
        ["2026-12-16T10:00:00+00:00", 0.75],
        ["2026-12-18T16:30:00+00:00", 0.5],
      ];
      const autoChanges = [
        {
          ts: "2026-12-18T16:30:00+00:00",
          line: "risk 0.75% -> 0.5% · trades/day 3 -> 2",
          changed: { risk_per_trade_pct: [0.75, 0.5], max_trades_per_day: [3, 2] },
          before: { risk_per_trade_pct: 0.75, max_trades_per_day: 3 },
          after: { risk_per_trade_pct: 0.5, max_trades_per_day: 2 },
          effect: "each trade risks 0.5% instead of 0.75% · up to 2 trades a day instead of 3",
          reasons: ["win rate 42% below the 50% line: half size"],
          numbers: { trades: 34, win_rate: 42.0, expectancy_r: 0.06, profit_factor: 1.08, drawdown_pct: 2.4, loss_streak: 3, volatility: 1.4, bucket: "close" },
        },
        {
          ts: "2026-12-16T10:00:00+00:00",
          line: "risk 1% -> 0.75%",
          changed: { risk_per_trade_pct: [1.0, 0.75] },
          before: { risk_per_trade_pct: 1.0 },
          after: { risk_per_trade_pct: 0.75 },
          effect: "each trade risks 0.75% instead of 1.0%",
          reasons: ["2 losses in a row: one step down"],
          numbers: { trades: 18, win_rate: 44.4, expectancy_r: 0.09, profit_factor: 1.12, drawdown_pct: 1.8, loss_streak: 2, volatility: 1.1, bucket: "midday" },
        },
      ];
      const payload = {
        ...baseBrain,
        decision: { ...baseBrain.decision, sentence: "Scanning paper: win rate 66.7%, risk 0.5% per trade.", tone: "ok", action: "trade", reasons: ["paper", "expectancy +0.4R"], panic: false },
        stats: { ...baseBrain.stats, trades: 6, win_rate: 0.667, expectancy_r: 0.4, profit_factor: 2.1 },
        today: { trades: 1, wins: 1, losses: 0, pnl: 46.3, best: 46.3, worst: 0, sentence: "1 trade today: won, up 46.", day: "2026-12-18" },
        preset: {
          ...baseBrain.preset,
          risk_per_trade_pct: 0.5,
          max_trades_per_day: 2,
          max_daily_loss_pct: 2.0,
          no_trade_after_consecutive_losses: 2,
          cooldown_minutes: 60,
          reasons: ["low win rate: half size, two trades, a 2 R daily guard and a cooldown after two losses"],
          base: { risk_per_trade_pct: 1.0, max_trades_per_day: 3, max_daily_loss_pct: 3.0 },
          basis: { trades: 34, min_sample: 10, win_rate_pct: 42.0, expectancy_r: 0.06, profit_factor: 1.08, drawdown_pct: 2.4, loss_streak: 3, volatility: 1.4, bucket: "midday", initial_capital: initial },
          explained: [
            { label: "edge", tone: "plain", text: "win rate 42.0% · expectancy +0.06R · profit factor 1.08 over 34 closed trades (step up from 55% and 0.15R, cut below 40%)" },
            { label: "risk history", tone: "bad", text: "drawdown 2.4% of 26,500 · worst losing streak 3 · R dispersion 1.40R (limits 20%, 3 losses, 1.5R)" },
            { label: "session", tone: "plain", text: "midday hour: no time trim" },
          ],
          forward: {
            trades: 6,
            min_trades: 40,
            profit_factor: 2.1,
            win_rate_pct: 66.7,
            expectancy_r: 0.4,
            min_profit_factor: 1.335,
            costs: "real and double",
            clears: false,
            text: "forward: 6 closed · PF 2.10 · 66.7% win · +0.40R · base preset stays (6/40 closed trades; the bar: 40 closed trades with PF above 1.335 on real and double costs)",
          },
        },
        risk_now: { risk_per_trade_pct: 0.5, max_trades_per_day: 2, max_daily_loss_pct: 2.0 },
        auto_mode: "auto",
        decisions: [
          { ts: "2026-12-18T16:30:00+00:00", kind: "auto", level: "info", message: "Auto preset applied: risk 0.5%, 2 trades a day, brake after 2 losses" },
          { ts: "2026-12-18T16:12:00+00:00", kind: "risk", level: "warn", message: "Trade skipped: daily loss guard 2R armed after 3 losses" },
          { ts: "2026-12-18T15:48:00+00:00", kind: "engine", level: "info", message: "Paper entry: BTC long, risk 0.5% of 26,500" },
        ],
        auto_changes: autoChanges,
        curves: { equity, drawdown, risk, equity_now: equity[equity.length - 1][1], drawdown_now_pct: drawdown[drawdown.length - 1][1], peak, points: equity.length },
      };
      for (const [width, height, mode] of [[1920, 1080, "simple"], [1440, 900, "simple"], [390, 844, "simple"], [1440, 900, "advanced"]]) {
        const ctx = await browser.newContext({ viewport: { width, height } });
        if (mode === "advanced") {
          await ctx.addInitScript(() => window.localStorage.setItem("ezur.ui.mode", "advanced"));
        }
        const page = await ctx.newPage();
        await page.route("**/api/brain**", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(payload) }));
        await page.goto(`http://127.0.0.1:${PORT}/`, { waitUntil: "networkidle" });
        if (mode === "simple") {
          await page.locator("[data-simple-more] > summary").click();
        } else {
          await page.waitForSelector("[data-brain-charts]", { timeout: 15000 });
        }
        await page.waitForSelector("[data-brain-charts] [data-brain-chart=\"equity\"] svg", { timeout: 15000 });
        await page.waitForTimeout(500);
        const file = path.join(OUT, `dashboard-book-${mode}-${width}x${height}.png`);
        await page.screenshot({ path: file, fullPage: width < 500 });
        const metrics = await page.evaluate(() => ({
          overflowX: document.documentElement.scrollWidth > window.innerWidth,
          charts: document.querySelectorAll("[data-brain-charts] svg").length,
          effect: document.querySelector("[data-auto-effect]")?.textContent,
          dd: document.querySelector('[data-brain-chart-now="drawdown"]')?.textContent,
        }));
        console.log(`brain-book ${mode} ${width}x${height}`, JSON.stringify(metrics));
        await ctx.close();
      }
    }
    // Record page (0.2.09): equity curve + daily P/L + Brain. The closed trades
    // come from a fixture so the chart is exercised even on a fresh paper book.
    const fixture = [
      [1, 187.1, "2026-12-12T16:26:00+00:00", "BTC", "long"],
      [2, -60.2, "2026-12-13T11:02:00+00:00", "ETH", "short"],
      [3, 92.4, "2026-12-15T18:40:00+00:00", "SOL", "long"],
      [4, -44.8, "2026-12-16T09:15:00+00:00", "BTC", "long"],
      [5, 131.9, "2026-12-17T21:05:00+00:00", "ETH", "long"],
      [6, 46.3, "2026-12-18T16:26:00+00:00", "BTC", "long"],
    ].map(([id, pnl, ts, symbol, side]) => ({
      id,
      symbol,
      side,
      units: 100,
      entry_price: 44000,
      exit_price: 44500,
      opened_ts: new Date(Date.parse(ts) - 6 * 3600 * 1000).toISOString(),
      closed_ts: ts,
      pnl_gross: pnl + 10,
      fees: 10,
      pnl_net: pnl,
      r_multiple: pnl / 100,
      exit_reason: pnl >= 0 ? "target" : "stop",
      mode: "paper",
    }));
    for (const [width, height, mode] of [
      [1920, 1080, "simple"],
      [1440, 900, "simple"],
      [390, 844, "simple"],
      [1440, 900, "advanced"],
    ]) {
      const ctx = await browser.newContext({ viewport: { width, height } });
      if (mode === "advanced") {
        await ctx.addInitScript(() => window.localStorage.setItem("ezur.ui.mode", "advanced"));
      }
      const page = await ctx.newPage();
      await page.route("**/api/trades**", (route) =>
        route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(fixture) }),
      );
      await page.goto(`http://127.0.0.1:${PORT}/`, { waitUntil: "networkidle" });
      if (mode === "simple") {
        await page.locator("[data-simple-hero]").waitFor({ state: "visible", timeout: 15000 });
        await page.locator("[data-simple-more] > summary").click();
      }
      const label = mode === "simple" ? "Record" : "History";
      await page.getByRole("button", { name: new RegExp(label) }).first().click();
      await page.waitForSelector('[data-record-chart="ready"]', { timeout: 15000 });
      await page.waitForTimeout(500);
      const file = path.join(OUT, `record-${mode}-${width}x${height}.png`);
      await page.screenshot({ path: file, fullPage: width < 500 });
      const metrics = await page.evaluate(() => ({
        overflowX: document.documentElement.scrollWidth > window.innerWidth,
        net: document.querySelector("[data-record-net]")?.textContent,
        winrate: document.querySelector("[data-record-winrate]")?.textContent,
        brain: Boolean(document.querySelector("[data-brain]")),
        days: document.querySelectorAll(".record-day").length,
      }));
      console.log(`record ${mode} ${width}x${height}`, JSON.stringify(metrics));
      await ctx.close();
    }
    // Auto Trading page (0.2.21): the preset that tunes itself, what changed
    // and why, and forward vs base. No apply button anywhere.
    {
      const baseBrain = await (await fetch(`http://127.0.0.1:${PORT}/api/brain`)).json();
      const autoChanges = [
        {
          ts: "2026-12-20T23:09:55+00:00",
          line: "risk 1% -> 0.5% · trades/day 3 -> 2 · daily loss 3% -> 2%",
          changed: { risk_per_trade_pct: [1.0, 0.5], max_trades_per_day: [3, 2], max_daily_loss_pct: [3.0, 2.0] },
          before: { risk_per_trade_pct: 1.0, max_trades_per_day: 3, max_daily_loss_pct: 3.0 },
          after: { risk_per_trade_pct: 0.5, max_trades_per_day: 2, max_daily_loss_pct: 2.0 },
          effect: "each trade risks 0.5% instead of 1.0% · up to 2 trades a day instead of 3",
          reasons: ["low win rate: half size, two trades, a 2 R daily guard and a cooldown after two losses"],
          numbers: { trades: 34, win_rate: 38.2, expectancy_r: 0.06, profit_factor: 1.08, drawdown_pct: 2.4, loss_streak: 3, volatility: 1.4, bucket: "midday" },
        },
        {
          ts: "2026-12-18T16:30:00+00:00",
          line: "risk 1.25% -> 1% · trades/day 4 -> 3",
          changed: { risk_per_trade_pct: [1.25, 1.0], max_trades_per_day: [4, 3] },
          before: { risk_per_trade_pct: 1.25, max_trades_per_day: 4 },
          after: { risk_per_trade_pct: 1.0, max_trades_per_day: 3 },
          effect: "each trade risks 1.0% instead of 1.25% · up to 3 trades a day instead of 4",
          reasons: ["losing streak of three or more: brake after two losses, a 2 R daily guard and a cooldown"],
          numbers: { trades: 18, win_rate: 44.4, expectancy_r: 0.09, profit_factor: 1.12, drawdown_pct: 1.8, loss_streak: 3, volatility: 1.1, bucket: "midday" },
        },
      ];
      const brain = {
        ...baseBrain,
        auto_mode: "auto",
        risk_now: { risk_per_trade_pct: 0.5, max_trades_per_day: 2, max_daily_loss_pct: 2.0 },
        auto_changes: autoChanges,
        decision: {
          sentence: "Scanning paper: waiting for confirmation (ADX 18 below 25), risk 0.5% per trade.",
          tone: "ok",
          action: "trade",
          reasons: ["paper", "expectancy +0.06R", "confirm: ADX 18 below 25"],
          panic: false,
          bucket: "midday",
        },
        feed: { ts: "2026-12-21T12:16:18+00:00", age_s: 42.0, state: "ok", text: "feed ok · last candle 42s ago" },
        forward_trades: [
          { ts: "2026-12-21T09:00:00+00:00", symbol: "BTC-USDT", side: "long", r: 1.9, pnl: 46.3, outcome: "win", exit_reason: "target" },
          { ts: "2026-12-20T17:00:00+00:00", symbol: "BTC-USDT", side: "short", r: -1.0, pnl: -24.5, outcome: "loss", exit_reason: "stop" },
          { ts: "2026-12-20T01:00:00+00:00", symbol: "BTC-USDT", side: "long", r: 1.85, pnl: 45.1, outcome: "win", exit_reason: "target" },
          { ts: "2026-12-19T09:00:00+00:00", symbol: "BTC-USDT", side: "long", r: -0.95, pnl: -23.2, outcome: "loss", exit_reason: "stop" },
          { ts: "2026-12-18T17:00:00+00:00", symbol: "BTC-USDT", side: "short", r: 1.7, pnl: 41.4, outcome: "win", exit_reason: "trail" },
        ],
        forward_equity: (() => {
          const rows = [
            ["2026-12-14T16:26:00+00:00", 187.1],
            ["2026-12-15T11:02:00+00:00", -60.2],
            ["2026-12-16T18:40:00+00:00", 92.4],
            ["2026-12-17T09:15:00+00:00", -44.8],
            ["2026-12-18T21:05:00+00:00", 131.9],
            ["2026-12-19T16:26:00+00:00", 46.3],
            ["2026-12-19T22:00:00+00:00", -23.2],
            ["2026-12-20T09:00:00+00:00", 45.1],
            ["2026-12-20T17:00:00+00:00", -24.5],
            ["2026-12-21T09:00:00+00:00", 46.3],
          ];
          const points = [];
          let running = 0;
          let best = 0;
          let worst = 0;
          for (const [ts, pnl] of rows) {
            running = Math.round((running + pnl) * 100) / 100;
            best = Math.max(best, running);
            worst = Math.min(worst, running);
            points.push({ ts, value: running });
          }
          return { points, trades: points.length, change: running, best, worst };
        })(),
        preset: {
          ...baseBrain.preset,
          risk_per_trade_pct: 0.5,
          max_trades_per_day: 2,
          max_daily_loss_pct: 2.0,
          no_trade_after_consecutive_losses: 2,
          cooldown_minutes: 60,
          reasons: ["low win rate: half size, two trades, a 2 R daily guard and a cooldown after two losses"],
          base: { risk_per_trade_pct: 1.0, max_trades_per_day: 3, max_daily_loss_pct: 3.0 },
          basis: { trades: 34, min_sample: 10, win_rate_pct: 38.2, expectancy_r: 0.06, profit_factor: 1.08, drawdown_pct: 2.4, loss_streak: 3, volatility: 1.4, bucket: "midday" },
          explained: [
            { label: "edge", tone: "bad", text: "win rate 38.2% · expectancy +0.06R · profit factor 1.08 over 34 closed trades (step up from 55% and 0.15R, cut below 40%)" },
            { label: "risk history", tone: "bad", text: "drawdown 2.4% of 26,500 · worst losing streak 3 · R dispersion 1.40R (limits 20%, 3 losses, 1.5R)" },
            { label: "session", tone: "plain", text: "midday hour: no time trim" },
          ],
          forward: {
            trades: 34,
            min_trades: 40,
            profit_factor: 1.08,
            win_rate_pct: 38.2,
            expectancy_r: 0.06,
            min_profit_factor: 1.335,
            costs: "real and double",
            clears: false,
            text: "forward: 34 closed · PF 1.08 · 38.2% win · +0.06R · base preset stays (34/40 closed trades; the bar: 40 closed trades with PF above 1.335 on real and double costs)",
          },
        },
      };
      const mode = {
        mode: "auto",
        live: true,
        changes: autoChanges,
        risk_now: brain.risk_now,
      };
      // Auto Trading is an Advanced view since 0.2.27.
      for (const [width, height] of [[1920, 1080], [1440, 900], [390, 844]]) {
        const ctx = await browser.newContext({ viewport: { width, height } });
        await ctx.addInitScript(() => window.localStorage.setItem("ezur.ui.mode", "advanced"));
        const page = await ctx.newPage();
        await page.route("**/api/brain**", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(brain) }));
        await page.route("**/api/auto-mode**", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(mode) }));
        await page.goto(`http://127.0.0.1:${PORT}/`, { waitUntil: "networkidle" });
        await page.getByRole("button", { name: /Auto Trading/ }).first().click();
        await page.waitForSelector("[data-auto-trading]", { timeout: 15000 });
        // Default view is Simple; capture it before switching to Advanced.
        await page.waitForSelector("[data-auto-trading-progress]", { timeout: 15000 });
        await page.waitForTimeout(500);
        const simpleFile = path.join(OUT, `auto-trading-simple-${width}x${height}.png`);
        await page.screenshot({ path: simpleFile, fullPage: width < 500 });
        const simpleMetrics = await page.evaluate(() => ({
          overflowX: document.documentElement.scrollWidth > window.innerWidth,
          view: document.querySelector("[data-auto-trading]")?.getAttribute("data-view") ?? null,
          feed: document.querySelector("[data-auto-feed]")?.textContent?.trim() ?? null,
          clock: document.querySelector("[data-auto-feed-clock]")?.textContent?.trim() ?? null,
          progress: Boolean(document.querySelector("[data-auto-trading-progress]")),
        }));
        console.log(`auto-trading-simple ${width}x${height}`, JSON.stringify(simpleMetrics));
        await page.locator('[data-auto-view="advanced"]').click();
        await page.waitForSelector("[data-auto-trading-preset] .auto-grid", { timeout: 15000 });
        await page.waitForTimeout(500);
        const file = path.join(OUT, `auto-trading-${width}x${height}.png`);
        await page.screenshot({ path: file, fullPage: width < 500 });
        const metrics = await page.evaluate(() => ({
          overflowX: document.documentElement.scrollWidth > window.innerWidth,
          view: document.querySelector("[data-auto-trading]")?.getAttribute("data-view") ?? null,
          fromBase: document.querySelector("[data-auto-from-base]")?.textContent,
          forward: Boolean(document.querySelector("[data-auto-trading-forward]")),
          progress: Boolean(document.querySelector("[data-auto-trading-progress]")),
          blocked: Boolean(document.querySelector("[data-auto-blocked]")),
          forwardRows: document.querySelectorAll("[data-forward-row]").length,
          eqPoints: document.querySelector("[data-auto-equity]")?.getAttribute("data-equity-points") ?? null,
          eqChange: document.querySelector("[data-auto-equity]")?.getAttribute("data-equity-change") ?? null,
          eqLine: Boolean(document.querySelector("[data-auto-equity] .auto-spark-line")),
          feed: document.querySelector("[data-auto-feed]")?.textContent?.trim() ?? null,
          feedState: document.querySelector("[data-auto-feed]")?.getAttribute("data-feed-state") ?? null,
          changes: document.querySelectorAll("[data-auto-change]").length,
          applyButtons: document.querySelectorAll("[data-auto-trading] [data-auto-apply]").length,
        }));
        console.log(`auto-trading ${width}x${height}`, JSON.stringify(metrics));
        await ctx.close();
      }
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
