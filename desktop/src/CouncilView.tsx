import type { CouncilEvent, CouncilResult } from "./api";

// The live Council panel (SHIP_PRD_V2 §16.2 B): a stage stepper, per-model
// status cards, and a cost meter ticking against the pre-run estimate.

type CardState = "waiting" | "researching" | "done" | "failed";

const STAGES = ["Framing", "Research", "Debate", "Vote", "Synthesis"] as const;

// Map the latest event type to the active stage index.
function stageIndex(events: CouncilEvent[], done: boolean): number {
  if (done) return STAGES.length;
  const last = events[events.length - 1];
  if (!last) return 0;
  switch (last.type) {
    case "objective_framed":
      return 0;
    case "fanout_started":
    case "report_completed":
      return 1;
    case "debate_completed":
      return 2;
    case "vote_completed":
      return 3;
    case "synthesis_started":
      return 4;
    default:
      return 0;
  }
}

export function CouncilView({
  events,
  result,
}: {
  events: CouncilEvent[];
  result: CouncilResult | null;
}) {
  const participants = new Set<string>();
  const state: Record<string, CardState> = {};
  let estimated = result?.estimated_cost ?? 0;
  let cost = result?.actual_cost ?? 0;
  let contested = 0;

  for (const e of events) {
    if (typeof e.cost === "number") cost = e.cost as number;
    if (e.type === "fanout_started") {
      estimated = (e.estimated_cost as number) ?? estimated;
      for (const m of (e.participants as string[]) ?? []) {
        participants.add(m);
        state[m] = "researching";
      }
    }
    if (e.type === "report_completed") {
      const m = e.model as string;
      participants.add(m);
      state[m] = e.ok ? "done" : "failed";
    }
    if (e.type === "vote_completed") contested = (e.contested as number) ?? contested;
  }
  if (result?.votes) contested = result.votes.outcomes.length;
  if (result) for (const m of result.participants) participants.add(m);

  const done = !!result;
  const active = stageIndex(events, done);
  const pct = estimated > 0 ? Math.min(100, (cost / estimated) * 100) : done ? 100 : 0;

  if (participants.size === 0 && !events.length) return null;

  return (
    <div className="council-panel">
      <div className="stepper">
        {STAGES.map((s, i) => (
          <div
            key={s}
            className={`step ${i < active ? "past" : ""} ${
              i === active && !done ? "active" : ""
            }`}
          >
            <span className="pip" />
            {s}
          </div>
        ))}
      </div>

      {participants.size > 0 && (
        <div className="council-grid">
          {[...participants].map((m) => (
            <div key={m} className={`crew-card ${done ? "done" : state[m] ?? "waiting"}`}>
              <div className="name">{m}</div>
              <div className="phase">{done ? "done" : state[m] ?? "waiting"}</div>
            </div>
          ))}
        </div>
      )}

      <div className="cost-rail">
        <div className="cost-bar">
          <span
            className={pct > 100 ? "over" : ""}
            style={{ width: `${Math.min(100, pct)}%` }}
          />
        </div>
        <div className="cost-legend">
          <span>${cost.toFixed(3)} spent</span>
          {estimated > 0 && <span>est ${estimated.toFixed(3)}</span>}
          {done && (
            <span>
              {contested} contested point{contested === 1 ? "" : "s"}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
