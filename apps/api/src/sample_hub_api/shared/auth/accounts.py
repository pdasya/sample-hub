"""Creating accounts, and how an existing one signs in."""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, insert
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import Account, AccountPassword, ExternalAccount, Provider
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.events import Change, record_event
from sample_hub_api.shared.step_templates import describe_copied_templates


def describe_external_account(external: ExternalAccount) -> dict[str, object]:
    """Its state for an event."""
    return {
        "account_id": external.account_id,
        "provider": external.provider,
        "subject": external.subject,
    }


def describe_new_way(way: AccountPassword | ExternalAccount) -> Change:
    """Call it after `flush()`."""
    if isinstance(way, AccountPassword):
        return Change(kind="account_password", id=way.id, old={}, new={})
    return Change(kind="external_account", id=way.id, old=None, new=describe_external_account(way))


async def create_account(
    session: AsyncSession, *, name: str, email: str, way: AccountPassword | ExternalAccount
) -> Account | None:
    """Creates it with its first way of signing in and its personal workspace.

    Call it only for an address that the person has confirmed. None if it already has an account.
    """
    account: Account | None = await session.scalar(
        insert(Account).values(name=name, email=email).on_conflict_do_nothing().returning(Account)
    )
    if account is None:
        return None
    way.account_id = account.id
    workspace = Workspace(personal_account_id=account.id)
    session.add_all([way, workspace])
    await session.flush()
    record_event(
        session,
        actor_id=account.id,
        action="account.created",
        changes=[
            Change(
                kind="account",
                id=account.id,
                old=None,
                new={"name": account.name, "email": account.email},
            ),
            describe_new_way(way),
            Change(
                kind="workspace",
                id=workspace.id,
                old=None,
                new={"personal_account_id": account.id},
            ),
            *await describe_copied_templates(session, workspace.id),
        ],
    )
    return account


@dataclass(frozen=True, slots=True)
class SignInWays:
    """`email` is the address as the account has it: a mailbox can depend on the letter case."""

    email: str
    has_password: bool
    providers: list[Provider]

    def as_text(self) -> str:
        """For an email to the owner: "your password or Google"."""
        password = ["your password"] if self.has_password else []
        return " or ".join([*password, *(provider.label for provider in self.providers)])


async def find_sign_in_ways(session: AsyncSession, email: str) -> SignInWays | None:
    """None if the address has no account. One statement in any case."""
    providers = (
        select(
            func.array_agg(
                aggregate_order_by(ExternalAccount.provider.distinct(), ExternalAccount.provider)
            )
        )
        .where(ExternalAccount.account_id == Account.id)
        .scalar_subquery()
    )
    found = (
        await session.execute(
            select(Account.email, AccountPassword.id.is_not(None), providers)
            .outerjoin(AccountPassword, AccountPassword.account_id == Account.id)
            .where(func.lower(Account.email) == email.lower())
        )
    ).one_or_none()
    if found is None:
        return None
    account_email, has_password, names = found
    return SignInWays(account_email, has_password, [Provider(name) for name in names or []])
