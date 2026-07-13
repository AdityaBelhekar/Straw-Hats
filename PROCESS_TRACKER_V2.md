# 🏴‍☠️ THE SHIP — V2 Build Tracker

**Tracks:** `SHIP_PRD_V2.md` (v0.2 — Multi-Model Ensemble Harness)
**Started:** 2026-07-06
**Rule:** One session = one part = one commit. Each part is self-contained, tested, and committed before the next begins.

> Legend: ⬜ not started · 🟨 in progress · ✅ done

---

## How we work

- Each **Part** below is one working session. Do not start a new part until the current one is committed.
- Every part ends with: (1) code + tests green, (2) this tracker updated, (3) a `feat:`/`refactor:`/`chore:` commit.
- Reuse the existing v0.1 backend wherever the PRD says "carried over." New work is the Council Engine, Cost Engine, Captain routing, and the desktop app.
- Commit message format: `feat(v2): Part N — <title>`.

---

## Phase A — v0.2 The Ensemble (backend foundation)

| # | Part | Scope | PRD ref | Status |
|---|------|-------|---------|--------|
| 1 | **Cleanup & Refocus** | Remove messaging channels (Telegram/Discord/Slack); keep CLI. Slim the gateway to a local harness. Migrate config to `helm.yaml` v0.2 schema (providers, captain, judge, routing, council, cost blocks). | §2, §19 | ✅ |
| 2 | **Cost & Efficiency Engine** | Task difficulty classifier (trivial→critical), cost ledger (tokens + USD per call/session/council), budget caps (hard/soft), pre-run estimates, savings tracking. | §10 | ✅ |
| 3 | **Extended Model Profiling** | Add `research_depth` + `synthesis_quality` dimensions to profiler. Composite orchestration score for Captain/judge selection. Cache + re-profile. | §11, §9.1 | ✅ |
| 4 | **Captain Routing** | Intent classifier → Quick / Crew / Council path. Cheap pre-classifier with escalation. Force-mode (`/quick`, `/crew`, `/council`). | §7, §9 | ✅ |
| 5 | **Council Engine — Fan-Out** | Stage 1: Captain frames shared objective + rubric; broadcast to N models in parallel (blind); structured report schema (findings, claims, confidence, sources). Participation caps via Cost Engine. | §8.1–8.2 | ✅ |
| 6 | **Council Engine — Debate & Vote** | Stage 2 cross-examination (anonymized reports, N rounds, early-stop on consensus, "challenge ≥1 claim"). Stage 3 voting (equal + capability-weighted), contested-point extraction, dedup. | §8.3–8.4, §8.9 | ✅ |
| 7 | **Council Engine — Synthesis & Output** | Stage 4 judge synthesis (consensus + contested resolution + minority view), no-new-claims guardrail. Consensus meter, dissent log, "Open the Council" data model. | §8.5–8.6 | ✅ |
| 8 | **Council Memory** | Persist each council (objective, participants, reports, debate, vote, synthesis, consensus, cost) in SQLite + FTS5 + vector index. Seed future councils from past ones; searchable recall. | §15 | ✅ |

## Phase B — v0.3 The Desktop Ship

| # | Part | Scope | PRD ref | Status |
|---|------|-------|---------|--------|
| 9 | **Backend Sidecar API** | Localhost WebSocket/HTTP API over the harness. Token streaming + live council state events. PyInstaller-friendly entry point. | §20 (Open Decision 2) | ✅ |
| 10 | **Desktop Shell Scaffold** | Tauri app + Python sidecar packaging. Skeleton/pirate theme system + design tokens. App boots and talks to backend. | §16, §20 | ✅ |
| 11 | **Chat / Command View** | Prompt bar, mode selector (Auto/Quick/Crew/Council), streaming answer, provenance strip ("Council of 4 · 92% · $0.18"), `@file`/`@url` context. | §16.2 A | ✅ |
| 12 | **Council View** | Live panel grid (per-model status), consensus meter, ticking cost meter, reports/debate/vote/dissent expandables. | §16.2 B | ✅ |
| 13 | **Helm / Cost / Settings Views** | Models+profiles+Captain/judge, cost/plunder history, encrypted keystore for keys, routing & council defaults, theme. | §16.2 D/E/H, §18 | ✅ |
| 14 | **In-App SOS** | In-app distress alerts (banner + OS notification) on loop/repeated-error/budget-exceeded, with intervene/raise-budget/abort. | §16.3 | ✅ |

## Phase C — v0.4 Depth


| # | Part | Scope | PRD ref | Status |
|---|------|-------|---------|--------|
| 15 | **Crew View + Collaboration** | Specialist board in-app: agent↔model↔sub-task, dependencies, status. Crew→Council escalation surfaced. | §16.2 C, §12 | ✅ |
| 16 | **Skills & Tools UI + MCP** | Skills hub (search/install/create), per-role tool permissions, MCP server management UI. | §16.2 G, §13–14 | ✅ |
| 17 | **Fleet + Dead Reckoning + Debate Tuning** | Fleet (multi-project) in app, Dead Reckoning degraded mode surfaced, multi-round debate + anti-sycophancy guard refinement. | §21 v0.4 | ✅ |

## Phase D — v1.0 Full Sail

| # | Part | Scope | PRD ref | Status |
|---|------|-------|---------|--------|
| 18 | **Plunder Reports & Analytics** | Savings/plunder report + budget analytics dashboards. | §10.5, §21 | ⬜ |
| 19 | **Replay** | Session & council replay (step through reports→debate→vote→synthesis). | §21 v1.0 | ⬜ |
| 20 | **MLOps Export** | Trajectory export of single + multi-agent councils as training data. | §21 v1.0 | ⬜ |
| 21 | **Ship It** | Auto-update, signed installers per OS, optional TUI parity. | §21 v1.0 | ⬜ |

---

## Open decisions to lock before the parts that need them

- **Part 10:** Tauri vs Electron → PRD recommends **Tauri**. (Open Decision 1)
- **Part 4/5:** Auto-trigger Council aggressiveness → default **on**, always show why + one-click downgrade. (Open Decision 4)
- **Part 6:** Vote weighting default → **capability-weighted**, show equal tally too. (Open Decision 6)
- **Part 7:** Default judge → **Captain**, with "designate judge" setting. (Open Decision 3)

---

## Log

- 2026-07-06 — Plan created. 21 parts across 4 phases. Ready to start Part 1.
- 2026-07-06 — Part 1 done. Removed Telegram/Discord/Slack channels + tests; migrated config to `helm.yaml` v0.2 schema (captain/judge/routing/council/cost/execution blocks) with YAML load/save; added `resolved_captain_model`; added `helm.example.yaml`; dropped `telegram` extra, added `pyyaml`. Suite: 121 passed.
- 2026-07-06 — Part 2 done. New `features/cost.py`: `DifficultyClassifier` (trivial→critical, keyword+length heuristic, security/synthesis force-critical), `PriceBook` (built-in prices + free local models + unknown fallback), `CostLedger` (per-call/session/council totals, per-council hard cap via `BudgetExceeded`, soft monthly budget, pre-run council estimates, savings/plunder report). Suite: 143 passed.
- 2026-07-06 — Part 3 done. Extended `ModelProfile` with `research_depth` + `synthesis_quality`, split in/out token pricing, and `best_for`/`avoid_for` tags; added `orchestration_score` property and two benchmark tasks (research + synthesis). Added `ModelProfiler.select_captain`/`select_judge` (§9.1). Surfaced new dims in `model profile` CLI. Suite: 146 passed.
- 2026-07-06 — Part 4 done. New `core/captain_router.py`: `CaptainRouter` classifies each prompt into Quick/Crew/Council with a stated reason; force prefixes `/quick|/crew|/council|/auto` via `parse_force_prefix`; intent verbs (research vs build) decide first, then difficulty; Quick-path model resolved from `quick_model`→difficulty_map→Captain. Wired into gateway (`classify_path`, strips prefix + logs path). Council/Crew execution still handled by Captain until Parts 5–7. Suite: 166 passed.
- 2026-07-06 — Part 5 done. New `features/council/` package: `schemas.py` (Claim/Rubric/CouncilObjective/ResearchReport with tolerant `parse`/FanOutResult), `selection.py` (`ParticipantSelector`: all/top_n-by-research-fitness/under_cost/manual), `engine.py` (`CouncilEngine.frame_objective` + `convene_fanout`: parallel blind research via asyncio.gather, per-council cost recording, pre-run estimate + cost-cap trim/abort, one failing model can't sink the council). Suite: 179 passed.
- 2026-07-06 — Part 6 done. Council Stage 2+3. Schemas: Critique/Challenge (with `parse`), ContestedPoint, Stance/Vote/ContestedOutcome/VoteResult, DebateResult. `CouncilEngine.cross_examine` (anonymized peer reports, N rounds, "must challenge ≥1", early-stop on consensus) + `_extract_contested` dedup (Jaccard≥0.8 or containment≥0.9). `vote` tallies equal + capability-weighted (records equal counts alongside), consensus + dissent per point. Fixed empty-block parser bug (colon eats inline spaces only). Suite: 187 passed.
- 2026-07-06 — Part 7 done. Council Stage 4 + full pipeline. `CouncilResult` (openable output) + `consensus_from_votes` (mean decisiveness meter). `CouncilEngine.synthesize` (judge reconciles reports+debate+votes into one answer with a no-new-claims guardrail; judge = captain or configured model) and `run` (fan-out→debate→vote→synthesis, assembles consensus meter + dissent log + cost totals, aborts cleanly when no models). Council engine is now complete; gateway/UI dispatch comes with the sidecar (Part 9). Suite: 197 passed.
- 2026-07-06 — Part 8 done. New `features/council/memory.py`: `CouncilStore` (aiosqlite) persists each `CouncilResult` as JSON + FTS5 (`search`) + a dependency-free hashing `Embedder` vector index (`semantic_search`), with `recent`, `get`, and `seed_context` (compact prior-council block for compounding). Engine gains optional `store`: `run` seeds framing from memory and persists the finished council. Malformed FTS queries return []. Suite: 209 passed. **Phase A (v0.2 backend) complete.**
- 2026-07-06 — Part 9 done. Council engine gains a live-event hook: `run(on_event=...)` emits stage events (objective_framed, fanout_started, report_completed×N, debate_completed, vote_completed, synthesis_started, council_completed/aborted). New `sidecar/` package: `HarnessService` (façade: models/classify/run_council/memory; `from_settings` builds real providers + cached profiles + auto-Captain), `create_app` (FastAPI: /health, /models, /classify, /council, /councils[/search|/{id}], WS /ws/council streaming events→result via lifespan), `server.main` (loopback-only uvicorn, PyInstaller entry + `straw-hats-sidecar` script). Added fastapi/uvicorn deps, httpx dev dep. Suite: 216 passed. **Phase B (desktop) begins.**
- 2026-07-06 — Part 10 done. **Decision:** no Rust toolchain on this machine → built the reusable web frontend now (runs in-browser via Node), native Tauri/Electron wrapper deferred (open decision stays open). New `desktop/` Vite+React+TS app with the skeleton theme (`theme.css`), skull-and-bones identity mark (`SkullMark.tsx`), sidecar client (`api.ts`: health/classify/runCouncil-over-WS), `PromptBar` (Auto/Quick/Crew/Council + force-prefix), live `CouncilView` (per-model crew grid + phase log from the event stream), and the `App` shell (topbar/hero/answer/provenance strip with consensus meter). Vite proxies /api+/ws to the sidecar. `npm run build` green; verified visually in-browser. `.claude/launch.json` added for preview.
- 2026-07-13 — Part 17 done. Fleet + Dead Reckoning + Debate Tuning. **Debate tuning** (core, §8.3): `CouncilConfig` gains `max_debate_rounds` + `anti_sycophancy`; `DebateResult` gains `challenge_counts` (per round) + `sycophancy_flag`. `cross_examine` rewritten — rounds after the first are *progressive* (each model sees the challenges raised so far via a new `_DEBATE_REFINE_SYSTEM` "don't cave" prompt + a CHALLENGES-SO-FAR block). A quiet first round = genuine early consensus (unchanged). If challenges instead *collapse* to zero in a later round, the anti-sycophancy guard runs one extra verification round (capped by `max_debate_rounds`): staying quiet confirms consensus, resurfacing challenges sets `sycophancy_flag` and prepends a caveat to the dissent log. **Fleet** (§21): service `list/create/switch_ship` over `FleetManager` + `/fleet` (GET/POST) & `PUT /fleet/active`; a Fleet section in `HelmView` (ships list, active ⚓ badge, Set-sail, Launch-ship). **Dead Reckoning** (§21): one-shot `reckoning()` (`DeadReckoningEngine._check_health`) → `GET /health/reckoning` (level/counts/banner); `ReckoningBanner` polled on load + every 60s, shows the degradation level when not FULL. Frontend also: Debate type + demo fixture updated, sycophancy note in `CouncilDetail`, `max_debate_rounds`+`anti_sycophancy` controls in `SettingsView`, api.ts bindings, theme CSS. Suite: **263 passed** (+9). `npm run build` green. Verified live: reckoning PORT banner rendered against unreachable providers, Fleet create+switch round-tripped E2E, Settings anti-sycophancy toggle persisted (test artifacts cleaned up); no console errors.
- 2026-07-12 — Part 16 done. Skills & Tools UI + MCP ("The Charts"). Config: new `MCPServerConfig`/`MCPConfig`, `ToolsConfig` (per-role tool permissions), added `tools`+`mcp` blocks to `StrawHatsSettings`. Service: lazy `SkillRegistry` + `SkillVetter`; `TOOL_CATALOG` (11 tools read off class attrs, grouped filesystem/execution/web/skills); methods `list/search/get/create_skill` (create routes through `WriteSkillTool`+vetting+reload), `list_tools`/`set_tool_permission`, `list/save/remove_mcp_server`, `_persist` helper. Sidecar routes: `GET /skills[?q]`, `GET /skills/{name}` (body+vetting), `POST /skills`; `GET /tools` (catalog+roles), `PUT /tools/{name}/permission`; `GET /mcp/servers`, `PUT /mcp/servers` (add/replace by name), `DELETE /mcp/servers/{name}`. Frontend: `SkillsView` ("Charts" nav tab) with 3 sub-tabs — Skills hub (search + card grid + detail modal w/ vetting badge + New-skill modal), Tool Permissions (role-chip grid per tool, empty = all crew), MCP Servers (list + add/remove); api.ts bindings + theme CSS. Suite: 254 passed; `npm run build` green. Verified live end-to-end against the running sidecar (10 builtin skills render, detail modal + vetting, permission toggle round-trips + resets, MCP add/persist/delete) via DOM inspection; no console errors.
- 2026-07-06 — Part 15 done. Crew Mode built out + board. New `features/crew/`: `schemas.py` (CrewTask/CrewResult/TaskStatus + tolerant `parse_plan`), `engine.py` (`CrewEngine`: Captain decomposes → text plan; per-role model assignment lead-roles→Captain / others→cheapest; dependency-ordered execution with parallel levels; a flagged decision **escalates to a Council**; Captain summarizes; streams crew_started/plan_ready/task_started/task_completed/crew_escalation/crew_completed + cost). Sidecar: `run_crew` + `/crew` + WS `/ws/crew`. Frontend: `CrewBoard` (specialist cards: role, model, status, deps, ⚖ council badge) + crew path wired into App turns. Suite: 242 passed; `npm run build` green; clean mount.
- 2026-07-06 — Part 14 done. In-app SOS. Council engine `_sos()` emits an `sos` event (over the same stream, carries kind/reason/actions) at three distress points: no models (`no_models`), per-council budget cap hit (`budget`), and every model failing (`errors` + abort). Frontend `SosBanner` (skeleton-red, slide-in) shows kind-specific title + action buttons (Raise the cap → Settings, Add a model → Settings, Try again, Dismiss) and fires a best-effort OS `Notification`. Wired into `App` council stream. Suite: 232 passed; `npm run build` green; clean mount verified. **Phase B (v0.3 desktop) complete.** Backend: `security/keystore.py` `EncryptedKeystore` (Fernet, master key in a 0600 file, decrypt-fail → empty not crash; added `cryptography` dep). Sidecar service+routes: `/providers` (+key status), `PUT /providers/{name}/key`, `/config` (GET + PUT with an editable allowlist, persists to helm.yaml), `/cost/summary`, `/cost/plunder`. Frontend: top-nav tabs (Command/Helm/Plunder/Settings); `HelmView` (models+profiles table, Captain badge, providers+key status), `CostView` (spend/saved stat tiles, budgets, spend-by-model bars, tasks-by-difficulty), `SettingsView` (council/cost toggles → live save, provider key entry). Views degrade to a graceful "Harness offline". Suite: 228 passed; `npm run build` green; nav+offline verified via DOM.
- 2026-07-06 — Part 12 done. Live Council View. Engine `_emit` now stamps every event with the running per-council `cost`. `CouncilView` rebuilt into a panel: a Framing→Research→Debate→Vote→Synthesis **stage stepper** (active pip pulses), per-model status cards, and a **ticking cost meter** (spent vs pre-run estimate, turns red if over). `CouncilDetail` gains a **Cross-examination** pane rendering debate rounds → per-model challenges (claim + reason + confidence). Extended `api.ts` with Debate/Critique/Challenge types + `debate` on CouncilResult; demo fixture gains debate data. Sidecar suite still 7 passed; `npm run build` green; verified render via DOM inspection.
- 2026-07-06 — Part 11 done. Chat/Command view deepened. `App` refactored into a multi-turn **transcript** (user msg + live council + answer per turn, auto-scroll). New `CouncilDetail` = the **"Open the Council"** expandable (objective+rubric, per-model report cards with findings/confidence/recommendation, contested points with agree/disagree/abstain tally bars + verdict + dissenters, minority-views log), toggled from a polished **provenance strip** ("☠ Council of N · consensus meter · $cost · dissent · Open ▸"). `context.ts` parses `@file:/@folder:/@url:/@git:` refs into chips. `demo.ts` + `?demo=1` renders a full sample council offline. Extended `api.ts` CouncilResult types (objective/reports/findings/votes/outcomes). `npm run build` green; verified via a11y snapshot (full Open-the-Council render) + no console errors.
