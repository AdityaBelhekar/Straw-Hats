import type { CouncilEvent, CrewResult, CrewTask } from "./api";

// The Crew board (SHIP_PRD_V2 §16.2 C): which specialist, on which model, is
// doing which sub-task — with dependencies and live status.

type Status = CrewTask["status"];

export function CrewBoard({
  events,
  result,
}: {
  events: CouncilEvent[];
  result: CrewResult | null;
}) {
  // Prefer the finished result; otherwise reconstruct from the live stream.
  let tasks: Partial<CrewTask>[] = [];
  const status: Record<number, Status> = {};

  for (const e of events) {
    if (e.type === "plan_ready") tasks = (e.tasks as Partial<CrewTask>[]) ?? [];
    if (e.type === "task_started") status[e.id as number] = "running";
    if (e.type === "task_completed")
      status[e.id as number] = e.escalated
        ? "escalated"
        : e.ok
          ? "done"
          : "failed";
  }
  if (result) tasks = result.tasks;

  if (tasks.length === 0) return null;

  return (
    <div className="crew-board">
      <div className="board-cols">
        {tasks.map((t) => {
          const st = (result ? t.status : status[t.id as number]) ?? "planned";
          return (
            <div key={t.id} className={`bounty ${st}`}>
              <div className="bounty-top">
                <span className="bounty-role">{t.role}</span>
                {t.escalate && <span className="escalate-badge">⚖ council</span>}
              </div>
              <div className="bounty-title">{t.title}</div>
              <div className="bounty-meta">
                <span className="mono">{t.model}</span>
                {t.depends_on && t.depends_on.length > 0 && (
                  <span className="deps">needs {t.depends_on.join(", ")}</span>
                )}
              </div>
              <div className={`bounty-status ${st}`}>{st}</div>
            </div>
          );
        })}
      </div>
      {result && result.escalations > 0 && (
        <div className="log-line">
          ⚖ {result.escalations} decision
          {result.escalations === 1 ? "" : "s"} escalated to a Council
        </div>
      )}
    </div>
  );
}
