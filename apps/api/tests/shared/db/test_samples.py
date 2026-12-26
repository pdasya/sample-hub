"""The rules of series and samples that the database keeps. All samples and values are invented."""

from decimal import Decimal

import pytest
from sqlalchemy import Text, cast, func, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    SampleTag,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    make_account,
    make_parameter,
    make_personal_workspace,
    make_sample,
    make_series,
    make_shared_workspace,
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

    value = await session.scalar(select(cast(SampleParameterValue.value, Text)))
    assert value == "0.10"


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


@pytest.mark.parametrize("wrong", ["", " invented", "invented\nline", "a" * 201])
@pytest.mark.parametrize(
    ("table", "column"),
    [
        (Series, "name"),
        (Series, "formula"),
        (SeriesParameter, "name"),
        (SeriesParameter, "unit"),
        (Sample, "label"),
        (Sample, "composition"),
        (Sample, "storage_place"),
        (SampleTag, "name"),
    ],
)
async def test_database_refuses_a_wrong_text(
    session: AsyncSession,
    workspace: Workspace,
    owner: Account,
    series: Series,
    table: type[Series | SeriesParameter | Sample | SampleTag],
    column: str,
    wrong: str,
) -> None:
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
        "DELETE FROM samples",
        "UPDATE samples SET workspace_id = workspace_id",
        "UPDATE samples SET series_id = series_id",
        "UPDATE series_parameters SET unit = 'K'",
        "UPDATE sample_parameter_values SET parameter_id = parameter_id",
    ],
)
async def test_api_cannot_delete_samples_or_change_what_values_mean(
    session: AsyncSession, statement: str
) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))
