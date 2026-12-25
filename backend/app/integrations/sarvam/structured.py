from dataclasses import dataclass, field
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from .client import Message, Metrics, SarvamClient, SarvamError

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class StructuredResult(Generic[T]):
    value: T = field(repr=False)
    calls: tuple[Metrics, ...]


def structured(client: SarvamClient, messages: list[Message], schema: type[T], *,
               corrections: int = 1, max_tokens: int = 512,
               temperature: float = 0.0) -> StructuredResult[T]:
    """Retry only invalid generated JSON, never provider or access errors."""
    if type(corrections) is not int or not 0 <= corrections <= 2:
        raise ValueError("corrections must be between 0 and 2")
    history = list(messages)
    calls = []
    for attempt in range(corrections + 1):
        result = client.chat(history, schema=schema.model_json_schema(),
                             temperature=temperature, max_tokens=max_tokens)
        calls.append(result.metrics)
        try:
            value = schema.model_validate_json(result.content, strict=True, extra="forbid")
        except ValidationError as exc:
            codes = sorted({item["type"] for item in exc.errors(include_input=False)})
        else:
            return StructuredResult(value, tuple(calls))
        if attempt < corrections:
            history.append(Message(
                role="user",
                content="Return corrected JSON only. Check required fields and types. "
                        "Validation errors: " + ", ".join(codes[:5]),
            ))
    raise SarvamError("structured_validation_failed")
