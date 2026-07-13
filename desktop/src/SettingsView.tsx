import { useEffect, useState } from "react";
import {
  getConfig,
  getProviders,
  setProviderKey,
  updateConfig,
  type Config,
  type ProviderInfo,
} from "./api";
import { Offline } from "./HelmView";

// Settings (§16.2 H): council defaults, cost caps, and provider keys.
export function SettingsView() {
  const [cfg, setCfg] = useState<Config | null>(null);
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [err, setErr] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    Promise.all([getConfig(), getProviders()])
      .then(([c, p]) => {
        setCfg(c);
        setProviders(p);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <Offline what="Settings" />;
  if (!cfg) return <div className="view" />;

  async function patch(block: string, value: Record<string, unknown>) {
    const next = await updateConfig({ [block]: value });
    setCfg(next);
    setSaved(true);
    setTimeout(() => setSaved(false), 1500);
  }

  return (
    <div className="view">
      <h2 className="view-title">
        Settings {saved && <span className="saved-flash">saved ✓</span>}
      </h2>

      <div className="view-section">
        <div className="detail-head">Council</div>
        <Field label="Auto-convene councils">
          <input
            type="checkbox"
            checked={cfg.council.auto_trigger}
            onChange={(e) => patch("council", { auto_trigger: e.target.checked })}
          />
        </Field>
        <Field label="Participants (top N)">
          <input
            type="number"
            min={1}
            value={cfg.council.top_n}
            onChange={(e) => patch("council", { top_n: Number(e.target.value) })}
          />
        </Field>
        <Field label="Debate rounds">
          <input
            type="number"
            min={0}
            value={cfg.council.debate_rounds}
            onChange={(e) =>
              patch("council", { debate_rounds: Number(e.target.value) })
            }
          />
        </Field>
        <Field label="Max debate rounds (incl. verification)">
          <input
            type="number"
            min={1}
            value={cfg.council.max_debate_rounds}
            onChange={(e) =>
              patch("council", { max_debate_rounds: Number(e.target.value) })
            }
          />
        </Field>
        <Field label="Anti-sycophancy guard">
          <input
            type="checkbox"
            checked={cfg.council.anti_sycophancy}
            onChange={(e) =>
              patch("council", { anti_sycophancy: e.target.checked })
            }
          />
        </Field>
        <Field label="Vote weighting">
          <select
            value={cfg.council.vote_weighting}
            onChange={(e) => patch("council", { vote_weighting: e.target.value })}
          >
            <option value="capability">capability</option>
            <option value="equal">equal</option>
          </select>
        </Field>
        <Field label="Anonymize reports in debate">
          <input
            type="checkbox"
            checked={cfg.council.anonymize_reports}
            onChange={(e) =>
              patch("council", { anonymize_reports: e.target.checked })
            }
          />
        </Field>
      </div>

      <div className="view-section">
        <div className="detail-head">Cost</div>
        <Field label="Per-council cap ($)">
          <input
            type="number"
            step="0.5"
            value={cfg.cost.per_council_cap}
            onChange={(e) =>
              patch("cost", { per_council_cap: Number(e.target.value) })
            }
          />
        </Field>
        <Field label="Prefer cheaper model when scores tie">
          <input
            type="checkbox"
            checked={cfg.cost.prefer_cheap_when_equal}
            onChange={(e) =>
              patch("cost", { prefer_cheap_when_equal: e.target.checked })
            }
          />
        </Field>
        <Field label="Free/local models first for trivial work">
          <input
            type="checkbox"
            checked={cfg.cost.free_first}
            onChange={(e) => patch("cost", { free_first: e.target.checked })}
          />
        </Field>
      </div>

      <div className="view-section">
        <div className="detail-head">Provider keys</div>
        {providers.map((p) => (
          <ProviderKeyRow
            key={p.name}
            provider={p}
            onSave={async (key) => {
              await setProviderKey(p.name, key);
              setProviders(await getProviders());
            }}
          />
        ))}
        {providers.length === 0 && (
          <div className="muted">
            Add providers to <code>helm.yaml</code>, then set their keys here.
          </div>
        )}
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="setting-field">
      <span>{label}</span>
      {children}
    </label>
  );
}

function ProviderKeyRow({
  provider,
  onSave,
}: {
  provider: ProviderInfo;
  onSave: (key: string) => void;
}) {
  const [key, setKey] = useState("");
  return (
    <div className="provider-row">
      <span className="mono">{provider.name}</span>
      <input
        type="password"
        placeholder={provider.has_key ? "••••••• (set)" : "paste API key"}
        value={key}
        onChange={(e) => setKey(e.target.value)}
      />
      <button
        className="send"
        disabled={!key}
        onClick={() => {
          onSave(key);
          setKey("");
        }}
      >
        Save
      </button>
    </div>
  );
}
