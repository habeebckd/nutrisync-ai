"""Append-only audit trail. Metadata must never contain PHI or secrets."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import SENSITIVE_KEYS
from app.core.security import hash_identifier
from app.models.admin import AuditLog


def record_audit(
    db: Session,
    action: str,
    *,
    actor_user_id: uuid.UUID | None,
    entity: str | None = None,
    entity_id: str | uuid.UUID | None = None,
    meta: dict[str, Any] | None = None,
    ip: str | None = None,
) -> AuditLog:
    safe_meta = {k: v for k, v in (meta or {}).items() if k.lower() not in SENSITIVE_KEYS}
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None,
        meta=safe_meta,
        ip_hash=hash_identifier(ip) if ip else None,
    )
    db.add(entry)
    return entry
