"""The rules of files and measurements that the database keeps. All samples are invented."""

from typing import Any

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.attempts import Attempt
from sample_hub_api.shared.db.files import File, Measurement, MeasurementFile
from sample_hub_api.shared.db.samples import Sample, Series
from sample_hub_api.shared.db.steps import SeriesStep
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    make_account,
    make_attempt,
    make_file,
    make_measurement,
    make_personal_workspace,
    make_piece,
    make_sample,
    make_series,
    make_shared_workspace,
    make_step,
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


@pytest.fixture
async def sample(session: AsyncSession, series: Series) -> Sample:
    return await make_sample(session, series)


@pytest.fixture
async def step(session: AsyncSession, series: Series) -> SeriesStep:
    return await make_step(session, series, "seebeck_resistivity")


@pytest.fixture
async def attempt(session: AsyncSession, step: SeriesStep, sample: Sample) -> Attempt:
    return await make_attempt(session, step, await make_piece(session, sample))


async def link(session: AsyncSession, measurement: Measurement, file: File, **values: Any) -> None:
    defaults = {
        "workspace_id": measurement.workspace_id,
        "measurement_id": measurement.id,
        "file_id": file.id,
    }
    session.add(MeasurementFile(**{**defaults, **values}))
    await session.flush()


async def test_one_file_belongs_to_measurements_of_two_crystals(
    session: AsyncSession, workspace: Workspace, owner: Account, sample: Sample, step: SeriesStep
) -> None:
    file = await make_file(session, workspace, owner)
    crystals = [await make_piece(session, sample) for _ in range(2)]
    for crystal in crystals:
        attempt = await make_attempt(session, step, crystal)
        await link(session, await make_measurement(session, workspace, attempt), file)

    assert await session.scalar(select(func.count(File.id))) == 1
    seen = (
        select(Attempt.piece_id)
        .join(Measurement, Measurement.attempt_id == Attempt.id)
        .join(MeasurementFile, MeasurementFile.measurement_id == Measurement.id)
        .where(MeasurementFile.file_id == file.id)
        .order_by(Attempt.id)
    )
    assert list(await session.scalars(seen)) == [crystal.id for crystal in crystals]

    # Taken from one crystal, the file stays with the other.
    await session.execute(
        text(
            "DELETE FROM measurement_files USING measurements, attempts"
            " WHERE measurements.id = measurement_id AND attempts.id = attempt_id"
            " AND piece_id = :piece_id"
        ),
        {"piece_id": crystals[0].id},
    )
    assert list(await session.scalars(seen)) == [crystals[1].id]


async def test_measurement_exists_before_its_files(
    session: AsyncSession, workspace: Workspace, owner: Account, attempt: Attempt
) -> None:
    measurement = await make_measurement(session, workspace, attempt)
    files = select(func.count(MeasurementFile.id))
    assert await session.scalar(files) == 0

    for _ in range(2):
        await link(session, measurement, await make_file(session, workspace, owner))

    assert await session.scalar(files) == 2


async def test_measurements_of_one_attempt_differ_in_their_name(
    session: AsyncSession, workspace: Workspace, attempt: Attempt
) -> None:
    for name in (None, "Diffusivity", "Heat capacity"):
        await make_measurement(session, workspace, attempt, name=name)

    for name in (None, "diffusivity"):
        with pytest.raises(IntegrityError, match="measurements_name_key"):
            async with session.begin_nested():
                await make_measurement(session, workspace, attempt, name=name)


async def test_same_content_is_one_file_in_a_workspace(
    session: AsyncSession, workspace: Workspace, owner: Account
) -> None:
    another_workspace = await make_shared_workspace(session, {})
    for target in (workspace, another_workspace):
        await make_file(session, target, owner, b"Invented content")

    with pytest.raises(IntegrityError, match="files_workspace_id_sha256_key"):
        await make_file(session, workspace, owner, b"Invented content", name="another-name.dat")


async def test_file_stays_within_its_workspace(
    session: AsyncSession, workspace: Workspace, owner: Account, attempt: Attempt
) -> None:
    another_workspace = await make_shared_workspace(session, {})
    measurement = await make_measurement(session, workspace, attempt)
    file = await make_file(session, another_workspace, owner)

    with pytest.raises(IntegrityError, match="measurement_files_file_id_workspace_id_fkey"):
        async with session.begin_nested():
            await link(session, measurement, file)
    # Naming the workspace of the file instead of the one of the measurement does not help.
    with pytest.raises(IntegrityError, match="measurement_files_measurement_id_workspace_id_fkey"):
        async with session.begin_nested():
            await link(session, measurement, file, workspace_id=another_workspace.id)
    with pytest.raises(IntegrityError, match="measurements_series_id_workspace_id_fkey"):
        await make_measurement(session, another_workspace, attempt, name="Invented")


async def test_measurement_names_the_series_of_its_attempt(
    session: AsyncSession, workspace: Workspace, owner: Account, attempt: Attempt
) -> None:
    another_series = await make_series(session, workspace, owner)

    with pytest.raises(IntegrityError, match="measurements_attempt_id_series_id_fkey"):
        await make_measurement(session, workspace, attempt, series_id=another_series.id)


async def test_file_is_linked_to_a_measurement_once(
    session: AsyncSession, workspace: Workspace, owner: Account, attempt: Attempt
) -> None:
    measurement = await make_measurement(session, workspace, attempt)
    file = await make_file(session, workspace, owner)
    await link(session, measurement, file)

    with pytest.raises(IntegrityError, match="measurement_files_measurement_id_file_id_key"):
        await link(session, measurement, file)


@pytest.mark.parametrize("name", [" Invented µ (1).dat ", "a" * 255])
async def test_file_keeps_its_name(
    session: AsyncSession, workspace: Workspace, owner: Account, name: str
) -> None:
    file = await make_file(session, workspace, owner, name=name)

    assert await session.scalar(select(File.name).where(File.id == file.id)) == name


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"name": ""}, "name"),
        ({"name": "  "}, "name"),
        ({"name": "a" * 256}, "name"),
        ({"name": "folder/invented.dat"}, "name"),
        ({"name": ".."}, "name"),
        ({"name": "invented\n.dat"}, "name"),
        ({"size_bytes": 0}, "size_bytes"),
        ({"sha256": b"too short"}, "sha256"),
    ],
)
async def test_database_refuses_a_wrong_file(
    session: AsyncSession,
    workspace: Workspace,
    owner: Account,
    values: dict[str, Any],
    constraint: str,
) -> None:
    with pytest.raises(IntegrityError, match=f"files_{constraint}_check"):
        await make_file(session, workspace, owner, **values)


@pytest.mark.parametrize("name", ["", " Invented", "a" * 201])
async def test_database_refuses_a_wrong_name_of_a_measurement(
    session: AsyncSession, workspace: Workspace, attempt: Attempt, name: str
) -> None:
    with pytest.raises(IntegrityError, match="measurements_name_check"):
        await make_measurement(session, workspace, attempt, name=name)


async def test_api_can_rename_a_measurement(
    session: AsyncSession, workspace: Workspace, attempt: Attempt
) -> None:
    measurement = await make_measurement(session, workspace, attempt)

    measurement.name = "Heat capacity"
    await session.flush()

    assert await session.scalar(select(Measurement.name)) == "Heat capacity"


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE files SET name = name",
        "UPDATE files SET sha256 = sha256",
        "DELETE FROM files",
        "INSERT INTO files (created_at) VALUES (now())",
        "UPDATE measurements SET attempt_id = attempt_id",
        "DELETE FROM measurements",
        "UPDATE measurement_files SET file_id = file_id",
    ],
)
async def test_api_cannot_change_an_original_file_or_move_a_measurement(
    session: AsyncSession, statement: str
) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))
