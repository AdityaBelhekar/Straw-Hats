// In-app distress banner (SHIP_PRD_V2 §16.3). Raised when a council signals
// an SOS (budget blown, all models failing, or nothing to sail with).

export type Sos = {
  kind: string;
  reason: string;
  actions: string[];
};

const ACTION_LABEL: Record<string, string> = {
  raise_budget: "Raise the cap ⚙",
  reduce_participants: "Fewer models",
  configure_models: "Add a model ⚙",
  retry: "Try again ⚓",
  abort: "Dismiss",
};

const KIND_TITLE: Record<string, string> = {
  budget: "The council ran aground on its budget",
  errors: "The crew is dead in the water",
  no_models: "No crew aboard",
};

export function SosBanner({
  sos,
  onAction,
}: {
  sos: Sos;
  onAction: (action: string) => void;
}) {
  return (
    <div className="sos-banner" role="alert">
      <div className="sos-mark">🆘</div>
      <div className="sos-body">
        <div className="sos-title">{KIND_TITLE[sos.kind] ?? "The crew is stuck"}</div>
        <div className="sos-reason">{sos.reason}</div>
      </div>
      <div className="sos-actions">
        {sos.actions.map((a) => (
          <button
            key={a}
            className={a === "abort" ? "sos-dismiss" : "sos-act"}
            onClick={() => onAction(a)}
          >
            {ACTION_LABEL[a] ?? a}
          </button>
        ))}
      </div>
    </div>
  );
}

// Fire an OS notification (best-effort; requests permission once).
export function notifySos(sos: Sos) {
  if (typeof Notification === "undefined") return;
  const show = () =>
    new Notification("🆘 The Ship — SOS", { body: sos.reason });
  if (Notification.permission === "granted") show();
  else if (Notification.permission !== "denied")
    Notification.requestPermission().then((p) => p === "granted" && show());
}
