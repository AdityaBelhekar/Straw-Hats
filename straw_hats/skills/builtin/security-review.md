---
name: security-review
version: 1.0.0
description: Security review checklist — OWASP Top 10, secrets management, dependency auditing
roles: [Powder_Monkey, Gunner]
tags: [security, owasp, review, appsec, vulnerabilities]
---
# Security Review Patterns

## When to use
Reviewing any code for security vulnerabilities before shipping.

## OWASP Top 10 Checklist

### A01 — Broken Access Control
- [ ] Authorization checked on every route, not just UI
- [ ] Resource ownership validated (user can only access their own data)
- [ ] Admin routes protected by role check, not just login check
- [ ] CORS configured restrictively — not `allow_origins=["*"]` in production

### A02 — Cryptographic Failures
- [ ] No sensitive data in URL parameters or logs
- [ ] Passwords hashed with bcrypt/argon2 (NOT MD5, SHA1, SHA256)
- [ ] TLS enforced everywhere (HSTS header set)
- [ ] JWT `alg` field validated — reject `"none"` algorithm

### A03 — Injection
- [ ] No raw string SQL queries — always use parameterized queries or ORM
- [ ] User input never passed to `eval()`, `exec()`, `os.system()`, `subprocess` without sanitization
- [ ] Template rendering escapes HTML (no `| safe` with user input in Jinja2)

### A05 — Security Misconfiguration
- [ ] Debug mode disabled in production (`DEBUG=false`)
- [ ] Default credentials changed
- [ ] Error messages do not expose stack traces to client
- [ ] Security headers set: `X-Content-Type-Options`, `X-Frame-Options`, `CSP`

### A07 — Auth & Session Failures
- [ ] JWT expiry is short (≤1 hour for access tokens)
- [ ] Refresh tokens are rotated on use
- [ ] Session invalidated on logout (stateless JWT = store blocklist or use short expiry)
- [ ] Rate limiting on auth endpoints (prevent brute force)

### A09 — Vulnerable Dependencies
```bash
# Python
pip-audit
safety check

# Node
npm audit --audit-level=high
```

## Secrets scanning
```bash
# Detect hardcoded secrets before commit
detect-secrets scan --all-files
gitleaks detect --source . --verbose
```

## Common Python-specific issues
- `pickle.loads()` on untrusted data → RCE. Use JSON instead.
- `yaml.load()` without `Loader=yaml.SafeLoader` → code execution
- `subprocess(shell=True)` with user input → command injection
- Logging `request.args` or `request.json` directly → credential leak in logs

## Secure code example
```python
# BAD — SQL injection
query = f"SELECT * FROM users WHERE email = '{email}'"

# GOOD — parameterized
stmt = select(User).where(User.email == email)
```
