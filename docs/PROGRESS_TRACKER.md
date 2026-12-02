# Progress Tracker

| Phase | Status | Evidence |
|-------|--------|----------|
| 0 Docs & contracts | In progress | this commit |
| 1 Backend foundation | Done | `feat/backend-foundation`: settings, error envelope, JWT + rotating refresh tokens, bcrypt, Fernet field encryption, PHI-redacting logs, security headers, in-memory rate limiting, all ORM models + Alembic `0001`, auth, profile, meal schedule, health profile (consent + encryption), allergies. `pytest`: 39 passed. `POST /profile/complete-onboarding` ships with the nutrition engine in phase 2. |
| 2 Nutrition core | Done | `feat/backend-nutrition-core`: pure `mifflin_st_jeor_v1` engine (supervision restriction, floors, BMI>30 protein rule, carb minimum, water), targets current/history/recalculate/professional, complete-onboarding, food catalogue + 92-item Indian seed (`python -m app.seed.run`), allergen synonyms, logs CRUD with nutrient snapshots, partial consumption, meal-period auto-detect, repeat, ledger with timezone day boundary + uncertainty + neutral guidance, water, body metrics. `pytest`: 85 passed. |
