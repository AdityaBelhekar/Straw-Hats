---
name: react
version: 1.0.0
description: React patterns, hooks, state management, and component design
roles: [Engineer]
tags: [javascript, react, frontend, ui, hooks]
---
# React Patterns

## When to use
Building interactive UI in React (v18+). Applies to both CRA and Vite setups.

## Component design rules
- Prefer **function components** — no class components in new code
- One component per file, named same as the file (PascalCase)
- Keep components under ~150 lines; split when they grow

## Hook patterns

### Data fetching with useEffect
```jsx
function UserProfile({ userId }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    fetchUser(userId).then(data => {
      if (!cancelled) { setUser(data); setLoading(false); }
    });
    return () => { cancelled = true; };  // cleanup prevents state updates after unmount
  }, [userId]);

  if (loading) return <Spinner />;
  return <div>{user.name}</div>;
}
```

### Custom hooks — extract logic, not JSX
```jsx
function useUser(userId) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => { /* fetch logic */ }, [userId]);
  return { user, loading };
}
```

### useCallback and useMemo — only when needed
- Use `useCallback` for functions passed as props to memoized children
- Use `useMemo` for expensive calculations (not for simple object creation)
- **Do NOT premature-optimize** — profile first

## State management
- Local component state → `useState`
- Shared state between siblings → lift to parent
- Cross-tree state → React Context (small apps) or Zustand/Jotai (larger apps)
- Server state → React Query / SWR (not useState + useEffect)

## Anti-patterns to avoid
- Do NOT mutate state directly — always create new objects/arrays
- Do NOT use index as `key` in lists that can reorder
- Do NOT fetch data in parent and pass everything as props — co-locate data fetching
- Do NOT use useEffect for event-driven actions — use event handlers
