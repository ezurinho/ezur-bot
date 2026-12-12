import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import { existsSync, readFileSync, rmSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

const ROOT = new URL("..", import.meta.url).pathname;
const PORT = 4188;
const BASE = `http://127.0.0.1:${PORT}`;
const DOWNLOAD = join("/tmp", `ezur-report-${process.pid}.txt`);
const CANDIDATES = [
  process.env.CHROME_PATH,
  join(homedir(), ".cache/ms-playwright/chromium-1255/chrome-linux64/chrome"),
  "/usr/bin/chromium",
  "/usr/bin/google-chrome",
].filter(Boolean);
const executablePath = CANDIDATES.find((path) => existsSync(path));
if (!executablePath) throw new Error("no Chrome found; set CHROME_PATH");

const localDay = (date = new Date()) => {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
};
const now = new Date();
const open = new Date(now.getFullYear(), now.getMonth(), now.getDate()).toISOString();
const closed = new Date(now.getTime() - 60_000).toISOString();

const snapshot = {
  status: "running",
  mode: "paper",
  session: {
    id: `${localDay()}:CRYPTO24`,
    label: "CRYPTO24",
    is_open: true,
    open_ts: open,
    close_ts: new Date(now.getFullYear(), now.getMonth(), now.getDate(), 23, 59, 59).toISOString(),
    phase: "open",
  },
  data: {
    provider: "okx",
    quality: "ok",
    last_bar_ts: new Date(now.getTime() - 30_000).toISOString(),
    staleness_ms: 30_000,
    bars_available: 8,
  },
  instruments: [
    {
      symbol: "BTC",
      role: "primary",
      enabled: true,
      tick_size: 0.01,
      tick_value: 0.00001,
      point_value: null,
      currency: "USDT",
      decimals: 2,
    },
  ],
  quotes: {
    BTC: {
      last: 59_417.2,
      bid: 59_417.1,
      ask: 59_417.2,
      change: 40.9,
      change_pct: 0.07,
      ts: closed,
    },
  },
  chart: { primary: "BTC", timeframe: "15m", timeframes: ["15m"], candles: [], series: [], zones: [], markers: [] },
  strategy: {
    id: "reference",
    name: "Reference (unvalidated)",
    version: "0.1.0",
    state: "idle",
    state_label: "Engine stopped",
    phases: [],
    metrics: {},
    signal: null,
    rejection: null,
    rejections: {},
  },
  position: null,
  orders: [],
  risk: {
    equity: 25_008,
    open_risk: 0,
    daily_pnl: 8,
    daily_trades: 3,
    blocked: false,
    block_reason: null,
    block_count: 0,
    limits: {
      initial_capital: 25_000,
      risk_per_trade_pct: 1.06,
      max_daily_loss_pct: 2,
      daily_loss_limit: 500,
      max_trades_per_day: 8,
      loss_streak_cooldown_min: 240,
    },
  },
  promotion: null,
  stats: { closed: { trades: 3 }, equity: [] },
  day_stats: { trades: 3 },
  rejections: {},
  settings: {},
  ui: { panels: [], theme: "dark", locale: "en" },
};

const trades = [
  { id: 1, symbol: "BTC", closed_ts: closed, pnl_net: 12, fees: 1, exit_reason: "target" },
  { id: 2, symbol: "BTC", closed_ts: new Date(now.getTime() - 120_000).toISOString(), pnl_net: -4, fees: 1, exit_reason: "stop" },
  { id: 3, symbol: "ETH", closed_ts: new Date(now.getTime() - 180_000).toISOString(), pnl_net: 0, fees: 1, exit_reason: "manual" },
];

const server = spawn(
  process.execPath,
  [join(ROOT, "node_modules/vite/bin/vite.js"), "preview", "--host", "127.0.0.1", "--port", String(PORT), "--strictPort"],
  { cwd: ROOT, stdio: "ignore" },
);
const stop = () => {
  server.kill("SIGTERM");
  rmSync(DOWNLOAD, { force: true });
};
process.on("exit", stop);

for (let attempt = 0; attempt < 50; attempt += 1) {
  try {
    const response = await fetch(BASE);
    if (response.ok) break;
  } catch {
    await sleep(200);
  }
  if (attempt === 49) throw new Error("the preview server did not start");
}

const browser = await chromium.launch({ executablePath, headless: true });
try {
  const context = await browser.newContext({ acceptDownloads: true });
  const page = await context.newPage();
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/status") {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ type: "snapshot", v: 1, ts: closed, data: snapshot }),
      });
    }
    if (url.pathname === "/api/trades") {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(trades) });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
  });

  await page.goto(BASE, { waitUntil: "networkidle" });
  const button = page.locator("[data-daily-report]");
  await button.waitFor({ state: "visible", timeout: 15_000 });
  const downloadPromise = page.waitForEvent("download", { timeout: 15_000 });
  await button.click();
  const download = await downloadPromise;
  await download.saveAs(DOWNLOAD);
  const name = download.suggestedFilename();
  const text = readFileSync(DOWNLOAD, "utf8");
  const expectedDay = localDay();

  if (name !== `ezur-daily-${expectedDay}.txt`) throw new Error(`wrong file name: ${name}`);
  if (!text.includes(`Day: ${expectedDay}`)) throw new Error("wrong local day in the report");
  if (!text.includes("Operations: 3")) throw new Error("wrong operation count");
  if (!text.includes("Net: 8")) throw new Error("wrong net result");
  if (!text.includes("made by ezur")) throw new Error("missing maker line");
  console.log(`real browser: ${name} downloaded and checked`);
  console.log(text.split("\n").slice(0, 5).join(" | "));
} finally {
  await browser.close();
}

server.kill("SIGKILL");
process.exit(0);
