---
name: docker
version: 1.0.0
description: Docker containerization patterns, multi-stage builds, and docker-compose
roles: [Rigger]
tags: [docker, devops, containers, compose, infrastructure]
---
# Docker Patterns

## When to use
Containerizing any application service for consistent builds, local dev parity, and production deployments.

## Dockerfile best practices

### Multi-stage builds (always use for production)
```dockerfile
# Stage 1: Build
FROM python:3.11-slim AS builder
WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir build && python -m build

# Stage 2: Runtime (minimal image)
FROM python:3.11-slim AS runtime
WORKDIR /app
COPY --from=builder /app/dist/*.whl .
RUN pip install --no-cache-dir *.whl && rm *.whl
ENTRYPOINT ["python", "-m", "myapp"]
```

### Layer caching — copy deps before source
```dockerfile
COPY pyproject.toml poetry.lock ./
RUN pip install -r requirements.txt   # cached layer — only reruns when deps change
COPY src/ ./src/                      # source layer — changes more often
```

### Security hardening
```dockerfile
# Run as non-root
RUN adduser --disabled-password --gecos "" appuser
USER appuser

# Pin base image digest, not just tag
FROM python:3.11-slim@sha256:<digest>
```

## docker-compose patterns

### Local dev with hot-reload
```yaml
services:
  api:
    build: .
    volumes:
      - ./src:/app/src   # mount source for hot-reload
    environment:
      - DEBUG=true
    ports:
      - "8000:8000"
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: devpassword
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 5
```

### Environment variable handling
- Use `.env` files for local dev, **never commit them**
- Use `env_file: .env` in compose, not hardcoded values
- In production: inject via orchestrator secrets (K8s, Docker Swarm, etc.)

## Anti-patterns to avoid
- Do NOT use `latest` tag in production — always pin versions
- Do NOT store secrets in image layers (even if deleted in later layer — still visible in history)
- Do NOT run as root in production containers
- Do NOT add `COPY . .` before installing dependencies (kills layer cache)
