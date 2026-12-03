# NutriSync AI

Intelligent personal nutrition and food recommendation platform for India. It tracks what you eat, works out what you still need today, and suggests your next meal — to order, to cook, or to log — while keeping allergies and medical limits ahead of everything else.

> **Not medical advice.** NutriSync AI is a wellness tool. It does not diagnose or treat any condition. See [Safety and medical limitations](docs/SAFETY_AND_MEDICAL_LIMITATIONS.md).

## Features

- Progressive onboarding with optional, consent-gated, encrypted health profile
- Deterministic, versioned nutrition targets (Mifflin–St Jeor) with supervision restrictions
- Indian food catalogue with aliases (dahi/curd, roti/chapati), Indian servings (katori, piece, plate)
- Manual and natural-language food logging, partial consumption, repeat meals
- Real-time daily ledger with timezone-aware day boundaries and night-shift meal windows
- Hybrid recommendation engine (safety exclusions → filters → weighted ranking)
- Deterministic allergen safety layer with synonym and derivative matching
- AI assistant with server-side tools and confirmation-gated actions (mock or Anthropic)
- Provider adapter interface with a clearly labelled mock Swiggy provider and idempotent order confirmation
- Recipes, pantry, grocery lists, meal planner, analytics, water and weight tracking, privacy export/delete, admin portal

## Stack

React 19 · TypeScript · Vite · Tailwind · TanStack Query · Zustand · React Hook Form · Zod — FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · PostgreSQL · Redis — Docker Compose — Pytest · Vitest · Playwright

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

The stack creates the database tables and sample foods by itself. Fill `JWT_SECRET` and `FIELD_ENCRYPTION_KEY` in `.env` first.

Or run each part directly — see [AGENTS.md](AGENTS.md#commands) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Documentation

| Doc | |
|-----|--|
| [Product requirements](docs/PRODUCT_REQUIREMENTS.md) | [System architecture](docs/SYSTEM_ARCHITECTURE.md) |
| [Database design](docs/DATABASE_DESIGN.md) | [API contracts](docs/API_CONTRACTS.md) |
| [Nutrition engine](docs/NUTRITION_ENGINE.md) | [Recommendation engine](docs/RECOMMENDATION_ENGINE.md) |
| [Safety & medical limitations](docs/SAFETY_AND_MEDICAL_LIMITATIONS.md) | [Security & privacy](docs/SECURITY_AND_PRIVACY.md) |
| [External integrations](docs/EXTERNAL_INTEGRATIONS.md) | [Food data sources](docs/FOOD_DATA_SOURCES.md) |
| [AI assistant](docs/AI_ASSISTANT.md) | [UI/UX guidelines](docs/UI_UX_GUIDELINES.md) |
| [User flows](docs/USER_FLOWS.md) | [Testing strategy](docs/TESTING_STRATEGY.md) |
| [Implementation plan](docs/IMPLEMENTATION_PLAN.md) | [Progress tracker](docs/PROGRESS_TRACKER.md) |
| [Decision log](docs/DECISION_LOG.md) | [Release checklist](docs/RELEASE_CHECKLIST.md) |

## How this repo is built

Built agentically with Claude Code using a Lead → Worker → Reviewer workflow: the lead writes the contracts in `docs/`, backend and frontend agents implement them on separate branches, and changes land through pull requests. GitHub Actions runs every test suite on each pull request and publishes Docker images from `main`; the lead reviews selected high-risk code rather than every line. Rules for agents live in [AGENTS.md](AGENTS.md).

