# UI/UX Guidelines

Feel: a calm food-and-wellness companion, not a medical dashboard. Mobile-first, premium, uncluttered.

## Tokens (Tailwind theme, CSS variables for light/dark)
- Brand: green scale `--brand-50 … --brand-900` (primary `#16a34a` light / `#22c55e` dark). Configurable via `VITE_BRAND_*`.
- Accents: protein `#6366f1`, carbs `#f59e0b`, fat `#ec4899`, fibre `#14b8a6`, water `#0ea5e9`.
- Neutrals: slate. Radius 12 px cards / 9999 px pills. Spacing 4-px grid.
- Type: Inter (system fallback); sizes 12/14/16/20/24/32.
- Contrast ≥ 4.5:1 for text. Focus ring visible (2 px brand).

## Layout
- Mobile: bottom nav **Home · Discover · Log · AI · Profile**. Desktop: left sidebar with the same plus Recipes, Pantry, Grocery, Planner, Analytics, Orders, Settings.
- Dashboard order: greeting + current meal period → energy ring + macro bars → remaining needs → "Next meal" card with three actions (**Order · Cook · Log**) → quick log → water → Ask AI.

## Components
Nutrition ring, macro bar, recommendation card (name, serving, kcal/protein, reason, confidence chip, warnings, price or "Price unavailable", "Demo data" badge when mock), skeletons for every async view, empty states with a single CTA, error state with Retry.

## Copy
Neutral, encouraging, never guilt-based. No "cheat", "bad food", "burn it off". Show "estimated" where data is estimated.
