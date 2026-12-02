# Decision Log

| ID | Date | Decision | Reason |
|----|------|----------|--------|
| D-001 | 2026-12-02 | Greenfield repo with spec-preferred stack (FastAPI + React/Vite) as a modular monolith | Spec preference; simplest deployable shape |
| D-002 | 2026-12-02 | Local JWT auth behind `AuthProvider`; Supabase optional via `AUTH_PROVIDER=supabase` | Self-contained dev/CI, no external account needed |
| D-003 | 2026-12-02 | Swiggy only as labelled mock adapter; Zomato not implemented | Official manifests restrict third-party apps; production access needs approval |
| D-004 | 2026-12-02 | Seed catalogue uses `estimated` values only; IFCT not imported | Licence unverified; never present estimates as verified |
| D-005 | 2026-12-02 | Mifflin–St Jeor + documented macro rules (`mifflin_st_jeor_v1`) | Widely used, documented; versioned for future review |
| D-006 | 2026-12-02 | SQLite for unit/API tests, PostgreSQL in compose/CI integration | Fast tests; portable ORM types |
