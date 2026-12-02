# Decision Log

| ID | Date | Decision | Reason |
|----|------|----------|--------|
| D-001 | 2026-12-02 | Greenfield repo with spec-preferred stack (FastAPI + React/Vite) as a modular monolith | Spec preference; simplest deployable shape |
| D-002 | 2026-12-02 | Local JWT auth behind `AuthProvider`; Supabase optional via `AUTH_PROVIDER=supabase` | Self-contained dev/CI, no external account needed |
| D-003 | 2026-12-02 | Swiggy only as labelled mock adapter; Zomato not implemented | Official manifests restrict third-party apps; production access needs approval |
| D-004 | 2026-12-02 | Seed catalogue uses `estimated` values only; IFCT not imported | Licence unverified; never present estimates as verified |
| D-005 | 2026-12-02 | Mifflin–St Jeor + documented macro rules (`mifflin_st_jeor_v1`) | Widely used, documented; versioned for future review |
| D-006 | 2026-12-02 | SQLite for unit/API tests, PostgreSQL in compose/CI integration | Fast tests; portable ORM types |
| D-007 | 2026-12-02 | Additive columns beyond DATABASE_DESIGN: `health_profiles.is_breastfeeding`, `food_servings.is_default`, `recipes.slug/description/meal_periods`, `meal_plans.status/notes`, `meal_plan_items.details`, `grocery_items.food_id`, `orders.consumption_logged_at`, `provider_connections.external_user_hash`, `safety_rules.created_by` | Needed by NUTRITION_ENGINE (breastfeeding triggers supervision), default servings, recipe period filtering, one-time order consumption logging; no existing column changed |
| D-008 | 2026-12-02 | Password-reset tokens are stateless JWTs bound to a fingerprint of the current password hash (single use, 30 min); delivery via an `EmailSender` interface with an in-memory development outbox | No extra table; token dies as soon as the password changes. Real email delivery is an open item |
| D-009 | 2026-12-02 | Enumerations stored as `VARCHAR` validated by Pydantic `Literal`s instead of native PG enums; UUIDs use SQLAlchemy `Uuid` (native `uuid` on PG, `CHAR(32)` on SQLite) | Portable schema for SQLite tests and painless enum evolution |
| D-010 | 2026-12-02 | Refresh-token reuse detection: presenting an already-rotated refresh token revokes every active refresh token of that user | Limits damage from stolen refresh tokens |
| D-011 | 2026-12-02 | Current target = newest `professional` target if any exists, otherwise newest version; `POST /targets/recalculate` still creates (and returns) a new calculated version | NUTRITION_ENGINE: professional targets always win |
| D-012 | 2026-12-02 | Jain compatibility: `jain` foods, plus `veg`/`vegan` foods whose known ingredient list has no Jain-excluded terms (onion, garlic, root vegetables...); unknown ingredients are never Jain-safe | A single `diet_type` tag cannot express "vegan and Jain" |
| D-013 | 2026-12-02 | Macro targets rounded to whole grams; energy to 10 kcal; water to 10 ml. Log nutrients rounded to 0.1 | Readable targets, precise history |
| D-014 | 2026-12-02 | Log edits recompute nutrients from the stored snapshot; snapshot is refreshed from the catalogue only when a draft is confirmed | Catalogue edits never rewrite confirmed history |
