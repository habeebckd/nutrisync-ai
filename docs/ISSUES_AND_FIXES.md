# Issues and Fixes

| Date | Issue | Fix / status |
|------|-------|--------------|
| 2026-12-02 | Rate limiter is process-local (in-memory token bucket) | Open: fine for a single instance; multi-instance deployments need the Redis-backed limiter (`REDIS_URL`) |
| 2026-12-02 | `AUTH_PROVIDER=supabase` is not implemented | Open: settings only accept `local`; Supabase JWT validation to be added behind the same dependency |
| 2026-12-02 | No real email delivery for password reset | Open: `OutboxEmailSender` (in-memory) only; add an SMTP/transactional adapter before production |
| 2026-12-02 | Postgres migration validated via offline DDL rendering only (Docker daemon unavailable on the dev machine) | Open: run `alembic upgrade head` against Postgres in CI |
| 2026-12-02 | Seed catalogue values are rough development estimates (92 items) | Open: replace with licensed/verified data (USDA importer, IFCT once licensed) before production |
