import logging
import smtplib
import threading
from dataclasses import replace
from email import message_from_bytes, policy
from email.message import EmailMessage
from typing import Any

import pytest

from sample_hub_api.shared.email import mailer as mailer_module
from sample_hub_api.shared.email.content import Email
from sample_hub_api.shared.email.mailer import open_mailer

EMAIL = Email(
    to="person@example.com",
    subject="Invented subject",
    heading="Invented heading",
    body=("Invented text",),
)
SETTINGS: dict[str, Any] = {
    "host": "mail.example.com",
    "port": 587,
    "security": "starttls",
    "username": "invented",
    "password": "invented-secret",
    "sender": "Sample Hub <hub@example.com>",
}


class FakeServer:
    """Stands in for the connection to the mail server and notes what happens on it."""

    steps: list[str]
    messages: list[EmailMessage]
    refuses_tls = False
    refuses_address = False

    def __init__(self, *_: object, **__: object) -> None:
        self.steps.append("connect")

    def __enter__(self) -> "FakeServer":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self.steps.append("close")

    def starttls(self, *, context: object) -> None:
        if self.refuses_tls:
            raise smtplib.SMTPNotSupportedError("STARTTLS not supported")
        self.steps.append("starttls")

    def login(self, username: str, password: str) -> None:
        self.steps.append(f"login {username} {password}")

    def send_message(self, message: EmailMessage) -> None:
        if self.refuses_address:
            raise smtplib.SMTPRecipientsRefused({EMAIL.to: (550, b"No such mailbox")})
        self.steps.append("send")
        self.messages.append(message)


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> type[FakeServer]:
    class Server(FakeServer):
        steps: list[str] = []
        messages: list[EmailMessage] = []

    monkeypatch.setattr(smtplib, "SMTP", Server)
    return Server


async def test_closing_waits_until_the_email_is_sent(server: type[FakeServer]) -> None:
    async with open_mailer(**SETTINGS) as mailer:
        mailer.send_soon(EMAIL)
        assert server.steps == []

    assert server.steps == [
        "connect",
        "starttls",
        "login invented invented-secret",
        "send",
        "close",
    ]
    (message,) = server.messages
    assert (message["From"], message["To"]) == ("Sample Hub <hub@example.com>", EMAIL.to)
    assert message["Subject"] == EMAIL.subject
    assert message["Message-ID"].endswith("@example.com>")


async def test_email_has_a_text_and_a_page_with_its_logo(server: type[FakeServer]) -> None:
    async with open_mailer(**SETTINGS) as mailer:
        await mailer.send(EMAIL)

    # As it travels and is read again.
    message = message_from_bytes(server.messages[0].as_bytes(), policy=policy.default)
    text, page = message.iter_parts()
    html, logo = page.iter_parts()
    assert (text.get_content_type(), text.get_content()) == ("text/plain", EMAIL.as_text())
    assert (html.get_content_type(), html.get_content()) == ("text/html", EMAIL.as_html())
    assert logo.get_content_type() == "image/png"
    assert f'src="cid:{logo["Content-ID"].strip("<>")}"' in html.get_content()


async def test_password_is_not_sent_without_encryption(server: type[FakeServer]) -> None:
    server.refuses_tls = True

    async with open_mailer(**SETTINGS) as mailer:
        mailer.send_soon(EMAIL)

    assert server.steps == ["connect", "close"]


@pytest.mark.parametrize("to", ["=?utf-8?q?person?=@example.com", "(1)person@example.com"])
async def test_address_that_means_another_mailbox_is_refused(
    server: type[FakeServer], to: str
) -> None:
    async with open_mailer(**SETTINGS) as mailer:
        mailer.send_soon(replace(EMAIL, to=to))

    assert server.messages == []


async def test_closing_does_not_wait_for_a_hanging_server(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    released = threading.Event()
    monkeypatch.setattr(smtplib, "SMTP", lambda *_, **__: released.wait(30))
    monkeypatch.setattr(mailer_module, "_FINISH_TIMEOUT_S", 0.05)

    try:
        async with open_mailer(**SETTINGS) as mailer:
            mailer.send_soon(EMAIL)
    finally:
        released.set()

    assert "Emails given up at shutdown: 1" in caplog.text


async def test_failure_is_logged_without_the_address(
    server: type[FakeServer], caplog: pytest.LogCaptureFixture
) -> None:
    server.refuses_address = True

    with caplog.at_level(logging.ERROR):
        async with open_mailer(**SETTINGS) as mailer:
            mailer.send_soon(EMAIL)

    assert "SMTPRecipientsRefused, SMTP status [550]" in caplog.text
    assert EMAIL.to not in caplog.text
