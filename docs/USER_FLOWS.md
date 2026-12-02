# User Flows

1. **Register → Onboarding** (5 steps, each saved via `PATCH /profile`): About you (name, birth date, height, weight) → Activity & goal → Diet & foods (diet type, cuisines, likes/dislikes, allergies) → Routine (wake/sleep, work schedule, meal windows, cooking, budget, city) → Health (optional, consent-gated; skip allowed) → `complete-onboarding` → targets reveal screen with formula explanation.
2. **Daily loop**: Dashboard → see current meal period and remaining → choose Order / Cook / Log → log confirmed → ledger + recommendations refresh (TanStack Query invalidation of `ledger`, `recommendations`, `logs`).
3. **AI text log**: "2 rotis, dal and a bowl of curd" → `/logs/parse-text` → editable draft list (food, quantity, unit) → confirm → logs created.
4. **Order (mock)**: Recommendation (order) → order review screen (items, qty, address, total, payment = COD) → explicit checkbox confirmations → confirm with idempotency key → order history → "Did you eat this?" → log consumption with fraction.
5. **Cook**: Recipe list (filter by pantry/time) → recipe detail with scaled servings and nutrition → add missing to grocery list → after cooking, "Log a serving".
6. **Privacy**: Settings → export JSON / delete account (type DELETE).
7. **Admin**: catalogue edit, safety rule draft → clinical reviewer approves.
