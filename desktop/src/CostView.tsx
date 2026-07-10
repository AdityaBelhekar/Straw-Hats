import { useEffect, useState } from "react";
import { getCostSummary, getPlunder, type CostSummary, type Plunder } from "./api";
import { Offline } from "./HelmView";

// The Plunder view (§16.2 E, §10.5): spend, budgets, and the savings report.
export function CostView() {
  const [plunder, setPlunder] = useState<Plunder | null>(null);
  const [summary, setSummary] = useState<CostSummary | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([getPlunder(), getCostSummary()])
      .then(([p, s]) => {
        setPlunder(p);
        setSummary(s);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <Offline what="Plunder" />;
  if (!plunder || !summary) return <div className="view" />;

  const maxSpend = Math.max(1, ...Object.values(plunder.by_model_spend));

  return (
    <div className="view">
      <h2 className="view-title">Plunder</h2>

      <div className="stat-row">
        <Stat label="Total spent" value={`$${summary.total_spent.toFixed(3)}`} />
        <Stat
          label="Saved by routing"
          value={`$${plunder.total_saved.toFixed(3)}`}
          tone="teal"
        />
        <Stat label="Model calls" value={String(plunder.call_count)} />
        <Stat label="Cheap-routed" value={String(plunder.routed_cheap_count)} />
      </div>

      <div className="view-section">
        <div className="detail-head">Budgets</div>
        <div className="provider-row">
          <span>Monthly budget</span>
          <span className="mono">
            {summary.monthly_budget != null ? `$${summary.monthly_budget}` : "none"}
          </span>
          <span className={summary.over_budget ? "key-missing" : "key-set"}>
            {summary.over_budget ? "over budget" : "within budget"}
          </span>
        </div>
        <div className="provider-row">
          <span>Per-council cap</span>
          <span className="mono">${summary.per_council_cap}</span>
          <span />
        </div>
      </div>

      <div className="view-section">
        <div className="detail-head">Spend by model</div>
        {Object.entries(plunder.by_model_spend).map(([model, spend]) => (
          <div key={model} className="spend-row">
            <span className="mono">{model}</span>
            <div className="spend-bar">
              <span style={{ width: `${(spend / maxSpend) * 100}%` }} />
            </div>
            <span className="mono">${spend.toFixed(3)}</span>
          </div>
        ))}
        {Object.keys(plunder.by_model_spend).length === 0 && (
          <div className="muted">No spend yet — run a council.</div>
        )}
      </div>

      {Object.keys(plunder.by_difficulty).length > 0 && (
        <div className="view-section">
          <div className="detail-head">Tasks by difficulty</div>
          <div className="tag-row">
            {Object.entries(plunder.by_difficulty).map(([d, n]) => (
              <span key={d} className="tag">
                {d}: {n}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "teal";
}) {
  return (
    <div className="stat">
      <div className={`stat-value ${tone ?? ""}`}>{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}
