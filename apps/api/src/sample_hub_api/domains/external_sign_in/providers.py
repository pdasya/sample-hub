"""Asking another service who a person is, with OpenID Connect.

The service sends the browser back to the web app with a code. Only this API can exchange it,
because that needs our client secret and the token in the cookie of the same browser.
"""

import asyncio
import base64
import hashlib
import http.client
import json
import time
import unicodedata
import urllib.request
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

from pydantic import BaseModel, Field, SecretStr

from sample_hub_api.shared.db.accounts import Provider
from sample_hub_api.shared.db.base import NAME_MAX_LENGTH
from sample_hub_api.shared.schemas import EmailAddress

_TIMEOUT_S = 10
_MAX_ANSWER_BYTES = 100_000
# Clocks of two servers are never quite equal.
_CLOCK_TOLERANCE_S = 60

# Each question holds a thread that hashing passwords needs too.
_free_connections = asyncio.Semaphore(4)
_MAX_WAIT_S = 10


class ProviderFailedError(Exception):
    """The service did not answer, or its answer does not prove who the person is."""


@dataclass(frozen=True, slots=True)
class FlowSecrets:
    """The three values that tie an answer to the browser that asked for it.

    All follow from the token in its cookie, so the database keeps none of them. They show nothing
    about the token or about each other.
    """

    token: str = field(repr=False)

    def _derive(self, purpose: str) -> str:
        digest = hashlib.sha256(f"{purpose}:{self.token}".encode()).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()

    @property
    def state(self) -> str:
        """Comes back with the code. An answer with another one belongs to another browser."""
        return self._derive("state")

    @property
    def nonce(self) -> str:
        """Comes back inside the ID token. Another one was made for another sign-in."""
        return self._derive("nonce")

    @property
    def code_verifier(self) -> str:
        """Leaves the API only together with the code, which is useless without it (PKCE)."""
        return self._derive("code_verifier")


@dataclass(frozen=True, slots=True)
class Identity:
    subject: str
    # None if the person hides it there.
    name: str | None
    # None if the service does not send it.
    email: str | None
    # True only if the service itself runs the mailbox. Otherwise the address was checked once, and
    # can belong to someone else by now.
    is_email_confirmed: bool


class _Claims(BaseModel):
    iss: str
    aud: str
    exp: int
    nonce: str
    sub: str = Field(min_length=1, max_length=255)
    email: EmailAddress | None = None
    email_verified: bool = False
    # The organisation whose Google Workspace the account belongs to.
    hd: str | None = None
    name: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderClient:
    """Sample Hub as the service knows it."""

    client_id: str
    client_secret: SecretStr
    redirect_uri: str
    authorization_endpoint: str
    token_endpoint: str
    issuers: frozenset[str]
    scope: str
    sends_email: bool
    prompt: str
    # In front of identifiers that the service gives to other people than the real one does.
    subject_prefix: str = ""

    def authorization_url(self, secrets: FlowSecrets) -> str:
        """Where the browser goes to sign in."""
        challenge = hashlib.sha256(secrets.code_verifier.encode()).digest()
        query = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": self.scope,
            "state": secrets.state,
            "nonce": secrets.nonce,
            "code_challenge": base64.urlsafe_b64encode(challenge).rstrip(b"=").decode(),
            "code_challenge_method": "S256",
            "prompt": self.prompt,
        }
        return f"{self.authorization_endpoint}?{urlencode(query)}"

    async def identify(self, code: str, secrets: FlowSecrets) -> Identity:
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret.get_secret_value(),
            "code_verifier": secrets.code_verifier,
        }
        try:
            async with asyncio.timeout(_MAX_WAIT_S):
                await _free_connections.acquire()
        except TimeoutError:
            raise ProviderFailedError("Too many people are signing in at once") from None
        try:
            answer = await asyncio.to_thread(_post_form, self.token_endpoint, form)
        finally:
            _free_connections.release()
        try:
            # ORCID puts the name next to the ID token instead of into it.
            claims = _Claims.model_validate(
                {"name": answer.get("name"), **_read_payload(answer["id_token"])}
            )
        except (LookupError, TypeError, AttributeError, ValueError):
            # Without the cause: it can quote the token or the address.
            raise ProviderFailedError("The answer holds no usable ID token") from None
        self._check(claims, secrets)
        subject = f"{self.subject_prefix}{claims.sub}"
        name = _clean_name(claims.name or "") or None
        if not self.sends_email:
            return Identity(subject, name, email=None, is_email_confirmed=False)
        email = claims.email
        if email is None:
            raise ProviderFailedError("The ID token holds no address")
        return Identity(
            subject=subject,
            name=name or email.partition("@")[0],
            email=email,
            is_email_confirmed=_is_run_by_google(email, claims),
        )

    def _check(self, claims: _Claims, secrets: FlowSecrets) -> None:
        """The checks of OpenID Connect Core 1.0, section 3.1.3.7, except the signature.

        That section allows to leave it out for a token that comes from the service itself over
        HTTPS, as here. A token from a browser must never get here.
        """
        is_right = (
            claims.iss in self.issuers
            and claims.aud == self.client_id
            and claims.exp > time.time() - _CLOCK_TOLERANCE_S
            and claims.nonce == secrets.nonce
        )
        if not is_right:
            raise ProviderFailedError("The ID token was not made for this sign-in")


def google_client(client_id: str, client_secret: SecretStr, *, web_url: str) -> ProviderClient:
    """https://accounts.google.com/.well-known/openid-configuration lists the addresses."""
    return ProviderClient(
        client_id=client_id,
        client_secret=client_secret,
        # A route of the web app, registered at Google letter by letter.
        redirect_uri=f"{web_url}/sign-in/{Provider.GOOGLE}",
        authorization_endpoint="https://accounts.google.com/o/oauth2/v2/auth",
        token_endpoint="https://oauth2.googleapis.com/token",
        issuers=frozenset({"https://accounts.google.com", "accounts.google.com"}),
        scope="openid email profile",
        sends_email=True,
        # Otherwise a browser with one Google account signs in with it without asking.
        prompt="select_account",
    )


def orcid_client(
    client_id: str, client_secret: SecretStr, *, web_url: str, is_sandbox: bool
) -> ProviderClient:
    """https://orcid.org/.well-known/openid-configuration lists the addresses.

    The sandbox is a copy for trying things out. An identifier there can belong to someone else in
    the real ORCID, so it opens no account that was created with the real one, or the reverse.
    """
    issuer = "https://sandbox.orcid.org" if is_sandbox else "https://orcid.org"
    return ProviderClient(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=f"{web_url}/sign-in/{Provider.ORCID}",
        authorization_endpoint=f"{issuer}/oauth/authorize",
        token_endpoint=f"{issuer}/oauth/token",
        issuers=frozenset({issuer}),
        scope="openid",
        # The address is not part of ORCID's answer, whatever the person allows.
        sends_email=False,
        # Otherwise ORCID signs in whoever used this browser last, for example at an instrument.
        prompt="login",
        subject_prefix="sandbox:" if is_sandbox else "",
    )


def _is_run_by_google(email: str, claims: _Claims) -> bool:
    """https://developers.google.com/identity/gsi/web/guides/verify-google-id-token"""
    is_gmail = email.lower().endswith("@gmail.com")
    return claims.email_verified and (is_gmail or bool(claims.hd))


def _post_form(url: str, form: dict[str, str]) -> Any:
    """Blocks. The standard library is enough for one request, so there is no dependency for it."""
    request = urllib.request.Request(
        url, data=urlencode(form).encode(), headers={"Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:
            return json.loads(response.read(_MAX_ANSWER_BYTES))
    except (OSError, http.client.HTTPException, ValueError) as error:
        # The kind only: the answer can hold tokens.
        raise ProviderFailedError(f"No usable answer: {type(error).__name__}") from None


def _read_payload(id_token: str) -> Any:
    payload = id_token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def _clean_name(name: str) -> str:
    """The rules of `NameText`, but a name that breaks them is corrected and not refused."""
    is_text = (unicodedata.category(character) not in {"Cc", "Cs"} for character in name)
    text = "".join(c if ok else " " for c, ok in zip(name, is_text, strict=True))
    return " ".join(text.split())[:NAME_MAX_LENGTH].strip()
