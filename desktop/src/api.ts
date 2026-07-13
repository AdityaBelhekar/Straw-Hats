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
  challenge_counts: number[];
  sycophancy_flag: boolean;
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

export type CrewTask = {
  id: number;
  title: string;
  role: string;
  model: string;
  depends_on: number[];
  escalate: boolean;
  status: "planned" | "running" | "done" | "failed" | "escalated";
  output: string;
  error: string | null;
};
export type CrewResult = {
  prompt: string;
  tasks: CrewTask[];
  summary: string;
  escalations: number;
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

export type ProviderInfo = {
  name: string;
  models: string[];
  endpoint: string | null;
  has_key: boolean;
};
export async function getProviders(): Promise<ProviderInfo[]> {
  const r = await fetch("/api/providers");
  return (await r.json()).providers;
}
export async function setProviderKey(name: string, key: string): Promise<void> {
  await fetch(`/api/providers/${encodeURIComponent(name)}/key`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key }),
  });
}

export type Config = {
  theme: string;
  version: string;
  captain: { mode: string; pinned: string | null };
  judge: { mode: string; pinned: string | null };
  routing: { auto_classify: boolean; quick_model: string | null };
  council: {
    auto_trigger: boolean;
    participants: string;
    top_n: number;
    debate_rounds: number;
    max_debate_rounds: number;
    anti_sycophancy: boolean;
    vote_weighting: string;
    anonymize_reports: boolean;
    max_cost_per_council: number;
  };
  cost: {
    monthly_budget: number | null;
    per_council_cap: number;
    free_first: boolean;
    prefer_cheap_when_equal: boolean;
  };
};
export async function getConfig(): Promise<Config> {
  return (await fetch("/api/config")).json();
}
export async function updateConfig(patch: Record<string, unknown>): Promise<Config> {
  const r = await fetch("/api/config", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  return r.json();
}

export type Plunder = {
  total_spent: number;
  total_saved: number;
  call_count: number;
  routed_cheap_count: number;
  by_difficulty: Record<string, number>;
  by_model_spend: Record<string, number>;
};
export async function getPlunder(): Promise<Plunder> {
  return (await fetch("/api/cost/plunder")).json();
}
export type CostSummary = {
  total_spent: number;
  monthly_budget: number | null;
  over_budget: boolean;
  per_council_cap: number;
};
export async function getCostSummary(): Promise<CostSummary> {
  return (await fetch("/api/cost/summary")).json();
}

// -- skills, tools & MCP (Part 16) -----------------------------------------

export type SkillSummary = {
  name: string;
  version: string;
  description: string;
  roles: string[];
  tags: string[];
  source: "builtin" | "user" | "workspace" | "auto_created";
};
export type SkillDetail = SkillSummary & {
  body: string;
  path: string;
  vetting: { is_safe: boolean; warnings: string[] };
};
export async function getSkills(q?: string): Promise<SkillSummary[]> {
  const url = q ? `/api/skills?q=${encodeURIComponent(q)}` : "/api/skills";
  return (await (await fetch(url)).json()).skills;
}
export async function getSkill(name: string): Promise<SkillDetail> {
  return (await fetch(`/api/skills/${encodeURIComponent(name)}`)).json();
}
export type CreateSkillResult = {
  ok: boolean;
  error?: string;
  path?: string;
  name?: string;
  vetting?: { is_safe: boolean; warnings: string[] } | null;
};
export async function createSkill(body: {
  skill_name: string;
  description: string;
  body: string;
  roles: string[];
  tags: string[];
}): Promise<CreateSkillResult> {
  const r = await fetch("/api/skills", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return r.json();
}

export type ToolInfo = {
  name: string;
  description: string;
  category: string;
  allowed_roles: string[];
};
export async function getTools(): Promise<{ tools: ToolInfo[]; roles: string[] }> {
  return (await fetch("/api/tools")).json();
}
export async function setToolPermission(
  name: string,
  roles: string[]
): Promise<{ ok: boolean; allowed_roles?: string[]; error?: string }> {
  const r = await fetch(`/api/tools/${encodeURIComponent(name)}/permission`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ roles }),
  });
  return r.json();
}

export type McpServer = {
  name: string;
  transport: "stdio" | "sse" | "http";
  command: string;
  args: string[];
  url: string | null;
  enabled: boolean;
};
export async function getMcpServers(): Promise<McpServer[]> {
  return (await (await fetch("/api/mcp/servers")).json()).servers;
}
export async function saveMcpServer(
  server: Partial<McpServer> & { name: string }
): Promise<{ ok: boolean; error?: string }> {
  const r = await fetch("/api/mcp/servers", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(server),
  });
  return r.json();
}
export async function removeMcpServer(name: string): Promise<void> {
  await fetch(`/api/mcp/servers/${encodeURIComponent(name)}`, { method: "DELETE" });
}

// -- fleet & dead reckoning (Part 17) --------------------------------------

export type FleetShip = { name: string; path: string; active: boolean };
export async function getFleet(): Promise<{ ships: FleetShip[]; active: string | null }> {
  return (await fetch("/api/fleet")).json();
}
export async function createShip(
  name: string
): Promise<{ ok: boolean; error?: string }> {
  const r = await fetch("/api/fleet", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  return r.json();
}
export async function switchShip(
  name: string
): Promise<{ ok: boolean; error?: string; active?: string }> {
  const r = await fetch("/api/fleet/active", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  return r.json();
}

export type Reckoning = {
  level: number;
  level_name: string;
  degraded: boolean;
  healthy: number;
  total: number;
  banner: string | null;
};
export async function getReckoning(): Promise<Reckoning> {
  return (await fetch("/api/health/reckoning")).json();
}

export async function classify(prompt: string): Promise<RoutingDecision> {
  const r = await fetch("/api/classify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt }),
  });
  return r.json();
}

// Run a job over a WebSocket, invoking onEvent for each stage event. Resolves
// with the final result payload.
function runOverWs<T>(
  path: string,
  prompt: string,
  onEvent: (e: CouncilEvent) => void
): Promise<T> {
  return new Promise((resolve, reject) => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}${path}`);
    ws.onopen = () => ws.send(JSON.stringify({ prompt }));
    ws.onmessage = (msg) => {
      const data = JSON.parse(msg.data);
      if (data.type === "result") {
        resolve(data.result as T);
        ws.close();
      } else if (data.type === "error") {
        reject(new Error(String(data.message)));
        ws.close();
      } else {
        onEvent(data as CouncilEvent);
      }
    };
    ws.onerror = () => reject(new Error(`${path} socket error`));
  });
}

export function runCouncil(
  prompt: string,
  onEvent: (e: CouncilEvent) => void
): Promise<CouncilResult> {
  return runOverWs<CouncilResult>("/ws/council", prompt, onEvent);
}

export function runCrew(
  prompt: string,
  onEvent: (e: CouncilEvent) => void
): Promise<CrewResult> {
  return runOverWs<CrewResult>("/ws/crew", prompt, onEvent);
}
