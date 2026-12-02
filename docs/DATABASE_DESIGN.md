# Database Design

PostgreSQL 16 in production (SQLite for fast unit tests). SQLAlchemy 2.0 typed ORM, Alembic migrations.
All timestamps are `timestamptz` stored in UTC. Primary keys are UUIDv4 (`uuid` / `CHAR(36)` on SQLite).
Every private table has `user_id` FK → `users.id ON DELETE CASCADE` and an index on it.

## Identity and profile

| Table | Key columns | Notes |
|-------|-------------|-------|
| `users` | id, email (unique, lower), password_hash, full_name, role (`user`/`admin`/`clinical_reviewer`/`support`), is_active, created_at, updated_at, deleted_at | `password_hash` uses Argon2/bcrypt. |
| `refresh_tokens` | id, user_id, token_hash (unique), expires_at, revoked_at, created_at | Only hashes stored. |
| `profiles` | user_id (PK/FK), birth_date, sex_for_calculation (`male`/`female`/null), height_cm, weight_kg, target_weight_kg, activity_level, exercise_days_per_week, goal, diet_type, cuisines (JSON), liked_foods (JSON), disliked_foods (JSON), timezone, city, budget_per_day_inr, can_cook, cooking_time_minutes, wake_time, sleep_time, work_schedule (`day`/`night`/`rotating`/`flexible`), onboarding_step, onboarding_completed_at | `sex_for_calculation` is optional and used only for BMR formula choice. |
| `meal_schedules` | id, user_id, meal_period, start_time, end_time, enabled | Unique (user_id, meal_period). Periods: `breakfast, mid_morning, lunch, evening_snack, dinner, late_night`. Supports windows crossing midnight. |
| `health_profiles` | user_id (PK/FK), consent_given_at, consent_version, conditions_enc, medications_enc, clinician_instructions_enc, is_pregnant, eating_disorder_history, requires_supervision (computed flag), updated_at | `_enc` columns are Fernet-encrypted text. Never logged. |
| `user_allergies` | id, user_id, allergen_code, severity (`allergy`/`intolerance`/`preference`), notes | Unique (user_id, allergen_code). |
| `consents` | id, user_id, consent_type (`health_data`, `ai_processing`, `provider_sharing`), version, granted_at, revoked_at | Audit trail of consent. |

## Nutrition targets

| Table | Key columns | Notes |
|-------|-------------|-------|
| `nutrition_targets` | id, user_id, version (int), effective_from, formula (`mifflin_st_jeor_v1` / `professional`), inputs (JSON), assumptions (JSON), bmr_kcal, tdee_kcal, energy_kcal, protein_g, carbs_g, fat_g, fibre_g, water_ml, restricted (bool), restriction_reason, created_at | Immutable rows; a new version supersedes. Unique (user_id, version). |

## Food catalogue

| Table | Key columns | Notes |
|-------|-------------|-------|
| `foods` | id, name, slug (unique), category, cuisine, diet_type (`veg`/`vegan`/`egg`/`non_veg`/`jain`), state (`raw`/`cooked`/`packaged`/`prepared`), kcal_100g, protein_100g, carbs_100g, fat_100g, fibre_100g, sodium_mg_100g, sugar_100g, data_source, source_ref, confidence (`verified`/`calculated`/`estimated`/`unknown`), allergen_status (`declared`/`unknown`), verified_at, is_active | Nutrients nullable: null = unknown, never zero-filled. |
| `food_aliases` | id, food_id, alias, language, region | Indexed `lower(alias)` for search (e.g. "dahi", "curd"). |
| `food_servings` | id, food_id, unit (`piece`/`katori`/`cup`/`tbsp`/`plate`/`g`/`ml`), label, grams | e.g. 1 katori dal = 150 g. |
| `food_ingredients` | id, food_id, ingredient_name, ingredient_food_id (nullable), grams | For composite dishes and recipe math. |
| `food_allergens` | id, food_id, allergen_code, presence (`contains`/`may_contain`) | |
| `allergen_synonyms` | id, allergen_code, term | e.g. `milk` ← ghee, paneer, khoa, casein, whey, curd, butter. |

## Logging and ledger

| Table | Key columns | Notes |
|-------|-------------|-------|
| `food_logs` | id, user_id, food_id (nullable), custom_name, meal_period, consumed_at (tstz), local_date, quantity, unit, grams, consumed_fraction (0–1, default 1), source (`manual`/`ai_text`/`photo`/`voice`/`barcode`/`order`/`recipe`), status (`draft`/`confirmed`), kcal, protein_g, carbs_g, fat_g, fibre_g, confidence, nutrition_snapshot (JSON), created_at, updated_at | Nutrients are **snapshotted** at confirmation so catalogue edits don't rewrite history. Only `confirmed` rows count in the ledger. Index (user_id, local_date). |
| `favourite_meals` | id, user_id, name, items (JSON) | |
| `water_logs` | id, user_id, amount_ml, logged_at, local_date | |
| `body_metrics` | id, user_id, recorded_at, weight_kg, steps, active_minutes | |

## Recipes, pantry, planning

| Table | Key columns |
|-------|-------------|
| `recipes` | id, title, cuisine, diet_type, servings, prep_minutes, cook_minutes, equipment (JSON), steps (JSON), is_public, owner_user_id (nullable) |
| `recipe_ingredients` | id, recipe_id, food_id, grams, note |
| `pantry_items` | id, user_id, food_id (nullable), name, quantity, unit, expires_on |
| `grocery_lists` / `grocery_items` | id, user_id, title, created_at / id, list_id, name, quantity, unit, checked |
| `meal_plans` / `meal_plan_items` | id, user_id, week_start / id, plan_id, date, meal_period, recipe_id or food_id, servings |

## Providers and orders

| Table | Key columns | Notes |
|-------|-------------|-------|
| `provider_connections` | id, user_id, provider, status, scopes, token_enc, expires_at | Tokens encrypted; hashed external IDs. |
| `orders` | id, user_id, provider, external_order_id, idempotency_key (unique per user), status (`draft`/`awaiting_confirmation`/`placed`/`failed`/`delivered`), items (JSON), delivery_address_label, total_inr, payment_method, is_mock, confirmed_at, created_at | A delivered order **never** creates a confirmed food log automatically. |

## Safety, admin, audit

| Table | Key columns | Notes |
|-------|-------------|-------|
| `safety_rules` | id, rule_type (`food_medication`/`condition`/`escalation`), trigger (JSON), effect (`exclude`/`warn`/`escalate`), message, source, verified_at, version, status (`draft`/`approved`/`retired`), approved_by, approved_at | Only `approved` rules run. Approval needs `clinical_reviewer` role. |
| `feature_flags` | key (PK), enabled, description, updated_at | |
| `audit_logs` | id, actor_user_id, action, entity, entity_id, metadata (JSON, no PHI), ip_hash, created_at | Append-only. |
| `ai_usage` | id, user_id, provider, model, input_tokens, output_tokens, cost_usd, tool_calls, created_at | |
| `push_subscriptions` | id, user_id, endpoint (unique), p256dh, auth, created_at | One per browser; never exported |
| `reminder_deliveries` | user_id + reminder_id (PK), local_date | Stops repeats; kept 7 days |
| `notification_preferences` | user_id (PK), meal_reminders, water_reminders, daily_summary, quiet_start, quiet_end, max_per_day | |
