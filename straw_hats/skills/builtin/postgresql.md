---
name: postgresql
version: 1.0.0
description: PostgreSQL schema design, query patterns, indexing, and SQLAlchemy ORM usage
roles: [Bosun, Alchemist]
tags: [sql, postgres, database, orm, sqlalchemy]
---
# PostgreSQL Patterns

## When to use
Designing schemas, writing queries, or using SQLAlchemy for a PostgreSQL-backed application.

## Schema design rules
- Always define a surrogate PK (`id BIGSERIAL PRIMARY KEY` or `UUID`)
- Add `created_at TIMESTAMPTZ DEFAULT NOW()` and `updated_at TIMESTAMPTZ` to every table
- Use `TEXT` over `VARCHAR(n)` — PostgreSQL stores them identically but TEXT is more flexible
- Prefer `TIMESTAMPTZ` (timezone-aware) over `TIMESTAMP`

## SQLAlchemy 2.x patterns

### Declarative model
```python
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import func
import uuid

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

### Async session (FastAPI)
```python
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

engine = create_async_engine("postgresql+asyncpg://user:pass@localhost/db")
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
```

### Query patterns
```python
# Select with filter
stmt = select(User).where(User.email == email).limit(1)
result = await session.scalar(stmt)

# Bulk insert (efficient)
await session.execute(insert(User), [{"email": e} for e in emails])
await session.commit()
```

## Indexing strategy
- Index all FK columns
- Index columns used in `WHERE` clauses on large tables
- Use partial indexes for filtered queries: `CREATE INDEX ON orders(status) WHERE status = 'pending'`
- Use `EXPLAIN ANALYZE` before adding indexes — don't guess

## Common pitfalls
- **N+1 queries**: Use `selectinload()` or `joinedload()` for relationships
- **Missing commit**: Always `await session.commit()` after writes
- **Connection leaks**: Always use `async with session` — never manually close
- **Timezone bugs**: Store all times as UTC, convert at display layer
