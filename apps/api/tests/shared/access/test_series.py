from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.access.series import open_series_ids
from sample_hub_api.shared.db.samples import GroupAccess, Series
from tests.factories import (
    make_account,
    make_personal_workspace,
    make_series,
    make_series_member,
    make_shared_workspace,
)


async def test_filter_finds_the_open_series_of_all_workspaces(session: AsyncSession) -> None:
    person, other = await make_account(session), await make_account(session)
    common = await make_shared_workspace(session, {other: Role.OWNER, person: Role.VIEWER})
    foreign = await make_shared_workspace(session, {other: Role.OWNER})
    own = await make_series(session, await make_personal_workspace(session, person), person)
    seen = await make_series(session, common, other)
    given = await make_series(session, common, other, group_access=GroupAccess.NONE)
    await make_series_member(session, given, person, Role.VIEWER)
    await make_series(session, common, other, group_access=GroupAccess.NONE)
    await make_series(session, foreign, other)
    # Owning a series opens nothing to someone who does not belong to its workspace.
    await make_series(session, foreign, person)
    await make_series(session, await make_personal_workspace(session, other), other)

    query = select(Series.id).where(Series.id.in_(open_series_ids(person.id)))
    found = await session.scalars(query)

    assert set(found) == {own.id, seen.id, given.id}
