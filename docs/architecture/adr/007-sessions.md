# ADR-007: Server-side sessions in HttpOnly cookies instead of JWT bearer tokens

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Vignesh, Bukka

## Context
v1 issued JWTs stored in `sessionStorage` and a short-lived ticket for EventSource. v2 needs revocation (sign out
everywhere, member disabled), view-as and operator support sessions that end on demand, and SSE that authenticates
without putting tokens in URLs. Tokens readable by JavaScript are exposed to any XSS.

## Decision
Random 32-byte session ids in an `HttpOnly; Secure; SameSite=Lax; Path=/api` cookie; only their SHA-256 is stored.
Idle timeout 12 h, absolute 7 days, rotation on login and privilege change. CSRF protection by requiring a matching
`Origin` (or `Sec-Fetch-Site: same-origin`) on unsafe methods. API keys (for ingest and models) remain bearer
secrets, hashed at rest, prefixed by mode.

## Options Considered

### Option A: Server-side sessions (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Low |
| Cost | One indexed lookup per request |
| Scalability | Fine; cacheable per request |
| Team familiarity | High |

### Option B: JWT access + refresh tokens
**Pros:** stateless verification. **Cons:** revocation needs a denylist anyway; tokens in JS memory or storage.

## Trade-off Analysis
Every hard requirement (revocation, view-as, support grants, SSE) is simpler with A; B's statelessness buys nothing
for a single-region monolith that already queries Postgres per request.

## Consequences
- Easier: SSE with cookies; instant revocation; no token handling in the SPA.
- Harder: cross-origin API use from other sites (not a requirement; API keys cover machine access).
- Revisit: when SSO arrives, sessions are still created by us after the IdP assertion.

## Action Items
1. [ ] Session table, cookie middleware, origin check, rotation.
2. [ ] Tests for fixation, expiry, revocation, CSRF rejection.
