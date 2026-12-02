# Implementation Plan

| Phase | Scope | Depends on | Branch / PR |
|-------|-------|-----------|-------------|
| 0 | Docs, contracts, CI skeleton | — | `docs/foundation` |
| 1 | Backend foundation: config, DB, models, migrations, auth, profile/onboarding, health profile + consent | 0 | `feat/backend-foundation` |
| 2 | Nutrition engine, food catalogue + seed, logs, ledger, water, metrics | 1 | `feat/backend-nutrition-core` |
| 3 | Safety engine, recommendation engine, text parser, AI assistant (mock + Anthropic) | 2 | `feat/backend-intelligence` |
| 4 | Provider abstraction, mock Swiggy, order draft/confirm/idempotency, consumption logging | 3 | `feat/backend-providers-orders` |
| 5 | Recipes, pantry, grocery, meal planner, analytics, notifications, privacy, admin | 2 | `feat/backend-advanced` |
| F1 | Frontend shell, design system, auth, onboarding | 0 | `feat/frontend-foundation` |
| F2 | Dashboard, logging, recommendations, assistant, orders, recipes, settings, admin | F1 + backend | `feat/frontend-core` |
| 6 | Docker, CI hardening, E2E, security review | all | `chore/production-readiness` |

Swiggy live integration is blocked on owner approval and never blocks core phases.
