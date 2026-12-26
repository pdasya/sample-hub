"""The rules of syntheses and pieces that the database keeps. All samples are invented."""

from collections.abc import Awaitable, Callable
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.pieces import Piece, PieceKind
from sample_hub_api.shared.db.samples import Sample, Series, Synthesis
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.events import Change, record_event
from tests.factories import (
    make_account,
    make_personal_workspace,
    make_piece,
    make_sample,
    make_series,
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


@pytest.fixture
async def another_series(session: AsyncSession, workspace: Workspace, owner: Account) -> Series:
    return await make_series(session, workspace, owner)


@pytest.fixture
async def sample(session: AsyncSession, series: Series) -> Sample:
    return await make_sample(session, series)


async def test_five_samples_share_one_synthesis(session: AsyncSession, series: Series) -> None:
    synthesis = await make_synthesis(session, series)
    for _ in range(5):
        await make_sample(session, series, synthesis_id=synthesis.id)

    shared = select(func.count()).where(Sample.synthesis_id == synthesis.id)
    assert await session.scalar(shared) == 5


async def test_sample_has_no_synthesis_of_another_series(
    session: AsyncSession, series: Series, another_series: Series
) -> None:
    synthesis = await make_synthesis(session, another_series)

    with pytest.raises(IntegrityError, match="samples_synthesis_id_series_id_fkey"):
        await make_sample(session, series, synthesis_id=synthesis.id)


async def test_crystal_moves_to_another_sample_with_its_history(
    session: AsyncSession, owner: Account, series: Series, sample: Sample
) -> None:
    new_sample = await make_sample(session, series)
    crystal = await make_piece(session, sample)
    crystal_id, label = crystal.id, crystal.label
    record_event(
        session,
        actor_id=owner.id,
        action="piece.created",
        changes=[Change(kind="piece", id=crystal.id, old=None, new={"sample_id": sample.id})],
        sample_ids=[sample.id],
    )
    await session.flush()

    crystal.sample_id = new_sample.id
    record_event(
        session,
        actor_id=owner.id,
        action="piece.moved",
        changes=[
            Change(
                kind="piece",
                id=crystal.id,
                old={"sample_id": sample.id},
                new={"sample_id": new_sample.id},
            )
        ],
        sample_ids=[sample.id, new_sample.id],
    )
    await session.commit()

    moved = (await session.scalars(select(Piece).where(Piece.sample_id == new_sample.id))).one()
    assert (moved.id, moved.label, moved.version) == (crystal_id, label, 2)
    history = select(Event.action).order_by(Event.id)
    of_crystal = history.where(Event.changes.contains([{"kind": "piece", "id": str(crystal_id)}]))
    assert (await session.scalars(of_crystal)).all() == ["piece.created", "piece.moved"]
    of_new_sample = history.where(Event.sample_ids.contains([new_sample.id]))
    assert (await session.scalars(of_new_sample)).all() == ["piece.moved"]


async def test_piece_does_not_move_to_another_series(
    session: AsyncSession, another_series: Series, sample: Sample
) -> None:
    crystal = await make_piece(session, sample)

    crystal.sample_id = (await make_sample(session, another_series)).id
    with pytest.raises(IntegrityError, match="pieces_sample_id_series_id_fkey"):
        await session.flush()


@pytest.mark.parametrize("kind", [PieceKind.BAR, PieceKind.DISC])
async def test_bar_and_disc_state_their_pellet(
    session: AsyncSession, sample: Sample, kind: PieceKind
) -> None:
    pellet = await make_piece(session, sample, kind=PieceKind.PELLET)
    piece = await make_piece(session, sample, kind=kind, cut_from_id=pellet.id)

    source = select(Piece.cut_from_id).where(Piece.id == piece.id)
    assert await session.scalar(source) == pellet.id

    with pytest.raises(IntegrityError, match="pieces_cut_from_check"):
        await make_piece(session, sample, kind=kind)


@pytest.mark.parametrize("kind", [PieceKind.CRYSTAL, PieceKind.POWDER, PieceKind.PELLET])
async def test_other_kinds_are_not_cut_from_a_pellet(
    session: AsyncSession, sample: Sample, kind: PieceKind
) -> None:
    pellet = await make_piece(session, sample, kind=PieceKind.PELLET)

    with pytest.raises(IntegrityError, match="pieces_cut_from_check"):
        await make_piece(session, sample, kind=kind, cut_from_id=pellet.id)


@pytest.mark.parametrize("kind", [PieceKind.CRYSTAL, PieceKind.POWDER])
async def test_bar_is_cut_only_from_a_pellet(
    session: AsyncSession, sample: Sample, kind: PieceKind
) -> None:
    source = await make_piece(session, sample, kind=kind)

    with pytest.raises(IntegrityError, match="pieces_cut_from_id_series_id_cut_from_kind_fkey"):
        await make_piece(session, sample, kind=PieceKind.BAR, cut_from_id=source.id)


async def test_bar_is_not_cut_from_a_pellet_of_another_series(
    session: AsyncSession, another_series: Series, sample: Sample
) -> None:
    elsewhere = await make_sample(session, another_series)
    pellet = await make_piece(session, elsewhere, kind=PieceKind.PELLET)

    with pytest.raises(IntegrityError, match="pieces_cut_from_id_series_id_cut_from_kind_fkey"):
        await make_piece(session, sample, kind=PieceKind.BAR, cut_from_id=pellet.id)


async def test_pellet_with_a_bar_stays_a_pellet(session: AsyncSession, sample: Sample) -> None:
    pellet = await make_piece(session, sample, kind=PieceKind.PELLET)
    await make_piece(session, sample, kind=PieceKind.BAR, cut_from_id=pellet.id)

    pellet.kind = PieceKind.CRYSTAL
    with pytest.raises(IntegrityError, match="pieces_cut_from_id_series_id_cut_from_kind_fkey"):
        await session.flush()


async def test_bar_can_move_without_its_pellet(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    pellet = await make_piece(session, sample, kind=PieceKind.PELLET)
    bar = await make_piece(session, sample, kind=PieceKind.BAR, cut_from_id=pellet.id)

    bar.sample_id = (await make_sample(session, series)).id
    await session.flush()


async def test_kind_is_one_of_the_list(session: AsyncSession, sample: Sample) -> None:
    with pytest.raises(IntegrityError, match="pieces_kind_check"):
        await make_piece(session, sample, kind="ingot")


type MakeLabelled = Callable[[AsyncSession, Series, str], Awaitable[object]]


async def _synthesis(session: AsyncSession, series: Series, label: str) -> None:
    await make_synthesis(session, series, label=label)


async def _piece(session: AsyncSession, series: Series, label: str) -> None:
    await make_piece(session, await make_sample(session, series), label=label)


LABELLED = [("syntheses", _synthesis), ("pieces", _piece)]


@pytest.mark.parametrize(("table", "make"), LABELLED)
async def test_label_is_unique_in_a_workspace(
    session: AsyncSession,
    owner: Account,
    series: Series,
    another_series: Series,
    table: str,
    make: MakeLabelled,
) -> None:
    await make(session, series, "INVENTED-01")
    await make(
        session,
        await make_series(session, await make_shared_workspace(session, {}), owner),
        "INVENTED-01",
    )

    with pytest.raises(IntegrityError, match=f"{table}_label_key"):
        await make(session, another_series, "invented-01")


@pytest.mark.parametrize(("table", "make"), LABELLED)
@pytest.mark.parametrize(
    ("label", "constraint"),
    [
        ("", "label_check"),
        ("a" * 101, "label_check"),
        ("INVENTED\u201101", "label_characters_check"),
    ],
)
async def test_database_refuses_a_wrong_label(
    session: AsyncSession,
    series: Series,
    table: str,
    make: MakeLabelled,
    label: str,
    constraint: str,
) -> None:
    with pytest.raises(IntegrityError, match=f"{table}_{constraint}"):
        await make(session, series, label)


async def test_syntheses_and_pieces_are_in_the_workspace_of_their_series(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    for make in (
        lambda: make_synthesis(session, series, workspace_id=uuid4()),
        lambda: make_piece(session, sample, workspace_id=uuid4()),
    ):
        with pytest.raises(IntegrityError, match="series_id_workspace_id_fkey"):
            async with session.begin_nested():
                await make()


@pytest.mark.parametrize("changed", ["synthesis", "piece"])
async def test_outdated_version_is_refused(
    session: AsyncSession, series: Series, sample: Sample, changed: str
) -> None:
    row: Synthesis | Piece
    if changed == "synthesis":
        row = await make_synthesis(session, series)
    else:
        row = await make_piece(session, sample)
    table = row.__tablename__
    await session.execute(text(f"UPDATE {table} SET version = version + 1"))

    row.label = "INVENTED-01"
    with pytest.raises(StaleDataError):
        await session.flush()


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM syntheses",
        "UPDATE syntheses SET workspace_id = workspace_id",
        "UPDATE syntheses SET series_id = series_id",
        "DELETE FROM pieces",
        "UPDATE pieces SET workspace_id = workspace_id",
        "UPDATE pieces SET series_id = series_id",
    ],
)
async def test_api_cannot_delete_syntheses_or_pieces_or_change_their_series(
    session: AsyncSession, statement: str
) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))


async def test_api_can_edit_syntheses_and_pieces(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    synthesis = await make_synthesis(session, series)
    pellet = await make_piece(session, sample, kind=PieceKind.PELLET)
    piece = await make_piece(session, sample)

    synthesis.label = "INVENTED-SYN"
    sample.synthesis_id = synthesis.id
    piece.label, piece.kind, piece.cut_from_id = "INVENTED-B1", PieceKind.BAR, pellet.id
    await session.flush()

    assert (synthesis.version, sample.version, piece.version) == (2, 2, 2)
