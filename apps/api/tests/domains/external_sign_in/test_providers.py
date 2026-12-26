import asyncio
import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

import pytest
from pydantic import SecretStr

from sample_hub_api.domains.external_sign_in import providers
from sample_hub_api.domains.external_sign_in.providers import (
    FlowSecrets,
    ProviderFailedError,
    google_client,
)


class TokenEndpoint(BaseHTTPRequestHandler):
    status = 200
    answer = b""
    received = b""

    def do_POST(self) -> None:
        type(self).received = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(self.status)
        self.end_headers()
        self.wfile.write(self.answer)

    def log_message(self, *_: object) -> None:
        pass


@pytest.fixture
def endpoint(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    server = HTTPServer(("127.0.0.1", 0), TokenEndpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/token"
    server.shutdown()
    server.server_close()


def test_question_is_a_form_and_the_answer_is_json(
    endpoint: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(TokenEndpoint, "answer", json.dumps({"id_token": "invented"}).encode())

    assert providers._post_form(endpoint, {"code": "a&b"}) == {"id_token": "invented"}
    assert parse_qs(TokenEndpoint.received.decode()) == {"code": ["a&b"]}


@pytest.mark.parametrize(
    ("status", "answer"), [(400, b'{"error": "invalid_grant"}'), (200, b"<html>"), (200, b"")]
)
def test_refusal_and_nonsense_are_failures_that_quote_nothing(
    endpoint: str, monkeypatch: pytest.MonkeyPatch, status: int, answer: bytes
) -> None:
    monkeypatch.setattr(TokenEndpoint, "status", status)
    monkeypatch.setattr(TokenEndpoint, "answer", answer)

    with pytest.raises(ProviderFailedError) as error:
        providers._post_form(endpoint, {"client_secret": "invented-secret"})

    assert "invented-secret" not in str(error.value)
    assert "invalid_grant" not in str(error.value)


def test_unreachable_service_is_a_failure(endpoint: str) -> None:
    with pytest.raises(ProviderFailedError):
        providers._post_form(endpoint.replace("http://", "http://invented.invalid."), {})


async def test_waiting_for_a_free_connection_has_an_end(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(providers, "_free_connections", asyncio.Semaphore(0))
    monkeypatch.setattr(providers, "_MAX_WAIT_S", 0)
    client = google_client("invented", SecretStr("invented"), web_url="https://hub.example.com")

    with pytest.raises(ProviderFailedError, match="Too many"):
        await client.identify("invented-code", FlowSecrets("invented-token"))


def test_values_of_a_sign_in_differ_and_do_not_show_the_token() -> None:
    secrets = FlowSecrets("invented-token")

    values = {secrets.state, secrets.nonce, secrets.code_verifier}

    assert len(values) == 3
    # PKCE asks for at least 43 characters.
    assert all(len(value) == 43 for value in values)
    assert FlowSecrets("another-token").state not in values
    assert "invented-token" not in repr(secrets)
