"""The application factory."""

from fastapi import FastAPI

OPENAPI_PATH = "/api/openapi.json"
DOCS_PATH = "/api/docs"


def create_app() -> FastAPI:
    return FastAPI(
        title="Sample Hub API",
        version="0.0.0",
        openapi_url=OPENAPI_PATH,
        docs_url=DOCS_PATH,
        redoc_url=None,
    )
