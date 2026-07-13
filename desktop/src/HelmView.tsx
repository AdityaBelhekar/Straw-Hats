import { useEffect, useState } from "react";
import {
  createShip,
  getFleet,
  getModels,
  getProviders,
  switchShip,
  type FleetShip,
  type ModelInfo,
  type ProviderInfo,
} from "./api";

// The Helm (§16.2 D): the fleet (multi-project), connected models + their
// profiles, who is Captain, and the providers with their key status.
export function HelmView() {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([getModels(), getProviders()])
      .then(([m, p]) => {
        setModels(m);
        setProviders(p);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <Offline what="The Helm" />;

  return (
    <div className="view">
      <h2 className="view-title">The Helm</h2>

      <FleetSection />

      <div className="view-section">
        <div className="detail-head">Crew ({models.length} models)</div>
        <table className="helm-table">
          <thead>
            <tr>
              <th>Model</th>
              <th>Reasoning</th>
              <th>Research</th>
              <th>Synthesis</th>
              <th>Role</th>
            </tr>
          </thead>
          <tbody>
            {models.map((m) => {
              const p = (m.profile ?? {}) as Record<string, number>;
              return (
                <tr key={m.model}>
                  <td className="mono">
                    {m.is_captain && <span className="captain-badge">🎖</span>}
                    {m.model}
                  </td>
                  <td>{fmt(p.reasoning)}</td>
                  <td>{fmt(p.research_depth)}</td>
                  <td>{fmt(p.synthesis_quality)}</td>
                  <td>{m.is_captain ? "Captain" : "—"}</td>
                </tr>
              );
            })}
            {models.length === 0 && (
              <tr>
                <td colSpan={5} className="muted">
                  No models connected. Add a provider key in Settings.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="view-section">
        <div className="detail-head">Providers</div>
        {providers.map((p) => (
          <div key={p.name} className="provider-row">
            <span className="mono">{p.name}</span>
            <span className="muted">{p.models.join(", ") || p.endpoint}</span>
            <span className={p.has_key ? "key-set" : "key-missing"}>
              {p.has_key ? "🔐 key set" : "no key"}
            </span>
          </div>
        ))}
        {providers.length === 0 && <div className="muted">No providers configured.</div>}
      </div>
    </div>
  );
}

function fmt(v: number | undefined): string {
  return typeof v === "number" ? v.toFixed(2) : "—";
}

// The Fleet (§21 v0.4): multiple Ship projects; one is active at a time.
function FleetSection() {
  const [ships, setShips] = useState<FleetShip[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [msg, setMsg] = useState("");

  function reload() {
    getFleet()
      .then((f) => {
        setShips(f.ships);
        setActive(f.active);
      })
      .catch(() => setShips([]));
  }
  useEffect(() => reload(), []);

  async function add() {
    setMsg("");
    const res = await createShip(name.trim());
    if (!res.ok) {
      setMsg(res.error || "Could not create ship.");
      return;
    }
    setName("");
    reload();
  }

  async function makeActive(shipName: string) {
    await switchShip(shipName);
    reload();
  }

  return (
    <div className="view-section">
      <div className="detail-head">The Fleet ({ships.length} ships)</div>
      <div className="fleet-list">
        {ships.map((s) => (
          <div key={s.name} className={`fleet-ship ${s.active ? "active" : ""}`}>
            <span className="mono">{s.active ? "⚓ " : ""}{s.name}</span>
            {s.active ? (
              <span className="fleet-badge">active</span>
            ) : (
              <button className="fleet-switch" onClick={() => makeActive(s.name)}>
                Set sail
              </button>
            )}
          </div>
        ))}
        {ships.length === 0 && (
          <div className="muted">No ships yet — every voyage starts with one.</div>
        )}
      </div>
      <div className="fleet-add">
        <input
          placeholder="new ship name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && name.trim() && add()}
        />
        <button className="skill-new" disabled={!name.trim()} onClick={add}>
          + Launch ship
        </button>
      </div>
      {active && <div className="muted">Active ship: <span className="mono">{active}</span></div>}
      {msg && <div className="vet-warn">{msg}</div>}
    </div>
  );
}

export function Offline({ what }: { what: string }) {
  return (
    <div className="view">
      <h2 className="view-title">{what}</h2>
      <div className="answer error-answer">
        Harness offline — start the sidecar with <code>straw-hats-sidecar</code> to
        load {what.toLowerCase()}.
      </div>
    </div>
  );
}
