# Issues and Fixes

| Date | Issue | Fix / status |
|------|-------|--------------|
| 2026-12-02 | Rate limiter is process-local (in-memory token bucket) | Open: fine for a single instance; multi-instance deployments need the Redis-backed limiter (`REDIS_URL`) |
| 2026-12-02 | `AUTH_PROVIDER=supabase` is not implemented | Open: settings only accept `local`; Supabase JWT validation to be added behind the same dependency |
| 2026-12-02 | No real email delivery for password reset | SMTP adapter added; set `SMTP_*`. Tested with a fake server only, not a real mail provider |
| 2026-12-02 | Postgres migration validated via offline DDL rendering only (Docker daemon unavailable on the dev machine) | Open: run `alembic upgrade head` against Postgres in CI |
| 2026-12-02 | Seed catalogue values are rough development estimates (92 items) | Open: replace with licensed/verified data (USDA importer, IFCT once licensed) before production |
| 2026-12-02 | `/logs/parse-text` has no LLM fallback for unmatched text | Open: deterministic parser only; unmatched segments are returned in `unmatched` |
| 2026-12-02 | No `ai_processing` consent gate before sending data to a live LLM | Open: contract has no endpoint to grant it; add before enabling `LLM_PROVIDER=anthropic` in production |
| 2026-12-02 | Assistant conversation memory is lost on restart and not shared across instances | Open (by design for now, see D-017) |
| 2026-12-02 | "Log a serving" on recipes always failed (unit not accepted), so home meals stayed 0 | Fixed: `POST /recipes/{id}/log` |
| 2026-12-02 | Adding a food in admin always failed (no diet type sent) | Fixed: diet type field; covered by E2E |
| 2026-12-02 | PostgreSQL and Docker untested | Done: migrations, seed, full backend suite and full stack run on PostgreSQL 16 |
| 2026-12-02 | Photo and receipt reading tested with a fake AI only; voice and push not tested on a real device | Open |
