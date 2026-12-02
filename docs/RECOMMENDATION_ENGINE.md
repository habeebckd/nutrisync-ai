# Recommendation Engine

Module: `backend/app/services/recommendation/`. Hybrid: deterministic filtering and ranking, optional AI wording of reasons.

## Pipeline

1. Load profile, allergies, approved safety rules.
2. Load current target and today's confirmed consumption (ledger).
3. Remaining needs → per-meal budget: `remaining / remaining_meal_periods_count`, with the current period weighted by its typical share (breakfast 25 %, mid-morning 10 %, lunch 30 %, evening snack 10 %, dinner 25 %, late-night 5 %).
4. Detect meal period from the user's schedule (or use the requested one).
5. Candidates: foods tagged for the period (`foods.category` mapping), recipes (cook mode), provider menu items (order mode, mock until approved).
6. **Mandatory safety exclusions** (see SAFETY doc). Excluded items are counted, never shown.
7. Diet filter (`jain ⊂ veg ⊂ egg ⊂ non_veg`; `vegan` strict) and disliked foods.
8. Nutrient availability: items with unknown energy are kept only if nothing else qualifies, with confidence warning.
9. Score (0–100):

| factor | default weight | description |
|--------|---------------|-------------|
| nutrition_fit | 0.40 | closeness of serving energy to per-meal budget + protein/fibre gap coverage |
| preference | 0.20 | liked foods / preferred cuisines |
| budget | 0.15 | price vs per-meal budget (unknown price = neutral 0.5) |
| time_fit | 0.10 | cook time vs available cooking time; period suitability |
| variety | 0.10 | penalty for foods eaten in last 3 days |
| confidence | 0.05 | verified 1.0, calculated 0.8, estimated 0.6, unknown 0.2 |

Weights are configurable (`RECO_WEIGHTS` setting, admin feature flag later) and returned in the response.

10. Return top N with `reasons[]` (deterministic templates; AI may rephrase but cannot add facts) and `warnings[]` (may-contain, unknown allergen data, cross-contact for restaurants).

A score can never re-admit an excluded item.
