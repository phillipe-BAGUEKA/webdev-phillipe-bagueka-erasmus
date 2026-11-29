"""Offline OpenAI transport and configuration tests; no paid request."""

import io
import importlib
import json
import os
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from typing import Any
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from src.config.local_ai_env import load_local_openai_key
from src.integrations import openai, openai_http
from src.integrations import openai_worker
from src.services.ai_suggestion import Candidate


@pytest.fixture(autouse=True)
def forbid_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        pytest.fail("Real network forbidden in OpenAI tests.")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def response(body: bytes, status: int = 200, media_type: str = "application/json") -> Mock:
    result = Mock()
    result.status = status
    result.headers = {"Content-Type": media_type}
    result.read = io.BytesIO(body).read
    result.__enter__ = Mock(return_value=result)
    result.__exit__ = Mock(return_value=False)
    return result


def answer(selection: object = None, *, status: str = "completed") -> bytes:
    text = json.dumps({"candidate_id": "c1"} if selection is None else selection)
    return json.dumps({
        "status": status,
        "output": [{
            "type": "message", "status": "completed",
            "content": [{"type": "output_text", "text": text}],
        }],
    }).encode()


@pytest.mark.parametrize("label", ["AC-31-OpenAI-minimal-structured"])
def test_one_structured_request_without_identity(label: str) -> None:
    opener = Mock()
    opener.open.return_value = response(answer())
    chosen = openai_http.generate(
        "synthetic-key", "Quiet desk", [{
            "candidate_id": "c1", "workstation_name": "A",
            "starts_at": "2030-01-07T06:00:00+00:00",
            "ends_at": "2030-01-07T07:00:00+00:00",
        }], deadline=monotonic() + 5, opener=opener,
    )
    assert chosen == {"candidate_id": "c1"}
    assert opener.open.call_count == 1
    request = opener.open.call_args.args[0]
    assert request.full_url == "https://api.openai.com/v1/responses"
    assert "synthetic-key" not in request.full_url
    assert request.get_header("Authorization") == "Bearer synthetic-key"
    body = json.loads(request.data)
    assert body["model"] == "gpt-6-luna"
    assert body["store"] is False and body["stream"] is False
    assert body["reasoning"] == {"effort": "none"}
    assert body["max_output_tokens"] == 64
    assert body["text"]["format"]["schema"]["properties"]["candidate_id"]["enum"] == ["c1"]
    assert set(json.loads(body["input"])) == {"need", "candidates"}
    assert "student" not in request.data.decode()
    assert 0 < opener.open.call_args.kwargs["timeout"] <= 5


@pytest.mark.parametrize("body", [
    b"", b"not-json", b"{}", b"x" * 65537,
    answer(status="incomplete"), answer({"candidate_id": "unknown"}),
    answer({"candidate_id": 1}), answer({"candidate_id": "c1", "extra": "x"}),
    b'{"status":"completed","output":[{"type":"message","status":"completed",'
    b'"content":[{"type":"refusal","refusal":"no"}]}]}',
    b'{"status":"completed","output":[{"type":"message","status":"completed",'
    b'"content":[{"type":"output_text","text":"{\\"candidate_id\\":\\"c1\\",'
    b'\\"candidate_id\\":\\"c1\\"}"}]}]}',
], ids=[f"AC-33-OpenAI-invalid-{n}" for n in range(10)])
def test_unusable_responses_fail_closed(body: bytes) -> None:
    opener = Mock()
    opener.open.return_value = response(body)
    with pytest.raises(openai_http.TransportFailure) as caught:
        openai_http.generate(
            "fake", "synthetic-private-need", [{"candidate_id": "c1"}],
            deadline=monotonic() + 5, opener=opener,
        )
    assert caught.value.reason == "invalid_output"
    assert "synthetic-private" not in str(caught.value)
    assert opener.open.call_count == 1


@pytest.mark.parametrize("status,reason", [
    (429, "quota"), (500, "provider_error"), (401, "provider_error"),
], ids=lambda value: f"AC-35-OpenAI-{value}")
def test_provider_http_refusals_are_safe(status: int, reason: str) -> None:
    opener = Mock()
    opener.open.return_value = response(b"sensitive body", status)
    with pytest.raises(openai_http.TransportFailure) as caught:
        openai_http.generate("fake", "need", [], deadline=monotonic() + 5, opener=opener)
    assert caught.value.reason == reason
    assert "sensitive" not in str(caught.value)
    assert opener.open.call_count == 1


@pytest.mark.parametrize("label", ["AC-35-OpenAI-HTTPError-no-body-leak"])
def test_http_error_body_is_not_read_or_exposed(label: str) -> None:
    opener = Mock()
    private_body = io.BytesIO(b"synthetic-sensitive-provider-body")
    opener.open.side_effect = HTTPError(
        openai_http.URL, 429, "synthetic-sensitive-reason", {}, private_body,
    )
    with pytest.raises(openai_http.TransportFailure) as caught:
        openai_http.generate("fake", "need", [], deadline=monotonic() + 5,
                             opener=opener)
    assert caught.value.reason == "quota"
    assert "synthetic-sensitive" not in str(caught.value)
    assert private_body.closed
    assert opener.open.call_count == 1


@pytest.mark.parametrize("failure,reason", [
    (TimeoutError, "timeout"), (OSError, "provider_error"),
], ids=["AC-36-OpenAI-timeout", "AC-35-OpenAI-network"])
def test_network_failures_are_safe(failure: type[Exception], reason: str) -> None:
    opener = Mock()
    opener.open.side_effect = failure("synthetic-sensitive")
    with pytest.raises(openai_http.TransportFailure) as caught:
        openai_http.generate("fake", "need", [], deadline=monotonic() + 5, opener=opener)
    assert caught.value.reason == reason
    assert "synthetic-sensitive" not in str(caught.value)
    assert opener.open.call_count == 1


def test_disabled_client_never_reads_key() -> None:
    environment = {"LAB_BOOKING_AI_ENABLED": "0"}
    assert openai.configured_client(environment) is None
    assert environment == {"LAB_BOOKING_AI_ENABLED": "0"}
    assert openai.configured_client({"LAB_BOOKING_AI_ENABLED": "1"}) is None
    client = openai.configured_client({
        "LAB_BOOKING_AI_ENABLED": "1", "OPENAI_API_KEY": "synthetic-key",
    })
    assert isinstance(client, openai.OpenAIClient)
    assert "synthetic-key" not in repr(client)


def test_local_env_loader_reads_only_synthetic_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / ".env"
    path.write_text("OTHER_SECRET=ignore\nOPENAI_API_KEY=synthetic-key\n", encoding="utf-8")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    load_local_openai_key(path)
    assert os.environ["OPENAI_API_KEY"] == "synthetic-key"
    assert "OTHER_SECRET" not in os.environ
    monkeypatch.setenv("OPENAI_API_KEY", "from-process")
    load_local_openai_key(path)
    assert os.environ["OPENAI_API_KEY"] == "from-process"


def test_local_postgres_settings_wire_the_env_loader_without_reading_real_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loaded = []
    monkeypatch.setattr("src.config.postgres_config.load_profile",
                        lambda name: {"django_key": "synthetic-key"})
    monkeypatch.setattr("src.config.postgres_config.database_settings",
                        lambda profile: {})
    monkeypatch.setattr("src.config.local_ai_env.load_local_openai_key", loaded.append)
    monkeypatch.delitem(sys.modules, "src.config.postgres", raising=False)
    try:
        module = importlib.import_module("src.config.postgres")
        assert loaded == [module.BASE_DIR / ".env"]
    finally:
        sys.modules.pop("src.config.postgres", None)


@pytest.mark.parametrize("mode", ["success", "quota"],
                         ids=["AC-32-OpenAI-worker-success", "AC-35-OpenAI-worker-quota"])
def test_private_worker_emits_only_selection_or_safe_code(
    mode: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    packet = json.dumps({
        "api_key": "synthetic-key", "need": "desk", "candidates": [{"candidate_id": "c1"}],
        "deadline": monotonic() + 5,
    }).encode()
    output = io.StringIO()
    monkeypatch.setattr(openai_worker.sys, "stdin", Mock(buffer=io.BytesIO(packet)))
    monkeypatch.setattr(openai_worker.sys, "stdout", output)

    def fake_generate(*args: Any, **kwargs: Any) -> dict[str, str]:
        if mode == "quota":
            raise openai_http.TransportFailure("quota")
        return {"candidate_id": "c1"}

    monkeypatch.setattr(openai_worker, "generate", fake_generate)
    openai_worker.main()
    assert json.loads(output.getvalue()) == (
        {"value": {"candidate_id": "c1"}} if mode == "success" else {"error": "quota"}
    )
    assert "synthetic-key" not in output.getvalue()


@pytest.mark.parametrize("label", ["AC-35-AC-36-OpenAI-bounded-worker"])
def test_openai_client_reuses_bounded_process(label: str, monkeypatch: Any) -> None:
    children = []
    spawn = subprocess.Popen

    def record(*args: Any, **kwargs: Any) -> Any:
        assert "synthetic-key" not in repr(args)
        assert "OPENAI_API_KEY" not in kwargs["env"]
        child = spawn(*args, **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr("src.integrations.gemini.subprocess.Popen", record)
    client = openai.OpenAIClient("synthetic-key", worker_command=(
        sys.executable, "-m", "tests.ai_worker_fixture", "normal",
    ))
    selected = client.select_candidate("need", (
        Candidate("c1", "A", datetime(2030, 1, 7, 6, tzinfo=timezone.utc),
                  datetime(2030, 1, 7, 7, tzinfo=timezone.utc)),
    ), deadline=monotonic() + 5)
    assert selected == {"candidate_id": "c1"}
    assert len(children) == 1 and children[0].poll() is not None


def test_default_transport_has_only_https_handler(monkeypatch: Any) -> None:
    def inspect(opener: Any, request: Any, **kwargs: Any) -> Any:
        assert [type(item).__name__ for item in opener.handlers] == ["HTTPSHandler"]
        return response(answer())

    monkeypatch.setattr(openai_http.OpenerDirector, "open", inspect)
    assert openai_http.generate("fake", "need", [{"candidate_id": "c1"}],
                                deadline=monotonic() + 5) == {"candidate_id": "c1"}
