# Safety and Medical Limitations

NutriSync AI is a general wellness and nutrition-tracking tool. It does **not** diagnose, treat or prevent disease and does not replace a doctor or registered dietitian.

## Deterministic safety layer (`backend/app/services/safety/`)

Runs independently of the LLM, before ranking, on every recommendation, food detail, AI suggestion and order draft.

| Check | Effect |
|-------|--------|
| Food `contains` an allergen the user has (severity `allergy` or `intolerance`) — via `food_allergens`, ingredient names matched through `allergen_synonyms` (e.g. ghee/paneer/khoa/whey → milk; maida/atta/suji/rava → wheat_gluten; besan is **not** wheat) | **Exclude** |
| Food `may_contain` a user allergen | Warn |
| Food `allergen_status = unknown` and user has any allergy | Warn "Allergen information unknown — not verified safe" (never shown as safe) |
| Restaurant / provider item and user has allergy | Warn about cross-contact |
| Diet violation (e.g. egg for veg) | Exclude |
| Approved `safety_rules` (food–medication, condition) | Exclude / warn / escalate as configured |
| `requires_supervision` | No deficit targets; notice on dashboard and recommendations |

## Medication interaction rules

- Rules ship as `draft` and only run after a user with role `clinical_reviewer` approves them.
- Each rule has `source`, `verified_at`, `version`. No rules are approved in the seed data.
- The UI states: "Medication interaction checks are limited and not comprehensive."

## Health alerts

`services/nutrition/health_alerts.py` warns after logging, and on Home, when a portion or the day is high in salt, sugar, fat or energy. Limits: UK front-of-pack "high" levels per portion; WHO daily salt (2000 mg sodium) and sugar (50 g). Not shown to people under 18, pregnant or breastfeeding, or with a history of disordered eating. Unknown values are not judged. Custom food and recipes have no salt or sugar data. The wording and limits need clinical review before production.

## Language rules

- No diagnosis, prescription, medication changes, or disease-specific diets.
- No encouragement of skipping meals, starvation, extreme restriction or compensatory exercise.
- If a safe personalised recommendation cannot be made, say so and suggest consulting a professional.

## Required owner action

Qualified clinical review of all safety rules and onboarding copy before production.
