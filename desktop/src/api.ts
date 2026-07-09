// Thin client for the Python sidecar (Part 9). HTTP goes through the Vite
// proxy at /api; the council stream uses the /ws WebSocket.

export type Health = {
  status: string;
  version: string;
  captain: string;
  models: number;
};

export type ModelInfo = {
  model: string;
  is_captain: boolean;
  profile: Record<string, unknown> | null;
};

export type RoutingDecision = {
  path: "quick" | "crew" | "council";
  difficulty: string;
  reason: string;
  forced: boolean;
  target_model: string | null;
  prompt: string;
};

export type CouncilEvent = {
  type: string;
  council_id: string;
  [k: string]: unknown;
};

export type Finding = { statement: string; confidence: number };
export type Report = {
  model: string;
  summary: string;
  recommendation: string;
  findings: Finding[];
  error: string | null;
};
export type Outcome = {
  point: { statement: string; challengers: string[] };
  consensus: "agree" | "disagree" | "abstain";
  agree_count: number;
  disagree_count: number;
  abstain_count: number;
  dissent: string[];
};
export type Challenge = { claim: string; reason: string; confidence: number };
export type Critique = {
  model: string;
  agreements: string[];
  challenges: Challenge[];
  revisions: string[];
  error: string | null;
};
export type Debate = {
  rounds: Critique[][];
  converged: boolean;
} | null;
export type CouncilResult = {
  council_id: string;
  objective: { objective: string; rubric: { criteria: string[] } };
  final_answer: string;
  consensus_meter: number;
  participants: string[];
  estimated_cost: number;
  actual_cost: number;
  reports: Report[];
  debate: Debate;
  votes: { weighting: string; outcomes: Outcome[] } | null;
  dissent: string[];
  aborted: boolean;
  abort_reason: string | null;
};

export async function getHealth(): Promise<Health> {
  const r = await fetch("/api/health");
  if (!r.ok) throw new Error(`health ${r.status}`);
  return r.json();
}

export async function getModels(): Promise<ModelInfo[]> {
  const r = await fetch("/api/models");
  return (await r.json()).models;
}

export async function classify(prompt: string): Promise<RoutingDecision> {
  const r = await fetch("/api/classify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt }),
  });
  return r.json();
}

// Run a council over the WebSocket, invoking onEvent for each stage event.
// Resolves with the final CouncilResult.
export function runCouncil(
  prompt: string,
  onEvent: (e: CouncilEvent) => void
): Promise<CouncilResult> {
  return new Promise((resolve, reject) => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws/council`);
    ws.onopen = () => ws.send(JSON.stringify({ prompt }));
    ws.onmessage = (msg) => {
      const data = JSON.parse(msg.data);
      if (data.type === "result") {
        resolve(data.result as CouncilResult);
        ws.close();
      } else if (data.type === "error") {
        reject(new Error(String(data.message)));
        ws.close();
      } else {
        onEvent(data as CouncilEvent);
      }
    };
    ws.onerror = () => reject(new Error("council socket error"));
  });
}
