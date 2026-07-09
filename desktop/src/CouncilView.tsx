import type { CouncilEvent, CouncilResult } from "./api";

// Derive per-participant card state from the event stream.
type CardState = "waiting" | "researching" | "done" | "failed";

export function CouncilView({
  events,
  result,
}: {
  events: CouncilEvent[];
  result: CouncilResult | null;
}) {
  const participants = new Set<string>();
  const state: Record<string, CardState> = {};
  let contested = 0;

  for (const e of events) {
    if (e.type === "fanout_started") {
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
    if (e.type === "vote_completed") {
      contested = (e.contested as number) ?? contested;
    }
  }
  // When a finished result is present (e.g. loaded from memory or demo), trust
  // its vote count over the streamed events.
  if (result?.votes) {
    contested = result.votes.outcomes.length;
  }

  const phase = latestPhase(events);

  return (
    <div>
      {participants.size > 0 && (
        <div className="council-grid">
          {[...participants].map((m) => (
            <div key={m} className={`crew-card ${state[m] ?? "waiting"}`}>
              <div className="name">{m}</div>
              <div className="phase">{state[m] ?? "waiting"}</div>
            </div>
          ))}
        </div>
      )}

      {!result && phase && (
        <div className="log-line">
          <b>Council</b> · {phase}
        </div>
      )}

      {result && (
        <div className="log-line">
          <b>Reconciled</b> · {result.participants.length} models ·{" "}
          {contested} contested point{contested === 1 ? "" : "s"} settled
        </div>
      )}
    </div>
  );
}

function latestPhase(events: CouncilEvent[]): string {
  const last = events[events.length - 1];
  if (!last) return "";
  switch (last.type) {
    case "objective_framed":
      return "framing the objective";
    case "fanout_started":
      return "researchers investigating (blind)";
    case "report_completed":
      return "reports coming in";
    case "debate_completed":
      return "cross-examination complete";
    case "vote_completed":
      return "votes tallied";
    case "synthesis_started":
      return "the judge is reconciling";
    default:
      return last.type.replace(/_/g, " ");
  }
}
