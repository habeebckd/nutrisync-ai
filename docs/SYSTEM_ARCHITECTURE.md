# System Architecture

Modular monolith. One FastAPI service, one React SPA, PostgreSQL, Redis (rate limiting / cache).

```
React SPA (Vite, TanStack Query, Zustand)
        │  HTTPS JSON /api/v1
        ▼
FastAPI app ──────────────────────────────────────────────
  api/v1 routers  →  services  →  repositories (SQLAlchemy)
                       │
   ┌───────────────────┼─────────────────────────────┐
   nutrition    safety   recommendation   ledger   ai (LLM abstraction + tools)
                       │
                 providers (adapter interface: mock_swiggy, swiggy_mcp[disabled])
        │                     │
   PostgreSQL              Redis
```

## Backend packages (`backend/app`)

| Package | Responsibility |
|---------|---------------|
| `core/` | settings (pydantic-settings), security (JWT, password hashing, Fernet), errors, rate limiting, logging with PHI redaction |
| `db/` | engine/session, Base, mixins |
| `models/` | ORM models per DATABASE_DESIGN |
| `schemas/` | Pydantic request/response models per API_CONTRACTS |
| `api/v1/` | routers; thin, call services; auth dependency `current_user` |
| `services/nutrition` | formulas, conversions, target generation |
| `services/ledger` | daily totals, meal-period detection, timezone logic |
| `services/safety` | allergen and rule evaluation |
| `services/recommendation` | candidate generation, scoring |
| `ai/` | `LLMProvider` protocol (`mock`, `anthropic`), tool registry, structured output validation |
| `providers/` | `FoodProvider` protocol + adapters |
| `seed/` | synthetic Indian food catalogue, allergen synonyms, recipes, demo user |

## Auth decision

Spec prefers Supabase Auth. To keep local development and CI self-contained, the API ships a local JWT provider behind an `AuthProvider` interface; `AUTH_PROVIDER=supabase` validates Supabase JWTs instead. See DECISION_LOG D-002.

## Cross-cutting

- Request ID middleware; structured JSON logs; redaction filter for health fields and tokens.
- CORS from `CORS_ORIGINS` only.
- Rate limiting: in-memory token bucket (Redis-backed when `REDIS_URL` reachable) on auth and AI endpoints.
- Audit log on auth events, health-profile changes, order confirmation, admin actions.
