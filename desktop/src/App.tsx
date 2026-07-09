import { useEffect, useRef, useState } from "react";
import { SkullMark } from "./SkullMark";
import { PromptBar, type Mode } from "./PromptBar";
import { CouncilView } from "./CouncilView";
import { CouncilDetail } from "./CouncilDetail";
import { parseRefs, refIcon, type ContextRef } from "./context";
import { DEMO_COUNCIL } from "./demo";
import {
  classify,
  getHealth,
  runCouncil,
  type CouncilEvent,
  type CouncilResult,
  type Health,
} from "./api";

type Turn = {
  id: number;
  prompt: string;
  refs: ContextRef[];
  reason: string;
  events: CouncilEvent[];
  result: CouncilResult | null;
  error: string;
  running: boolean;
  open: boolean;
};

let nextId = 1;

export function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [busy, setBusy] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth(null));
    if (new URLSearchParams(location.search).get("demo")) {
      setTurns([
        {
          id: nextId++,
          prompt: "Which database should I use for my new SaaS app?",
          refs: [],
          reason: "COUNCIL — Research/analysis/decision intent.",
          events: [],
          result: DEMO_COUNCIL,
          error: "",
          running: false,
          open: true,
        },
      ]);
    }
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns]);

  function patch(id: number, fn: (t: Turn) => Turn) {
    setTurns((prev) => prev.map((t) => (t.id === id ? fn(t) : t)));
  }

  async function onSend(prompt: string, _mode: Mode) {
    const id = nextId++;
    setTurns((prev) => [
      ...prev,
      {
        id,
        prompt,
        refs: parseRefs(prompt),
        reason: "",
        events: [],
        result: null,
        error: "",
        running: true,
        open: false,
      },
    ]);
    setBusy(true);
    try {
      const decision = await classify(prompt);
      patch(id, (t) => ({
        ...t,
        reason: `${decision.path.toUpperCase()} — ${decision.reason}`,
      }));
      if (decision.path === "council") {
        const res = await runCouncil(decision.prompt, (e) =>
          patch(id, (t) => ({ ...t, events: [...t.events, e] }))
        );
        patch(id, (t) => ({ ...t, result: res, running: false }));
      } else {
        patch(id, (t) => ({
          ...t,
          running: false,
          result: {
            council_id: "",
            objective: { objective: "", rubric: { criteria: [] } },
            final_answer: `(${decision.path} path) routing to ${
              decision.target_model ?? "the crew"
            }. Quick/Crew execution lands in a later part.`,
            consensus_meter: 1,
            participants: [],
            estimated_cost: 0,
            actual_cost: 0,
            reports: [],
            debate: null,
            votes: null,
            dissent: [],
            aborted: false,
            abort_reason: null,
          },
        }));
      }
    } catch (err) {
      patch(id, (t) => ({
        ...t,
        running: false,
        error: `Sidecar not reachable — start it with \`straw-hats-sidecar\`. (${String(
          err
        )})`,
      }));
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
          {turns.length === 0 && (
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

          {turns.map((t) => (
            <TurnView key={t.id} turn={t} onToggle={() => patch(t.id, (x) => ({ ...x, open: !x.open }))} />
          ))}
          <div ref={endRef} />
        </div>
      </main>

      <PromptBar onSend={onSend} busy={busy} />
    </div>
  );
}

function TurnView({ turn, onToggle }: { turn: Turn; onToggle: () => void }) {
  const r = turn.result;
  return (
    <div className="turn">
      <div className="user-msg">
        {turn.prompt}
        {turn.refs.length > 0 && (
          <div className="ref-chips">
            {turn.refs.map((ref) => (
              <span key={ref.raw} className="ref-chip">
                {refIcon(ref.kind)} {ref.value}
              </span>
            ))}
          </div>
        )}
      </div>

      {turn.reason && <div className="log-line">⚑ {turn.reason}</div>}

      {(turn.running || (r && r.participants.length > 0)) && (
        <CouncilView events={turn.events} result={r} />
      )}

      {turn.error && (
        <div className="answer error-answer">{turn.error}</div>
      )}

      {r && !turn.error && (
        <>
          <div className="answer">{r.final_answer}</div>
          {r.participants.length > 0 && (
            <div className="provenance">
              <span className="chip">☠ Council of {r.participants.length}</span>
              <span className="chip">
                <span className="meter">
                  <span style={{ width: `${Math.round(r.consensus_meter * 100)}%` }} />
                </span>
                {Math.round(r.consensus_meter * 100)}% consensus
              </span>
              <span className="chip">${r.actual_cost.toFixed(3)}</span>
              {r.dissent.length > 0 && (
                <span className="chip" style={{ color: "var(--blood)" }}>
                  {r.dissent.length} dissent
                </span>
              )}
              <button className="open-toggle" onClick={onToggle}>
                {turn.open ? "Close the Council ▾" : "Open the Council ▸"}
              </button>
            </div>
          )}
          {turn.open && r.participants.length > 0 && <CouncilDetail result={r} />}
        </>
      )}
    </div>
  );
}
