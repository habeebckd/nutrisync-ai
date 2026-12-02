"""SMTP delivery, with a fake server: no real email is ever sent."""

from __future__ import annotations

import logging
import smtplib

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.services import email as email_service
from tests.conftest import API


class FakeSMTP:
    instances: list[FakeSMTP] = []

    def __init__(self, host, port, **kwargs) -> None:
        self.host, self.kwargs, self.calls, self.sent = host, kwargs, [], []
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def starttls(self, context):
        assert context.check_hostname
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append("login")

    def send_message(self, mime):
        self.calls.append("send")
        self.sent.append(mime)


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.instances = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    for key, value in {
        "smtp_host": "mail.example.test",
        "smtp_from": "app@example.test",
        "smtp_username": "u",
        "smtp_password": "p",
        "public_web_url": "https://app.example.test/",
    }.items():
        monkeypatch.setattr(get_settings(), key, value)
    return FakeSMTP


def test_reset_email_link_works(client, register, smtp) -> None:
    user = register()["user"]
    assert client.post(f"{API}/auth/password-reset/request", json={"email": user["email"]}).status_code == 202
    sent = smtp.instances[0]
    assert sent.calls == ["starttls", "login", "send"]  # encrypted before the password is sent
    mime = sent.sent[0]
    assert mime["To"] == user["email"]
    token = mime.get_content().split("https://app.example.test/reset-password?token=")[1].split()[0]
    done = client.post(
        f"{API}/auth/password-reset/confirm", json={"token": token, "new_password": "brand-new-password"}
    )
    assert done.status_code == 204


def test_unknown_address_gets_no_email(client, smtp) -> None:
    assert client.post(f"{API}/auth/password-reset/request", json={"email": "no@example.com"}).status_code == 202
    assert smtp.instances == []


def test_ssl_mode(smtp, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "smtp_security", "ssl")
    email_service.deliver(email_service.EmailMessage("a@example.com", "s", "b"))
    assert smtp.instances[0].calls == ["login", "send"]
    assert smtp.instances[0].kwargs["context"].check_hostname


def test_failure_is_hidden_and_not_logged_in_detail(client, register, smtp, monkeypatch, caplog) -> None:
    def fail(self, mime):
        raise smtplib.SMTPRecipientsRefused({mime["To"]: (550, b"private detail")})

    monkeypatch.setattr(FakeSMTP, "send_message", fail)
    user = register()["user"]
    with caplog.at_level(logging.INFO):
        resp = client.post(f"{API}/auth/password-reset/request", json={"email": user["email"]})
    assert resp.status_code == 202
    assert "SMTPRecipientsRefused" in caplog.text
    assert user["email"] not in caplog.text and "private detail" not in caplog.text and "token=" not in caplog.text


def test_header_injection_is_rejected(smtp) -> None:
    email_service.deliver(email_service.EmailMessage("a@example.com\nBcc: x@example.com", "s", "b"))
    assert all(not i.sent for i in smtp.instances)


def test_outbox_is_bounded() -> None:
    box = email_service.OutboxEmailSender()
    for i in range(60):
        box.send(email_service.EmailMessage("a@example.com", str(i), "b"))
    assert len(box.outbox) == email_service.OUTBOX_LIMIT and box.outbox[-1].subject == "59"


def test_from_address_required() -> None:
    with pytest.raises(ValidationError):
        Settings(smtp_host="mail.example.test", smtp_from=None)
