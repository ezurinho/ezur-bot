import { useEffect, useState } from "react";
import { api } from "../api";
import type { ResearchHistoryInfo } from "../types";

/**
 * Research history: every round that tested families on the strict gate, the
 * best family of each round and the decision. In-sample research, not a
 * promise: the forward paper test stays the gate.
 */
export function ResearchHistoryPanel() {
  const [data, setData] = useState<ResearchHistoryInfo | null>(null);
  const [error, setError] = useState(false);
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
  const rounds = [...data.rounds].reverse();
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
            {rounds.map((item) => (
              <tr key={item.round} data-research-round={item.round}>
                <th scope="row">{item.round}</th>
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
            ))}
          </tbody>
        </table>
      </div>
      {data.note ? <p className="muted small research-history-note">{data.note}</p> : null}
    </section>
  );
}
