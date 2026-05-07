---
name: pytest-patterns
version: 1.0.0
description: pytest patterns, fixtures, parametrize, async tests, and test organization
roles: [Surgeon]
tags: [python, testing, pytest, tdd, fixtures]
---
# pytest Patterns

## When to use
Writing unit tests, integration tests, or any automated test in Python.

## Project structure
```
tests/
  conftest.py          # shared fixtures
  test_auth.py         # group by feature/module
  test_users.py
  integration/
    test_api.py
```

## Fixture patterns

### Scope management
```python
import pytest

@pytest.fixture(scope="session")
def db_engine():
    """Created once per test session — expensive setup."""
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()

@pytest.fixture
def db_session(db_engine):
    """New transaction per test — rolled back after each."""
    with db_engine.connect() as conn:
        with conn.begin():
            yield conn
            conn.rollback()  # no test pollution
```

### Factory fixtures
```python
@pytest.fixture
def make_user(db_session):
    def _make(email="test@example.com", **kwargs):
        user = User(email=email, **kwargs)
        db_session.add(user)
        db_session.flush()
        return user
    return _make
```

## Parametrize
```python
@pytest.mark.parametrize("email,valid", [
    ("good@example.com", True),
    ("bad-email", False),
    ("", False),
    ("@nodomain.com", False),
])
def test_email_validation(email, valid):
    assert validate_email(email) == valid
```

## Async tests
```python
import pytest_asyncio

@pytest.mark.asyncio
async def test_fetch_user(async_client):
    response = await async_client.get("/api/users/1")
    assert response.status_code == 200

@pytest_asyncio.fixture
async def async_client(app):
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
```

## Mocking
```python
from unittest.mock import AsyncMock, patch

async def test_send_email(monkeypatch):
    mock_send = AsyncMock(return_value=True)
    monkeypatch.setattr("myapp.email.send_email", mock_send)
    result = await notify_user(user_id=1)
    mock_send.assert_called_once()
```

## Coverage
```
pytest --cov=straw_hats --cov-report=term-missing --cov-fail-under=80
```

## Anti-patterns to avoid
- Do NOT use `assert` in fixtures — use `pytest.fail()` 
- Do NOT rely on test execution order — each test must be independent
- Do NOT mock what you don't own — mock at your own code's boundary
- Do NOT use `time.sleep()` — use `freezegun` or mock time
