"""A route without an access check fails here, before anyone calls it."""

from collections.abc import Iterator

from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import iter_route_contexts

from sample_hub_api.app.main import create_app
from sample_hub_api.shared.access.roles import Action
from sample_hub_api.shared.http.series import OpenSeries, RequireSeries
from sample_hub_api.shared.http.sign_in import get_signed_in_account
from sample_hub_api.shared.http.workspace import OpenWorkspace, RequireWorkspace

# Open to everyone, also without signing in.
PUBLIC = {
    ("GET", "/api/docs"),
    ("GET", "/docs/oauth2-redirect"),
    ("GET", "/api/openapi.json"),
    ("GET", "/api/ready"),
    # The cookie of the browser says which sign-in it is.
    ("GET", "/api/external-sign-in/providers"),
    ("POST", "/api/external-sign-in"),
    ("POST", "/api/external-sign-in/answer"),
    ("POST", "/api/external-sign-in/code"),
    ("POST", "/api/external-sign-in/confirmation"),
    ("POST", "/api/external-sign-in/link"),
    ("POST", "/api/session"),
    ("POST", "/api/password-resets"),
    ("POST", "/api/password-resets/{reset_id}/password"),
    ("DELETE", "/api/session"),
    # Whoever has the link may see the invitation. Answering needs the invited address.
    ("GET", "/api/invitations/{invitation_id}"),
    ("POST", "/api/sign-ups"),
    ("POST", "/api/sign-ups/{sign_up_id}/code"),
    ("POST", "/api/sign-ups/{sign_up_id}/confirmation"),
}
# The same for everyone with an account, and nobody's data.
REFERENCE = {("GET", "/api/quantities")}
# Only about the signed-in person: their account, a list filtered by what they may open, a new
# workspace of their own, or an invitation to their address.
OWN = {
    ("GET", "/api/session"),
    ("GET", "/api/workspaces"),
    ("POST", "/api/workspaces"),
    ("POST", "/api/invitations/{invitation_id}/answer"),
}


def _calls(dependant: Dependant | None) -> Iterator[object]:
    if dependant is None:
        return
    yield dependant.call
    for child in dependant.dependencies:
        yield from _calls(child)


def routes_with_checks(app: FastAPI) -> dict[tuple[str, str | None], list[object]]:
    # `app.routes` alone holds an included router as one entry, without its routes.
    return {
        (method, route.path): list(_calls(getattr(route, "dependant", None)))
        for route in iter_route_contexts(app.routes)
        for method in (route.methods or {"ANY"}) - {"HEAD"}
    }


def without_workspace_check(app: FastAPI) -> set[tuple[str, str | None]]:
    return {
        route
        for route, calls in routes_with_checks(app).items()
        if not any(isinstance(call, RequireWorkspace) for call in calls)
    }


def changing_with_the_right_to_view(app: FastAPI) -> set[tuple[str, str | None]]:
    return {
        route
        for route, calls in routes_with_checks(app).items()
        if route[0] != "GET"
        and RequireWorkspace(Action.VIEW) in calls
        # The check of a series asks for the right to open its workspace, and for its own.
        and (
            RequireSeries(Action.VIEW) in calls
            or not any(isinstance(call, RequireSeries) for call in calls)
        )
    }


def without_series_check(app: FastAPI) -> set[tuple[str, str | None]]:
    """The right to the workspace is not enough: a series can be closed, or changed only by some."""
    return {
        (method, path)
        for (method, path), calls in routes_with_checks(app).items()
        if "{series_id}" in (path or "")
        and not any(isinstance(call, RequireSeries) for call in calls)
    }


def with_a_workspace_from_elsewhere(app: FastAPI) -> set[tuple[str, str | None]]:
    """The caller could name a workspace of their own there, and the record of someone else."""
    return {
        (method, path)
        for (method, path), calls in routes_with_checks(app).items()
        if any(isinstance(call, RequireWorkspace) for call in calls)
        and "{workspace_id}" not in (path or "")
    }


def test_only_listed_routes_lack_the_check_of_a_workspace() -> None:
    assert without_workspace_check(create_app()) == PUBLIC | OWN | REFERENCE


def test_only_public_routes_are_open_without_signing_in() -> None:
    routes = routes_with_checks(create_app())

    assert {r for r, calls in routes.items() if get_signed_in_account not in calls} == PUBLIC


def test_no_route_changes_something_with_the_right_to_view() -> None:
    assert changing_with_the_right_to_view(create_app()) == set()


def test_every_route_about_a_series_checks_the_access_to_it() -> None:
    assert without_series_check(create_app()) == set()


def test_every_checked_workspace_is_named_in_the_path() -> None:
    assert with_a_workspace_from_elsewhere(create_app()) == set()


def test_finds_a_route_without_the_right_check() -> None:
    app = create_app()

    @app.get("/invented")
    async def list_invented() -> None: ...

    @app.delete("/invented/{workspace_id}")
    async def delete_invented(access: OpenWorkspace) -> None: ...

    @app.get("/invented/samples/{sample_id}")
    async def get_invented(sample_id: str, access: OpenWorkspace) -> None: ...

    @app.get("/invented/{workspace_id}/{series_id}")
    async def get_invented_series(series_id: str, access: OpenWorkspace) -> None: ...

    @app.put("/invented/{workspace_id}/{series_id}")
    async def change_invented_series(access: OpenSeries) -> None: ...

    assert without_series_check(app) == {("GET", "/invented/{workspace_id}/{series_id}")}
    assert with_a_workspace_from_elsewhere(app) == {("GET", "/invented/samples/{sample_id}")}
    assert without_workspace_check(app) - PUBLIC - OWN - REFERENCE == {("GET", "/invented")}
    assert changing_with_the_right_to_view(app) == {
        ("DELETE", "/invented/{workspace_id}"),
        ("PUT", "/invented/{workspace_id}/{series_id}"),
    }
