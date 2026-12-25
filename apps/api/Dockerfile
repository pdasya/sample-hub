# Development image: it reloads the code. The image for a server comes with the choice of hosting.
FROM astral/uv:0.11-python3.13-trixie-slim

ENV UV_LINK_MODE=copy UV_NO_CACHE=1 PYTHONUNBUFFERED=1
WORKDIR /repo

COPY pyproject.toml uv.lock .python-version ./
COPY apps/api/pyproject.toml apps/api/
RUN uv sync --frozen --no-dev --package sample-hub-api --no-install-workspace

COPY apps/api apps/api
RUN uv sync --frozen --no-dev --package sample-hub-api

ENV PATH="/repo/.venv/bin:$PATH"
CMD ["uvicorn", "sample_hub_api.app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "apps/api/src"]
