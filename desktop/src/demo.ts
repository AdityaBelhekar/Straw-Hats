import type { CouncilResult } from "./api";

// A sample council result so the full UI (answer + Open-the-Council detail)
// can be viewed without a running backend. Enabled with ?demo=1.
export const DEMO_COUNCIL: CouncilResult = {
  council_id: "demo00000001",
  objective: {
    objective: "Choose the best primary database for a new SaaS app.",
    rubric: { criteria: ["scalability", "operational cost", "team familiarity"] },
  },
  final_answer:
    "Use PostgreSQL. The council converged strongly: it scales to the app's " +
    "expected load, the team already knows it, and its operational cost is " +
    "lower than the managed NoSQL alternatives considered. One member argued " +
    "MongoDB would speed early iteration — worth revisiting only if the schema " +
    "proves highly volatile, which the reports did not find likely.",
  consensus_meter: 0.83,
  participants: ["claude-opus-4-8", "gpt-5", "gemini-3-pro", "deepseek-v4"],
  estimated_cost: 0.21,
  actual_cost: 0.184,
  reports: [
    {
      model: "claude-opus-4-8",
      summary: "Postgres is the safe, well-understood default that fits the load.",
      recommendation: "PostgreSQL",
      findings: [
        { statement: "Postgres handles the projected 5k writes/s with room to spare", confidence: 0.9 },
        { statement: "Rich ecosystem lowers operational risk", confidence: 0.85 },
      ],
      error: null,
    },
    {
      model: "gpt-5",
      summary: "Agrees on Postgres; flags JSONB as covering most NoSQL needs.",
      recommendation: "PostgreSQL with JSONB",
      findings: [
        { statement: "JSONB covers semi-structured data without a second store", confidence: 0.8 },
      ],
      error: null,
    },
    {
      model: "gemini-3-pro",
      summary: "Prefers Mongo for iteration speed on an unsettled schema.",
      recommendation: "MongoDB",
      findings: [
        { statement: "Schemaless writes speed up early product iteration", confidence: 0.65 },
      ],
      error: null,
    },
    {
      model: "deepseek-v4",
      summary: "Postgres; managed NoSQL raises operational cost materially.",
      recommendation: "PostgreSQL",
      findings: [
        { statement: "Managed NoSQL is ~2x the monthly cost at this scale", confidence: 0.7 },
      ],
      error: null,
    },
  ],
  debate: {
    converged: false,
    challenge_counts: [2],
    sycophancy_flag: false,
    rounds: [
      [
        {
          model: "claude-opus-4-8",
          agreements: ["Postgres fits the load"],
          challenges: [
            {
              claim: "MongoDB is the better default here",
              reason: "the schema is not volatile enough to justify it",
              confidence: 0.8,
            },
          ],
          revisions: [],
          error: null,
        },
        {
          model: "deepseek-v4",
          agreements: [],
          challenges: [
            {
              claim: "Schemaless writes speed up early iteration",
              reason: "JSONB gives the same flexibility inside Postgres",
              confidence: 0.7,
            },
          ],
          revisions: [],
          error: null,
        },
      ],
    ],
  },
  votes: {
    weighting: "capability",
    outcomes: [
      {
        point: { statement: "MongoDB is the better default here", challengers: ["gemini-3-pro"] },
        consensus: "disagree",
        agree_count: 1,
        disagree_count: 3,
        abstain_count: 0,
        dissent: ["gemini-3-pro"],
      },
    ],
  },
  dissent: ["gemini-3-pro agreed on: MongoDB is the better default here"],
  aborted: false,
  abort_reason: null,
};
