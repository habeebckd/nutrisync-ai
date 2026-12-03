# API Contracts (v1) — FROZEN

Base path `/api/v1`. JSON uses **snake_case**. OpenAPI served at `/api/docs` and `/api/openapi.json`.

## Conventions

- Auth: `Authorization: Bearer <access_token>` (JWT, 30 min). Refresh tokens are opaque and rotated.
- Errors: `{"error": {"code": "STRING_CODE", "message": "human text", "details": {...}|null}}`.
  Codes: `VALIDATION_ERROR`(422) `UNAUTHORIZED`(401) `FORBIDDEN`(403) `NOT_FOUND`(404) `CONFLICT`(409) `RATE_LIMITED`(429) `PROVIDER_CAPABILITY_UNSUPPORTED`(409) `PROVIDER_UNAVAILABLE`(503) `SAFETY_BLOCKED`(422) `SUPERVISION_REQUIRED`(422) `CONSENT_REQUIRED`(403).
- Pagination: `?page=1&page_size=20` → `{"items": [...], "page": 1, "page_size": 20, "total": 134}`.
- Dates: `local_date` is `YYYY-MM-DD` in the user's timezone; timestamps are ISO-8601 with offset.
- Nutrient object (`Nutrients`): `{"kcal": number|null, "protein_g": ..., "carbs_g": ..., "fat_g": ..., "fibre_g": ...}`. `null` = unknown.
- `confidence`: `verified | calculated | estimated | unknown`.

## Health

| Method | Path | Response |
|--------|------|----------|
| GET | `/health` | `{"status":"ok","version":"0.1.0"}` |

## Auth

| Method | Path | Body | Response |
|--------|------|------|----------|
| POST | `/auth/register` | `{email, password (min 10), full_name}` | 201 `TokenPair` + `user` |
| POST | `/auth/login` | `{email, password}` | `TokenPair` + `user` |
| POST | `/auth/refresh` | `{refresh_token}` | `TokenPair` |
| POST | `/auth/logout` | `{refresh_token}` | 204 |
| POST | `/auth/password-reset/request` | `{email}` | 202 (always, no user enumeration) |
| POST | `/auth/password-reset/confirm` | `{token, new_password}` | 204 |
| GET | `/auth/me` | — | `User` |

`TokenPair` = `{access_token, refresh_token, token_type:"bearer", expires_in}`.
`User` = `{id, email, full_name, role, onboarding_completed: bool, created_at}`.

## Profile and onboarding

| Method | Path | Notes |
|--------|------|-------|
| GET | `/profile` | `Profile` (all fields nullable until set) |
| PATCH | `/profile` | Partial update of any profile field; also accepts `onboarding_step` |
| POST | `/profile/complete-onboarding` | Validates required fields (birth_date, height_cm, weight_kg, activity_level, goal, diet_type, timezone), generates target v1. Returns `{profile, target}` |
| GET | `/profile/meal-schedule` | `MealWindow[]` |
| PUT | `/profile/meal-schedule` | Replace all windows: `[{meal_period, start_time "HH:MM", end_time "HH:MM", enabled}]` |
| GET | `/profile/health` | Decrypted `HealthProfile` (owner only) |
| PUT | `/profile/health` | Requires `consent: true` in body when sensitive fields present, else `CONSENT_REQUIRED` |
| DELETE | `/profile/health` | Wipes sensitive fields and revokes consent |
| GET/PUT | `/profile/allergies` | `[{allergen_code, severity, notes}]` |

Enums: `activity_level`: `sedentary, light, moderate, active, very_active`. `goal`: `maintain, healthy_eating, lose_weight, gain_muscle`. `diet_type`: `veg, vegan, egg, non_veg, jain`.
Allergen codes: `milk, egg, peanut, tree_nut, soy, wheat_gluten, fish, shellfish, sesame, mustard, celery, lupin, sulphite, mollusc`.

## Nutrition targets

| Method | Path | Notes |
|--------|------|-------|
| GET | `/targets/current` | `NutritionTarget` |
| GET | `/targets/history` | `NutritionTarget[]` newest first |
| POST | `/targets/recalculate` | Creates new version from current profile |
| POST | `/targets/professional` | `{energy_kcal, protein_g, carbs_g, fat_g, fibre_g, water_ml, note}` → `formula:"professional"` |

`NutritionTarget` = `{id, version, formula, effective_from, bmr_kcal, tdee_kcal, energy_kcal, protein_g, carbs_g, fat_g, fibre_g, water_ml, restricted, restriction_reason, assumptions: string[], inputs: {...}}`.
When `restricted` is true, `energy_kcal` is maintenance (no deficit) and `restriction_reason` explains why.

## Foods

| Method | Path | Notes |
|--------|------|-------|
| GET | `/foods?q=&diet_type=&category=&page=` | Searches name + aliases. `FoodSummary[]` paginated |
| GET | `/foods/{id}/image`, `/recipes/{id}/image` | Live photo link: `{image: {url, source_url, author, licence} or null, retry, similar}` |
| GET | `/foods/barcode/{code}` | Packaged food from Open Food Facts: `{barcode, name, brand, per_100, confidence, data_source, attribution, safety}` |
| GET | `/foods/{id}` | `FoodDetail` (servings, aliases, allergens, ingredients, nutrients per 100 g, source, confidence) |
| GET | `/foods/{id}/safety` | Safety evaluation for current user: `SafetyResult` |

`FoodSummary` = `{id, name, category, cuisine, diet_type, state, per_100g: Nutrients, confidence, data_source, default_serving: {unit,label,grams}|null}`.

## Food logs and ledger

| Method | Path | Notes |
|--------|------|-------|
| GET | `/logs?date=YYYY-MM-DD` | `FoodLog[]` for local date (default today) |
| POST | `/logs` | `{food_id?, custom_name?, custom_nutrients?, meal_period?, consumed_at?, quantity, unit, consumed_fraction?, status? = "confirmed"}`. Either `food_id` or `custom_name`+`custom_nutrients`. Meal period auto-detected from schedule if absent. |
| GET / POST | `/logs/parse-image` | GET → `{available}`. POST `{image_base64, media_type, kind: meal or receipt, consent: true}` → same as parse-text; nothing saved |
| PATCH | `/logs/{id}` | Edit quantity/unit/fraction/meal_period/status |
| DELETE | `/logs/{id}` | 204 |
| POST | `/logs/{id}/confirm` | Draft → confirmed |
| — | `?acknowledge_allergens=true` | POST `/logs`, PATCH, confirm, repeat and recipe log answer 409 `ALLERGY_CONFIRMATION_REQUIRED` (`details.reasons`) when a food conflicts with a listed allergy, unless this is set |
| POST | `/logs/repeat` | `{source_date, meal_period}` copies confirmed logs to today |
| POST | `/logs/parse-text` | `{text}` → `{drafts: FoodLogDraft[], unmatched: string[]}` (AI-assisted; drafts are **not** saved until confirmed) |
| GET | `/ledger/today` | `DailyLedger` |
| GET | `/ledger?date=` | `DailyLedger` |

`DailyLedger` = `{local_date, timezone, target: NutritionTarget, consumed: Nutrients, remaining: Nutrients, percent: Nutrients, water_ml, current_meal_period, remaining_meal_periods: string[], missed_meal_periods: string[], uncertainty: {estimated_share: 0..1, unknown_items: int}, guidance: string[], health_alerts: [{kind, issue, risk, tip}], logs_count}`.
`remaining` floors at 0; over-target produces neutral guidance only.

## Recommendations

| Method | Path | Notes |
|--------|------|-------|
| GET | `/recommendations?meal_period=&mode=all|order|cook&limit=5` | `RecommendationResponse` |

`RecommendationResponse` = `{meal_period, remaining: Nutrients, supervision_notice: string|null, items: Recommendation[], excluded_count, weights}`.
`Recommendation` = `{food_id|null, recipe_id|null, name, mode: "order"|"cook"|"log", serving: {label, grams}, nutrients: Nutrients, confidence, data_source, score, reasons: string[], warnings: string[], price_inr: number|null, provider: string|null, availability: "available"|"unknown"|"unavailable", is_mock: bool}`.

## Water, body metrics

| Method | Path |
|--------|------|
| GET/POST | `/water?date=` / `{amount_ml}` |
| DELETE | `/water/{id}` |
| GET/POST | `/metrics/body` / `{weight_kg?, steps?, active_minutes?, recorded_at?}` |

## Analytics

| GET | `/analytics/summary?range=week|month&end=YYYY-MM-DD` | `{days: [{local_date, consumed: Nutrients, target_kcal, water_ml, logs}], averages: Nutrients, food_diversity: int, home_vs_ordered: {home, ordered, other}, protein_trend, fibre_trend}` |

## Recipes, pantry, grocery, meal plan

| Method | Path |
|--------|------|
| GET | `/recipes?q=&diet_type=&max_minutes=&use_pantry=bool` |
| POST | `/recipes/{id}/log` `{servings, meal_period?}` → `FoodLog` with source `recipe` |
| GET | `/recipes/{id}?servings=` (scaled ingredients + calculated nutrition per serving, confidence) |
| GET/POST/PATCH/DELETE | `/pantry`, `/pantry/{id}` |
| GET/POST | `/grocery-lists`, `POST /grocery-lists/from-recipe/{recipe_id}` |
| PATCH/DELETE | `/grocery-lists/{id}/items/{item_id}` |
| GET/POST | `/meal-plans?week_start=` / generate draft plan |

## Providers and orders

| Method | Path | Notes |
|--------|------|-------|
| GET | `/providers` | `[{provider, display_name, enabled, is_mock, capabilities: {...}, connected}]` |
| GET | `/providers/{provider}/search?q=&meal_period=` | Menu items with matched nutrition (`confidence` usually `estimated`) and `is_mock` |
| POST | `/orders/draft` | `{provider, items:[{external_item_id, quantity}], delivery_address_label}` → `Order` (`awaiting_confirmation`) with totals from provider |
| POST | `/orders/{id}/confirm` | Header `Idempotency-Key` required. Body must echo `{confirm_items: true, confirm_address: true, confirm_total_inr, confirm_payment_method}`; mismatched total → 409 |
| GET | `/orders`, `/orders/{id}` | |
| POST | `/orders/{id}/log-consumption` | `{items: [{external_item_id, consumed_fraction}]}` → creates confirmed food logs |

## AI assistant

| Method | Path | Notes |
|--------|------|-------|
| POST | `/assistant/chat` | `{message, conversation_id?}` → `{conversation_id, reply, tool_calls: [{name, summary}], proposed_actions: [{type: "create_food_log"|"update_profile"|"place_order", payload, requires_confirmation: true}]}` |

Tools available to the model: `get_profile_summary` (no medications/conditions text), `get_daily_ledger`, `search_foods`, `get_recommendations`, `check_food_safety`, `draft_food_log`. Proposed actions are never executed by the assistant.

## Notifications, privacy

| Method | Path |
|--------|------|
| GET/PUT | `/notifications/preferences` (all reminders off by default) |
| GET / POST / DELETE | `/notifications/push` → status and public key / add this browser / remove it |
| GET | `/notifications/due` → `{max_per_day, items: [{id, kind, title, body, link}]}`; the client shows each id once |
| GET | `/privacy/export` (JSON of all user data) |
| DELETE | `/privacy/account` (`{confirm: "DELETE"}`) → soft delete + purge within retention |

## Admin (role-gated)

| Method | Path | Role |
|--------|------|------|
| GET/POST/PATCH | `/admin/foods` | admin |
| GET/POST | `/admin/safety-rules` | admin (create draft) |
| POST | `/admin/safety-rules/{id}/approve` | clinical_reviewer |
| GET/PUT | `/admin/feature-flags` | admin |
| GET | `/admin/audit-logs` | admin |
| GET | `/admin/ai-usage` | admin |
| GET | `/admin/stats` | admin (aggregate counts only, no PHI) |
