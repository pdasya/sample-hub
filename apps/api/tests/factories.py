"""Rows for tests. The values are invented."""

from collections.abc import Mapping
from decimal import Decimal
from hashlib import sha256
from itertools import count
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.auth.passwords import hash_password
from sample_hub_api.shared.db.accounts import Account, AccountPassword, ExternalAccount, Provider
from sample_hub_api.shared.db.attempts import Attempt
from sample_hub_api.shared.db.files import File, Measurement
from sample_hub_api.shared.db.pieces import Piece, PieceKind
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    Series,
    SeriesMember,
    SeriesParameter,
    Synthesis,
)
from sample_hub_api.shared.db.steps import SeriesStep, StepType
from sample_hub_api.shared.db.workspaces import (
    INVITATION_LIFETIME,
    Invitation,
    Workspace,
    WorkspaceMember,
)
from sample_hub_api.shared.quantities import find_unit

PASSWORD = "invented-password"

_numbers = count(1)


def another_code(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06}"


async def make_account(session: AsyncSession, **values: Any) -> Account:
    number = next(_numbers)
    defaults = {"name": f"Invented Person {number}", "email": f"person-{number}@example.com"}
    account = Account(**{**defaults, **values})
    session.add(account)
    await session.flush()
    return account


async def make_account_with_password(session: AsyncSession, **values: Any) -> Account:
    """Signs in with PASSWORD."""
    account = await make_account(session, **values)
    session.add(AccountPassword(account_id=account.id, password_hash=hash_password(PASSWORD)))
    await session.flush()
    return account


async def make_external_account(
    session: AsyncSession, account: Account, **values: Any
) -> ExternalAccount:
    defaults = {"provider": Provider.GOOGLE, "subject": f"invented-{next(_numbers)}"}
    external = ExternalAccount(account_id=account.id, **{**defaults, **values})
    session.add(external)
    await session.flush()
    return external


async def make_personal_workspace(session: AsyncSession, account: Account) -> Workspace:
    workspace = Workspace(personal_account_id=account.id)
    session.add(workspace)
    await session.flush()
    return workspace


async def make_shared_workspace(
    session: AsyncSession, members: Mapping[Account, Role]
) -> Workspace:
    workspace = Workspace(name=f"Invented Group {next(_numbers)}")
    session.add(workspace)
    await session.flush()
    for account, role in members.items():
        await make_member(session, workspace, account, role)
    return workspace


async def make_member(
    session: AsyncSession, workspace: Workspace, account: Account, role: Role
) -> WorkspaceMember:
    member = WorkspaceMember(workspace_id=workspace.id, account_id=account.id, role=role)
    session.add(member)
    await session.flush()
    return member


async def make_invitation(
    session: AsyncSession, workspace: Workspace, invited_by: Account, **values: Any
) -> Invitation:
    defaults = {
        "email": f"invited-{next(_numbers)}@example.com",
        "role": Role.VIEWER,
        "expires_at": func.now() + INVITATION_LIFETIME,
    }
    invitation = Invitation(
        workspace_id=workspace.id, invited_by_id=invited_by.id, **{**defaults, **values}
    )
    session.add(invitation)
    await session.flush()
    return invitation


async def make_series(
    session: AsyncSession, workspace: Workspace, owner: Account, **values: Any
) -> Series:
    defaults = {"name": f"Invented Series {next(_numbers)}"}
    series = Series(workspace_id=workspace.id, owner_id=owner.id, **{**defaults, **values})
    session.add(series)
    await session.flush()
    return series


async def make_series_member(
    session: AsyncSession, series: Series, account: Account, role: Role
) -> SeriesMember:
    member = SeriesMember(
        series_id=series.id, workspace_id=series.workspace_id, account_id=account.id, role=role
    )
    session.add(member)
    await session.flush()
    return member


async def make_parameter(session: AsyncSession, series: Series, **values: Any) -> SeriesParameter:
    if "unit_id" not in values:
        values["unit_id"] = (await find_unit(session, "number", "1")).id
    defaults = {"name": f"parameter {next(_numbers)}"}
    parameter = SeriesParameter(series_id=series.id, **{**defaults, **values})
    session.add(parameter)
    await session.flush()
    return parameter


async def make_synthesis(session: AsyncSession, series: Series, **values: Any) -> Synthesis:
    defaults = {
        "workspace_id": series.workspace_id,
        "series_id": series.id,
        "label": f"INVENTED-SYN-{next(_numbers):02}",
    }
    synthesis = Synthesis(**{**defaults, **values})
    session.add(synthesis)
    await session.flush()
    return synthesis


async def make_sample(
    session: AsyncSession,
    series: Series,
    parameters: Mapping[SeriesParameter, Decimal] | None = None,
    **values: Any,
) -> Sample:
    defaults = {
        "workspace_id": series.workspace_id,
        "series_id": series.id,
        "label": f"INVENTED-{next(_numbers):03}",
    }
    sample = Sample(**{**defaults, **values})
    session.add(sample)
    await session.flush()
    for parameter, value in (parameters or {}).items():
        session.add(
            SampleParameterValue(
                sample_id=sample.id, parameter_id=parameter.id, series_id=series.id, value=value
            )
        )
    await session.flush()
    return sample


async def make_piece(session: AsyncSession, sample: Sample, **values: Any) -> Piece:
    defaults = {
        "workspace_id": sample.workspace_id,
        "series_id": sample.series_id,
        "sample_id": sample.id,
        "label": f"{sample.label}-C{next(_numbers)}",
        "kind": PieceKind.CRYSTAL,
    }
    piece = Piece(**{**defaults, **values})
    session.add(piece)
    await session.flush()
    return piece


async def make_step(
    session: AsyncSession, series: Series, code: str = "annealing", **values: Any
) -> SeriesStep:
    """A step of a built-in type, unless `step_type_id` names another."""
    is_wanted = (
        StepType.id == values["step_type_id"] if "step_type_id" in values else StepType.code == code
    )
    step_type = (await session.scalars(select(StepType).where(is_wanted))).one()
    defaults = {
        "step_type_id": step_type.id,
        "name": f"{step_type.name} {next(_numbers)}",
        "done_on": step_type.done_on,
        "position": next(_numbers),
    }
    step = SeriesStep(series_id=series.id, **{**defaults, **values})
    session.add(step)
    await session.flush()
    return step


async def make_attempt(
    session: AsyncSession, step: SeriesStep, subject: Synthesis | Sample | Piece, **values: Any
) -> Attempt:
    defaults: dict[str, Any] = {"done_on": step.done_on}
    match subject:
        case Synthesis():
            defaults["synthesis_id"] = subject.id
        case Sample():
            defaults["sample_id"] = subject.id
        case Piece():
            defaults["sample_id"] = subject.sample_id
            defaults["piece_id"] = subject.id
    attempt = Attempt(series_id=step.series_id, series_step_id=step.id, **{**defaults, **values})
    session.add(attempt)
    await session.flush()
    return attempt


async def make_file(
    session: AsyncSession,
    workspace: Workspace,
    uploaded_by: Account,
    content: bytes | None = None,
    **values: Any,
) -> File:
    """Only the row. Nothing is put into the file store."""
    number = next(_numbers)
    content = content or f"Invented content {number}".encode()
    defaults = {
        "name": f"invented-{number}.dat",
        "size_bytes": len(content),
        "sha256": sha256(content).digest(),
    }
    file = File(workspace_id=workspace.id, uploaded_by_id=uploaded_by.id, **{**defaults, **values})
    session.add(file)
    await session.flush()
    return file


async def make_measurement(
    session: AsyncSession, workspace: Workspace, attempt: Attempt, **values: Any
) -> Measurement:
    defaults = {
        "workspace_id": workspace.id,
        "series_id": attempt.series_id,
        "attempt_id": attempt.id,
    }
    measurement = Measurement(**{**defaults, **values})
    session.add(measurement)
    await session.flush()
    return measurement
