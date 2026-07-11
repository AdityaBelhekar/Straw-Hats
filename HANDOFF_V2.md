# 🏴‍☠️ THE SHIP v2 — Session Handoff

**Purpose:** Everything a new chat needs to continue the v2 build without re-deriving context.
**Last updated:** after Part 15. **HEAD:** `f12298f` (branch `main`).

---

## 1. What we're doing

Building **v0.2 of The Ship** per [SHIP_PRD_V2.md](SHIP_PRD_V2.md): a local-first, multi-model **ensemble reasoning harness** with a skeleton/pirate-themed desktop UI. The flagship is the **Council Engine** (fan-out → debate → vote → synthesize).

Work is divided into **21 parts across 4 phases**, tracked in [PROCESS_TRACKER_V2.md](PROCESS_TRACKER_V2.md). **One part = one session = one commit.**

## 2. The working rules (follow these exactly)

- **One part at a time.** Do not start the next part until the current one is committed.
- Every part ends with: (1) code + tests green, (2) tracker updated (mark ✅ + add a Log line), (3) a commit `feat(v2): Part N — <title>`.
- **Commit to `main`** (matches this repo's established history — every prior part committed directly to main).
- **Do NOT** stage `.claude/settings.local.json` — it's an unrelated local file; leave it out of every commit.
- Commit message footer line: `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`
- Mark a chapter (`mcp__ccd_session__mark_chapter`) at the start of each part.
- Keep pre-existing style quirks alone (the v0.1 test files use `if x: y` one-liners and `import a, b` — ruff isn't gated on tests; don't churn them).

## 3. Environment / how to run things

- **Python venv:** `D:/Projects/Straw-Hats/.venv` (created with `uv`, gitignored). Python 3.11.
  - Run tests: `.venv/Scripts/python.exe -m pytest -q`
  - Lint: `.venv/Scripts/python.exe -m ruff check <paths>`
  - Install a dep: `uv pip install --python .venv "<pkg>"` **and** add it to `pyproject.toml`.
- **Frontend:** `desktop/` (Vite + React + TS). `node_modules`/`dist` gitignored.
  - Build/typecheck: `cd desktop && npm run build`
  - Dev server: `npm run dev` → http://localhost:5273  (config name `desktop` in `.claude/launch.json`)
  - **Offline demo:** http://localhost:5273/?demo=1 renders a full sample council with no backend.
- **Backend sidecar:** `straw-hats-sidecar` console script → http://127.0.0.1:8777 (needs providers in `~/.straw_hats/helm.yaml`). Vite proxies `/api`→HTTP and `/ws`→WebSocket.
- **Toolchain note:** **No Rust/Cargo/Tauri on this machine** (Node IS present). We deliberately built the **web frontend** now and **deferred the native Tauri/Electron wrapper** (that open decision is still open — see Part 21 / Open Decisions).
- **Preview screenshot tool times out** on the tall gradient pages — verify frontend via `preview_snapshot` (a11y tree) or `preview_eval` (DOM queries) + `preview_console_logs` instead. `npm run build` (tsc) is the real typecheck.

## 4. Progress: 15 / 21 done

### ✅ Phase A — v0.2 backend (Parts 1–8), all Python
1. **Cleanup & Refocus** — removed Telegram/Discord/Slack channels; `helm.yaml` v0.2 config schema (`config/settings.py`).
2. **Cost & Efficiency Engine** — `features/cost.py`: `DifficultyClassifier`, `PriceBook`, `CostLedger` (budgets, estimates, plunder/savings).
3. **Extended Model Profiling** — `features/profiler.py`: `research_depth`/`synthesis_quality`, `orchestration_score`, `select_captain`/`select_judge`.
4. **Captain Routing** — `core/captain_router.py`: `CaptainRouter` → Quick/Crew/Council, force prefixes `/quick /crew /council /auto`.
5. **Council Fan-Out** — `features/council/` (schemas, selection, engine): parallel blind research, cost cap.
6. **Council Debate & Vote** — cross-examine (anonymized, dedup) + vote (equal/capability), contested points.
7. **Council Synthesis** — judge synthesis, consensus meter, dissent, `CouncilResult`, `run()` end-to-end.
8. **Council Memory** — `features/council/memory.py`: `CouncilStore` (SQLite+FTS5+vector), seeding.

### ✅ Phase B — v0.3 desktop (Parts 9–14)
9. **Backend Sidecar API** — `sidecar/` (FastAPI): `HarnessService`, `create_app`, `server.main`; WS `/ws/council` streams stage events. Engine got the `on_event` hook.
10. **Desktop Shell** — `desktop/` Vite+React+TS, skeleton theme (`theme.css`), `SkullMark` identity, `api.ts` client.
11. **Chat / Command View** — multi-turn transcript, "Open the Council" detail, provenance strip, `@file`/`@url` chips, `?demo=1`.
12. **Council View** — stage stepper, per-model status, ticking cost meter, cross-examination pane. Events now carry running `cost`.
13. **Helm / Cost / Settings** — `security/keystore.py` (Fernet encrypted keystore); sidecar `/providers`, `/config`, `/cost/*`; `HelmView`/`CostView`/`SettingsView` + top-nav tabs.
14. **In-App SOS** — engine emits `sos` events (no_models/budget/errors); `SosBanner` + OS notification.

### ✅ Phase C — v0.4 depth (started)
15. **Crew View + Collaboration** — `features/crew/` (`CrewEngine`: plan → assign → dependency-ordered execute → escalate-to-Council → summarize); sidecar `/crew` + WS `/ws/crew`; `CrewBoard` frontend.

## 5. Remaining work (start here → Part 16)

**Phase C:**
- **16 — Skills & Tools UI + MCP** (§16.2 G, §13–14): skills hub (search/install/create), per-role tool permissions, MCP server management UI. Backend already has `skills/` (registry/loader), `tools/` (registry), `security/skill_vetting.py` to expose — leans frontend + a few read/write sidecar endpoints.
- **17 — Fleet + Dead Reckoning + Debate Tuning** (§21 v0.4): Fleet multi-project in app, Dead Reckoning degraded mode surfaced, multi-round debate + anti-sycophancy refinement. Reuse `features/fleet.py`, `features/dead_reckoning.py`.

**Phase D — v1.0 (Parts 18–21):**
- **18 — Plunder Reports & Analytics** (§10.5) — build on `CostLedger.plunder_report()` + `/cost/plunder`.
- **19 — Replay** — step through a stored council's reports→debate→vote→synthesis (data already in `CouncilStore`).
- **20 — MLOps Export** — trajectory export of councils/crews as training data. Reuse `features/mlops.py`.
- **21 — Ship It** — auto-update, signed installers, **native Tauri/Electron wrapper** (needs Rust for Tauri), optional TUI parity.

## 6. Architecture cheat-sheet

```
desktop/ (React UI)  ──HTTP /api + WS /ws──►  straw_hats/sidecar/ (FastAPI)
                                                    │ HarnessService
                                     ┌──────────────┼───────────────┐
                              CaptainRouter    CouncilEngine    CrewEngine
                                (quick/crew/council)  │              │
                                                 features/council/  features/crew/
                                                      │
                        shared: features/cost.py · features/profiler.py ·
                        providers/ (LiteLLM) · security/keystore.py ·
                        config/settings.py (helm.yaml) · CouncilStore (SQLite)
```

- **Sidecar endpoints:** `/health` `/models` `/classify` `/council` `/crew` `/councils[/search|/{id}]` `/providers[/{name}/key]` `/config` `/cost/summary` `/cost/plunder`; WS `/ws/council` `/ws/crew`.
- **Engine event streaming:** `CouncilEngine.run(on_event=...)` / `CrewEngine.run(on_event=...)` take an **async** callback; every event dict has `type`, `council_id` (council), and running `cost`.
- **Council pipeline:** `frame_objective` → `convene_fanout` → `cross_examine` → `vote` → `synthesize`, assembled by `run()` → `CouncilResult`.

## 7. Key conventions & gotchas

- **Pydantic + regex:** never put a compiled regex as an underscore class attribute on a `BaseModel` (pydantic captures it as a private attr) — use a **module-level** constant. (Bit us in Part 5.)
- **Async fixtures** need `@pytest_asyncio.fixture` (not `@pytest.fixture`). Async event callbacks passed to engines must be `async def` (they're awaited).
- **Section parser** in `council/schemas.py` eats only inline spaces after a header colon, never the newline (empty blocks otherwise swallow the next header).
- **Frontend `CouncilResult`/`CrewResult` types** in `desktop/src/api.ts` must mirror the backend pydantic `model_dump()` — computed `@property` fields (e.g. `ok`, `ok_reports`) are **not** serialized; recompute in TS.
- **Test model IDs** must match `PriceBook` entries when asserting exact costs (e.g. `claude-opus-4-8` = $0.005 in / $0.025 out per 1k).
- Current test count: **242 passed**. Full run ~15s.

## 8. First moves for the new chat

1. Read `PROCESS_TRACKER_V2.md` (progress + Log) and this file.
2. `mcp__ccd_session__mark_chapter` "Part 16 — Skills & Tools UI + MCP".
3. Survey `straw_hats/skills/`, `straw_hats/tools/`, `straw_hats/security/skill_vetting.py` to see what to expose.
4. Add sidecar endpoints → frontend `SkillsView`/tools UI → tests → `npm run build` → commit `feat(v2): Part 16 — Skills & Tools UI + MCP`.
