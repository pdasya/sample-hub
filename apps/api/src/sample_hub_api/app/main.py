"""The application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.routing import APIRoute

from sample_hub_api.app.settings import Settings, open_configured_mailer
from sample_hub_api.domains.external_sign_in.providers import (
    ProviderClient,
    google_client,
)
from sample_hub_api.domains.external_sign_in.router import router as external_sign_in_router
from sample_hub_api.domains.health.router import router as health_router
from sample_hub_api.domains.invitations.router import router as invitations_router
from sample_hub_api.domains.password_reset.router import router as password_reset_router
from sample_hub_api.domains.quantities.router import router as quantities_router
from sample_hub_api.domains.series.router import labels_router
from sample_hub_api.domains.series.router import router as series_router
from sample_hub_api.domains.sign_in.router import router as sign_in_router
from sample_hub_api.domains.sign_up.router import router as sign_up_router
from sample_hub_api.domains.steps.router import router as steps_router
from sample_hub_api.domains.workspaces.router import router as workspaces_router
from sample_hub_api.shared.db.accounts import Provider
from sample_hub_api.shared.db.engine import create_sessionmaker, open_engine
from sample_hub_api.shared.errors import ERROR_RESPONSES, add_error_handlers
from sample_hub_api.shared.files.store import open_file_store
from sample_hub_api.shared.http.sign_in import SessionCookie

OPENAPI_PATH = "/api/openapi.json"
DOCS_PATH = "/api/docs"


def _configured_providers(settings: Settings) -> dict[Provider, ProviderClient]:
    web_url = str(settings.web_url).rstrip("/")
    providers = {}
    if settings.google_client_id and settings.google_client_secret:
        providers[Provider.GOOGLE] = google_client(
            settings.google_client_id, settings.google_client_secret, web_url=web_url
        )
    return providers


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Read here and not in create_app(), so that tests and the OpenAPI export need no configuration.
    settings = Settings()  # pyright: ignore[reportCallIssue]
    async with (
        open_engine(settings.database_url.get_secret_value()) as engine,
        open_file_store(
            endpoint_url=settings.s3_endpoint_url,
            region=settings.s3_region,
            bucket=settings.s3_bucket,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key.get_secret_value(),
        ) as file_store,
        open_configured_mailer(settings) as mailer,
    ):
        app.state.engine = engine
        app.state.sessions = create_sessionmaker(engine)
        app.state.session_cookie = SessionCookie(is_secure=settings.session_cookie_secure)
        app.state.file_store = file_store
        app.state.mailer = mailer
        app.state.sign_in_providers = _configured_providers(settings)
        yield


def _name_operation(route: APIRoute) -> str:
    # FastAPI's own name contains the path, so the web types would change with every address.
    return route.name


def create_app() -> FastAPI:
    app = FastAPI(
        title="Sample Hub API",
        version="0.0.0",
        openapi_url=OPENAPI_PATH,
        docs_url=DOCS_PATH,
        redoc_url=None,
        lifespan=lifespan,
        generate_unique_id_function=_name_operation,
        responses=ERROR_RESPONSES,
    )
    add_error_handlers(app)
    app.include_router(health_router, prefix="/api")
    app.include_router(sign_in_router, prefix="/api")
    app.include_router(sign_up_router, prefix="/api")
    app.include_router(external_sign_in_router, prefix="/api")
    app.include_router(password_reset_router, prefix="/api")
    app.include_router(workspaces_router, prefix="/api")
    app.include_router(invitations_router, prefix="/api")
    app.include_router(quantities_router, prefix="/api")
    app.include_router(series_router, prefix="/api")
    app.include_router(labels_router, prefix="/api")
    app.include_router(steps_router, prefix="/api")
    return app
