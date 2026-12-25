"""Non-streaming Sarvam Token Factory chat. No business or tool execution logic."""
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import perf_counter, sleep
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.core.config import Settings, settings


class SarvamError(Exception):
    """Safe to report without provider payloads, request headers or prompts."""

    def __init__(self, code: str, status: int | None = None, *,
                 metrics: "Metrics | None" = None):
        super().__init__(code)
        self.code = code
        self.status = status
        self.metrics = metrics


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True, frozen=True)
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, repr=False)

    @field_validator("content")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Empty message")
        return value


class _Request(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    messages: list[Message] = Field(min_length=1)
    temperature: float = Field(ge=0, le=2, strict=True)
    max_tokens: int = Field(ge=1, le=4096, strict=True)


class CompletionDetails(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)
    reasoning_tokens: int | None = Field(None, ge=0)


class Usage(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)
    prompt_tokens: int | None = Field(None, ge=0)
    completion_tokens: int | None = Field(None, ge=0)
    total_tokens: int | None = Field(None, ge=0)
    completion_tokens_details: CompletionDetails | None = None


class _Reply(BaseModel):
    role: Literal["assistant"]
    content: str | None = Field(repr=False)
    refusal: None = None


class _Choice(BaseModel):
    finish_reason: str
    message: _Reply


class _Envelope(BaseModel):
    model: str = Field(min_length=1)
    choices: list[_Choice] = Field(min_length=1, max_length=1)
    usage: Usage | None = None


@dataclass(frozen=True)
class Metrics:
    model: str
    latency_ms: float
    attempts: int
    usage: Usage | None


class Completion(BaseModel):
    content: str = Field(repr=False)
    metrics: Metrics


def _delay(response: httpx.Response | None, attempt: int) -> float:
    backoff = 0.5 * 2**attempt
    header = response.headers.get("Retry-After") if response is not None else None
    if not header:
        return backoff
    try:
        seconds = float(header)
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return backoff
    return max(backoff, seconds)


class SarvamClient:
    def __init__(self, config: Settings = settings, *, transport: httpx.BaseTransport | None = None):
        self._config = config
        self._transport = transport

    def chat(self, messages: list[Message], *, temperature: float = 0.6,
             max_tokens: int = 512, schema: dict | None = None) -> Completion:
        config = self._config
        key = config.SARVAM_API_KEY.get_secret_value().strip()
        if not key:
            raise SarvamError("missing_api_key")
        if not key.isascii() or not key.isprintable():
            raise SarvamError("invalid_api_key")
        request = _Request(messages=messages, temperature=temperature, max_tokens=max_tokens)
        payload = request.model_dump()
        payload.update(model=config.SARVAM_LLM_MODEL, reasoning_effort=None, stream=False)
        if schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "unlived_response", "strict": True, "schema": schema},
            }

        started = perf_counter()
        with httpx.Client(timeout=config.SARVAM_REQUEST_TIMEOUT, transport=self._transport,
                          follow_redirects=False, trust_env=False) as http:
            for attempt in range(config.SARVAM_MAX_RETRIES + 1):
                response = None
                try:
                    response = http.post(
                        config.SARVAM_LLM_BASE_URL + "/chat/completions",
                        headers={"api-subscription-key": key}, json=payload,
                    )
                except httpx.TimeoutException:
                    error = SarvamError("timeout")
                except httpx.TransportError:
                    error = SarvamError("transport_error")
                else:
                    status = response.status_code
                    if status == 200:
                        return self._parse(response, started, attempt + 1)
                    if status in (401, 403):
                        raise SarvamError("authentication_or_access", status)
                    if status == 429:
                        error = SarvamError("rate_limited", status)
                    elif status in (500, 502, 503, 504):
                        error = SarvamError("server_error", status)
                    else:
                        raise SarvamError("request_rejected", status)
                delay = _delay(response, attempt)
                if attempt >= config.SARVAM_MAX_RETRIES or delay > 30:
                    raise error
                sleep(delay)
        raise SarvamError("invalid_retry_configuration")

    @staticmethod
    def _parse(response: httpx.Response, started: float, attempts: int) -> Completion:
        try:
            envelope = _Envelope.model_validate_json(response.content)
        except ValidationError:
            envelope = None
        if envelope is None:
            raise SarvamError("malformed_response")
        choice = envelope.choices[0]
        metrics = Metrics(envelope.model, (perf_counter() - started) * 1000, attempts, envelope.usage)
        # V2 may exhaust its budget on reasoning before emitting any visible text.
        # Never return reasoning_content or partial generations as answers.
        if choice.finish_reason == "length":
            raise SarvamError("incomplete_response", response.status_code, metrics=metrics)
        if choice.message.content is None:
            raise SarvamError("malformed_response", response.status_code, metrics=metrics)
        if choice.finish_reason != "stop" or not choice.message.content.strip():
            raise SarvamError("incomplete_response", response.status_code, metrics=metrics)
        return Completion(content=choice.message.content, metrics=metrics)
