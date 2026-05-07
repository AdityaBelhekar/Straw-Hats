---
name: github-actions
version: 1.0.0
description: GitHub Actions CI/CD pipeline patterns, reusable workflows, and secrets management
roles: [Rigger]
tags: [ci, cd, github, devops, automation, pipelines]
---
# GitHub Actions Patterns

## When to use
Setting up automated CI (lint, test, build) and CD (deploy) pipelines on GitHub.

## Standard CI pipeline
```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12"]

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python ${{ matrix.python-version }}
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: "pip"

      - name: Install dependencies
        run: pip install -e ".[dev]"

      - name: Lint
        run: ruff check . && ruff format --check .

      - name: Type check
        run: pyright

      - name: Test
        run: pytest --cov=straw_hats --cov-fail-under=80
```

## Caching dependencies
```yaml
- uses: actions/cache@v4
  with:
    path: ~/.cache/pip
    key: ${{ runner.os }}-pip-${{ hashFiles('**/pyproject.toml') }}
    restore-keys: |
      ${{ runner.os }}-pip-
```

## Secrets management
```yaml
- name: Deploy
  env:
    API_KEY: ${{ secrets.API_KEY }}          # repository secret
    DEPLOY_TOKEN: ${{ secrets.DEPLOY_TOKEN }}
  run: ./deploy.sh
```

**Never** hardcode secrets in workflow files. Add them at:
`Settings → Secrets and variables → Actions`

## Reusable workflows
```yaml
# .github/workflows/deploy.yml
on:
  workflow_call:
    inputs:
      environment:
        required: true
        type: string
    secrets:
      DEPLOY_KEY:
        required: true
```

## Conditional steps
```yaml
- name: Deploy to production
  if: github.ref == 'refs/heads/main' && github.event_name == 'push'
  run: ./deploy_prod.sh
```

## Docker build + push
```yaml
- name: Build and push Docker image
  uses: docker/build-push-action@v5
  with:
    context: .
    push: true
    tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
    cache-from: type=gha
    cache-to: type=gha,mode=max
```

## Anti-patterns to avoid
- Do NOT use `pull_request_target` without careful review — it's a security risk
- Do NOT store secrets in env vars at the job level if step-level suffices
- Do NOT use `ubuntu-latest` in prod workflows — pin to `ubuntu-22.04` for reproducibility
- Do NOT skip pinning Action versions — use SHA pinning for security-critical Actions
