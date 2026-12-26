"""Sending email through an SMTP server."""

import asyncio
import logging
import smtplib
import ssl
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr
from typing import Literal

from fastapi import Request

_logger = logging.getLogger(__name__)

_TIMEOUT_S = 10
# Docker stops a container after 10 s, and the database is closed after the mailer. The process
# itself can take longer: a thread that is already sending cannot be stopped.
_FINISH_TIMEOUT_S = 5


@dataclass(frozen=True, slots=True)
class Email:
    to: str
    subject: str
    text: str


def _smtp_status(error: Exception) -> object:
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return [code for code, _ in error.recipients.values()]
    return getattr(error, "smtp_code", None)


class Mailer:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        security: Literal["starttls", "tls", "none"],
        username: str | None,
        password: str | None,
        sender: str,
    ) -> None:
        self._host = host
        self._port = port
        self._security = security
        self._username = username
        self._password = password
        self._sender = sender
        self._tasks = set[asyncio.Task[None]]()
        # Each one holds a thread, and passwords are checked in the same threads.
        self._free_connections = asyncio.Semaphore(4)

    def send_soon(self, email: Email) -> None:
        """Returns at once, so that the time of an answer does not show whether an email was sent.

        A failure is only logged, and a restart of the API can lose the email. Use it only for an
        email that the person can request again, or a notice that nothing depends on.
        """
        task = asyncio.create_task(self._send_or_log(email))
        self._tasks.add(task)  # The event loop itself keeps only a weak reference.
        task.add_done_callback(self._tasks.discard)

    async def finish(self) -> None:
        """Gives emails on their way a moment. The rest is lost, as `send_soon` says."""
        if not self._tasks:
            return
        _, waiting = await asyncio.wait(self._tasks, timeout=_FINISH_TIMEOUT_S)
        for task in waiting:
            task.cancel()
        if waiting:
            _logger.error("Emails given up at shutdown: %d", len(waiting))

    async def _send_or_log(self, email: Email) -> None:
        try:
            async with self._free_connections:
                await asyncio.to_thread(self._send, email)
        except Exception as error:
            # Not the text of an SMTP error, which can hold the address.
            _logger.error(
                "An email was not sent: %s, SMTP status %s",
                type(error).__name__,
                _smtp_status(error),
            )

    def _send(self, email: Email) -> None:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = email.to
        # The library decodes some spellings and would then send to another mailbox.
        if [address.addr_spec for address in message["To"].addresses] != [email.to]:
            raise ValueError("Not a plain address")
        message["Subject"] = email.subject
        message["Date"] = formatdate()
        # Without a domain it would contain the name of the server.
        message["Message-ID"] = make_msgid(domain=parseaddr(self._sender)[1].rpartition("@")[2])
        # Keeps out-of-office replies away.
        message["Auto-Submitted"] = "auto-generated"
        message.set_content(email.text)
        with self._connect() as server:
            if self._username is not None and self._password is not None:
                server.login(self._username, self._password)
            server.send_message(message)

    def _connect(self) -> smtplib.SMTP:
        if self._security == "tls":
            return smtplib.SMTP_SSL(
                self._host, self._port, timeout=_TIMEOUT_S, context=ssl.create_default_context()
            )
        server = smtplib.SMTP(self._host, self._port, timeout=_TIMEOUT_S)
        if self._security == "starttls":
            try:
                server.starttls(context=ssl.create_default_context())
            except BaseException:
                server.close()
                raise
        return server


@asynccontextmanager
async def open_mailer(
    *,
    host: str,
    port: int,
    security: Literal["starttls", "tls", "none"],
    username: str | None,
    password: str | None,
    sender: str,
) -> AsyncIterator[Mailer]:
    """Does not connect yet, so the API also starts while the mail server is down."""
    mailer = Mailer(
        host=host,
        port=port,
        security=security,
        username=username,
        password=password,
        sender=sender,
    )
    try:
        yield mailer
    finally:
        await mailer.finish()


def get_mailer(request: Request) -> Mailer:
    mailer: Mailer = request.app.state.mailer
    return mailer
