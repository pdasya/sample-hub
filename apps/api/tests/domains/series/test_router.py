from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import event as sqlalchemy_event
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import (
    SampleParameterValue,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_parameter,
    make_personal_workspace,
    make_sample,
    make_series,
    make_shared_workspace,
    make_step,
)

# Invented, like all values here.
NEW_SERIES: dict[str, Any] = {
    "name": "Invented Series",
    "formula": "Bi2-xSbxTe3",
    "parameters": [
        {"name": "x", "quantity": "number", "unit": "1"},
        {"name": "T_ann", "quantity": "temperature", "unit": "°C"},
    ],
    "step_template_id": None,
}

NUMBER = {"quantity": "number", "unit": "1"}
KELVIN = {"quantity": "temperature", "unit": "K"}


async def sign_in(client: AsyncClient, account: Account) -> None:
    await client.post("/api/session", json={"email": account.email, "password": PASSWORD})


async def make_workspace_of(session: AsyncSession, role: Role) -> tuple[Account, Workspace]:
    """A person with this role in a shared workspace."""
    person = await make_account_with_password(session)
    members = {person: role}
    if role != Role.OWNER:
        members[await make_account(session)] = Role.OWNER
    return person, await make_shared_workspace(session, members)


def code(answer: Response) -> tuple[int, str]:
    return answer.status_code, answer.json()["code"]


async def only_event(session: AsyncSession) -> Event:
    return (await session.scalars(select(Event))).one()


async def test_an_editor_creates_a_series(client: AsyncClient, session: AsyncSession) -> None:
    editor, workspace = await make_workspace_of(session, Role.EDITOR)
    await sign_in(client, editor)

    created = await client.post(f"/api/workspaces/{workspace.id}/series", json=NEW_SERIES)

    assert created.status_code == 201
    series = created.json()
    first, second = series["parameters"]
    assert series == {
        "id": series["id"],
        "name": "Invented Series",
        "formula": "Bi2-xSbxTe3",
        "owner": {"account_id": str(editor.id), "name": editor.name},
        "parameters": [
            {"id": first["id"], **NEW_SERIES["parameters"][0], "value_count": 0},
            {"id": second["id"], **NEW_SERIES["parameters"][1], "value_count": 0},
        ],
        "steps": [],
        "group_access": "view",
        "version": 1,
        "can_edit": True,
        "can_manage": True,
    }
    assert (await client.get(f"/api/workspaces/{workspace.id}/series")).json() == [series]
    path = f"/api/workspaces/{workspace.id}/series/{series['id']}"
    assert (await client.get(path)).json() == series
    event = await only_event(session)
    assert (event.actor_id, event.action) == (editor.id, "series.created")
    assert event.changes == [
        {
            "kind": "series",
            "id": series["id"],
            "old": None,
            "new": {
                "workspace_id": str(workspace.id),
                "name": "Invented Series",
                "formula": "Bi2-xSbxTe3",
                "owner_id": str(editor.id),
                "group_access": "view",
            },
        },
        *(
            {
                "kind": "series_parameter",
                "id": parameter["id"],
                "old": None,
                "new": {
                    "series_id": series["id"],
                    "name": parameter["name"],
                    "quantity": parameter["quantity"],
                    "unit": parameter["unit"],
                },
            }
            for parameter in (first, second)
        ),
    ]


async def test_a_series_needs_neither_formula_nor_parameters(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    workspace = await make_personal_workspace(session, person)
    await sign_in(client, person)

    created = await client.post(
        f"/api/workspaces/{workspace.id}/series",
        json={
            "name": "Invented Trials",
            "formula": None,
            "parameters": [],
            "step_template_id": None,
        },
    )

    assert created.status_code == 201
    assert (created.json()["formula"], created.json()["parameters"]) == (None, [])


async def test_parameters_keep_the_order_in_which_they_were_given(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, workspace = await make_workspace_of(session, Role.OWNER)
    await sign_in(client, owner)
    names = [f"parameter {number}" for number in (3, 1, 2, 9, 5, 4)]

    created = await client.post(
        f"/api/workspaces/{workspace.id}/series",
        json={**NEW_SERIES, "parameters": [{"name": name, **NUMBER} for name in names]},
    )

    assert [parameter["name"] for parameter in created.json()["parameters"]] == names


async def test_name_and_formula_are_changed(client: AsyncClient, session: AsyncSession) -> None:
    editor, workspace = await make_workspace_of(session, Role.EDITOR)
    series = await make_series(session, workspace, editor, name="Old", formula="Bi2Te3")
    await sign_in(client, editor)
    path = f"/api/workspaces/{workspace.id}/series/{series.id}"

    changed = await client.patch(path, json={"name": "Old", "formula": "Sb2Te3", "version": 1})
    repeated = await client.patch(path, json={"name": "Old", "formula": "Sb2Te3", "version": 2})
    outdated = await client.patch(path, json={"name": "New", "formula": None, "version": 1})

    assert (changed.json()["formula"], changed.json()["version"]) == ("Sb2Te3", 2)
    assert repeated.json() == changed.json()
    assert code(outdated) == (409, "edit_conflict")
    event = await only_event(session)  # none for the repeated or the outdated change
    assert (event.actor_id, event.action) == (editor.id, "series.changed")
    assert event.changes == [
        {
            "kind": "series",
            "id": str(series.id),
            "old": {"formula": "Bi2Te3"},
            "new": {"formula": "Sb2Te3"},
        }
    ]


async def test_a_parameter_is_added_and_renamed(client: AsyncClient, session: AsyncSession) -> None:
    editor, workspace = await make_workspace_of(session, Role.EDITOR)
    series = await make_series(session, workspace, editor)
    await make_parameter(session, series, name="x")
    await sign_in(client, editor)
    path = f"/api/workspaces/{workspace.id}/series/{series.id}/parameters"

    taken = await client.post(path, json={"name": "x", **NUMBER, "version": 1})
    added = await client.post(path, json={"name": "T", **KELVIN, "version": 1})
    outdated = await client.post(path, json={"name": "t", **KELVIN, "version": 1})
    parameter = added.json()["parameters"][1]
    path = f"{path}/{parameter['id']}"
    taken_later = await client.patch(path, json={"name": "x", "version": 2})
    renamed = await client.patch(path, json={"name": "T_ann", "version": 2})
    unchanged = await client.patch(path, json={"name": "T_ann", "version": 3})

    assert code(taken) == code(taken_later) == (409, "name_taken")
    assert code(outdated) == (409, "edit_conflict")
    assert (added.status_code, added.json()["version"]) == (201, 2)
    assert parameter == {"id": parameter["id"], "name": "T", **KELVIN, "value_count": 0}
    assert renamed.json()["version"] == 3
    assert renamed.json()["parameters"][1] == {**parameter, "name": "T_ann"}
    assert unchanged.json() == renamed.json()
    events = (await session.scalars(select(Event).order_by(Event.id))).all()
    assert [event.action for event in events] == [
        "series_parameter.added",
        "series_parameter.renamed",
    ]
    old = {"series_id": str(series.id), "name": "T", **KELVIN}
    assert [event.changes for event in events] == [
        [{"kind": "series_parameter", "id": parameter["id"], "old": None, "new": old}],
        [
            {
                "kind": "series_parameter",
                "id": parameter["id"],
                "old": old,
                "new": {**old, "name": "T_ann"},
            }
        ],
    ]


async def test_a_parameter_with_values_is_removed_only_on_purpose(
    client: AsyncClient, session: AsyncSession
) -> None:
    editor, workspace = await make_workspace_of(session, Role.EDITOR)
    series = await make_series(session, workspace, editor)
    x = await make_parameter(session, series, name="x")
    other = await make_parameter(session, series, name="T")
    first = await make_sample(session, series, {x: Decimal("0.10"), other: Decimal(300)})
    second = await make_sample(session, series, {x: Decimal("0.2")})
    without = await make_sample(session, series)
    values = {
        value.sample_id: value.id
        for value in await session.scalars(
            select(SampleParameterValue).where(SampleParameterValue.parameter_id == x.id)
        )
    }
    await sign_in(client, editor)
    path = f"/api/workspaces/{workspace.id}/series/{series.id}"

    before = await client.get(path)
    refused = await client.delete(f"{path}/parameters/{x.id}", params={"version": 1})
    # Someone has entered another one since the person was asked.
    more_than_agreed = await client.delete(
        f"{path}/parameters/{x.id}", params={"version": 1, "value_count": 1}
    )
    outdated = await client.delete(
        f"{path}/parameters/{x.id}", params={"version": 7, "value_count": 2}
    )
    assert (await session.scalars(select(Event))).all() == []
    removed = await client.delete(
        f"{path}/parameters/{x.id}", params={"version": 1, "value_count": 2}
    )

    assert [parameter["value_count"] for parameter in before.json()["parameters"]] == [2, 1]
    assert code(refused) == code(more_than_agreed) == (409, "parameter_has_values")
    assert code(outdated) == (409, "edit_conflict")
    assert removed.json()["version"] == 2
    assert [parameter["name"] for parameter in removed.json()["parameters"]] == ["T"]
    left = await session.scalars(select(SampleParameterValue.parameter_id))
    assert left.all() == [other.id]
    for sample in (first, second, without):
        await session.refresh(sample)
    assert [sample.version for sample in (first, second, without)] == [2, 2, 1]
    event = await only_event(session)
    assert (event.actor_id, event.action) == (editor.id, "series_parameter.removed")
    assert event.sample_ids == [first.id, second.id]
    assert event.changes == [
        {
            "kind": "series_parameter",
            "id": str(x.id),
            "old": {"series_id": str(series.id), "name": "x", **NUMBER},
            "new": None,
        },
        *(
            {
                "kind": "sample_parameter_value",
                "id": str(values[sample.id]),
                "old": {"sample_id": str(sample.id), "parameter_id": str(x.id), "value": value},
                "new": None,
            }
            for sample, value in ((first, "0.10"), (second, "0.2"))
        ),
    ]


async def test_a_parameter_without_values_is_simply_removed(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, workspace = await make_workspace_of(session, Role.OWNER)
    series = await make_series(session, workspace, owner)
    parameter = await make_parameter(session, series)
    await sign_in(client, owner)

    removed = await client.delete(
        f"/api/workspaces/{workspace.id}/series/{series.id}/parameters/{parameter.id}",
        params={"version": 1},
    )

    assert (removed.status_code, removed.json()["parameters"]) == (200, [])
    assert (await only_event(session)).sample_ids == []


async def test_the_number_of_parameters_is_limited(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, workspace = await make_workspace_of(session, Role.OWNER)
    await sign_in(client, owner)
    path = f"/api/workspaces/{workspace.id}/series"
    parameters = [{"name": f"p{number}", **NUMBER} for number in range(51)]

    too_many = await client.post(path, json={**NEW_SERIES, "parameters": parameters})
    most = await client.post(path, json={**NEW_SERIES, "parameters": parameters[:50]})
    one_more = await client.post(
        f"{path}/{most.json()['id']}/parameters", json={**parameters[50], "version": 1}
    )

    assert code(too_many) == (422, "validation_error")
    assert most.status_code == 201
    assert code(one_more) == (409, "too_many_parameters")


async def send_all(
    client: AsyncClient, workspace_id: UUID, series_id: UUID, parameter_id: UUID
) -> list[Response]:
    """Every route for the content of series, first the two that read and then the ones that change.
    Those for access are in `test_access.py`.
    """
    path = f"/api/workspaces/{workspace_id}/series"
    parameters = f"{path}/{series_id}/parameters"
    return [
        await client.get(path),
        await client.get(f"{path}/{series_id}"),
        await client.post(path, json=NEW_SERIES),
        await client.patch(
            f"{path}/{series_id}", json={"name": "New", "formula": None, "version": 1}
        ),
        await client.post(parameters, json={"name": "New", **NUMBER, "version": 1}),
        await client.patch(f"{parameters}/{parameter_id}", json={"name": "New", "version": 1}),
        await client.delete(f"{parameters}/{parameter_id}", params={"version": 1}),
    ]


async def test_a_viewer_reads_and_others_see_nothing(
    client: AsyncClient, session: AsyncSession
) -> None:
    viewer, workspace = await make_workspace_of(session, Role.VIEWER)
    owner = await make_account(session)
    series = await make_series(session, workspace, owner, name="Old")
    parameter = await make_parameter(session, series)
    foreign = await make_shared_workspace(session, {owner: Role.OWNER})
    foreign_series = await make_series(session, foreign, owner, name="Old")
    foreign_parameter = await make_parameter(session, foreign_series)

    signed_out = await send_all(client, workspace.id, series.id, parameter.id)
    await sign_in(client, viewer)
    as_viewer = await send_all(client, workspace.id, series.id, parameter.id)
    as_stranger = await send_all(client, foreign.id, foreign_series.id, foreign_parameter.id)

    assert {code(answer) for answer in signed_out} == {(401, "not_signed_in")}
    assert [answer.status_code for answer in as_viewer[:2]] == [200, 200]
    assert as_viewer[1].json()["can_edit"] is False
    assert {code(answer) for answer in as_viewer[2:]} == {(403, "forbidden")}
    assert {code(answer) for answer in as_stranger} == {(404, "not_found")}
    names = await session.scalars(
        select(Series.name).execution_options(populate_existing=True).order_by(Series.id)
    )
    assert names.all() == ["Old", "Old"]
    assert (await session.scalars(select(Event))).all() == []


async def test_a_series_is_found_only_in_its_own_workspace(
    client: AsyncClient, session: AsyncSession
) -> None:
    """Also for someone who may edit both."""
    editor, workspace = await make_workspace_of(session, Role.EDITOR)
    other = await make_shared_workspace(session, {editor: Role.OWNER})
    series = await make_series(session, other, editor)
    parameter = await make_parameter(session, series)
    own_series = await make_series(session, workspace, editor)
    await sign_in(client, editor)

    listed, *through_workspace = await send_all(client, workspace.id, series.id, parameter.id)
    del through_workspace[1]  # creating a series names no other one
    unknown = await client.get(f"/api/workspaces/{workspace.id}/series/{uuid4()}")

    assert [item["id"] for item in listed.json()] == [str(own_series.id)]
    assert {code(answer) for answer in through_workspace} == {(404, "not_found")}
    assert through_workspace[0].json() == unknown.json()
    foreign_parameter = await client.delete(
        f"/api/workspaces/{workspace.id}/series/{own_series.id}/parameters/{parameter.id}",
        params={"version": 1},
    )
    assert code(foreign_parameter) == (404, "not_found")
    assert await session.scalar(
        select(SeriesParameter.id).where(SeriesParameter.id == parameter.id)
    )


@pytest.mark.parametrize(
    ("change", "location", "problem", "position"),
    [
        ({"formula": " Bi2Xx3"}, ["formula"], "formula_unknown_element", 3),
        ({"formula": "Bi0,5Te3"}, ["formula"], "formula_decimal_comma", 3),
        ({"formula": ""}, ["formula"], "string_too_short", None),
        ({"formula": "Bi" * 101}, ["formula"], "string_too_long", None),
        ({"name": " "}, ["name"], "string_too_short", None),
        ({"owner_id": str(uuid4())}, ["owner_id"], "extra_forbidden", None),
        (
            {"parameters": [{"name": "x", **NUMBER}, {"name": " x", **KELVIN}]},
            ["parameters"],
            "repeated_name",
            None,
        ),
        (
            {"parameters": [{"name": "x", "quantity": "number"}]},
            ["parameters", 0, "unit"],
            "missing",
            None,
        ),
        (
            {"parameters": [{"name": "x", **NUMBER}, {"name": "T", **KELVIN, "unit": "mV"}]},
            ["parameters", 1, "unit"],
            "unit_mismatch",
            None,
        ),
        (
            {"parameters": [{"name": "x", "quantity": "number", "unit": "a\nb"}]},
            ["parameters", 0, "unit"],
            "value_error",
            None,
        ),
    ],
)
async def test_says_what_is_wrong_in_a_new_series(
    client: AsyncClient,
    session: AsyncSession,
    change: dict[str, Any],
    location: list[str | int],
    problem: str,
    position: int | None,
) -> None:
    owner, workspace = await make_workspace_of(session, Role.OWNER)
    await sign_in(client, owner)

    refused = await client.post(
        f"/api/workspaces/{workspace.id}/series", json={**NEW_SERIES, **change}
    )

    assert code(refused) == (422, "validation_error")
    (detail,) = refused.json()["details"]
    assert detail["location"] == ["body", *location]
    assert (detail["code"], detail["position"]) == (problem, position)
    assert (await session.scalars(select(Series))).all() == []


async def test_a_change_is_checked_like_a_new_series(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, workspace = await make_workspace_of(session, Role.OWNER)
    series = await make_series(session, workspace, owner)
    parameter = await make_parameter(session, series)
    await sign_in(client, owner)
    path = f"/api/workspaces/{workspace.id}/series/{series.id}"

    refused = [
        await client.patch(path, json={"name": "New", "formula": "Xx", "version": 1}),
        await client.patch(path, json={"name": "New", "version": 1}),
        await client.patch(path, json={"name": "New", "formula": None}),
        await client.post(f"{path}/parameters", json={"name": "T", "version": 1}),
        await client.post(
            f"{path}/parameters",
            json={"name": "T", "quantity": "number", "unit": "K", "version": 1},
        ),
        # The unit cannot change.
        await client.patch(
            f"{path}/parameters/{parameter.id}", json={"name": "T", "unit": "K", "version": 1}
        ),
        await client.delete(f"{path}/parameters/{parameter.id}"),
    ]

    assert {code(answer) for answer in refused} == {(422, "validation_error")}
    assert (await session.scalars(select(Event))).all() == []


async def test_a_long_list_takes_as_many_statements_as_a_short_one(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner, workspace = await make_workspace_of(session, Role.OWNER)
    await sign_in(client, owner)
    statements: list[str] = []
    connection = (await session.connection()).sync_connection
    assert connection is not None
    sqlalchemy_event.listen(
        connection, "before_cursor_execute", lambda *arguments: statements.append(arguments[2])
    )

    async def count_statements() -> int:
        statements.clear()
        listed = await client.get(f"/api/workspaces/{workspace.id}/series")
        assert listed.status_code == 200
        return len(statements)

    async def add_series(number: int) -> None:
        for _ in range(number):
            series = await make_series(session, workspace, owner)
            for _ in range(2):
                await make_parameter(session, series)
                await make_step(session, series)

    await add_series(2)
    short = await count_statements()
    await add_series(18)

    assert short > 0
    assert await count_statements() == short
