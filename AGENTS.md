# AGENTS.md — rules for every agent working in this repository

This file is authoritative. Read it before changing anything.

## Repository layout

| Path | Owner role | Notes |
|------|-----------|-------|
| `backend/` | Backend engineer agent | FastAPI modular monolith (Python 3.12+) |
| `frontend/` | Frontend engineer agent | React 19 + TypeScript + Vite + Tailwind |
| `docs/` | Lead / documenter | Single source of truth for architecture, schema and API contract |
| `.github/workflows/` | Lead | CI |

One writer per area at a time. Agents working in parallel use separate git worktrees and branches.

## Contracts

- `docs/API_CONTRACTS.md` is the frozen API contract. Backend implements it; frontend consumes it. Changing it requires a decision entry in `docs/DECISION_LOG.md`.
- `docs/DATABASE_DESIGN.md` describes every table. Schema changes require an Alembic migration.

## Non-negotiable rules

1. **Nutrition maths is deterministic.** The LLM never computes BMR, TDEE, macro targets or totals. It may only explain numbers produced by `app/services/nutrition`.
2. **Safety beats ranking.** Allergy and restriction exclusions run before scoring and can never be overridden by a score or by the AI.
3. **Unknown allergen data is "unknown", never "safe".**
4. **Never invent nutrient values, prices, availability or delivery times.** Every nutrient value carries a `data_source` and a `confidence` (`verified | calculated | estimated | unknown`).
5. **Mock providers are labelled.** Any provider result from a mock adapter has `is_mock: true` and the UI shows a "Demo data" badge.
6. **No real orders in tests.** Order placement requires explicit user confirmation and an idempotency key.
7. **Never log** medications, medical conditions, tokens or full health records.
8. **No secrets in the repo or the frontend bundle.** Use `.env` (ignored) and `.env.example`.
9. **Every private record is owner-scoped.** All queries filter by the authenticated `user_id`.
10. **No medical claims.** No diagnosis, treatment, or medication advice. Users needing supervision (minors, pregnancy, eating-disorder risk, complex conditions) get no automated deficit targets.

## Definition of done

Feature implemented end to end, migrations present, validation and ownership checks in place, tests passing (`pytest`, `vitest`), docs updated, limitations recorded in `docs/ISSUES_AND_FIXES.md` or `docs/PROGRESS_TRACKER.md`.

## Commands

```bash
# backend
cd backend && python -m venv .venv && . .venv/Scripts/activate  # or .venv/bin/activate
pip install -e ".[dev]" && pytest
# frontend
cd frontend && npm ci && npm run lint && npm run test && npm run build
# full stack
docker compose up --build
```

## Git

- Branch per feature: `feat/<area>-<topic>`, `fix/<topic>`, `docs/<topic>`.
- Conventional commits. One PR per coherent change; PRs merge into `main` after CI passes.
