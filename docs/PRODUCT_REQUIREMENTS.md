# Product Requirements — NutriSync AI

## Problem
People in India who want to eat better don't know what to eat next given what they've already eaten today, their goals, allergies, budget and whether they'll cook or order. Calorie apps track; they don't guide, and they handle Indian food poorly.

## Users
- **Working professional** (primary): orders 1–2 meals/day, wants protein and budget guidance.
- **Home cook**: wants recipes that fit remaining needs with what's in the pantry.
- **Fitness-focused**: muscle gain, protein tracking.
- **Health-conscious with restrictions**: allergies, clinician instructions — needs safety first.

## Goals (MVP)
1. Personal, versioned targets from a documented formula, restricted for supervised users.
2. Fast logging of Indian foods (search, natural-language, repeat).
3. Real-time ledger and next-meal recommendations across Order / Cook / Log.
4. Deterministic safety layer for allergies and restrictions.
5. AI assistant that explains and drafts, never decides or invents.

## Non-goals (MVP)
Live ordering (until provider approval), medical diet plans, wearables sync, social features.

## Functional requirements
See API_CONTRACTS for the full surface. Must-haves: auth, progressive onboarding (5 steps), health profile with consent, targets, food search, logging with servings and partial consumption, ledger, recommendations, water, analytics, recipes, pantry, grocery list, assistant, privacy export/delete, admin catalogue + safety-rule approval.

## Success metrics
- Onboarding completion ≥ 70 %.
- Day-7 retention with ≥ 1 log/day ≥ 35 %.
- Median log time < 20 s.
- Zero allergen-unsafe recommendations shown (safety test suite gates release).

## Acceptance criteria (MVP)
- A new user can register, complete onboarding and see targets in < 3 minutes.
- Logging a meal updates the ledger and next recommendations immediately.
- A user with a peanut allergy never sees a food containing peanut in recommendations; unknown-allergen foods show a warning.
- Users flagged for supervision get maintenance targets and a professional-guidance notice.
- Mock provider results are visibly labelled "Demo data".
