# Security and Privacy

- Passwords: bcrypt via passlib/`bcrypt`; min length 10.
- JWT access tokens (HS256, 30 min); opaque refresh tokens stored hashed (SHA-256), rotated on use, revoked on logout.
- Sensitive health fields encrypted at rest with Fernet (`FIELD_ENCRYPTION_KEY`); key never in repo.
- Ownership: every private query filters by `current_user.id`; tests cover cross-user access (404, not 403, to avoid enumeration).
- RBAC: `user`, `admin`, `clinical_reviewer`, `support`. Admin endpoints never return health profiles.
- Input validation via Pydantic; photos are limited to 3 MB, checked by type and first bytes, sent only after consent, and never stored.
- Rate limiting on `/auth/*` and `/assistant/*`.
- CORS allowlist; security headers middleware.
- Logging: redaction filter drops `medications`, `conditions`, `clinician_instructions`, `password`, `token`, `authorization`.
- Consent: health data requires explicit consent (versioned, revocable); revocation wipes sensitive fields.
- Data export (`/privacy/export`) and account deletion (`/privacy/account`).
- Retention: soft-deleted accounts purged after 30 days (configurable `ACCOUNT_PURGE_DAYS`).
- Compliance: India DPDP Act 2023 obligations must be reviewed by counsel before production. **No compliance is claimed.**
