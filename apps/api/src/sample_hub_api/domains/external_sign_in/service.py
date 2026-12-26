"""Signing in with an account at another service.

That account is recognised by its permanent identifier, never by its email address. The address
only matters when it is used here for the first time: a confirmed one gets an account of its own.
ORCID sends no address, so the person enters it.
If it already has one, nothing is linked until the person has signed in to it.

A sign-in that is under way writes no events. A created account and a linked one do.
"""

import hashlib
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import ColumnElement, and_, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.external_sign_in.emails import code_email
from sample_hub_api.domains.external_sign_in.providers import (
    FlowSecrets,
    Identity,
    ProviderClient,
)
from sample_hub_api.domains.external_sign_in.worker import send_linked_notice
from sample_hub_api.shared.auth.accounts import (
    create_account,
    describe_new_way,
    find_sign_in_ways,
)
from sample_hub_api.shared.auth.attempts import EMAIL_LIMIT, count_email, delete_attempts
from sample_hub_api.shared.auth.codes import (
    CODE_LIFETIME,
    CODE_LIFETIME_MINUTES,
    MAX_CODE_ATTEMPTS,
    CodeExpiredError,
    WrongCodeError,
    new_code,
)
from sample_hub_api.shared.auth.credentials import check_credentials
from sample_hub_api.shared.auth.passwords import check_password, hash_in_thread
from sample_hub_api.shared.auth.sessions import replace_session
from sample_hub_api.shared.db.accounts import (
    Account,
    AccountPassword,
    ExternalAccount,
    ExternalSignIn,
    Provider,
)
from sample_hub_api.shared.email.content import Email
from sample_hub_api.shared.events import record_event
from sample_hub_api.shared.jobs import queue_job

# So long a new code can be requested without going to the other service again.
EXTERNAL_SIGN_IN_LIFETIME = timedelta(days=1)


class ExternalSignInEndedError(Exception):
    """Finished, too old, or not started in this browser."""


@dataclass(frozen=True, slots=True)
class SignedIn:
    account: Account
    token: str


@dataclass(frozen=True, slots=True)
class AddressMissing:
    """The person has to enter an address. `name` is None if the service sent none."""

    name: str | None


@dataclass(frozen=True, slots=True)
class CodeSent:
    email: Email


@dataclass(frozen=True, slots=True)
class AddressTaken:
    """The address already has an account."""

    email: str
    has_password: bool


def _hash_token(token: str) -> bytes:
    # A fast hash is enough for 256 random bits, as for sessions.
    return hashlib.sha256(token.encode()).digest()


def _is_open(token: str) -> ColumnElement[bool]:
    return and_(
        ExternalSignIn.token_hash == _hash_token(token),
        ExternalSignIn.created_at > func.now() - EXTERNAL_SIGN_IN_LIFETIME,
    )


async def start(
    session: AsyncSession, provider: Provider, client: ProviderClient
) -> tuple[str, str]:
    """Returns the address of the other service, and the token for the cookie of this browser."""
    token = secrets.token_urlsafe(32)
    await session.execute(
        delete(ExternalSignIn).where(
            ExternalSignIn.created_at <= func.now() - EXTERNAL_SIGN_IN_LIFETIME
        )
    )
    session.add(ExternalSignIn(token_hash=_hash_token(token), provider=provider))
    await session.commit()
    return client.authorization_url(FlowSecrets(token)), token


async def take_answer(
    session: AsyncSession,
    clients: Mapping[Provider, ProviderClient],
    *,
    token: str,
    provider: Provider,
    code: str,
    state: str,
    previous_token: str | None,
) -> SignedIn | AddressMissing | CodeSent | AddressTaken:
    flow_secrets = FlowSecrets(token)
    client = clients.get(provider)
    # An answer for another browser ends nothing here: a link from a stranger can bring one.
    if client is None or not secrets.compare_digest(
        state.encode(errors="replace"), flow_secrets.state.encode()
    ):
        raise ExternalSignInEndedError
    flow_id = await session.scalar(
        update(ExternalSignIn)
        .where(
            _is_open(token),
            ExternalSignIn.provider == provider,
            ExternalSignIn.is_answered.is_(False),
        )
        .values(is_answered=True)
        .returning(ExternalSignIn.id)
    )
    # Before the slow request: the same answer does not work twice, and no connection waits.
    await session.commit()
    if flow_id is None:
        raise ExternalSignInEndedError
    identity = await client.identify(code, flow_secrets)

    account = await _find_account(session, provider, identity.subject)
    if account is not None:
        return await _sign_in(session, token, account, previous_token)
    flow = await _save_identity(session, token, identity)
    if identity.email is None:
        await session.commit()
        return AddressMissing(identity.name)
    if not identity.is_email_confirmed:
        return CodeSent(await _send_code(session, token, identity.email))
    return await _use_confirmed_address(session, token, flow, previous_token)


async def enter_address(
    session: AsyncSession,
    clients: Mapping[Provider, ProviderClient],
    token: str,
    *,
    name: str,
    email: str,
) -> Email:
    """Returns the email with a code. The address can be replaced until it is confirmed, but never
    one that the service itself has sent.
    """
    without_email = [provider for provider, client in clients.items() if not client.sends_email]
    flow_id = await session.scalar(
        update(ExternalSignIn)
        .where(
            _is_open(token),
            ExternalSignIn.provider.in_(without_email),
            ExternalSignIn.subject.is_not(None),
            ExternalSignIn.is_email_confirmed.is_(False),
        )
        # A code that went to another address must not confirm this one.
        .values(name=name, email=email, code_hash=None, code_expires_at=None)
        .returning(ExternalSignIn.id)
    )
    if flow_id is None:
        raise ExternalSignInEndedError
    return await _send_code(session, token, email)


async def renew_code(session: AsyncSession, token: str) -> Email:
    """Returns the email with a new code. The old code stops working."""
    flow = await session.scalar(
        select(ExternalSignIn).where(
            _is_open(token),
            ExternalSignIn.code_hash.is_not(None),
            ExternalSignIn.is_email_confirmed.is_(False),
        )
    )
    if flow is None or flow.email is None:
        raise ExternalSignInEndedError
    return await _send_code(session, token, flow.email)


async def confirm_address(
    session: AsyncSession, token: str, code: str, *, previous_token: str | None
) -> SignedIn | AddressTaken:
    # Counted before the code is checked, so simultaneous attempts cannot pass the limit.
    code_hash = await session.scalar(
        update(ExternalSignIn)
        .where(
            _is_open(token),
            ExternalSignIn.is_email_confirmed.is_(False),
            ExternalSignIn.code_attempts < MAX_CODE_ATTEMPTS,
            ExternalSignIn.code_expires_at > func.now(),
        )
        .values(code_attempts=ExternalSignIn.code_attempts + 1)
        .returning(ExternalSignIn.code_hash)
    )
    await session.commit()
    if code_hash is None:
        await _check_waits_for_code(session, token)
        raise CodeExpiredError
    if not await check_password(code, code_hash):
        raise WrongCodeError

    # The code can have been used or replaced while it was checked.
    flow = await session.scalar(
        update(ExternalSignIn)
        .where(
            _is_open(token),
            ExternalSignIn.code_hash == code_hash,
            ExternalSignIn.is_email_confirmed.is_(False),
        )
        .values(is_email_confirmed=True)
        .returning(ExternalSignIn)
    )
    if flow is None:
        raise CodeExpiredError
    return await _use_confirmed_address(session, token, flow, previous_token)


async def link_account(
    session: AsyncSession, token: str, email: str, password: str, *, previous_token: str | None
) -> SignedIn:
    """Signs in to the account that has the address, and links the other service to it.

    `email` is the address that the person sees. Another tab can have started again with another
    one, whose account must not be linked here. A job tells the owner by email.
    """
    flow_id = await session.scalar(
        select(ExternalSignIn.id).where(
            _is_open(token),
            ExternalSignIn.is_email_confirmed.is_(True),
            ExternalSignIn.email == email,
        )
    )
    if flow_id is None:
        raise ExternalSignInEndedError
    account = await check_credentials(session, email, password)

    # It can have been finished in another tab while the password was checked.
    flow = await session.scalar(
        delete(ExternalSignIn).where(ExternalSignIn.id == flow_id).returning(ExternalSignIn)
    )
    if flow is None:
        raise ExternalSignInEndedError
    linked = await session.scalar(
        insert(ExternalAccount)
        .values(account_id=account.id, provider=flow.provider, subject=flow.subject)
        .on_conflict_do_nothing()
        .returning(ExternalAccount)
    )
    if linked is not None:
        record_event(
            session,
            actor_id=account.id,
            action="external_account.linked",
            changes=[describe_new_way(linked)],
        )
        await queue_job(session, send_linked_notice, external_account_id=linked.id)
    else:
        # Linked in another browser in the meantime.
        owner = await _find_account(session, flow.provider, flow.subject or "")
        if owner is None or owner.id != account.id:
            raise ExternalSignInEndedError
    return await _sign_in(session, token, account, previous_token)


async def _find_account(session: AsyncSession, provider: str, subject: str) -> Account | None:
    """Until the caller commits, a new password for the account waits. So it also ends a session
    that is started before that.
    """
    linked = (
        select(Account)
        .join(ExternalAccount, ExternalAccount.account_id == Account.id)
        .where(ExternalAccount.provider == provider, ExternalAccount.subject == subject)
    )
    account: Account | None = await session.scalar(linked)
    if account is None:
        return None
    # The lock of `check_credentials`. Without a password there is nothing to replace.
    await session.execute(
        select(AccountPassword.id)
        .where(AccountPassword.account_id == account.id)
        .with_for_update(read=True)
    )
    # A new password can have disconnected the service while this waited for the lock. A link that
    # has moved to another account counts as gone too, because that one is not locked.
    account = await session.scalar(linked.where(Account.id == account.id))
    return account


async def _save_identity(session: AsyncSession, token: str, identity: Identity) -> ExternalSignIn:
    flow: ExternalSignIn | None = await session.scalar(
        update(ExternalSignIn)
        .where(_is_open(token))
        .values(
            subject=identity.subject,
            name=identity.name,
            email=identity.email,
            is_email_confirmed=identity.is_email_confirmed,
        )
        .returning(ExternalSignIn)
    )
    if flow is None:
        raise ExternalSignInEndedError
    return flow


async def _send_code(session: AsyncSession, token: str, email: str) -> Email:
    """The email is the same if the address has an account: only its reader may find that out."""
    await count_email(session, email)
    await session.commit()
    code = new_code()
    code_hash = await hash_in_thread(code)

    await delete_attempts(session, EMAIL_LIMIT)
    # The address can have been confirmed or replaced in the meantime.
    provider = await session.scalar(
        update(ExternalSignIn)
        .where(
            _is_open(token),
            ExternalSignIn.email == email,
            ExternalSignIn.is_email_confirmed.is_(False),
        )
        .values(code_hash=code_hash, code_attempts=0, code_expires_at=func.now() + CODE_LIFETIME)
        .returning(ExternalSignIn.provider)
    )
    if provider is None:
        raise ExternalSignInEndedError
    await session.commit()
    return code_email(
        email, code, provider=Provider(provider).label, valid_minutes=CODE_LIFETIME_MINUTES
    )


async def _check_waits_for_code(session: AsyncSession, token: str) -> None:
    """A new code helps only a sign-in that is still under way."""
    waiting_id = await session.scalar(
        select(ExternalSignIn.id).where(
            _is_open(token),
            ExternalSignIn.code_hash.is_not(None),
            ExternalSignIn.is_email_confirmed.is_(False),
        )
    )
    if waiting_id is None:
        raise ExternalSignInEndedError


async def _use_confirmed_address(
    session: AsyncSession, token: str, flow: ExternalSignIn, previous_token: str | None
) -> SignedIn | AddressTaken:
    """Creates the account, unless the address already has one."""
    # The database lets no identity be saved in parts.
    assert flow.subject is not None and flow.name is not None and flow.email is not None
    # It can have been linked in another browser while the code was awaited.
    account = await _find_account(session, flow.provider, flow.subject)
    account = account or await create_account(
        session,
        name=flow.name,
        email=flow.email,
        way=ExternalAccount(provider=flow.provider, subject=flow.subject),
    )
    # A simultaneous sign-in of the same person can have created it.
    account = account or await _find_account(session, flow.provider, flow.subject)
    if account is not None:
        return await _sign_in(session, token, account, previous_token)
    ways = await find_sign_in_ways(session, flow.email)
    await session.commit()
    return AddressTaken(email=flow.email, has_password=ways is not None and ways.has_password)


async def _sign_in(
    session: AsyncSession, token: str, account: Account, previous_token: str | None
) -> SignedIn:
    await session.execute(
        delete(ExternalSignIn).where(ExternalSignIn.token_hash == _hash_token(token))
    )
    session_token = await replace_session(session, account.id, previous_token=previous_token)
    await session.commit()
    return SignedIn(account, session_token)
