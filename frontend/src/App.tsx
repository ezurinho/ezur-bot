import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Sidebar, SIMPLE_VIEWS, VIEWS } from "./components/Sidebar";
import { TopBar } from "./components/TopBar";
import { LinkBanner } from "./components/LinkBanner";
import { EngineBanner } from "./components/EngineBanner";
import { StoreProvider, useStore } from "./store";
import { DashboardPage } from "./pages/Dashboard";
import { ChartPage, requestChartSymbol } from "./pages/Chart";
import { OperationsPage } from "./pages/Operations";
import { HistoryPage } from "./pages/History";
import { StatsPage } from "./pages/Stats";
import { ConfigPage } from "./pages/Config";
import { ConsolePage } from "./pages/Console";
import { SimpleDashboard } from "./pages/SimpleDashboard";
import { SimpleSettings } from "./pages/SimpleSettings";
import { PaperTestPage } from "./pages/PaperTest";
import { SetupCheckPage } from "./pages/SetupCheck";
import { LabPage } from "./pages/Lab";
import { AutoTrading } from "./pages/AutoTrading";
import { UiModeProvider, useUiMode } from "./mode";
import { ThemeProvider, THEMES, useTheme } from "./theme";
import { ToastProvider, useToast } from "./toast";
import { CommandPalette, type PaletteItem } from "./components/CommandPalette";
import { Shortcuts } from "./components/Shortcuts";
import { api } from "./api";
import { useClock } from "./components/Sparkline";
import { connectionNotice, linkBanner } from "./utils";
import { useEngineNotices } from "./useEngineNotices";

const PAGES: Record<string, () => JSX.Element> = {
  home: DashboardPage,
  auto: AutoTrading,
  chart: ChartPage,
  operations: OperationsPage,
  history: HistoryPage,
  paper: PaperTestPage,
  stats: StatsPage,
  lab: LabPage,
  config: ConfigPage,
  console: ConsolePage,
  settings: SimpleSettings,
  setup: SetupCheckPage,
};

function Shell() {
  const { snapshot, connection, lastUpdate, refresh } = useStore();
  const { isSimple, setMode } = useUiMode();
  const { setTheme } = useTheme();
  const { push } = useToast();
  const [view, setView] = useState("home");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);

  const linkTick = useClock(5_000);
  const link = linkBanner(connection, lastUpdate, linkTick.getTime());
  const openHistory = useCallback(() => setView("history"), []);
  const engineNotice = useEngineNotices(
    snapshot,
    connection,
    lastUpdate,
    linkTick.getTime(),
    push,
    openHistory,
  );
  const linkDown = useRef(false);
  useEffect(() => {
    const { notice, down } = connectionNotice(linkDown.current, connection);
    linkDown.current = down;
    if (notice) push({ ...notice, ttl: 8000 });
  }, [connection, push]);

  // A view that only exists in one mode must not survive a mode change.
  const available = isSimple ? SIMPLE_VIEWS : VIEWS;
  const current = available.some((item) => item.id === view) ? view :"home";
  const Page = PAGES[current] ?? DashboardPage;
  const openPaperTest = useCallback(() => setView("paper"), []);
  const openChart = useCallback(
    (symbol?: string) => {
      requestChartSymbol(symbol ?? null);
      setMode("advanced");
      setView("chart");
    },
    [setMode],
  );

  // A new view starts at the top: the old scroll would hide its title under the bar.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [current, isSimple]);

  const control = useCallback(
    async (action:"start"|"pause"|"stop", label: string) => {
      try {
        await api.bot(action);
        push({ title: label, tone:"good", detail:"The engine has accepted the command." });
      } catch (cause) {
        push({ title: `Could not ${action} the engine`, tone: "bad", detail: (cause as Error).message });
      }
    },
    [push],
  );

  const paletteItems = useMemo<PaletteItem[]>(() => {
    const views: PaletteItem[] = available.map((item) => ({
      id: `view-${item.id}`,
      label: item.label,
      hint: item.hint,
      group: "View",
      keywords: item.id,
      run: () => setView(item.id),
    }));
    const controls: PaletteItem[] = [
      { id:"act-start", label:"Restart the engine", group:"Engine", hint:"running", run: () => void control("start","Engine resumed") },
      { id:"act-pause", label:"Pause the engine", group:"Engine", hint:"paused", run: () => void control("pause","Engine paused") },
      { id:"act-stop", label:"Stop the engine", group:"Engine", hint:"stopped", run: () => void control("stop","Engine stopped") },
      {
        id:"act-mode",
        label: isSimple ?"Switch to Advanced mode":"Switch to Simple mode",
        group:"Interface",
        run: () => setMode(isSimple ?"advanced":"simple"),
      },
      {
        id:"act-alert-test",
        label:"Send test alert",
        hint:"webhook",
        group:"Alerts",
        keywords:"test webhook notification",
        run: () => {
          void api
            .alertsTest()
            .then((result) =>
              push(
                result.sent
                  ? { title:"Test alert delivered", tone:"good"}
                  : {
                      title:"The alert did not go out",
                      detail: result.reason ??"no reason given",
                      tone:"warn",
                    },
              ),
            )
            .catch((cause: Error) =>
              push({ title:"The alert did not go out", detail: cause.message, tone:"bad"}),
            );
        },
      },
      {
        id:"act-reset-stats",
        label:"Reset statistics?",
        hint:"deletes trades",
        group:"Data",
        keywords:"delete clear reset",
        run: () => {
          void api
            .statsResetPreview()
            .then((preview) => {
              const ok = window.confirm(
                `Delete ${preview.trades} trade(s) and the test history?
` +
                  "This cannot be undone. The engine must be stopped and not in position.",
              );
              if (!ok) return;
              return api
                .resetStats(false)
                .then(() =>
                  push({ title:"Statistics reset", detail:"The engine has not been touched.", tone:"good"}),
                );
            })
            .catch((cause: Error) =>
              push({ title:"Unable to Reset", detail: cause.message, tone:"bad" }),
            );
        },
      },
      ...THEMES.map((theme) => ({
        id: `theme-${theme.id}`,
        label: `Theme ${theme.label}`,
        hint: theme.hint,
        group: "Theme",
        keywords:"color appearance",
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

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() ==="k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
        return;
      }
      if (event.key ==="Escape") {
        setPaletteOpen(false);
        setShortcutsOpen(false);
        return;
      }
      if (event.key ==="?"&& !typing && !paletteOpen) {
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
      ?"gain": snapshot.risk.daily_pnl < 0
        ?"loss":"flat":"flat";

  return (
    <div className={`app-shell ${isSimple ? "mode-simple":"mode-advanced"}`} data-mood={mood}>
      <a className="skip-link" href="#main">Skip to content</a>
      <div className="ambient"aria-hidden="true"/>
      <TopBar
        snapshot={snapshot}
        connection={connection}
        lastUpdateMs={lastUpdate}
        onOpenPalette={() => setPaletteOpen(true)}
        onHome={() => setView("home")}
      />
      {link ? <LinkBanner info={link} onRetry={refresh} /> : null}
      {engineNotice ? <EngineBanner info={engineNotice} onOpen={() => setView("home")} /> : null}
      <div className="app-body">
        <Sidebar active={current} onSelect={setView} simple={isSimple} />
        <main className="app-main" id="main">
          <div className="page-swap" key={`${isSimple ? "simple":"advanced"}-${current}`}>
            {isSimple && current === "home" ? (
              <SimpleDashboard onOpenPaperTest={openPaperTest} onOpenChart={openChart} />
            ) : (
              <Page />
            )}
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