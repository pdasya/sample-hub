"""The rules of series and samples that the database keeps. All samples and values are invented."""

from collections.abc import AsyncIterator
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import URL, Text, cast, func, select, text
from sqlalchemy.exc import DataError, IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.base import Base
from sample_hub_api.shared.db.pieces import PieceKind
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    SampleTag,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.quantities import find_unit
from tests.factories import (
    make_account,
    make_parameter,
    make_personal_workspace,
    make_piece,
    make_sample,
    make_series,
    make_series_member,
    make_shared_workspace,
    make_synthesis,
)


@pytest.fixture
async def owner(session: AsyncSession) -> Account:
    return await make_account(session)


@pytest.fixture
async def workspace(session: AsyncSession, owner: Account) -> Workspace:
    return await make_personal_workspace(session, owner)


@pytest.fixture
async def series(session: AsyncSession, workspace: Workspace, owner: Account) -> Series:
    return await make_series(session, workspace, owner)


async def test_group_access_is_one_of_three(
    session: AsyncSession, workspace: Workspace, owner: Account
) -> None:
    with pytest.raises(IntegrityError, match="series_group_access_check"):
        await make_series(session, workspace, owner, group_access="all")


async def test_a_role_in_a_series_is_for_members_of_its_workspace(session: AsyncSession) -> None:
    owner, member, stranger = [await make_account(session) for _ in range(3)]
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, member: Role.VIEWER})
    series = await make_series(session, workspace, owner)
    await make_series_member(session, series, member, Role.EDITOR)

    for account, role, constraint in (
        (stranger, Role.EDITOR, "series_members_workspace_id_account_id_fkey"),
        (owner, Role.OWNER, "series_members_role_check"),
        (member, Role.VIEWER, "series_members_series_id_account_id_key"),
    ):
        with pytest.raises(IntegrityError, match=constraint):
            async with session.begin_nested():
                await make_series_member(session, series, account, role)
    # While the role is there, the member cannot be removed from the workspace.
    with pytest.raises(IntegrityError, match="series_members_workspace_id_account_id_fkey"):
        await session.execute(
            text("DELETE FROM workspace_members WHERE account_id = :id"), {"id": member.id}
        )


async def test_sample_needs_a_series(session: AsyncSession, workspace: Workspace) -> None:
    with pytest.raises(IntegrityError, match='null value in column "series_id"'):
        await session.execute(
            text("INSERT INTO samples (workspace_id, label) VALUES (:id, 'INVENTED-01')"),
            {"id": workspace.id},
        )


async def test_sample_is_in_the_workspace_of_its_series(
    session: AsyncSession, series: Series
) -> None:
    other = await make_shared_workspace(session, {})

    with pytest.raises(IntegrityError, match="samples_series_id_workspace_id_fkey"):
        await make_sample(session, series, workspace_id=other.id)


@pytest.mark.parametrize("label", ["INVENTED-01", "invented-01"])
async def test_label_is_unique_in_a_workspace(
    session: AsyncSession, workspace: Workspace, owner: Account, series: Series, label: str
) -> None:
    await make_sample(session, series, label="INVENTED-01")
    another_series = await make_series(session, workspace, owner)

    with pytest.raises(IntegrityError, match="samples_label_key"):
        await make_sample(session, another_series, label=label)


@pytest.mark.parametrize(
    "label",
    [
        "INVENTED-01\u00a0",
        "INVENTED-01\u200b",
        "\ufeffINVENTED-01",
        "INVENTED\u201101",
        "INVENTED\u221201",
        "INVENTED\u202801",
        "INVENTE\u0301-01",
    ],
)
async def test_label_has_no_characters_that_hide_a_difference(
    session: AsyncSession, series: Series, label: str
) -> None:
    with pytest.raises(IntegrityError, match="samples_label_characters_check"):
        await make_sample(session, series, label=label)


async def test_label_can_have_letters_beyond_ascii(session: AsyncSession, series: Series) -> None:
    await make_sample(session, series, label="ERFUNDEN-ÄÉ-Ω 01")


async def test_another_workspace_can_have_the_same_label(
    session: AsyncSession, owner: Account, series: Series
) -> None:
    elsewhere = await make_series(session, await make_shared_workspace(session, {}), owner)

    for each in (series, elsewhere):
        await make_sample(session, each, label="INVENTED-01")


@pytest.mark.parametrize("number", [0, 1, 3])
async def test_series_has_any_number_of_parameters(
    session: AsyncSession, series: Series, number: int
) -> None:
    parameters = [await make_parameter(session, series) for _ in range(number)]
    sample = await make_sample(session, series, dict.fromkeys(parameters, Decimal(1)))

    values = select(func.count()).where(SampleParameterValue.sample_id == sample.id)
    assert await session.scalar(values) == number


async def test_parameter_name_is_unique_in_a_series(session: AsyncSession, series: Series) -> None:
    await make_parameter(session, series, name="x")

    with pytest.raises(IntegrityError, match="series_parameters_series_id_name_key"):
        await make_parameter(session, series, name="x")


async def test_sample_has_one_value_for_a_parameter(session: AsyncSession, series: Series) -> None:
    parameter = await make_parameter(session, series)
    sample = await make_sample(session, series, {parameter: Decimal(1)})
    session.add(
        SampleParameterValue(
            sample_id=sample.id, parameter_id=parameter.id, series_id=series.id, value=Decimal(2)
        )
    )

    with pytest.raises(IntegrityError, match="sample_parameter_values_sample_id_parameter_id_key"):
        await session.flush()


async def test_sample_has_no_value_for_a_parameter_of_another_series(
    session: AsyncSession, workspace: Workspace, owner: Account, series: Series
) -> None:
    parameter = await make_parameter(session, await make_series(session, workspace, owner))
    sample = await make_sample(session, series)

    for series_id, constraint in (
        (series.id, "parameter_id_series_id_fkey"),
        (parameter.series_id, "sample_id_series_id_fkey"),
    ):
        with pytest.raises(IntegrityError, match=constraint):
            async with session.begin_nested():
                session.add(
                    SampleParameterValue(
                        sample_id=sample.id,
                        parameter_id=parameter.id,
                        series_id=series_id,
                        value=Decimal(1),
                    )
                )


async def test_value_stays_as_entered(session: AsyncSession, series: Series) -> None:
    parameter = await make_parameter(session, series, name="x")
    await make_sample(session, series, {parameter: Decimal("0.10")})

    as_text = select(cast(SampleParameterValue.value, Text))
    assert await session.scalar(as_text) == "0.10"

    value = (await session.scalars(select(SampleParameterValue))).one()
    value.value = Decimal("0.100")
    await session.flush()
    assert await session.scalar(as_text) == "0.100"


async def test_value_in_si_follows_the_value(session: AsyncSession, series: Series) -> None:
    celsius = await find_unit(session, "temperature", "°C")
    parameter = await make_parameter(session, series, unit_id=celsius.id)
    await make_sample(session, series, {parameter: Decimal("600.0")})
    value = (await session.scalars(select(SampleParameterValue))).one()
    assert value.value_si == 873.15

    value.value = Decimal("650.0")
    await session.flush()
    assert value.value_si == 923.15

    # Neither a statement that forgets the value in SI nor one that invents it gets through.
    await session.execute(text("UPDATE sample_parameter_values SET value = 0"))
    await session.refresh(value)
    assert value.value_si == 273.15

    # A temporary table of the same name does not replace the real units.
    await session.execute(text("CREATE TEMP TABLE units (id uuid, si_factor int, si_offset int)"))
    sample = await make_sample(session, series)
    invented = SampleParameterValue(
        sample_id=sample.id, parameter_id=parameter.id, series_id=series.id, value=Decimal(1)
    )
    invented.value_si = 1
    session.add(invented)
    await session.flush()
    await session.refresh(invented)
    assert invented.value_si == 274.15


@pytest.mark.parametrize("value", ["1e400", "1e-400"])
async def test_value_beyond_double_precision_is_refused(
    session: AsyncSession, series: Series, value: str
) -> None:
    parameter = await make_parameter(session, series)

    with pytest.raises(DataError, match="out of range"):
        await make_sample(session, series, {parameter: Decimal(value)})


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
async def test_value_is_a_finite_number(session: AsyncSession, series: Series, value: str) -> None:
    parameter = await make_parameter(session, series)

    with pytest.raises(IntegrityError, match="sample_parameter_values_value_check"):
        await make_sample(session, series, {parameter: Decimal(value)})


async def test_two_samples_can_have_the_same_values(session: AsyncSession, series: Series) -> None:
    parameter = await make_parameter(session, series)

    for _ in range(2):
        await make_sample(session, series, {parameter: Decimal(1)})


async def test_parameter_with_values_cannot_be_deleted(
    session: AsyncSession, series: Series
) -> None:
    parameter = await make_parameter(session, series)
    await make_sample(session, series, {parameter: Decimal(1)})

    await session.delete(parameter)
    with pytest.raises(IntegrityError, match="sample_parameter_values_parameter_id_series_id_fkey"):
        await session.flush()


@pytest.mark.parametrize("reason", ["", " \n", "a" * 2001])
async def test_dropping_a_sample_needs_a_reason_with_text(
    session: AsyncSession, series: Series, reason: str
) -> None:
    sample = await make_sample(session, series, drop_reason="Invented:\nthe ampoule broke")
    assert sample.drop_reason is not None

    with pytest.raises(IntegrityError, match="samples_drop_reason_check"):
        await make_sample(session, series, drop_reason=reason)


async def test_sample_has_a_storage_place_a_person_in_charge_and_tags(
    session: AsyncSession, owner: Account, series: Series
) -> None:
    sample = await make_sample(
        session, series, storage_place="Invented box 1, A3", responsible_id=owner.id
    )
    session.add_all(SampleTag(sample_id=sample.id, name=name) for name in ("first", "second"))
    await session.flush()

    with pytest.raises(IntegrityError, match="sample_tags_name_key"):
        async with session.begin_nested():
            session.add(SampleTag(sample_id=sample.id, name="First"))


@pytest.mark.parametrize("role", ["owner", "responsible"])
async def test_account_with_samples_cannot_be_deleted(
    session: AsyncSession, workspace: Workspace, owner: Account, role: str
) -> None:
    person = await make_account(session)
    series = await make_series(session, workspace, person if role == "owner" else owner)
    if role == "responsible":
        await make_sample(session, series, responsible_id=person.id)

    await session.delete(person)
    with pytest.raises(IntegrityError, match=f"{role}_id_fkey"):
        await session.flush()


@pytest.mark.parametrize("wrong", ["", " invented", "invented\nline", None])
@pytest.mark.parametrize(
    ("table", "column", "max_length"),
    [
        (Series, "name", 200),
        (Series, "formula", 200),
        (SeriesParameter, "name", 200),
        (Sample, "label", 100),
        (Sample, "composition", 200),
        (Sample, "storage_place", 200),
        (SampleTag, "name", 200),
    ],
)
async def test_database_refuses_a_wrong_text(
    session: AsyncSession,
    workspace: Workspace,
    owner: Account,
    series: Series,
    table: type[Series | SeriesParameter | Sample | SampleTag],
    column: str,
    max_length: int,
    wrong: str | None,
) -> None:
    if wrong is None:
        wrong = "a" * (max_length + 1)
    with pytest.raises(IntegrityError, match=f"{table.__tablename__}_{column}_check"):
        if table is Series:
            await make_series(session, workspace, owner, **{column: wrong})
        elif table is SeriesParameter:
            await make_parameter(session, series, **{column: wrong})
        elif table is Sample:
            await make_sample(session, series, None, **{column: wrong})
        else:
            sample = await make_sample(session, series)
            session.add(SampleTag(sample_id=sample.id, name=wrong))
            await session.flush()


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM series",
        "UPDATE series SET workspace_id = workspace_id",
        "UPDATE series SET owner_id = owner_id",
        "DELETE FROM samples",
        "UPDATE samples SET workspace_id = workspace_id",
        "UPDATE samples SET series_id = series_id",
        "UPDATE series_parameters SET unit_id = unit_id",
        "UPDATE sample_parameter_values SET parameter_id = parameter_id",
    ],
)
async def test_api_cannot_delete_samples_or_change_what_values_mean(
    session: AsyncSession, statement: str
) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))


async def test_api_can_edit_a_series_and_its_samples(
    session: AsyncSession, owner: Account, series: Series
) -> None:
    parameter = await make_parameter(session, series)
    sample = await make_sample(session, series, {parameter: Decimal(1)})
    value = (await session.scalars(select(SampleParameterValue))).one()
    tag = SampleTag(sample_id=sample.id, name="invented")
    session.add(tag)
    await session.flush()

    series.name, series.formula = "Invented", "A1-xBx"
    parameter.name = "x"
    sample.label, sample.composition, sample.storage_place = "INVENTED-01", "A", "Invented box"
    sample.responsible_id = owner.id
    value.value = Decimal(2)
    await session.flush()
    assert (series.version, sample.version) == (2, 2)

    for row in (tag, value, parameter):
        await session.delete(row)
        await session.flush()


@pytest.fixture
async def owner_session(owner_url: URL) -> AsyncIterator[AsyncSession]:
    """With the rights of the migrations, because the API cannot delete a series or a sample."""
    engine = create_async_engine(owner_url, poolclass=NullPool)
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
    await engine.dispose()


async def test_deleting_takes_only_the_parts_of_a_sample_or_a_series(
    owner_session: AsyncSession,
) -> None:
    session = owner_session
    account = await make_account(session)
    workspace = await make_personal_workspace(session, account)
    series = await make_series(session, workspace, account)
    parameter = await make_parameter(session, series)
    sample = await make_sample(session, series, {parameter: Decimal(1)})
    session.add(SampleTag(sample_id=sample.id, name="invented"))
    await session.flush()

    for parent, constraint in (
        (workspace, "series_workspace_id_fkey"),
        (series, "samples_series_id_workspace_id_fkey"),
    ):
        with pytest.raises(IntegrityError, match=constraint):
            async with session.begin_nested():
                await session.delete(parent)

    await session.delete(sample)
    await session.flush()
    for part in (SampleParameterValue, SampleTag):
        assert await session.scalar(select(func.count()).select_from(part)) == 0
    assert await session.scalar(select(func.count()).select_from(SeriesParameter)) == 1

    await session.delete(series)
    await session.flush()
    assert await session.scalar(select(func.count()).select_from(SeriesParameter)) == 0


async def test_what_has_material_in_it_cannot_be_deleted(owner_session: AsyncSession) -> None:
    session = owner_session
    account = await make_account(session)
    series = await make_series(session, await make_personal_workspace(session, account), account)
    synthesis = await make_synthesis(session, series)
    sample = await make_sample(session, series, synthesis_id=synthesis.id)
    pellet = await make_piece(session, sample, kind=PieceKind.PELLET)
    await make_piece(session, sample, kind=PieceKind.BAR, cut_from_id=pellet.id)

    for parent, constraint in (
        (synthesis, "samples_synthesis_id_series_id_fkey"),
        (sample, "pieces_sample_id_series_id_fkey"),
        (pellet, "pieces_cut_from_id_series_id_cut_from_kind_fkey"),
    ):
        with pytest.raises(IntegrityError, match=constraint):
            async with session.begin_nested():
                await session.delete(parent)


@pytest.mark.parametrize(
    ("row", "constraint"),
    [
        (
            Series(workspace_id=uuid4(), owner_id=uuid4(), name="Invented"),
            "series_(workspace|owner)_id_fkey",
        ),
        (
            SeriesParameter(series_id=uuid4(), unit_id=uuid4(), name="x"),
            "series_parameters_(series|unit)_id_fkey",
        ),
        (SampleTag(sample_id=uuid4(), name="invented"), "sample_tags_sample_id_fkey"),
    ],
)
async def test_parts_need_their_parent(session: AsyncSession, row: Base, constraint: str) -> None:
    session.add(row)
    with pytest.raises(IntegrityError, match=constraint):
        await session.flush()
