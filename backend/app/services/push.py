"""Web push: reminders that arrive while the app is closed.

Off unless VAPID keys are set. Make a pair with `python -m app.services.push`.
"""

from __future__ import annotations

import base64
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ProviderUnavailable, ValidationFailed
from app.models.admin import PushSubscription, ReminderDelivery
from app.models.user import User
from app.services.ledger.logs import localise
from app.services.profile import ensure_profile
from app.services.reminders import Reminder, reminders_for

logger = logging.getLogger(__name__)

MAX_PER_USER = 5
KEEP_DAYS = 7
TTL_SECONDS = 1800
# The address comes from the browser, so only known push services may be contacted.
HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com")
HOST_SUFFIXES = (".notify.windows.com", ".push.apple.com")

Sender = Callable[[PushSubscription, dict[str, Any]], int]


def available() -> bool:
    s = get_settings()
    return bool(s.vapid_public_key and s.vapid_private_key and s.vapid_subject)


def check_endpoint(url: str) -> str:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise ValidationFailed("Unsupported push service") from None
    host = (parts.hostname or "").lower()
    known = host in HOSTS or host.endswith(HOST_SUFFIXES)
    if parts.scheme != "https" or parts.username or parts.password or port not in (None, 443) or not known:
        raise ValidationFailed("Unsupported push service")
    return url


def subscribe(db: Session, user: User, endpoint: str, p256dh: str, auth: str) -> None:
    if not available():
        raise ProviderUnavailable("Push reminders are not set up on this server")
    check_endpoint(endpoint)
    # A browser has one address: whoever signs in last on it owns it.
    db.execute(delete(PushSubscription).where(PushSubscription.endpoint == endpoint))
    mine = list(
        db.scalars(
            select(PushSubscription).where(PushSubscription.user_id == user.id).order_by(PushSubscription.created_at)
        )
    )
    for old in mine[: max(0, len(mine) - MAX_PER_USER + 1)]:
        db.delete(old)
    db.add(PushSubscription(user_id=user.id, endpoint=endpoint, p256dh=p256dh, auth=auth))
    db.commit()


def unsubscribe(db: Session, user: User, endpoint: str) -> None:
    db.execute(
        delete(PushSubscription).where(PushSubscription.user_id == user.id, PushSubscription.endpoint == endpoint)
    )
    db.commit()


def send_webpush(sub: PushSubscription, payload: dict[str, Any]) -> int:
    """Returns the push service's HTTP status, or 0 if it could not be reached."""
    import requests
    from pywebpush import WebPushException, webpush

    s = get_settings()
    session = requests.Session()
    session.max_redirects = 0
    try:
        resp = webpush(
            subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
            data=json.dumps(payload),
            vapid_private_key=s.vapid_private_key,
            vapid_claims={"sub": s.vapid_subject},
            ttl=TTL_SECONDS,
            timeout=10,
            requests_session=session,
        )
        return int(resp.status_code)
    except WebPushException as exc:
        return int(exc.response.status_code) if exc.response is not None else 0
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Push failed (%s)", type(exc).__name__)
        return 0


def _claim(db: Session, user: User, reminder: Reminder, day: Any, limit: int) -> bool:
    """Record first, send second: a crash may lose a reminder but never repeats one."""
    sent = db.scalar(
        select(func.count()).where(ReminderDelivery.user_id == user.id, ReminderDelivery.local_date == day)
    )
    if (sent or 0) >= limit or db.get(ReminderDelivery, (user.id, reminder.id)) is not None:
        return False
    db.add(ReminderDelivery(user_id=user.id, reminder_id=reminder.id, local_date=day))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return False
    return True


def send_due(db: Session, now: datetime | None = None, sender: Sender = send_webpush) -> int:
    if not available():
        return 0
    now = now or datetime.now(UTC)
    count = 0
    users = list(
        db.scalars(
            select(User).where(
                User.id.in_(select(PushSubscription.user_id)), User.is_active.is_(True), User.deleted_at.is_(None)
            )
        )
    )
    for user in users:
        try:
            prefs, due = reminders_for(db, user, now)
            day = localise(ensure_profile(db, user), now)[0]
            for reminder in due:
                if not _claim(db, user, reminder, day, prefs.max_per_day):
                    continue
                payload = {"id": reminder.id, "title": reminder.title, "body": reminder.body, "link": reminder.link}
                for sub in list(db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id))):
                    status = sender(sub, payload)
                    if status in (404, 410):
                        db.delete(sub)
                    elif 200 <= status < 300:
                        count += 1
                db.commit()
        except Exception as exc:  # one person's failure must not stop everyone else's reminders
            db.rollback()
            logger.warning("Reminder run failed for one user (%s)", type(exc).__name__)
    return count


def forget_old_deliveries(db: Session, now: datetime | None = None) -> None:
    from datetime import timedelta

    cutoff = ((now or datetime.now(UTC)) - timedelta(days=KEEP_DAYS)).date()
    db.execute(delete(ReminderDelivery).where(ReminderDelivery.local_date < cutoff))
    db.commit()


def make_keys() -> tuple[str, str]:
    key = ec.generate_private_key(ec.SECP256R1())

    def b64(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    public = key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return b64(public), b64(key.private_numbers().private_value.to_bytes(32, "big"))


if __name__ == "__main__":
    pub, priv = make_keys()
    print(f"VAPID_PUBLIC_KEY={pub}\nVAPID_PRIVATE_KEY={priv}")
