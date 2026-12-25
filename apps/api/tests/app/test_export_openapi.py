from pathlib import Path

from sample_hub_api.app.export_openapi import render_openapi

OPENAPI_FILE = Path(__file__).parents[2] / "openapi.json"


def test_committed_api_description_matches_the_code() -> None:
    committed = OPENAPI_FILE.read_text(encoding="utf-8")

    assert committed == render_openapi(), "openapi.json is out of date. Run `pnpm api:generate`."
