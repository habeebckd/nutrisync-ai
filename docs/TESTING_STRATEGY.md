# Testing Strategy

| Layer | Tool | Scope |
|-------|------|-------|
| Unit | pytest | nutrition formulas, conversions, serving math, aggregation, meal-period detection, timezone boundaries, safety (allergen synonyms, unknown allergen, diet), recommendation ranking, text parser, AI output validation |
| API integration | pytest + httpx `TestClient`, SQLite in-memory | auth flows, onboarding, logs CRUD → ledger recalculation, cross-user access, consent, account deletion, order confirmation + idempotency, provider errors |
| Frontend unit | Vitest + Testing Library | components, hooks, form validation |
| E2E | Playwright | `npm run e2e` against `docker compose up`: sign-up, allergy confirmation, recipe logging, main screens, admin. Desktop Chrome only |

Rules: synthetic users and health profiles only; mock provider only — no real orders; test evidence required before a feature is marked done. GitHub Actions (`.github/workflows/ci-cd.yml`) runs every suite on each pull request and on `main`. Set `TEST_DATABASE_URL` to a PostgreSQL database named `nutrisync_test` to run the backend suite there (it is wiped).
