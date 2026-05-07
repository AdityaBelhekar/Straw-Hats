---
name: git
version: 1.0.0
description: Git workflow patterns, conventional commits, branch strategy, and common operations
roles: []
tags: [git, version-control, workflow, commits, branching]
---
# Git Patterns

## When to use
Every agent working with code. Git is universal.

## Commit message format (Conventional Commits)
```
<type>(<scope>): <short description>

[optional body]

[optional footer(s)]
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `perf`, `ci`

Examples:
```
feat(auth): add JWT refresh token rotation
fix(api): return 404 when user not found instead of 500
test(memory): add FTS5 search integration tests
docs(readme): update installation instructions
```

## Branch strategy (GitHub Flow — simple projects)
```
main              → always deployable
feature/<name>    → new features
fix/<name>        → bug fixes
chore/<name>      → maintenance tasks
```

## Common operations

### Undo last commit (keep changes staged)
```bash
git reset --soft HEAD~1
```

### Undo last commit (discard changes)
```bash
git reset --hard HEAD~1
```

### Amend last commit message
```bash
git commit --amend -m "new message"
```

### Interactive rebase (clean up before PR)
```bash
git rebase -i HEAD~3   # squash/reword last 3 commits
```

### Stash work-in-progress
```bash
git stash push -m "WIP: auth feature"
git stash pop
```

### Cherry-pick a specific commit
```bash
git cherry-pick <commit-sha>
```

### Find who changed a line
```bash
git blame -L 42,55 src/auth.py
```

## .gitignore essentials
```
__pycache__/
*.pyc
.env
.env.*
!.env.example
*.egg-info/
dist/
.venv/
node_modules/
.DS_Store
```

## Anti-patterns to avoid
- Do NOT commit secrets — use `detect-secrets` pre-commit hook
- Do NOT force-push to `main` — ever
- Do NOT commit large binary files — use Git LFS
- Do NOT use vague commit messages like "fix" or "update" — be specific
