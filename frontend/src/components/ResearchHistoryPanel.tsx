import { Fragment, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { familyCagr, familyStatus, filterRounds, roundDetailLine, uniqueFamilies } from "../researchHistory";
import type { ResearchHistoryInfo } from "../types";

/**
 * Research history: every round that tested families on the strict gate, the
 * best family of each round and the decision. In-sample research, not a
 * promise: the forward paper test stays the gate.
 */
export function ResearchHistoryPanel() {
  const [data, setData] = useState<ResearchHistoryInfo | null>(null);
  const [error, setError] = useState(false);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<Record<string, boolean>>({});
  useEffect(() => {
    let cancelled = false;
    api
      .researchHistory()
      .then((payload) => {
        if (cancelled) return;
        setData(payload);
        setError(false);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);
  const rounds = useMemo(() => (data?.rounds ? [...data.rounds].reverse() : []), [data]);
  const visible = useMemo(() => filterRounds(rounds, query), [rounds, query]);
  const unique = useMemo(() => uniqueFamilies(rounds), [rounds]);
  const allOpen = visible.length > 0 && visible.every((item) => open[item.round]);
  const toggle = (id: string) => setOpen((prev) => ({ ...prev, [id]: !prev[id] }));
  const toggleAll = () => {
    if (allOpen) {
      setOpen({});
      return;
    }
    const next: Record<string, boolean> = {};
    for (const item of visible) next[item.round] = true;
    setOpen(next);
  };
  if (error) {
    return (
      <section className="card research-history-card" data-research-history>
        <header className="card-header">
          <h3>Research history</h3>
        </header>
        <p className="empty">Research history could not be loaded.</p>
      </section>
    );
  }
  if (data === null) {
    return (
      <section className="card research-history-card" data-research-history>
        <header className="card-header">
          <h3>Research history</h3>
        </header>
        <p className="empty">Loading…</p>
      </section>
    );
  }
  if (!data.available || !data.rounds || data.rounds.length === 0) {
    return (
      <section className="card research-history-card" data-research-history>
        <header className="card-header">
          <h3>Research history</h3>
        </header>
        <p className="empty">No research round with proposals yet.</p>
      </section>
    );
  }
  const best = data.best_family ?? null;
  return (
    <section className="card research-history-card" data-research-history>
      <header className="card-header">
        <h3>Research history</h3>
        <span className="badge">
          {data.count} round{data.count === 1 ? "" : "s"}
        </span>
      </header>
      <p className="muted small" data-research-summary>
        {data.count} rounds · {data.tested} families tested · {data.passed} passed
        {best ? ` · best ${best.family} ${best.cagr7.toFixed(2)}% in round ${data.best_round}` : ""}
      </p>
      {unique.length > 0 ? (
        <p className="muted small" data-research-unique title={unique.join(", ")}>
          {unique.length} unique famil{unique.length === 1 ? "y" : "ies"} tested across {rounds.length} round
          {rounds.length === 1 ? "" : "s"}
        </p>
      ) : null}
      <div className="research-toolbar">
        <input
          className="research-filter"
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Find a family, round or decision"
          aria-label="Find a family, round or decision"
          data-research-filter
        />
        <button type="button" className="btn" data-research-toggle-all onClick={toggleAll}>
          {allOpen ? "Collapse all" : "Expand all"}
        </button>
      </div>
      {visible.length === 0 ? (
        <p className="empty" data-research-empty>
          No round matches “{query.trim()}”.
        </p>
      ) : (
        <div className="research-history-scroll">
          <table className="research-history-table">
            <thead>
              <tr>
                <th scope="col">Round</th>
                <th scope="col">Tested</th>
                <th scope="col">Passed</th>
                <th scope="col">Best family</th>
                <th scope="col">Best CAGR</th>
                <th scope="col">Baseline</th>
                <th scope="col">Decision</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((item) => {
                const isOpen = Boolean(open[item.round]);
                return (
                  <Fragment key={item.round}>
                    <tr
                      data-research-round={item.round}
                      className={isOpen ? "research-round open" : "research-round"}
                    >
                      <th scope="row">
                        <button
                          type="button"
                          className="research-toggle"
                          data-research-toggle={item.round}
                          aria-expanded={isOpen}
                          onClick={() => toggle(item.round)}
                        >
                          <span className="research-caret" aria-hidden="true">
                            {isOpen ? "▾" : "▸"}
                          </span>
                          {item.round}
                        </button>
                      </th>
                      <td>{item.tested}</td>
                      <td>{item.passed}</td>
                      <td>
                        {item.best ? (
                          <>
                            <span className="research-family">{item.best.family}</span>
                            <small className="muted"> {item.best.name}</small>
                          </>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="mono" title={item.best?.why ?? ""}>
                        {item.best ? `${item.best.cagr7.toFixed(2)}%` : "—"}
                      </td>
                      <td className="mono">{item.baseline_cagr7.toFixed(2)}%</td>
                      <td>
                        {item.ship ? (
                          <span className="research-ship">Shipped {item.decision}</span>
                        ) : (
                          <span className="muted">Baseline kept</span>
                        )}
                      </td>
                    </tr>
                    {isOpen ? (
                      <tr className="research-detail-row" data-research-detail={item.round}>
                        <td colSpan={7}>
                          <p className="research-detail-line">{roundDetailLine(item)}</p>
                          {item.reason ? <p className="research-detail-reason">{item.reason}</p> : null}
                          {item.families.length > 0 ? (
                            <ul className="research-detail-list">
                              {item.families.map((family, index) => (
                                <li
                                  key={`${family.family}-${index}`}
                                  className={
                                    family.passes
                                      ? "research-detail-item pass"
                                      : "research-detail-item fail"
                                  }
                                  data-research-family={family.family}
                                >
                                  <span className="research-family">{family.family}</span>
                                  <span className="research-detail-name">{family.name}</span>
                                  <span className="research-source">{family.source}</span>
                                  <span className={family.passes ? "research-pass" : "research-fail"}>
                                    {familyStatus(family)}
                                  </span>
                                  <span className="mono">{familyCagr(family)}</span>
                                  {family.why ? (
                                    <small className="muted research-detail-why">{family.why}</small>
                                  ) : null}
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <p className="muted small">No family detail in this report.</p>
                          )}
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {data.note ? <p className="muted small research-history-note">{data.note}</p> : null}
    </section>
  );
}
