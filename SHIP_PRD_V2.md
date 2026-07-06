
# 🏴‍☠️ THE SHIP — Product Requirements Document

**Version:** 0.2 (Redesign — Multi-Model Ensemble Harness)
**Status:** Design Phase
**Author:** Aditya Belhekar
**Last Updated:** July 2026
**Supersedes:** `SHIP_PRD.md` (v0.1)

> This document is a living PRD. It captures the redesigned vision. New capabilities will be appended over time. Where v0.2 conflicts with v0.1, **v0.2 wins.**

---

## Table of Contents

1. [Vision & Philosophy](#1-vision--philosophy)
2. [What Changed from v0.1](#2-what-changed-from-v01)
3. [Problem Statement — The Real Pain](#3-problem-statement--the-real-pain)
4. [What The Ship Is Now](#4-what-the-ship-is-now)
5. [The Pirate Metaphor — Updated World Map](#5-the-pirate-metaphor--updated-world-map)
6. [Core Architecture — The Harness](#6-core-architecture--the-harness)
7. [The Two Modes — Crew Mode & Council Mode](#7-the-two-modes--crew-mode--council-mode)
8. [The Council Engine (Flagship Feature)](#8-the-council-engine-flagship-feature)
9. [The Captain — Orchestration & Routing](#9-the-captain--orchestration--routing)
10. [Cost & Efficiency Engine](#10-cost--efficiency-engine)
11. [Model Profiling & Capability Mapping](#11-model-profiling--capability-mapping)
12. [The Crew — Role System (Agents per Model)](#12-the-crew--role-system-agents-per-model)
13. [Tools & Execution](#13-tools--execution)
14. [Skills System](#14-skills-system)
15. [Memory System](#15-memory-system)
16. [The Desktop App (Primary Interface)](#16-the-desktop-app-primary-interface)
17. [Model & Provider Support](#17-model--provider-support)
18. [Security](#18-security)
19. [Configuration Reference](#19-configuration-reference)
20. [Tech Stack](#20-tech-stack)
21. [Roadmap](#21-roadmap)
22. [Open Decisions](#22-open-decisions)
23. [Glossary](#23-glossary)

---

## 1. Vision & Philosophy

### The One-Line Vision
> **A ship of many minds. You give one order to the Captain — the strongest brain aboard — and a crew of different AI models research, argue, vote, and reconcile until a single best answer surfaces. You never manage the models. The Captain does.**

### The Core Insight

Every serious AI user eventually does the same thing by hand:

1. They have an important question or task.
2. They don't trust a single model to get it right.
3. So they open ChatGPT, Claude, Gemini, DeepSeek — one at a time.
4. They paste the **same prompt** into each.
5. They read all the answers.
6. Then they paste all those answers back into *one* model and ask it: *"Compare these, tell me which is right, give me the best final version."*

This is slow, manual, and repetitive — but it produces **dramatically better answers** than any single model alone. That process *is* the product. The Ship automates it end-to-end so that from the user's side it is **one prompt in, one reconciled answer out.**

### What We Believe

**1. No single model is trustworthy enough alone.**
Every model has blind spots, biases, and failure modes. A panel of diverse models catches what any one misses. Diversity of models is diversity of thought.

**2. Disagreement between models is signal, not noise.**
When four models converge, confidence is high. When they split, that split *is* the most important information — it marks exactly where the hard trade-off lives. The Ship surfaces consensus and dissent instead of hiding them.

**3. The strongest model should lead, not do everything.**
Your best (most expensive) model is a bad choice for trivial work. Its job is to **orchestrate, judge, and synthesize** — not to grind through tasks a cheap model does just as well. Credits spent on a frontier model summarizing a file is credits wasted.

**4. The user commands the Captain, not the fleet.**
The user should never think about *which* model does *what*. They give one instruction. The Captain decomposes, routes, runs the debate, and reconciles. The complexity stays below the waterline.

**5. Local-first, your keys, your machine.**
A standalone desktop app. Your API keys, your data, your code stay on your machine. No telemetry, no cloud lock-in.

**6. The ship keeps sailing.**
Memory, decisions, skills, and past councils persist across sessions. You return to a crew that remembers.

---

## 2. What Changed from v0.1

The v0.1 PRD described a **role-specialized dev team** reachable over 20+ messaging channels. The redesign keeps the crew metaphor and much of the machinery, but re-centers the product on a different primary use case and a different interface.

| Area | v0.1 (old) | v0.2 (this doc) |
|---|---|---|
| **Primary purpose** | Multi-agent software dev team | General multi-model reasoning harness (research, analysis, decisions, *and* dev) |
| **Core loop** | Captain assigns fixed roles to models; specialists build software | Captain routes each prompt to the right **mode**; ensemble models research → debate → vote → synthesize |
| **Flagship feature** | Mutiny Engine (reactive conflict) | **Council Engine** (proactive fan-out, debate, and reconciliation on one prompt) |
| **Model → work mapping** | 1 model = 1 fixed role | 1 model = *many* autonomous agents; role is dynamic and task-driven |
| **Cost model** | Implicit (routing config) | **Explicit Cost & Efficiency Engine** — cheap models do cheap work, the flagship only judges/synthesizes |
| **Interface** | TUI "War Room" + 20+ messaging channels | **Standalone desktop app** (Claude-app style) with pirate/skeleton theme |
| **Messaging channels** | Telegram, Discord, Slack, WhatsApp, +16 more | **Removed.** Not a messaging bot. A desktop application. |
| **Daemon** | Background gateway daemon reachable from anywhere | Local backend service bundled inside the desktop app |

**Kept from v0.1 (still valid, reused):** the crew/role concept, Model Profiling, Crew Scaling, Mutiny (now a sub-mode of Council), Fog of War context scoping, Memory system, Skills system, Tools, Checkpoints/Rollback, Cargo Manifest, Ship's Log, Team Constitution, Fleet mode, Security hardening, the pirate world map.

**Removed from v0.1:** all messaging channel integrations (Telegram/Discord/Slack/WhatsApp/Signal/etc.), the SOS-over-messaging concept (SOS becomes an in-app alert), and the "reachable from anywhere over the internet" daemon framing.

---

## 3. Problem Statement — The Real Pain

### The pains that motivated this redesign

**Pain 1 — Single-model distrust on important work.**
For anything that matters (research, a big decision, an architecture choice, a legal/medical/financial reading), one model's answer isn't enough. Users manually poll several models. There is no tool that does this natively.

**Pain 2 — Manual copy-paste reconciliation.**
The user is the integration layer. They physically copy each model's answer and paste them into another model for comparison. This is tedious, error-prone, and doesn't scale past 2-3 models or more than a couple of rounds.

**Pain 3 — Credit waste on a single "smart" model.**
Users route *everything* through their best model because switching is friction. A frontier model reformatting JSON or summarizing a paragraph burns money for no quality gain. There's no automatic "use the cheap model for the cheap task" layer.

**Pain 4 — No structured disagreement.**
When models disagree, the user has to notice it themselves and adjudicate. There is no system that says "3 of 4 models agree on X; the dissenter, model Y, argues Z — here's why."

**Pain 5 — No memory of the reconciliation.**
Every manual multi-model session is thrown away. The reasoning, the votes, the winning synthesis — gone. Nothing persists or compounds.

> **Note from Aditya:** There are more specific pains I've hit that I haven't written down yet. I'll append them to this PRD as I remember them. Each one should be checked against the Council Engine design (Section 8) to make sure the pipeline handles it. Placeholder list is in [Section 8.9](#89-known-pain-points-to-validate-against).

### What exists today and why it falls short

| Tool | What it does | What it misses |
|---|---|---|
| ChatGPT / Claude / Gemini apps | One excellent model, clean UI | One model. No ensemble. No cross-model debate. |
| OpenRouter | Access to 200+ models via one API | A router, not a reconciler. You still pick one model per call. |
| CrewAI / AutoGen | Multi-agent orchestration frameworks | Libraries, not products. Agents tend to agree. No desktop app. No cost routing. No persistent council memory. |
| LMSYS / Chatbot Arena | Side-by-side model comparison | Evaluation tool, not a work tool. No synthesis into one answer. |
| Manual multi-model workflow | Produces great answers | Entirely manual. Slow. Unrepeatable. No memory. |

**The gap:** nobody has built a **local-first desktop app that takes one prompt, orchestrates a panel of your connected models through research + structured debate + voting, and hands back one reconciled answer** — with a strongest-model Captain routing work by capability and cost.

---

## 4. What The Ship Is Now

The Ship is a **standalone, local-first desktop application** that turns your collection of LLM API keys into a single reasoning engine that is smarter and cheaper than any one of them.

**In one paragraph:** You install the app. You connect your model providers (Anthropic, OpenAI, Google, DeepSeek, local Ollama, OpenRouter, etc.). The Ship profiles each model and appoints the strongest as **Captain**. You type one prompt. The Captain decides how to handle it — a quick answer from a cheap model, a specialist crew for a build task, or a full **Council** where every capable model researches independently, then debates, votes, and reconciles into one final answer. You get back a single response, with the option to open the hood and see who said what, who disagreed, and why.

**Technical summary:**
- Standalone desktop app (Windows / macOS / Linux) — the pirate/skeleton themed UI, in the spirit of the Claude desktop app.
- Local Python backend bundled inside the app (no separate install, no exposed network daemon).
- Model-agnostic via a single abstraction layer (LiteLLM) — connect any combination of LLMs.
- Persistent local storage: SQLite for sessions/councils/decisions + a vector index for semantic recall.
- Two orchestration modes under one Captain: **Crew Mode** (specialists) and **Council Mode** (ensemble debate).
- Strong tools + skills support (SKILL.md standard).
- Local-first: your keys, your data, your machine. No telemetry.
- Python 3.11+, open source.

---

## 5. The Pirate Metaphor — Updated World Map

| Pirate World | Product Reality |
|---|---|
| **The Ship** | The desktop app — the environment everything runs inside |
| **The Ocean / The Internet** | The world the crew researches — web, APIs, docs, services |
| **The Captain** | The strongest connected model — orchestrates, routes, judges, synthesizes |
| **The Crew** | All the connected models and the agents they run |
| **The Council** | The ensemble debate — every capable model weighs in, argues, votes |
| **Parley** | Direct 1:1 conversation with one specific model/agent |
| **Mutiny** | A sharp disagreement escalated for resolution (now a phase inside Council) |
| **The Helm** | The main config — models, keys, routing rules, cost limits |
| **Ship's Log** | The decision log — every council outcome, vote, and reasoning trail |
| **Cargo** | The working files / deliverables |
| **Cargo Manifest** | `MANIFEST.md` — every file touched, by whom, why |
| **Skill Scrolls** | The Skills system — SKILL.md files |
| **The Cannons** | The tool system — shell, files, web, browser, code exec |
| **Fog of War** | Context scoping — agents only see what they need |
| **Shore Leave** | Idle-time autonomous improvement work |
| **Dead Reckoning** | Degraded mode — sail with fewer/local models when providers are down |
| **SOS** | In-app distress alert when the crew is stuck (no longer a messaging ping) |
| **Fleet** | Multi-project mode — several ships managed from one app |
| **The Bone Flag / Skeleton** | The visual theme — skull-and-bones, dark, nautical |

---

## 6. Core Architecture — The Harness

The Ship is a **harness that sits above many models**. The architecture has four layers.

```
┌──────────────────────────────────────────────────────────────┐
│  DESKTOP APP (UI)  — pirate/skeleton theme, Claude-app feel    │
│  Prompt bar · Answer view · Council view · Crew view · Settings│
└──────────────────────────────┬───────────────────────────────┘
                               │  local IPC / localhost
┌──────────────────────────────▼───────────────────────────────┐
│  THE CAPTAIN (Orchestration Layer)                             │
│  · Intent classification (quick / crew / council)             │
│  · Task decomposition                                          │
│  · Routing by capability + cost                                │
│  · Debate moderation · Vote tallying · Final synthesis         │
└───────┬───────────────────────────┬───────────────────────────┘
        │                           │
┌───────▼─────────┐        ┌────────▼──────────┐
│  CREW MODE      │        │  COUNCIL MODE     │
│  Specialist     │        │  Ensemble debate  │
│  agents per     │        │  fan-out → argue  │
│  role           │        │  → vote → synth   │
└───────┬─────────┘        └────────┬──────────┘
        │                           │
┌───────▼───────────────────────────▼───────────────────────────┐
│  MODEL LAYER  (LiteLLM abstraction)                            │
│  Anthropic · OpenAI · Google · DeepSeek · Ollama · OpenRouter …│
│  Each model can run MULTIPLE autonomous agents concurrently     │
└───────┬───────────────────────────────────────────────────────┘
        │
┌───────▼───────────────────────────────────────────────────────┐
│  SHARED SERVICES                                               │
│  Tools · Skills · Memory (SQLite + vectors) · Checkpoints ·    │
│  Cost ledger · Model profiles · Ship's Log · Manifest          │
└───────────────────────────────────────────────────────────────┘
```

### 6.1 Multi-Model Connection
The user connects any number of models across any number of providers. Each connected model becomes a **hand** the Captain can call on. A single provider key may expose many models (e.g. OpenRouter → 200+); each is individually addressable.

### 6.2 Agents per Model (many-to-one)
A **model** is the raw engine. An **agent** is a model instance running with a specific system prompt, tool set, context scope, and objective. **One model can back many agents simultaneously.** Example: DeepSeek might simultaneously be running a "researcher" agent, a "summarizer" agent, and a "fact-checker" agent — three autonomous agents, one underlying model, running concurrently with isolated contexts.

This is the key structural change from v0.1's rigid 1-model = 1-role mapping. Roles are now *dynamic assignments*, not fixed identities.

### 6.3 The Captain
On startup (and whenever models change), the Ship profiles every connected model and appoints the **highest-capability model as Captain** (user-overridable). The Captain is the only component the user talks to. Everything else is delegated.

### 6.4 Shared Services
All modes and agents draw on shared services: the tool registry, the skill registry, memory, checkpoints, the cost ledger, and model profiles. These already exist in the v0.1 codebase and are reused.

---

## 7. The Two Modes — Crew Mode & Council Mode

Every prompt the Captain receives is routed into one of three handling paths:

### 7.1 Quick Path (no ensemble)
Trivial or clearly-scoped requests ("summarize this", "reformat this JSON", "what's the syntax for X"). The Captain routes to the **cheapest capable model** and returns the answer directly. No debate, no crew. This is the cost-saver — see [Section 10](#10-cost--efficiency-engine).

### 7.2 Crew Mode (specialists collaborate)
Multi-part *building/making* tasks ("build me an auth system", "refactor this module", "write tests + docs"). The Captain decomposes into sub-tasks and assigns **specialist agents** (Navigator/architect, Bosun/backend, Surgeon/QA, etc. — see [Section 12](#12-the-crew--role-system-agents-per-model)). Agents may run on different models chosen by fit and cost. Conflicts between specialists can escalate into a Council.

### 7.3 Council Mode (ensemble debate — the flagship)
High-stakes reasoning, research, analysis, and open-ended decisions ("research the best database for my use case", "analyze these three strategies", "is this contract clause safe?"). The Captain fans the **same objective** out to *all* capable models, runs a structured debate, holds a vote, and synthesizes one answer. Detailed in [Section 8](#8-the-council-engine-flagship-feature).

### 7.4 How the Captain chooses the path

```
Prompt → Captain classifies:
  ├─ Trivial / single-step / low-stakes ........... Quick Path
  ├─ Build / make / multi-file engineering ........ Crew Mode
  └─ Research / analyze / decide / high-stakes ..... Council Mode
```

The user can **force a mode** explicitly (a toggle in the UI, or a prefix like `/council`, `/crew`, `/quick`), overriding the Captain's classification. Default is **auto**.

---

## 8. The Council Engine (Flagship Feature)

> This is the heart of the redesign. It automates the manual "ask everyone, then reconcile" workflow into a single prompt.

### 8.1 The Pipeline (end to end)

```
                       ┌─────────────────────────────┐
   User's one prompt ──►         CAPTAIN             │
                       │  frames the shared objective │
                       └──────────────┬──────────────┘
                                      │  broadcast same objective
        ┌───────────────┬─────────────┼─────────────┬───────────────┐
        ▼               ▼             ▼             ▼               ▼
   ┌─────────┐    ┌─────────┐   ┌─────────┐   ┌─────────┐    ┌─────────┐
   │ Model A │    │ Model B │   │ Model C │   │ Model D │    │ Model … │
   │ research│    │ research│   │ research│   │ research│    │ research│
   └────┬────┘    └────┬────┘   └────┬────┘   └────┬────┘    └────┬────┘
        └───────────────┴─────────────┼─────────────┴───────────────┘
                                      ▼
                       ┌─────────────────────────────┐
                       │   STAGE 2 — CROSS-EXAMINE    │
                       │ each model sees the others'  │
                       │ (anonymized) reports and can │
                       │ rebut, agree, or revise      │
                       └──────────────┬──────────────┘
                                      ▼
                       ┌─────────────────────────────┐
                       │   STAGE 3 — VOTE             │
                       │ models vote on the contested │
                       │ points; ties noted           │
                       └──────────────┬──────────────┘
                                      ▼
                       ┌─────────────────────────────┐
                       │   STAGE 4 — SYNTHESIS        │
                       │ Captain (or a dedicated      │
                       │ judge model) reconciles into │
                       │ ONE final answer + dissent    │
                       └──────────────┬──────────────┘
                                      ▼
                          Single reconciled answer
                          (+ optional "show the debate")
```

### 8.2 Stage 1 — Independent Research (Fan-Out)
- The Captain reframes the user's prompt into a precise **shared objective** and a **rubric** (what a good answer must contain).
- The objective is broadcast to every participating model **in parallel**, each as an autonomous research agent with tool access (web search, file read, code exec as appropriate).
- Each model works **blind to the others** — no cross-contamination in round 1. This preserves genuine diversity of approach.
- Output of each: a structured **report** (findings, claims, confidence, sources).
- Participation is governed by the Cost Engine — the user can cap how many / which models join a council (e.g. "top 4 by reasoning score", "everything under $X", "exclude the two most expensive").

### 8.3 Stage 2 — Cross-Examination (Debate)
- Each model is shown the **anonymized** reports of the others ("Report 1", "Report 2"… — identities hidden to reduce brand-bias and sycophancy).
- Each model is asked to: identify agreements, challenge specific claims it disagrees with (with reasoning), flag anything it now wants to revise in its own report, and rate the others' key claims.
- Configurable **N rounds** (default 1, up to a cap). More rounds = deeper scrutiny = more cost. Debate stops early if the models converge.
- The engine extracts a set of **contested points** — the specific claims where models disagree. These are the crux.

### 8.4 Stage 3 — Vote
- For each contested point, participating models cast a vote (agree / disagree / abstain, with a one-line rationale and a confidence score).
- Votes are tallied. Configurable weighting:
  - **Equal** — one model, one vote.
  - **Capability-weighted** — votes weighted by the voter's profiled skill on the *relevant dimension* (e.g. a model with a high `reasoning` score counts more on a reasoning question). Uses profiles from [Section 11](#11-model-profiling--capability-mapping).
- The result: for each contested point, a consensus position + the dissent (who disagreed and why).

### 8.5 Stage 4 — Synthesis
- A **judge** (the Captain by default, or a dedicated high-reasoning "judge" model the user designates) receives: all reports, the debate transcript, and the vote outcomes.
- The judge produces **one final answer** that: adopts the consensus, integrates the strongest supported points, explicitly handles the contested points (states the winning position and why), and notes any minority view worth preserving.
- The judge is **forbidden from introducing new unsupported claims** — it reconciles, it doesn't invent. (Guardrail: synthesis is constrained to material that appeared in the reports/debate.)

### 8.6 The Output — One Answer, Openable
By default the user sees **one clean reconciled answer**, exactly as if they'd asked a single very good model. Below it, an expandable **"Open the Council"** view shows:
- Each model's original report.
- The debate transcript (who challenged what).
- The vote breakdown per contested point.
- A **consensus meter** (how much the panel agreed — high agreement = high confidence).
- The dissent log (minority positions preserved).

This mirrors the Mutiny Card idea from v0.1 but generalizes it to the whole panel.

### 8.7 Council Configuration
```yaml
council:
  auto_trigger: true              # let Captain decide when to convene a council
  participants: top_n             # all | top_n | under_cost | manual
  top_n: 4                        # if participants = top_n
  anonymize_reports: true         # hide model identities during debate
  debate_rounds: 1                # 0 = fan-out + vote only; higher = deeper
  early_stop_on_consensus: true   # skip debate rounds if models already agree
  vote_weighting: capability      # equal | capability
  judge: captain                  # captain | <specific-model-id>
  show_debate_by_default: false   # user can always expand
  max_cost_per_council: 2.00      # hard USD cap; abort/reduce if exceeded
```

### 8.8 Why This Beats a Single Model
- **Error cancellation:** independent models rarely make the *same* mistake; the debate surfaces and removes outliers.
- **Blind-spot coverage:** different training data / RLHF = different strengths. The union beats any single member.
- **Calibrated confidence:** the consensus meter gives the user a real signal of how sure to be.
- **Adversarial pressure:** cross-examination forces each model to defend claims, killing confident-but-wrong answers.

### 8.9 Known Pain Points to Validate Against
*(Aditya to expand — each item here must be verified as handled by the pipeline above.)*
- [ ] Near-duplicate findings across models should be **deduped** before voting, so a point isn't over-counted just because three models phrased it similarly.
- [ ] Models that **over-hedge** shouldn't dominate synthesis; the judge should weight substance over caveats.
- [ ] Cost must be **predictable and capped** — the user should see an estimated council cost *before* it runs.
- [ ] The debate must not **degrade into sycophancy** (models agreeing to agree) — anonymization + explicit "you must find at least one point to challenge" prompting.
- [ ] Long research reports must not blow context windows — chunk/summarize between stages.
- [ ] *(add more as remembered)*

---

## 9. The Captain — Orchestration & Routing

### 9.1 Captain Selection
- On startup and on any model-set change, the Ship profiles all connected models ([Section 11](#11-model-profiling--capability-mapping)).
- The model with the highest **composite orchestration score** (reasoning + instruction-following + synthesis quality) is appointed Captain.
- User can **override** and pin a specific model as Captain in settings.

### 9.2 Captain Responsibilities
1. **Classify** each incoming prompt → Quick / Crew / Council.
2. **Decompose** complex prompts into sub-tasks with dependencies.
3. **Route** each sub-task to the best-fit model by capability + cost.
4. **Moderate** the Council debate (frame objective, run rounds, extract contested points).
5. **Tally** votes.
6. **Synthesize** the final answer (unless a separate judge model is designated).
7. **Record** the outcome to the Ship's Log.

### 9.3 The Captain is Cheap to Run When Idle
The Captain only spends tokens when actually orchestrating. Classification of a trivial prompt is itself routed cheaply where possible (a small fast model can pre-classify, escalating to the Captain only when needed) — configurable.

---

## 10. Cost & Efficiency Engine

> Directly addresses Pain 3: stop wasting frontier-model credits on cheap work.

### 10.1 The Principle
Match task difficulty to model cost. The strongest/most expensive model should only run when its capability is actually needed (judging, synthesis, hard reasoning). Everything else flows to cheaper models.

### 10.2 The Task Difficulty Classifier
Every sub-task gets a difficulty estimate (trivial / simple / moderate / hard / critical). Mapping:

| Difficulty | Example | Routed to |
|---|---|---|
| Trivial | reformat, extract, rename | cheapest local/free model |
| Simple | short summary, boilerplate code | cheap fast model |
| Moderate | standard function, focused research | mid-tier model |
| Hard | architecture, multi-step reasoning | high-tier model |
| Critical | final synthesis, security judgment | Captain / best model |

### 10.3 The Cost Ledger
- Every model call records tokens + estimated USD.
- Live running total per session and per council.
- Per-council and per-session **budget caps** (hard stop or graceful degrade).
- The UI shows **estimated cost before** a council runs, and **actual cost after**.

### 10.4 Efficiency Controls (user-facing)
```yaml
cost:
  monthly_budget: 50.00           # optional soft ceiling with warnings
  per_council_cap: 2.00           # hard cap per council
  prefer_cheap_when_equal: true   # if two models score similarly, pick cheaper
  free_first: true                # use local/free models for trivial work
  show_estimates: true            # always show projected cost before big runs
```

### 10.5 Savings Report
A periodic "Plunder Report": *"This week the Ship routed 340 trivial tasks to cheap models, saving an estimated \$X versus running everything on the Captain."* Turns the cost engine into a visible, satisfying feature.

---

## 11. Model Profiling & Capability Mapping

*(Carried over from v0.1, extended for Council use.)*

On connect, each model runs a short benchmark (~60s) of micro-tasks and gets a capability profile:

```yaml
model: claude-opus-4-8
profile:
  reasoning: 0.94
  code_quality: 0.90
  research_depth: 0.88
  synthesis_quality: 0.93
  instruction_following: 0.96
  speed: 0.62
  cost_per_1k_tokens_in: 0.005
  cost_per_1k_tokens_out: 0.025
best_for: [captain, judge, hard_reasoning, synthesis]
avoid_for: [high_volume_trivial]   # too expensive for cheap work
```

**New profile dimensions for Council:**
- `research_depth` — quality/thoroughness of independent research.
- `synthesis_quality` — ability to reconcile multiple inputs into one coherent answer (drives judge selection).
- Used for **capability-weighted voting** (Section 8.4) and **Captain/judge selection** (Section 9.1).

Profiles are cached and refreshed on demand (`Re-profile` button, or automatically when a model is added/updated).

---

## 12. The Crew — Role System (Agents per Model)

Crew Mode still uses specialist roles, but roles are now **dynamic agent assignments** rather than fixed model identities. Any model can be assigned any role for a given task, chosen by capability + cost. The roster (kept from v0.1):

- 🎖️ **Captain** — orchestrator, router, judge.
- 🗺️ **Navigator** — architecture / system design.
- ⚓ **Bosun** — backend.
- ⚙️ **Engineer** — frontend.
- 🔧 **Carpenter** — full-stack / rapid prototyping.
- 🐳 **Rigger** — DevOps / infra.
- 🔐 **Powder Monkey** — security / AppSec.
- 🤖 **Artificer** — AI/ML.
- 📊 **Cartographer** — data science.
- 🧬 **Alchemist** — data engineering.
- 🔬 **Surgeon** — QA / testing.
- 💥 **Gunner** — red team / adversarial.
- 📋 **Quartermaster** — code review.
- 🗒️ **Scribe** — docs.
- 📦 **Purser** — project management / scope.
- 🎨 **Artisan** — UI/UX.
- 🌐 **Lookout** — performance / SEO.
- 🔗 **Liaison** — integrations / APIs.

Each role has: a specialty, a behavioral archetype, a trust level, a context scope (Fog of War), and a default skill set. Full definitions carry over from `SHIP_PRD.md` §5 — unchanged and still valid.

**Crew scaling** (1 model → N models) also carries over: with few models, one model backs several roles; with many, near 1:1. See v0.1 §6.

---

## 13. Tools & Execution

Strong tool support is a first-class requirement. The tool system from v0.1 is reused and expanded.

### 13.1 Core Tools
- **Shell execution** — run terminal commands (with a dangerous-command blocklist + readonly variant).
- **File system** — read / write / edit / list (with `.shipignore` + path-escape protection).
- **Web search** — pluggable providers (Tavily, Brave, DuckDuckGo, SearXNG, Exa, Perplexity).
- **Browser automation** — navigate / click / fill / screenshot / extract (Playwright).
- **Code execution** — sandboxed Python/JS/shell with timeout.
- **Checkpoints & rollback** — snapshot before file changes; roll back on demand.
- **Vision** — image analysis via multimodal models.
- **Image generation** — optional (FLUX / DALL·E / etc.).
- **MCP integration** — connect any Model Context Protocol server, exposing its tools to agents.

### 13.2 Per-Agent Tool Permissions
Tools are gated by trust level and role (from v0.1's `ToolRegistry` + `ToolPermission`). A research agent in a Council might get web-search + file-read only; a Bosun agent in Crew Mode gets write + execute.

### 13.3 Council-Aware Tools
In a Council, each research agent gets its own **isolated tool session** so parallel web searches / file reads don't interfere. Results are attributed to the agent that produced them.

### 13.4 Context References
`@file:`, `@folder:`, `@url:`, `@git:diff` injection into any prompt (from v0.1).

---

## 14. Skills System

Strong skill support is a first-class requirement. Reused from v0.1, unchanged in format.

- **SKILL.md format** — compatible with the agentskills.io open standard (frontmatter + body).
- **Progressive disclosure** — skills load on demand, no token waste.
- **Role/agent scoping** — a skill can belong to a role; only agents in that role pay its token cost.
- **Sources:** built-in skills, auto-created skills (agents write skills from experience), community hub, workspace skills, crew-level skills.
- **Skill vetting** — static scan before install (from v0.1 security).
- **Council skills** — skills that encode *how to research a domain well* (e.g. "how to evaluate a database choice") can be attached to Council research agents to raise baseline quality.
- **CLI/UI:** search, install, update, list, create.

---

## 15. Memory System

Four-layer memory from v0.1, extended with a **Council memory**.

### Layer 1 — Agent Personal Memory
Per-agent `MEMORY.md` + `USER.md`. What each agent has learned about the project and the user.

### Layer 2 — Team Working Memory
Shared `TEAM_MEMORY.md` visible to all agents; Captain arbitrates conflicts.

### Layer 3 — Team Constitution
`CONSTITUTION.md` — locked decisions, standards, definition-of-done, no-go zones. Amendable by consensus.

### Layer 4 — Session & Council Search
All sessions **and councils** stored in SQLite with FTS5 + a vector index. The user (or an agent) can ask "what did the council conclude about databases last month?" and get the reconciled answer, the vote, and the dissent.

### Council Memory (new)
Every council's outcome is persisted as a first-class record: objective, participants, reports, debate, vote, final synthesis, consensus level, cost. This means:
- Councils **compound** — a future council can be seeded with a past council's conclusion.
- Reconciliations are never thrown away (fixes Pain 5).

### Memory Security
All memory writes scanned for prompt injection, credential exfiltration, and invisible Unicode; duplicates blocked. (From v0.1.)

---

## 16. The Desktop App (Primary Interface)

> Replaces the v0.1 TUI-only + messaging-channels model. The Ship is now a **standalone desktop application**, in the spirit of the Claude desktop app, with the pirate/skeleton theme.

### 16.1 Design Principles
- **Feels like a great chat app first.** A clean prompt bar and a single answer stream — the ensemble complexity is hidden until the user wants it.
- **One-click depth.** "Open the Council" reveals the debate; collapsed by default.
- **Skeleton/pirate identity.** Dark theme, skull-and-bones motif, nautical language — tasteful, not gimmicky. Consistent visual language with the Claude-app's calm layout.
- **Local and private.** No login required beyond the user's own API keys. No cloud account.

### 16.2 Primary Screens

**A. Chat / Command View (home)**
- Big prompt bar. Mode selector: `Auto | Quick | Crew | Council` (default Auto).
- Streaming answer. Below the answer: a compact **provenance strip** — "Answered by Council of 4 · 92% consensus · $0.18 · Open ▸".
- Attachments / context references (`@file`, `@url`).

**B. Council View (the differentiator)**
- Live, during a running council: a **panel grid** — one card per participating model showing its status (researching / debating / voting / done), like the Crow's Nest radar but for the ensemble.
- After: the reports, debate transcript, vote breakdown, consensus meter, dissent log.
- A **cost meter** ticking up, with the pre-run estimate shown.

**C. Crew View**
- For Crew Mode tasks: the specialist board — which agent (on which model) is doing which sub-task, dependencies, status. (Bounty-board style.)

**D. Models / Helm View**
- Connected providers + models, their capability profiles, cost per token, who is Captain, who is the designated judge.
- Buttons: Add model, Re-profile, Set Captain, Set judge, Test connection.

**E. Cost / Plunder View**
- Running spend, budgets, per-council history, the savings report.

**F. Memory & Log View**
- Searchable sessions + councils, Ship's Log (decisions), Constitution, Manifest.

**G. Skills & Tools View**
- Installed skills, install/search, tool permissions per role, MCP servers.

**H. Settings**
- Providers/keys (stored in local encrypted keystore), routing rules, cost caps, council defaults, theme, execution backend.

### 16.3 In-App SOS
When the crew is stuck (loop, repeated error, budget exceeded mid-task), the app raises an **in-app alert** (banner + optional OS notification) — not a messaging ping. The user can intervene, raise the budget, or abort.

### 16.4 Keyboard-First
Full keyboard navigation and shortcuts (the app should feel fast to power users, like a good terminal/IDE).

---

## 17. Model & Provider Support

Model-agnostic via LiteLLM. Any combination of:

| Provider | Notes |
|---|---|
| Anthropic | Claude (Opus / Sonnet / Haiku, latest) |
| OpenAI | GPT family, reasoning models |
| Google | Gemini family |
| DeepSeek | V-series |
| Mistral | Large / Medium / Small |
| Meta Llama, Qwen, etc. | via Ollama / OpenRouter |
| xAI Grok, MiniMax, Nous | via native or OpenRouter |
| **OpenRouter** | single key → 200+ models |
| **Ollama / LM Studio / vLLM / any OpenAI-compatible endpoint** | local & self-hosted |

**Provider features carried over:** provider routing, fallback providers (auto-failover), credential pools (rotate keys on rate limit), Dead Reckoning degraded mode when providers are down.

---

## 18. Security

- **Local-first:** all data in a local app-data directory. No telemetry. API keys in a local **encrypted keystore**.
- **No exposed daemon:** the backend runs on localhost inside the app; not a network service reachable from outside.
- **Sandboxed execution:** optional Docker backend with read-only root, dropped capabilities, no network for sandboxed code.
- **Memory scanning:** injection / exfiltration / invisible-Unicode filtering on all memory writes.
- **Inter-agent validation:** messages between agents validated (HMAC) to prevent impersonation across a council/crew. (From v0.1 §23 security hardening — reused.)
- **Skill vetting:** static scan + user-visible diff before installing any community skill.
- **Trust levels:** per-role tool gating.

---

## 19. Configuration Reference

### `helm.yaml` — The Helm (main config)
```yaml
ship:
  name: "my-ship"
  version: "0.2"
  theme: skeleton            # skeleton | dark | nautical | custom

# Model providers
providers:
  - name: anthropic
    api_key: "${ANTHROPIC_API_KEY}"
    models: [claude-opus-4-8, claude-sonnet-5, claude-haiku-4-5]
  - name: openai
    api_key: "${OPENAI_API_KEY}"
    models: [gpt-5, gpt-5-mini]
  - name: google
    api_key: "${GEMINI_API_KEY}"
    models: [gemini-3-pro, gemini-3-flash]
  - name: deepseek
    api_key: "${DEEPSEEK_API_KEY}"
    models: [deepseek-v4]
  - name: ollama
    endpoint: "http://localhost:11434"
    models: [llama3.3, qwen3]
  - name: openrouter
    api_key: "${OPENROUTER_API_KEY}"
    models: [auto]

# Captain & judge
captain:
  mode: auto                 # auto (highest-profiled) | pinned
  pinned: null               # e.g. claude-opus-4-8
judge:
  mode: captain              # captain | pinned
  pinned: null

# Routing / difficulty
routing:
  auto_classify: true        # Captain classifies quick/crew/council
  quick_model: gemini-3-flash
  difficulty_map:
    trivial: ollama/llama3.3
    simple: gemini-3-flash
    moderate: claude-sonnet-5
    hard: gpt-5
    critical: claude-opus-4-8

# Council defaults
council:
  auto_trigger: true
  participants: top_n
  top_n: 4
  anonymize_reports: true
  debate_rounds: 1
  early_stop_on_consensus: true
  vote_weighting: capability
  judge: captain
  show_debate_by_default: false
  max_cost_per_council: 2.00

# Cost engine
cost:
  monthly_budget: 50.00
  per_council_cap: 2.00
  prefer_cheap_when_equal: true
  free_first: true
  show_estimates: true

# Memory
memory:
  agent_memory: true
  team_memory: true
  council_memory: true
  vector_index: true
  external_provider: null

# Execution
execution:
  backend: local             # local | docker
  docker:
    image: python:3.11-slim
    readonly_root: true

# Security
security:
  memory_scanning: true
  skill_vetting: true
  inter_agent_validation: true
  encrypted_keystore: true

# Features
fog_of_war: { enabled: true }
shore_leave: { enabled: true, max_tasks_per_agent: 3 }
checkpoints: { enabled: true, max: 20 }
```

---

## 20. Tech Stack

| Layer | Technology | Why |
|---|---|---|
| Language (backend) | Python 3.11+ | Existing codebase; richest agent/LLM ecosystem |
| LLM abstraction | LiteLLM | One interface to 100+ models |
| Schemas | Pydantic v2 | Strict typing throughout (already used) |
| Async | asyncio + anyio | Parallel fan-out is core to the Council |
| Local storage | SQLite + FTS5 | Sessions, councils, decisions, full-text search |
| Vectors | FAISS / sqlite-vec + sentence-transformers | Semantic recall over councils/memory |
| Tools | Playwright (browser), subprocess (exec) | Reused from v0.1 |
| **Desktop shell** | **Tauri** (recommended) or Electron | Web-tech UI + native window; Tauri = smaller/faster, Electron = more mature. **See Open Decisions.** |
| Frontend | React/Svelte + a design system | Claude-app-like feel; skeleton theme |
| Backend↔UI bridge | Local IPC / localhost HTTP + WebSocket | Stream tokens + live council state to the UI |
| Packaging | Tauri/Electron bundlers + PyInstaller sidecar | Ship Python backend inside the desktop app |
| Build/CI | GitHub Actions | Test + build installers per OS |

**Migration note:** the v0.1 Textual TUI can remain as an optional "terminal mode," but the **desktop app is now the primary interface.** The Python backend (core, providers, tools, skills, memory, features) is largely reusable; the new work is (a) the Council Engine, (b) the Cost Engine, (c) the desktop shell + UI, and (d) removing the messaging-channel layer.

---

## 21. Roadmap

### v0.2 — The Ensemble (this redesign's foundation)
- [ ] Remove messaging-channel layer; refocus backend around the harness.
- [ ] **Council Engine** — fan-out → cross-examine → vote → synthesize (Section 8).
- [ ] Council memory (persist every council outcome).
- [ ] **Cost & Efficiency Engine** — difficulty classifier + cost ledger + caps + estimates.
- [ ] Captain routing (Quick / Crew / Council auto-classification).
- [ ] Extended model profiling (research_depth, synthesis_quality).
- [ ] Capability-weighted voting.

### v0.3 — The Desktop Ship
- [ ] Desktop shell (Tauri/Electron) with Python sidecar.
- [ ] Chat view + Council view (live panel grid + consensus meter).
- [ ] Models/Helm view, Cost/Plunder view, Settings, encrypted keystore.
- [ ] Skeleton/pirate theme system.
- [ ] In-app SOS alerts.

### v0.4 — Depth
- [ ] Crew view + full specialist collaboration in the desktop app.
- [ ] Skills hub UI + MCP server management UI.
- [ ] Multi-round debate tuning + dedup/anti-sycophancy guards.
- [ ] Fleet mode (multi-project) in the app.
- [ ] Dead Reckoning degraded mode surfaced in UI.

### v1.0 — Full Sail
- [ ] Savings/Plunder reports + budget analytics.
- [ ] Session & council replay.
- [ ] MLOps trajectory export (single + multi-agent councils as training data).
- [ ] Auto-update, signed installers, one-click install per OS.
- [ ] Optional terminal mode (TUI) parity.

---

## 22. Open Decisions

These need a call before/early in build. Recommendations included.

1. **Desktop framework — Tauri vs Electron.**
   *Recommendation: **Tauri.*** Smaller binaries, lower memory, better security posture; pairs cleanly with a bundled Python sidecar. Electron is the safer/more-documented fallback if the team wants maximum ecosystem maturity. This is the single biggest architectural fork.

2. **Backend embedding — sidecar process vs REST-over-localhost vs embedded.**
   *Recommendation:* run the existing Python backend as a **local sidecar** exposing a localhost WebSocket/HTTP API the UI talks to. Cleanest reuse of the current code; enables token streaming + live council state.

3. **Default judge — Captain vs a dedicated judge model.**
   *Recommendation:* default judge = Captain, but expose a "designate judge" setting for users who want a specific model synthesizing.

4. **How aggressive is auto-classification?**
   Should Council trigger automatically, or only on explicit `/council`? *Recommendation:* auto-trigger **on**, but always show *why* a council was convened and let the user downgrade to Quick with one click (cost control + trust).

5. **Anonymization in debate — always vs optional.**
   *Recommendation:* anonymize by default (reduces brand-bias/sycophancy); allow power users to reveal identities.

6. **Vote weighting default — equal vs capability-weighted.**
   *Recommendation:* capability-weighted by the *relevant* dimension, but show the equal-weight tally too so the user can see if weighting changed the outcome.

7. **Terminal mode — keep or drop?**
   *Recommendation:* keep the existing TUI as an optional secondary interface (cheap to maintain, useful for headless/servers), but do not let it slow the desktop app.

---

## 23. Glossary

- **Harness** — the whole system sitting above many models, orchestrating them.
- **Captain** — the strongest connected model; orchestrates, routes, judges, synthesizes.
- **Agent** — a model instance running with a specific prompt, tools, scope, and objective. One model can back many agents.
- **Quick Path** — trivial prompts answered directly by the cheapest capable model.
- **Crew Mode** — specialist agents collaborate on a build/make task.
- **Council Mode** — every capable model researches the same objective independently, then debates, votes, and reconciles into one answer.
- **Council** — one run of the Council pipeline; persisted as a first-class memory record.
- **Cross-examination** — the debate stage where each model critiques the others' (anonymized) reports.
- **Judge** — the model (Captain by default) that writes the final synthesized answer.
- **Consensus meter** — a measure of how much the panel agreed; a confidence signal.
- **Cost Ledger** — the running record of token spend and USD estimates.
- **Plunder Report** — the savings summary from routing cheap work to cheap models.
- **The Helm** — the main config file.

---

*The Ship — PRD v0.2*
*Status: Design phase — redesign toward a multi-model ensemble desktop app.*
*"One order to the Captain. A crew of many minds. One answer that's better than any of them alone."*
🏴‍☠️💀
