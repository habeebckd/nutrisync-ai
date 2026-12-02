# Testing Strategy

| Layer | Tool | Scope |
|-------|------|-------|
| Unit | pytest | nutrition formulas, conversions, serving math, aggregation, meal-period detection, timezone boundaries, safety (allergen synonyms, unknown allergen, diet), recommendation ranking, text parser, AI output validation |
| API integration | pytest + httpx `TestClient`, SQLite in-memory | auth flows, onboarding, logs CRUD → ledger recalculation, cross-user access, consent, account deletion, order confirmation + idempotency, provider errors |
| Frontend unit | Vitest + Testing Library | components, hooks, form validation |
| E2E | Playwright | register → onboarding → log → recommendations; mobile viewport |

Rules: synthetic users and health profiles only; mock provider only — no real orders; test evidence required before a feature is marked done. CI runs backend and frontend suites on every PR.
