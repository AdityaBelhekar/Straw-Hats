---
name: nextjs
version: 1.0.0
description: Next.js 14+ App Router patterns, server components, data fetching, and deployment
roles: [Engineer]
tags: [nextjs, react, frontend, ssr, app-router, typescript]
---
# Next.js 14+ Patterns (App Router)

## When to use
Building full-stack React apps with SSR, SSG, or hybrid rendering using the App Router.

## App Router structure
```
app/
  layout.tsx          # Root layout (persistent shell)
  page.tsx            # Home route "/"
  (auth)/
    login/page.tsx    # Route group — doesn't add to URL
  dashboard/
    page.tsx          # /dashboard
    loading.tsx       # Streaming loading UI
    error.tsx         # Error boundary
  api/
    users/route.ts    # API route handler
```

## Server vs Client components

### Server Component (default — runs on server, zero JS sent to client)
```tsx
// app/users/page.tsx — no "use client"
async function UsersPage() {
  const users = await db.query.users.findMany();  // direct DB access OK
  return <ul>{users.map(u => <li key={u.id}>{u.name}</li>)}</ul>;
}
```

### Client Component (needed for interactivity)
```tsx
"use client";  // must be first line

import { useState } from "react";

export function Counter() {
  const [count, setCount] = useState(0);
  return <button onClick={() => setCount(c => c + 1)}>{count}</button>;
}
```

**Rule**: Keep client components as leaf nodes. Pass data from server → client as props.

## Data fetching

### Fetch with caching
```tsx
// Cached (default) — revalidated every 60s
const data = await fetch("https://api.example.com/data", {
  next: { revalidate: 60 },
});

// No cache — always fresh (like SSR)
const data = await fetch(url, { cache: "no-store" });
```

### Route handlers (API routes)
```tsx
// app/api/users/route.ts
import { NextRequest, NextResponse } from "next/server";

export async function GET(request: NextRequest) {
  const users = await getUsers();
  return NextResponse.json(users);
}
```

## Metadata (SEO)
```tsx
export const metadata = {
  title: "Dashboard | MyApp",
  description: "Manage your account and settings",
};
```

## Environment variables
- `NEXT_PUBLIC_*` — exposed to browser
- Everything else — server-only (never exposed)

## Anti-patterns to avoid
- Do NOT use `useEffect` for data that can be fetched server-side
- Do NOT make Client Components unnecessarily — they increase JS bundle
- Do NOT call API routes from Server Components — import the function directly
- Do NOT use the Pages Router (`pages/`) in new projects — use App Router
