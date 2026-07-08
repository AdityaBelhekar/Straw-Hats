import { useEffect, useState } from "react";
import { SkullMark } from "./SkullMark";
import { PromptBar, type Mode } from "./PromptBar";
import { CouncilView } from "./CouncilView";
import {
  classify,
  getHealth,
  runCouncil,
  type CouncilEvent,
  type CouncilResult,
  type Health,
} from "./api";

export function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [busy, setBusy] = useState(false);
  const [events, setEvents] = useState<CouncilEvent[]>([]);
  const [result, setResult] = useState<CouncilResult | null>(null);
  const [note, setNote] = useState<string>("");

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth(null));
  }, []);

  async function onSend(prompt: string, _mode: Mode) {
    setBusy(true);
    setEvents([]);
    setResult(null);
    setNote("");
    try {
      const decision = await classify(prompt);
      setNote(`${decision.path.toUpperCase()} — ${decision.reason}`);
      if (decision.path === "council") {
        const res = await runCouncil(decision.prompt, (e) =>
          setEvents((prev) => [...prev, e])
        );
        setResult(res);
      } else {
        // Quick/Crew paths are wired in later parts; show the routing for now.
        setResult({
          council_id: "",
          final_answer:
            `(${decision.path} path) — routing to ${decision.target_model ?? "the crew"}.\n` +
            "Quick/Crew execution arrives in a later part.",
          consensus_meter: 1,
          participants: [],
          actual_cost: 0,
          reports: [],
          dissent: [],
          aborted: false,
          abort_reason: null,
        });
      }
    } catch (err) {
      setNote(
        `The sidecar is not reachable — start it with \`straw-hats-sidecar\`. (${String(
          err
        )})`
      );
    } finally {
      setBusy(false);
    }
  }

  const online = !!health && health.status === "ok";

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <SkullMark size={30} />
          <div>
            <h1>THE SHIP</h1>
            <small>a crew of many minds</small>
          </div>
        </div>
        <div className="status">
          <span>
            <span className={`dot ${online ? "up" : "down"}`} />
            {online ? "Harness online" : "Harness offline"}
          </span>
          {online && (
            <span>
              <span className="captain">🎖 {health!.captain || "—"}</span> ·{" "}
              {health!.models} models
            </span>
          )}
        </div>
      </header>

      <main className="main">
        <div className="stage">
          {!result && events.length === 0 && (
            <div className="hero">
              <div className="mark">
                <SkullMark size={92} />
              </div>
              <div className="tagline">
                One order to the Captain. A crew of many minds.
                <br />
                One answer that's better than any of them alone.
              </div>
            </div>
          )}

          {note && <div className="log-line">⚑ {note}</div>}

          <CouncilView events={events} result={result} />

          {result && (
            <>
              <div className="answer">{result.final_answer}</div>
              {result.participants.length > 0 && (
                <div className="provenance">
                  <span className="chip">
                    ☠ Council of {result.participants.length}
                  </span>
                  <span className="chip">
                    <span className="meter">
                      <span
                        style={{
                          width: `${Math.round(result.consensus_meter * 100)}%`,
                        }}
                      />
                    </span>
                    {Math.round(result.consensus_meter * 100)}% consensus
                  </span>
                  <span className="chip">${result.actual_cost.toFixed(3)}</span>
                  {result.dissent.length > 0 && (
                    <span className="chip" style={{ color: "var(--blood)" }}>
                      {result.dissent.length} dissent
                    </span>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </main>

      <PromptBar onSend={onSend} busy={busy} />
    </div>
  );
}
