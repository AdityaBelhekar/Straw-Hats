---
name: fastapi
version: 1.0.0
description: FastAPI patterns, routing, dependency injection, middleware, and error handling
roles: [Bosun]
tags: [python, api, fastapi, backend, rest]
---
# FastAPI Patterns

## When to use
Building Python REST APIs that need automatic OpenAPI docs, async support, and type-safe request/response handling.

## Key Patterns

### Router structure
```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/v1/users", tags=["users"])

@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user
```

### Dependency injection
```python
from functools import lru_cache
from fastapi import Depends

@lru_cache
def get_settings() -> Settings:
    return Settings()

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    settings: Settings = Depends(get_settings),
) -> User:
    ...
```

### Pydantic request/response models
```python
from pydantic import BaseModel, EmailStr

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserRead(BaseModel):
    id: int
    email: str
    model_config = {"from_attributes": True}  # Pydantic v2
```

### Error handling
- Use `HTTPException` with proper status codes (`status.HTTP_422_UNPROCESSABLE_ENTITY`, etc.)
- Use `@app.exception_handler(ValueError)` for domain exceptions
- Never expose stack traces in 500 responses — use a global error handler

### Middleware
```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
```

### Background tasks
```python
from fastapi import BackgroundTasks

@router.post("/send-email")
async def send_email(bg: BackgroundTasks, payload: EmailPayload):
    bg.add_task(send_email_async, payload.to, payload.subject)
    return {"status": "queued"}
```

## Anti-patterns to avoid
- Do NOT use synchronous DB calls inside async routes (blocks event loop)
- Do NOT return raw SQLAlchemy models — always use Pydantic response models
- Do NOT put business logic inside route handlers — delegate to service layer
