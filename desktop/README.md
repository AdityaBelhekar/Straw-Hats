# The Ship — Desktop Frontend

The skeleton-themed UI for The Ship. Built with Vite + React + TypeScript. It
talks to the Python backend **sidecar** (`straw-hats-sidecar`, Part 9) over
localhost HTTP + WebSocket.

This is the reusable frontend core. A native window (Tauri recommended, Electron
as the documented fallback) wraps it in a later part — the choice is deferred
until the Rust toolchain is available; nothing here is Tauri- or Electron-
specific.

## Run it

```bash
# 1. start the backend sidecar (from the repo root, Python env active)
straw-hats-sidecar            # serves http://127.0.0.1:8777

# 2. start the frontend
cd desktop
npm install
npm run dev                   # http://localhost:5273
```

The Vite dev server proxies `/api/*` → the sidecar's HTTP and `/ws/*` → its
WebSocket (see `vite.config.ts`), so there are no CORS issues in development.
The UI renders fine with the sidecar offline — it just shows "Harness offline".

## Layout

- `src/theme.css` — the skeleton/pirate theme (colors, layout, the crew grid).
- `src/SkullMark.tsx` — the skull-and-bones identity mark (inline SVG).
- `src/api.ts` — the sidecar client (`getHealth`, `classify`, `runCouncil` over WS).
- `src/PromptBar.tsx` — prompt input + `Auto/Quick/Crew/Council` mode selector.
- `src/CouncilView.tsx` — live per-model crew grid + phase log, driven by the
  council event stream.
- `src/App.tsx` — the shell: topbar, hero, answer view, provenance strip.
