# Sarvam Token Factory integration

## Status

V2 authentication, text and structured output verified with sarvam-105b.
The follow-up used three requests with no retries or corrections.

| Check | HTTP | ms | Input | Completion (reasoning subset) | Result |
| --- | --- | --- | --- | --- | --- |
| Diagnosis, cap 16 | 200 | 328.1 | 14 | 16 (15) | Token limit, null content |
| Text, cap 128 | 200 | 286.5 | 14 | 25 (21) | OK |
| JSON, cap 64 | 200 | 231.5 | 18 | 6 (0) | Pydantic validated `{"ok":true}` |

Total for these calls was 93 tokens (46 input, 47 completion). Reasoning
is included in completion. Diagnostic elapsed time includes inspection.
Billing and quota are unknown. The earlier failed call was not retained,
so its usage and exact payload cannot be reconstructed.

## Text response diagnosis

The repeated 16-token probe returned a single assistant message with null
content and refusal, a string reasoning_content, and finish_reason length.
The original required string produced Pydantic string_type at
choices[0].message.content before the cutoff could be checked. The V2
reference documents reasoning as part of the output budget.

Content remains a required field. A length cutoff raises incomplete_response
even when content is null. Error metrics include usage and optional
completion_tokens_details.reasoning_tokens. A stop reply still requires
nonblank text. Reasoning is never returned as an answer. No raw payloads
are saved. Use a sufficient budget rather than retrying cutoffs automatically.
The 128-token probe used the original prompt. The parser fix classifies
truncation correctly and the larger budget allowed a visible answer.
All 77 automated tests passed, including 30 mocked Sarvam cases.

## Official references consulted

- [Sarvam chat guide](https://docs.sarvam.ai/api/token-factory/chat-completions)
  covers OpenAI-compatible messages, the legacy V1 endpoint, model selection,
  reasoning, output limits, tools and JSON Schema.
- [V2 reference](https://docs.sarvam.ai/api-reference/chat/chat-completions-v2)
  lists accepted model IDs, headers, parameters, responses and HTTP errors.
- [Rate limits](https://docs.sarvam.ai/api/getting-started/rate-limits)
  lists 60, 200, 1,000 and 2,000 requests per minute for pay-as-you-go, Pro,
  Growth and Business respectively for the two Sarvam 105B variants. Check the
  account for actual limits.

## Configuration

Set the key privately in backend/.env. Leave backend/.env.example empty for
the key. Do not put credentials in frontend variables, notebooks or Git.
The existing backend settings load the file. Restart a running backend after edits.

| Variable | Default or requirement |
| --- | --- |
| SARVAM_API_KEY | Required only for Sarvam requests. Stored as SecretStr and excluded from settings serialization. |
| SARVAM_LLM_BASE_URL | https://api.sarvam.ai/v2 (recommended). Only this and https://api.sarvam.ai/v1 (legacy) are allowed. |
| SARVAM_LLM_MODEL | sarvam-105b. Alternative sarvam-105b-conversations. |
| SARVAM_REQUEST_TIMEOUT | 30 seconds per HTTPX timeout phase, positive and at most 120. |
| SARVAM_MAX_RETRIES | 2 additional attempts per request, configurable from 0 to 3. |

The default model is Sarvam's general model for reasoning and agent tasks
with a 128K context window. The conversational variant has 32K context and
targets dialogue and voice. No other provider or open-weight model is used.
The chat guide lists completion ceilings of 4,096, 16,384 and 128,000 tokens
by tier. Unlived explicitly requests 512 by default and caps requests at
4,096. Temperature is 0 through 2. The client sends reasoning_effort=null, but V2 still reported
reasoning tokens in both live text probes. Total context includes messages and generation. Callers manage history.

## Client and examples

From backend Python code, pass ordered messages to the synchronous client.
Use a worker thread when calling from async code. Each call opens a client
and sends one non-streaming POST to /chat/completions with api-subscription-key.
Sarvam also supports bearer authentication for compatible tools. The wire
format requires no OpenAI client or account.

```python
from app.integrations.sarvam import Message, SarvamClient, structured
from pydantic import BaseModel, ConfigDict

client = SarvamClient()
history = [
    Message(role="system", content="Reply concisely."),
    Message(role="user", content="Say OK."),
]
reply = client.chat(history, max_tokens=128, temperature=0)
history.append(Message(role="assistant", content=reply.content))
history.append(Message(role="user", content="Was that an acknowledgement?"))

class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    acknowledged: bool

result = structured(client, history, Check, max_tokens=64, corrections=0)
confirmed = result.value.acknowledged
```

These examples consume credits when configured. The returned text comes from
choices[0].message.content. Only a nonempty assistant reply with finish_reason
stop is accepted. reply.metrics provides model, elapsed milliseconds including
backoff, attempt count and optional prompt, completion and total token counts.
result.calls retains metrics for each parsed completion including corrections.
Usage from unsuccessful transport calls is unknown.

## Structured output and failures

The provider supports response_format with json_schema or json_object. The
structured helper sends the Pydantic JSON schema with strict enabled and
validates returned JSON locally with strict types and unexpected fields forbidden.
Required fields must be present. Use explicit required fields and simple schemas.
One correction is allowed by default (0 to 2). Only validation error codes are
added to the prompt. Provider errors do not trigger correction. Each correction
can incur another billable request. No prompt-only fallback is attempted.
Sarvam supports tools and tool_choice with tool_calls in the reply. This
module does not execute tools or accept tool calls as text.

Catch SarvamError and inspect code and status. Local invalid input raises
Pydantic ValidationError or ValueError. Do not log raw requests or responses.

- Missing key fails locally. 401 and 403 signal authentication or access denial.
- 400, 402, 404, 413 and other permanent failures are returned without retry.
- Timeouts, transport errors, 429 and 500/502/503/504 use bounded exponential
  backoff starting at 0.5 seconds. Retry-After supports seconds and HTTP dates.
  Delays over 30 seconds return the error immediately. Redirects are disabled.
- Invalid envelopes, truncated text and exhausted schema corrections fail
  explicitly. No provider body is included in the error message.
- Transport retries can repeat a billed request. There is no global deadline,
  request queue, streaming, automatic context trimming or cost estimator.

## Live verification procedure

After securely configuring the key, set SARVAM_MAX_RETRIES to 0 for the probe.
Run the example once, stopping on the first failure. Verify OK and a true boolean.
Record only the returned model, latency, counts and success status. Restore the
normal retry setting. Never save the key, response headers or personal data.
The automated tests in backend/tests/test_sarvam.py use synthetic credentials
and HTTPX MockTransport exclusively.
