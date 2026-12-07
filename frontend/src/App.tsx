import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Sidebar, SIMPLE_VIEWS, VIEWS } from "./components/Sidebar";
import { TopBar } from "./components/TopBar";
import { LinkBanner } from "./components/LinkBanner";
import { StoreProvider, useStore } from "./store";
import { DashboardPage } from "./pages/Dashboard";
import { ChartPage } from "./pages/Chart";
import { OperationsPage } from "./pages/Operations";
import { HistoryPage } from "./pages/History";
import { StatsPage } from "./pages/Stats";
import { ConfigPage } from "./pages/Config";
import { ConsolePage } from "./pages/Console";
import { SimpleDashboard } from "./pages/SimpleDashboard";
import { SimpleSettings } from "./pages/SimpleSettings";
import { LabPage } from "./pages/Lab";
import { UiModeProvider, useUiMode } from "./mode";
import { ThemeProvider, THEMES, useTheme } from "./theme";
import { ToastProvider, useToast } from "./toast";
import { CommandPalette, type PaletteItem } from "./components/CommandPalette";
import { Shortcuts } from "./components/Shortcuts";
import { api } from "./api";
import { useClock } from "./components/Sparkline";
import { marketFreshness, connectionNotice, stallNotice, linkBanner, type Freshness } from "./utils";

const PAGES: Record<string, () => JSX.Element> = {
  home: DashboardPage,
  chart: ChartPage,
  operations: OperationsPage,
  history: HistoryPage,
  stats: StatsPage,
  lab: LabPage,
  config: ConfigPage,
  console: ConsolePage,
  settings: SimpleSettings,
  simple_home: SimpleDashboard,
};

function Shell() {
  const { snapshot, connection, lastUpdate, refresh } = useStore();
  const { isSimple, setMode } = useUiMode();
  const { setTheme } = useTheme();
  const { push } = useToast();
  const [view, setView] = useState("home");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);

  // The clock matters even if snapshots don't arrive: it's what makes “the
  // The last candle is from 40 minutes ago" in an alert without waiting for the next tick.
  const now = useClock(15_000);
  const linkTick = useClock(5_000);
  const link = linkBanner(connection, lastUpdate, linkTick.getTime());
  const fresh = marketFreshness(snapshot?.data.last_bar_ts ?? null, now.getTime());
  const feedTone = useRef<Freshness["tone"] | undefined>(undefined);

  useEffect(() => {
    const notice = stallNotice(feedTone.current, fresh.tone, fresh.label);
    feedTone.current = fresh.tone;
    if (notice) push({ ...notice, ttl: 8000 });
  }, [fresh.tone, fresh.label, push]);

  const linkDown = useRef(false);
  useEffect(() => {
    const { notice, down } = connectionNotice(linkDown.current, connection);
    linkDown.current = down;
    if (notice) push({ ...notice, ttl: 8000 });
  }, [connection, push]);

  // A warning when closing a trade: The engine wins or loses without anyone watching.
  // No amount, because the result is not yet in the snapshot at that tick and
  // A filler "+0.00" would be a made-up figure.
  const tradesSeen = useRef<number | null>(null);
  const tradesToday = snapshot?.risk.daily_trades ?? null;
  useEffect(() => {
    if (tradesToday === null) return;
    const previous = tradesSeen.current;
    tradesSeen.current = tradesToday;
    if (previous === null || tradesToday <= previous) return;
    const closed = tradesToday - previous;
    push({
      title: closed === 1 ? "A transaction was closed" : `They are closed ${closed} operaciones`,
      detail: "The result is in Home and History.",
      tone: "info",
      ttl: 8000,
    });
  }, [tradesToday, push]);

  // A view that only exists in one mode must not survive a mode change.
  const available = isSimple ? SIMPLE_VIEWS : VIEWS;
  const current = available.some((item) => item.id === view) ? view : "home";
  const Page = isSimple && current === "home" ? PAGES.simple_home : (PAGES[current] ?? DashboardPage);

  const control = useCallback(
    async (action: "start" | "pause" | "stop", label: string) => {
      try {
        await api.bot(action);
        push({ title: label, tone: "good", detail: "The engine has accepted the command." });
      } catch (cause) {
        push({ title: `${label}Unable To`, tone: "bad", detail: (cause as Error).message });
      }
    },
    [push],
  );

  const paletteItems = useMemo<PaletteItem[]>(() => {
    const views: PaletteItem[] = available.map((item) => ({
      id: `view-${item.id}`,
      label: item.label,
      hint: item.hint,
      group: "Vista",
      keywords: item.id,
      run: () => setView(item.id),
    }));
    const controls: PaletteItem[] = [
      { id: "act-start", label: "Restart the engine", group: "Motor", hint: "running", run: () => void control("start", "Motor reanudado") },
      { id: "act-pause", label: "Pause the motor", group: "Motor", hint: "paused", run: () => void control("pause", "Motor paused") },
      { id: "act-stop", label: "Stop the engine.", group: "Motor", hint: "stopped", run: () => void control("stop", "Engine stopped") },
      {
        id: "act-mode",
        label: isSimple ? "Cambiar a modo avanzado" : "Switch to Basic mode",
        group: "Interfaz",
        run: () => setMode(isSimple ? "advanced" : "simple"),
      },
      {
        id: "act-alert-test",
        label: "Send test alert",
        hint: "webhook",
        group: "Alerta",
        keywords: "test webhook notificacion",
        run: () => {
          void api
            .alertsTest()
            .then((result) =>
              push(
                result.sent
                  ? { title: "Test alert delivered", tone: "good" }
                  : {
                      title: "The alert did not go out",
                      detail: result.reason ?? "no reason given",
                      tone: "warn",
                    },
              ),
            )
            .catch((cause: Error) =>
              push({ title: "The alert did not go out", detail: cause.message, tone: "bad" }),
            );
        },
      },
      {
        id: "act-reset-stats",
        label: "Reset statistics?",
        hint: "borra operaciones",
        group: "Data",
        keywords: "borrar limpiar reset",
        run: () => {
          void api
            .statsResetPreview()
            .then((preview) => {
              const ok = window.confirm(
                `¿Borrar ${preview.trades} operación(es) y el historial de pruebas?
` +
                  "This cannot be undone. The motor must be stopped and not in position.",
              );
              if (!ok) return;
              return api
                .resetStats(false)
                .then(() =>
                  push({ title: "Statistics reset", detail: "The engine has not been touched.", tone: "good" }),
                );
            })
            .catch((cause: Error) =>
              push({ title: "Unable to Reset", detail: cause.message, tone: "bad" }),
            );
        },
      },
      ...THEMES.map((theme) => ({
        id: `theme-${theme.id}`,
        label: `Tema ${theme.label}`,
        hint: theme.hint,
        group: "Tema",
        keywords: "color apariencia",
        run: () => setTheme(theme.id),
      })),
    ];
    return [...views, ...controls];
  }, [available, control, isSimple, push, setMode, setTheme]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing =
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target instanceof HTMLSelectElement ||
        target?.isContentEditable;

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
        return;
      }
      if (event.key === "Escape") {
        setPaletteOpen(false);
        setShortcutsOpen(false);
        return;
      }
      if (event.key === "?" && !typing && !paletteOpen) {
        event.preventDefault();
        setShortcutsOpen((open) => !open);
        return;
      }
      if (typing || paletteOpen || shortcutsOpen || event.metaKey || event.ctrlKey || event.altKey) return;
      // 1..N jump between the views the current mode shows.
      const index = Number(event.key) - 1;
      if (Number.isInteger(index) && index >= 0 && index < available.length) {
        setView(available[index].id);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [available, paletteOpen, shortcutsOpen]);

  // The room changes temperature with the day's result: the same screen reads
  // green or red from across the room, before any number is legible.
  const mood = snapshot
    ? snapshot.risk.daily_pnl > 0
      ? "gain"
      : snapshot.risk.daily_pnl < 0
        ? "loss"
        : "flat"
    : "flat";

  return (
    <div className={`app-shell ${isSimple ? "mode-simple" : "mode-advanced"}`} data-mood={mood}>
      <div className="ambient" aria-hidden="true" />
      <TopBar snapshot={snapshot} connection={connection} onOpenPalette={() => setPaletteOpen(true)} />
      {link ? <LinkBanner info={link} onRetry={refresh} /> : null}
      <div className="app-body">
        <Sidebar active={current} onSelect={setView} simple={isSimple} />
        <main className="app-main">
          <div className="page-swap" key={`${isSimple ? "simple" : "advanced"}-${current}`}>
            <Page />
          </div>
        </main>
      </div>
      <CommandPalette open={paletteOpen} items={paletteItems} onClose={() => setPaletteOpen(false)} />
      <Shortcuts open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} views={available} />
    </div>
  );
}

export default function App() {
  return (
    <StoreProvider>
      <ThemeProvider>
        <ToastProvider>
          <UiModeProvider>
            <Shell />
          </UiModeProvider>
        </ToastProvider>
      </ThemeProvider>
    </StoreProvider>
  );
}