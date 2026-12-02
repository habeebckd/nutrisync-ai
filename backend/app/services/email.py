"""Outbound email abstraction.

SMTP (always over TLS) when SMTP_HOST is set, otherwise a small in-memory
outbox. Bodies and recipients are never logged: they can contain reset tokens
and personal data.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage as MimeMessage
from typing import Protocol

from app.core.config import Settings, get_settings

OUTBOX_LIMIT = 50
SMTP_TIMEOUT_SECONDS = 15

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str
    meta: dict[str, str] = field(default_factory=dict)


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class OutboxEmailSender:
    def __init__(self) -> None:
        self.outbox: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)
        del self.outbox[:-OUTBOX_LIMIT]
        logger.info("Queued email in development outbox (subject=%s)", message.subject)


class SmtpEmailSender:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send(self, message: EmailMessage) -> None:
        s = self._settings
        assert s.smtp_host and s.smtp_from
        mime = MimeMessage()
        mime["From"], mime["To"], mime["Subject"] = s.smtp_from, message.to, message.subject
        mime.set_content(message.body)
        context = ssl.create_default_context()
        if s.smtp_security == "ssl":
            connection: smtplib.SMTP = smtplib.SMTP_SSL(
                s.smtp_host, s.smtp_port, timeout=SMTP_TIMEOUT_SECONDS, context=context
            )
        else:
            connection = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=SMTP_TIMEOUT_SECONDS)
        with connection as smtp:
            if s.smtp_security == "starttls":
                smtp.starttls(context=context)
            if s.smtp_username and s.smtp_password:
                smtp.login(s.smtp_username, s.smtp_password)
            smtp.send_message(mime)


_outbox = OutboxEmailSender()


def get_email_sender() -> EmailSender:
    settings = get_settings()
    return SmtpEmailSender(settings) if settings.smtp_host else _outbox


def deliver(message: EmailMessage) -> None:
    """Send without ever failing the caller. Only the error type is logged."""
    try:
        get_email_sender().send(message)
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        logger.error("Email delivery failed (%s)", type(exc).__name__)
