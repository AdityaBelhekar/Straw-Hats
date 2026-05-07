---
name: api-design
version: 1.0.0
description: REST API design principles, versioning, error formats, and OpenAPI documentation
roles: [Navigator, Bosun, Liaison]
tags: [api, rest, design, openapi, http]
---
# REST API Design Patterns

## When to use
Designing or reviewing a REST API contract before or during implementation.

## URL structure rules
- Use **nouns**, not verbs: `/users` not `/getUsers`
- Use **plural** resource names: `/orders`, `/items`
- Nest for ownership: `/users/{id}/orders` (max 2 levels deep)
- Actions that don't map to CRUD: use sub-resources or POST: `POST /orders/{id}/cancel`

## HTTP method semantics
| Method | Use for | Idempotent? |
|--------|---------|------------|
| GET | Read, no side effects | Yes |
| POST | Create, non-idempotent actions | No |
| PUT | Full replace (upsert) | Yes |
| PATCH | Partial update | No (often) |
| DELETE | Remove resource | Yes |

## Versioning strategy
Prefer URL versioning for public APIs:
```
/api/v1/users
/api/v2/users
```
Header versioning (`Accept: application/vnd.api+json;version=2`) for internal APIs.

## Standard error format
Always return structured errors — never plain strings:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      { "field": "email", "issue": "Invalid email format" }
    ],
    "request_id": "req_abc123"
  }
}
```

## Status code guide
- `200 OK` — success with body
- `201 Created` — resource created (include `Location` header)
- `204 No Content` — success, no body (DELETE)
- `400 Bad Request` — client validation error
- `401 Unauthorized` — not authenticated
- `403 Forbidden` — authenticated but not authorized
- `404 Not Found` — resource doesn't exist
- `409 Conflict` — state conflict (duplicate resource)
- `422 Unprocessable Entity` — semantically invalid (FastAPI default for Pydantic errors)
- `429 Too Many Requests` — rate limited (include `Retry-After` header)
- `500 Internal Server Error` — never expose details to client

## Pagination
```json
GET /api/v1/users?page=2&limit=25

{
  "data": [...],
  "pagination": {
    "page": 2,
    "limit": 25,
    "total": 143,
    "has_next": true
  }
}
```
Prefer cursor-based pagination for large, frequently-updated datasets.

## OpenAPI documentation
- Every endpoint must have `summary`, `description`, and response schemas
- Use `tags` to group endpoints logically
- Document all error responses, not just 200
