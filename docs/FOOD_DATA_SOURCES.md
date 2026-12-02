# Food Data Sources

| Source | Licence | Use in NutriSync | Attribution |
|--------|---------|------------------|-------------|
| USDA FoodData Central | CC0 1.0 (attribution requested) | Optional importer (`backend/app/seed/usda_import.py`) for generic ingredients; needs `USDA_FDC_API_KEY`; 1,000 req/h | "Source: USDA FoodData Central" on food detail |
| Open Food Facts | ODbL (database), DbCL (contents), CC BY-SA (images) | Barcode lookup at runtime (short in-memory cache); we do not bulk-merge into our catalogue to avoid share-alike on the derived DB until reviewed | "Data from Open Food Facts (ODbL)" + link |
| ICMR-NIN IFCT 2017 | Not confirmed for redistribution | Not imported | — |
| NutriSync seed catalogue | Project-owned | ~60 common Indian dishes and ingredients with approximate per-100 g values, all marked `confidence: estimated`, `data_source: "nutrisync_seed_estimate"` | Shown as "Estimated" |

Rules: never fabricate `verified` values; null means unknown; record `verified_at` and `source_ref` for verified imports; raw vs cooked are separate foods (e.g. "Rice, raw" vs "Rice, cooked").
