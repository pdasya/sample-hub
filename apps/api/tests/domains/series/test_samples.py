"""Creating samples from the grid of parameters. All values are invented."""

from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import event as sqlalchemy_event
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import (
    GroupAccess,
    Sample,
    SampleParameterValue,
    SampleTag,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.quantities import find_unit
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_member,
    make_parameter,
    make_sample,
    make_series,
    make_series_member,
    make_shared_workspace,
    make_synthesis,
)


async def sign_in(client: AsyncClient, account: Account) -> None:
    await client.post("/api/session", json={"email": account.email, "password": PASSWORD})


async def make_open_series(client: AsyncClient, session: AsyncSession) -> tuple[Account, Series]:
    """A series of a person who is signed in."""
    owner = await make_account_with_password(session)
    series = await make_series(
        session, await make_shared_workspace(session, {owner: Role.OWNER}), owner
    )
    await sign_in(client, owner)
    return owner, series


async def send(client: AsyncClient, series: Series, **values: Any) -> Response:
    body = {"label_pattern": "INV-###", "parameters": [], "version": series.version, **values}
    path = f"/api/workspaces/{series.workspace_id}/series/{series.id}/samples"
    return await client.post(path, json=body)


def grid(parameter: SeriesParameter, *values: str) -> dict[str, Any]:
    return {"parameter_id": str(parameter.id), "values": list(values)}


def labels(answer: Response) -> list[str]:
    assert answer.status_code == 201, answer.json()
    return [sample["label"] for sample in answer.json()]


def details(answer: Response) -> list[tuple[list[str | int], str]]:
    assert (answer.status_code, answer.json()["code"]) == (422, "validation_error")
    return [(detail["location"], detail["code"]) for detail in answer.json()["details"]]


async def count_samples(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(Sample)) or 0


async def test_20_compositions_at_5_temperatures_give_100_samples(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, series = await make_open_series(client, session)
    x = await make_parameter(session, series, name="x")
    celsius = await find_unit(session, "temperature", "°C")
    t_ann = await make_parameter(session, series, name="T_ann", unit_id=celsius.id)
    compositions = [f"0.{number:02}" for number in range(20)]
    temperatures = ["600", "625", "650", "675", "700"]

    created = await send(
        client,
        series,
        label_pattern="ABC-###",
        parameters=[grid(x, *compositions), grid(t_ann, *temperatures)],
    )

    assert labels(created) == [f"ABC-{number:03}" for number in range(1, 101)]
    assert [[value["value"] for value in sample["values"]] for sample in created.json()] == [
        [composition, temperature] for composition in compositions for temperature in temperatures
    ]
    # The rows say the same as the answer, and 0.10 keeps its decimal places.
    rows = (
        await session.execute(
            select(SampleParameterValue.value, SampleParameterValue.value_si)
            .join(Sample, Sample.id == SampleParameterValue.sample_id)
            .where(Sample.label == "ABC-051")
            .order_by(SampleParameterValue.value)
        )
    ).all()
    assert [str(row.value) for row in rows] == ["0.10", "600"]
    assert [row.value_si for row in rows] == pytest.approx([0.1, 873.15])
    assert await session.scalar(select(func.count()).select_from(SampleParameterValue)) == 200

    event = (await session.scalars(select(Event))).one()
    assert (event.actor_id, event.action) == (owner.id, "sample.created")
    assert [str(sample_id) for sample_id in event.sample_ids] == [
        sample["id"] for sample in created.json()
    ]
    assert len(event.changes) == 300
    first = created.json()[0]["id"]
    assert event.changes[0] == {
        "kind": "sample",
        "id": first,
        "old": None,
        "new": {
            "workspace_id": str(series.workspace_id),
            "series_id": str(series.id),
            "label": "ABC-001",
            "storage_place": None,
            "responsible_id": None,
        },
    }
    assert event.changes[100]["kind"] == "sample_parameter_value"
    assert event.changes[100]["new"] == {
        "sample_id": first,
        "parameter_id": str(x.id),
        "value": "0.00",
    }


async def test_if_ids_are_taken_nothing_is_created_and_the_answer_names_them(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, series = await make_open_series(client, session)
    x = await make_parameter(session, series)
    workspace = await session.get_one(Workspace, series.workspace_id)
    other_series = await make_series(session, workspace, owner)
    await make_sample(session, series, label="INV-002")
    await make_sample(session, other_series, label="inv-004")
    elsewhere = await make_shared_workspace(session, {owner: Role.OWNER})
    await make_sample(session, await make_series(session, elsewhere, owner), label="INV-001")

    refused = await send(client, series, parameters=[grid(x, "1", "2", "3", "4", "5")])

    assert (refused.status_code, refused.json()["code"]) == (409, "labels_taken")
    assert [detail["label"] for detail in refused.json()["details"]] == ["INV-002", "INV-004"]
    assert await count_samples(session) == 3
    assert (await session.scalars(select(Event))).all() == []


async def test_shared_fields_are_copied_from_a_sample_of_another_series(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, series = await make_open_series(client, session)
    workspace = await session.get_one(Workspace, series.workspace_id)
    colleague = await make_account(session)
    await make_member(session, workspace, colleague, Role.VIEWER)
    other_series = await make_series(session, workspace, owner)
    source = await make_sample(
        session,
        other_series,
        storage_place="Invented box 1",
        responsible_id=colleague.id,
        composition="Bi2Te3",
        drop_reason="Invented reason",
        synthesis_id=(await make_synthesis(session, other_series)).id,
    )
    session.add_all(SampleTag(sample_id=source.id, name=name) for name in ("invented", "trial"))
    await session.flush()
    x = await make_parameter(session, series)

    created = await send(
        client, series, parameters=[grid(x, "1", "2")], copy_from_sample_id=str(source.id)
    )

    assert labels(created) == ["INV-001", "INV-002"]
    samples = (await session.scalars(select(Sample).where(Sample.series_id == series.id))).all()
    for sample in samples:
        assert (sample.storage_place, sample.responsible_id) == ("Invented box 1", colleague.id)
        assert (sample.composition, sample.drop_reason, sample.synthesis_id) == (None, None, None)
        tags = await session.scalars(select(SampleTag.name).where(SampleTag.sample_id == sample.id))
        assert sorted(tags) == ["invented", "trial"]
    event = (await session.scalars(select(Event))).one()
    assert event.changes[0]["new"]["storage_place"] == "Invented box 1"
    recorded = [change["new"]["name"] for change in event.changes if change["kind"] == "sample_tag"]
    assert recorded == ["invented", "trial"] * 2


async def test_a_person_in_charge_who_left_is_not_copied(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)
    gone = await make_account(session)
    source = await make_sample(
        session, series, responsible_id=gone.id, storage_place="Invented box 1"
    )

    created = await send(client, series, copy_from_sample_id=str(source.id))

    sample = (await session.scalars(select(Sample).where(Sample.label == labels(created)[0]))).one()
    assert (sample.storage_place, sample.responsible_id) == ("Invented box 1", None)


async def test_a_sample_that_the_person_may_not_see_cannot_be_copied(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, series = await make_open_series(client, session)
    workspace = await session.get_one(Workspace, series.workspace_id)
    colleague = await make_account(session)
    await make_member(session, workspace, colleague, Role.EDITOR)
    closed = await make_series(session, workspace, colleague, group_access=GroupAccess.NONE)
    elsewhere = await make_shared_workspace(session, {owner: Role.OWNER})
    sources = [
        (await make_sample(session, closed)).id,
        (await make_sample(session, await make_series(session, elsewhere, owner))).id,
        uuid4(),
    ]

    for source in sources:
        refused = await send(client, series, copy_from_sample_id=str(source))
        assert details(refused) == [(["body", "copy_from_sample_id"], "unknown_sample")]


async def test_combinations_that_are_left_out_take_no_number(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)
    first = await make_parameter(session, series)
    second = await make_parameter(session, series)

    created = await send(
        client,
        series,
        parameters=[grid(first, "1", "2"), grid(second, "10", "20")],
        left_out=[[0, 1], [0, 1]],
    )

    assert labels(created) == ["INV-001", "INV-002", "INV-003"]
    assert [[value["value"] for value in sample["values"]] for sample in created.json()] == [
        ["1", "10"],
        ["2", "10"],
        ["2", "20"],
    ]


async def test_numbers_can_go_on_and_stand_inside_the_id(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)
    x = await make_parameter(session, series)

    created = await send(
        client, series, label_pattern=" INV##-B ", first_number=99, parameters=[grid(x, "1", "2")]
    )

    assert labels(created) == ["INV99-B", "INV100-B"]


async def test_a_combination_can_repeat_in_another_request(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)
    x = await make_parameter(session, series)
    await make_sample(session, series, {x: Decimal("0.1")})

    assert labels(await send(client, series, parameters=[grid(x, "0.1")])) == ["INV-001"]


async def test_a_parameter_that_is_not_named_stays_unknown(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)
    x = await make_parameter(session, series)
    await make_parameter(session, series)

    created = await send(client, series, parameters=[grid(x, "1.5e3")])

    assert created.json()[0]["values"] == [{"parameter_id": str(x.id), "value": "1500"}]
    event = (await session.scalars(select(Event))).one()
    assert event.changes[1]["new"]["value"] == "1500"


async def test_the_number_of_statements_does_not_grow_with_the_samples(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)
    x = await make_parameter(session, series)
    source = await make_sample(session, series)
    session.add(SampleTag(sample_id=source.id, name="invented"))
    await session.flush()
    connection = (await session.connection()).sync_connection
    statements: list[str] = []

    def count(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(statement)

    async def count_for(pattern: str, size: int) -> int:
        statements.clear()
        values = [str(number) for number in range(size)]
        created = await send(
            client,
            series,
            label_pattern=pattern,
            parameters=[grid(x, *values)],
            copy_from_sample_id=str(source.id),
        )
        assert len(labels(created)) == size
        return len(statements)

    sqlalchemy_event.listen(connection, "before_cursor_execute", count)
    try:
        assert await count_for("A-#", 2) == await count_for("B-#", 20)
    finally:
        sqlalchemy_event.remove(connection, "before_cursor_execute", count)


async def test_a_refused_character_is_found_in_the_typed_text(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)

    # é as two characters, which are one in the stored form.
    refused = await send(client, series, label_pattern="e\u0301\u2011#")

    assert refused.json()["details"][0]["position"] == 2


async def test_parameters_and_values_that_do_not_fit_are_named(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, series = await make_open_series(client, session)
    workspace = await session.get_one(Workspace, series.workspace_id)
    x = await make_parameter(session, series)
    foreign = await make_parameter(session, await make_series(session, workspace, owner))

    unknown = await send(client, series, parameters=[grid(x, "1"), grid(foreign, "1")])
    extreme = await send(client, series, parameters=[grid(x, "1", "1e400", "1e-400")])

    assert details(unknown) == [
        (["body", "parameters", 1, "parameter_id"], "unknown_parameter"),
    ]
    assert details(extreme) == [
        (["body", "parameters", 0, "values", 1], "value_out_of_range"),
        (["body", "parameters", 0, "values", 2], "value_out_of_range"),
    ]
    assert await count_samples(session) == 0


ID = "00000000-0000-7000-8000-000000000001"
OTHER_ID = "00000000-0000-7000-8000-000000000002"


def wide(parameter_id: str, count: int) -> dict[str, Any]:
    return {"parameter_id": parameter_id, "values": [str(number) for number in range(count)]}


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ({"label_pattern": "INV"}, "label_number"),
        ({"label_pattern": "INV-#-#"}, "label_number"),
        ({"label_pattern": "INV\u2011#"}, "label_character"),
        ({"label_pattern": "INV\n#"}, "value_error"),
        ({"label_pattern": "I" * 90 + "#"}, "string_too_long"),
        # Each becomes two characters in the stored form.
        ({"label_pattern": "\u0958" * 60 + "#"}, "string_too_long"),
        ({"first_number": -1}, "greater_than_equal"),
        ({"parameters": [wide(ID, 0)]}, "too_short"),
        ({"parameters": [{"parameter_id": ID, "values": [0.1]}]}, "string_type"),
        ({"parameters": [{"parameter_id": ID, "values": ["0,1"]}]}, "string_pattern_mismatch"),
        ({"parameters": [{"parameter_id": ID, "values": ["NaN"]}]}, "string_pattern_mismatch"),
        ({"parameters": [{"parameter_id": ID, "values": ["0.1", "0.10"]}]}, "repeated_value"),
        ({"parameters": [wide(ID, 1), wide(ID, 1)]}, "repeated_parameter"),
        ({"parameters": [wide(ID, 1001)]}, "too_long"),
        ({"parameters": [wide(ID, 7), wide(OTHER_ID, 143)]}, "too_many_samples"),
        ({"parameters": [wide(ID, 2)], "left_out": [[2]]}, "unknown_combination"),
        ({"parameters": [wide(ID, 2)], "left_out": [[-1]]}, "unknown_combination"),
        ({"parameters": [wide(ID, 2)], "left_out": [[0, 0]]}, "unknown_combination"),
        ({"parameters": [wide(ID, 2)], "left_out": [[0], [1]]}, "no_samples"),
        ({"unknown": 1}, "extra_forbidden"),
    ],
)
async def test_a_wrong_request_is_refused(
    client: AsyncClient, session: AsyncSession, values: dict[str, Any], problem: str
) -> None:
    _, series = await make_open_series(client, session)

    refused = await send(client, series, **values)

    assert [code for _, code in details(refused)] == [problem]


async def test_a_series_that_changed_meanwhile_gets_no_samples(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series = await make_open_series(client, session)

    refused = await send(client, series, version=series.version + 1)

    assert (refused.status_code, refused.json()["code"]) == (409, "edit_conflict")
    assert await count_samples(session) == 0


async def test_only_who_may_change_the_series_creates_samples(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner = await make_account(session)
    person = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, person: Role.EDITOR})
    visible = await make_series(session, workspace, owner)
    closed = await make_series(session, workspace, owner, group_access=GroupAccess.NONE)
    shared = await make_series(session, workspace, owner)
    await make_series_member(session, shared, person, Role.EDITOR)

    assert (await send(client, shared)).status_code == 401
    await sign_in(client, person)
    assert (await send(client, visible)).status_code == 403
    assert (await send(client, closed)).status_code == 404
    assert await count_samples(session) == 0
    assert labels(await send(client, shared)) == ["INV-001"]
