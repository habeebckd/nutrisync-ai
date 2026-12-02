"""Outbound email abstraction.

Only an in-memory outbox exists today (development and tests). A real SMTP /
transactional-email adapter is an open item (see ISSUES_AND_FIXES). Message
bodies are never logged because they can contain reset tokens.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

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
        logger.info("Queued email in development outbox (subject=%s)", message.subject)


_sender: EmailSender = OutboxEmailSender()


def get_email_sender() -> EmailSender:
    return _sender
