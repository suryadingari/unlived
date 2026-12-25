import json
import secrets

import httpx
import pytest
from pydantic import BaseModel, SecretStr, ValidationError

from app.core.config import settings
from app.integrations.sarvam import Message, SarvamClient, SarvamError, structured

MESSAGES = [Message(role="system", content="Be brief."),
            Message(role="user", content="Hi"), Message(role="assistant", content="Hello"),
            Message(role="user", content="Reply OK")]


class Answer(BaseModel):
    ok: bool


def reply(content="OK", finish="stop", **extra):
    return httpx.Response(200, json={
        "model": "sarvam-105b", "choices": [
            {"finish_reason": finish, "message": {"role": "assistant", "content": content}}
        ], **extra,
    })


@pytest.fixture
def mock(monkeypatch):
    waits, requests = [], []
    monkeypatch.setattr("app.integrations.sarvam.client.sleep", waits.append)
    config = settings.model_copy(update={
        "SARVAM_API_KEY": SecretStr(secrets.token_hex(18)), "SARVAM_MAX_RETRIES": 2,
        "SARVAM_LLM_BASE_URL": "https://api.sarvam.ai/v2",
        "SARVAM_LLM_MODEL": "sarvam-105b", "SARVAM_REQUEST_TIMEOUT": 7.0,
    })

    def build(*responses):
        def handle(request):
            requests.append(request)
            response = responses[len(requests) - 1]
            if isinstance(response, Exception):
                raise response
            return response

        return SarvamClient(config, transport=httpx.MockTransport(handle))

    return build, requests, waits, config


def test_chat(mock):
    build, requests, waits, config = mock
    result = build(reply(usage=dict(prompt_tokens=12, completion_tokens=1, total_tokens=13))).chat(
        MESSAGES, temperature=0.2, max_tokens=8)
    assert result.content == "OK"
    assert result.metrics.model == "sarvam-105b"
    assert result.metrics.latency_ms >= 0 and result.metrics.attempts == 1
    assert result.metrics.usage.total_tokens == 13
    request, = requests
    assert str(request.url) == "https://api.sarvam.ai/v2/chat/completions"
    assert request.headers["api-subscription-key"] == config.SARVAM_API_KEY.get_secret_value()
    assert request.extensions["timeout"]["read"] == 7
    body = json.loads(request.content)
    assert body["messages"] == [m.model_dump() for m in MESSAGES]
    assert body["temperature"] == 0.2 and body["max_tokens"] == 8
    assert body["reasoning_effort"] is None
    assert not waits


def test_missing_key(mock):
    build, requests, _, config = mock
    config.SARVAM_API_KEY = SecretStr("")
    with pytest.raises(SarvamError, match="missing_api_key"):
        build().chat(MESSAGES)
    assert not requests


@pytest.mark.parametrize("status", [400, 401, 402, 403, 404, 413, 422, 307])
def test_permanent_errors_and_privacy(mock, status):
    build, requests, waits, config = mock
    fake = config.SARVAM_API_KEY.get_secret_value()
    response = httpx.Response(status, text=fake, headers={"Location": "https://example.com"})
    with pytest.raises(SarvamError) as caught:
        structured(build(response), MESSAGES, Answer)
    assert caught.value.status == status
    if status in (401, 403):
        assert caught.value.code == "authentication_or_access"
    assert fake not in repr(caught.value) and fake not in repr(config)
    assert "SARVAM_API_KEY" not in config.model_dump()
    assert fake not in requests[0].content.decode()
    assert len(requests) == 1 and not waits


def test_timeout(mock):
    build, requests, waits, _ = mock
    with pytest.raises(SarvamError, match="timeout"):
        build(*[httpx.ReadTimeout("timeout") for _ in range(3)]).chat(MESSAGES)
    assert waits == [0.5, 1] and len(requests) == 3


def test_backoff(mock):
    build, _, waits, _ = mock
    result = build(httpx.Response(429, headers={"Retry-After": "3"}),
                   httpx.Response(503), reply()).chat(MESSAGES)
    assert waits == [3, 1]
    assert result.metrics.attempts == 3 and result.metrics.usage is None


def test_long_retry_after(mock):
    build, _, waits, _ = mock
    with pytest.raises(SarvamError, match="rate_limited"):
        build(httpx.Response(429, headers={"Retry-After": "120"})).chat(MESSAGES)
    assert not waits


def test_server_limit(mock):
    build, requests, _, _ = mock
    with pytest.raises(SarvamError, match="server_error"):
        build(*[httpx.Response(502) for _ in range(3)]).chat(MESSAGES)
    assert len(requests) == 3


@pytest.mark.parametrize("response", [
    httpx.Response(200, text="invalid"), httpx.Response(200, json={"choices": []}),
    reply(""), reply("partial", finish="length"), reply(usage={"total_tokens": -1}),
])
def test_malformed_response(mock, response):
    build, requests, _, _ = mock
    with pytest.raises(SarvamError):
        build(response).chat(MESSAGES)
    assert len(requests) == 1


def test_structured_correction(mock):
    build, requests, _, _ = mock
    result = structured(build(reply("bad"), reply('{"ok":true}')), MESSAGES, Answer)
    assert result.value.ok and len(result.calls) == 2
    body = json.loads(requests[0].content)
    fmt = body["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"]
    assert fmt["json_schema"]["schema"] == Answer.model_json_schema()
    assert len(json.loads(requests[1].content)["messages"]) == len(MESSAGES) + 1


@pytest.mark.parametrize("content", ["{", "{}", '{"ok":"true"}', '{"ok":true,"extra":1}'])
def test_invalid_structured(mock, content):
    build, requests, _, _ = mock
    with pytest.raises(SarvamError, match="structured_validation_failed"):
        structured(build(reply(content), reply(content)), MESSAGES, Answer)
    assert len(requests) == 2


def test_local_limits(mock):
    build, requests, _, _ = mock
    with pytest.raises(ValidationError):
        build().chat(MESSAGES, temperature=3)
    with pytest.raises(ValidationError):
        build().chat(MESSAGES, max_tokens=0)
    with pytest.raises(ValueError):
        structured(build(), MESSAGES, Answer, corrections=3)
    assert not requests


def test_v2_reasoning_exhausted_budget(mock):
    build, requests, waits, _ = mock
    # Sanitized shape from the 16-token live probe. No provider text retained.
    response = httpx.Response(200, json={
        "model": "sarvam-105b",
        "choices": [{"index": 0, "logprobs": None, "finish_reason": "length",
                     "message": {"role": "assistant", "content": None,
                                 "refusal": None, "reasoning_content": "private trace"}}],
        "usage": {"prompt_tokens": 14, "completion_tokens": 16, "total_tokens": 30,
                  "prompt_tokens_details": {"cached_tokens": 0},
                  "completion_tokens_details": {"reasoning_tokens": 15}},
    })
    with pytest.raises(SarvamError, match="incomplete_response") as caught:
        build(response).chat(MESSAGES, max_tokens=16)
    error = caught.value
    assert error.status == 200 and error.metrics.usage.total_tokens == 30
    assert error.metrics.usage.completion_tokens_details.reasoning_tokens == 15
    assert "private trace" not in repr(vars(error))
    assert len(requests) == 1 and not waits


@pytest.mark.parametrize("content", [None, 12, ["text"]])
def test_stop_requires_string_content(mock, content):
    build, *_ = mock
    with pytest.raises(SarvamError, match="malformed_response"):
        build(reply(content)).chat(MESSAGES)


def test_reasoning_is_never_visible_text(mock):
    build, *_ = mock
    response = httpx.Response(200, json={
        "model": "sarvam-105b",
        "choices": [{"finish_reason": "stop", "message": {
            "role": "assistant", "content": "OK", "reasoning_content": "private trace"}}],
    })
    assert build(response).chat(MESSAGES).content == "OK"
