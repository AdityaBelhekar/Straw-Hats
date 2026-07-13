// Dead Reckoning banner (§21 v0.4). Surfaced when provider health degrades:
// the harness can still sail, but with fewer minds. Polled on load + interval.

import type { Reckoning } from "./api";

const LEVEL_NOTE: Record<string, string> = {
  REDUCED: "Some providers are down — roles are consolidated.",
  LOCAL_ONLY: "Only local models remain — running lean.",
  CAPTAIN_ONLY: "One model left — the Captain sails solo.",
  PORT: "No models reachable — the Ship is in port (read-only).",
};

export function ReckoningBanner({
  reckoning,
  onDismiss,
}: {
  reckoning: Reckoning;
  onDismiss: () => void;
}) {
  return (
    <div className="reckoning-banner" role="status">
      <div className="reckoning-mark">🧭</div>
      <div className="sos-body">
        <div className="sos-title">
          Dead Reckoning — Level {reckoning.level}: {reckoning.level_name}
        </div>
        <div className="sos-reason">
          {LEVEL_NOTE[reckoning.level_name] ?? "Running in degraded mode."}{" "}
          {reckoning.healthy}/{reckoning.total} models healthy.
        </div>
      </div>
      <div className="sos-actions">
        <button className="sos-dismiss" onClick={onDismiss}>
          Dismiss
        </button>
      </div>
    </div>
  );
}
