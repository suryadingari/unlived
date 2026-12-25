from datetime import date, datetime, time
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


class Payload(BaseModel):
    model_config = ConfigDict(
        extra="forbid", from_attributes=True, str_strip_whitespace=True
    )


def valid_zone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError, OSError):
        raise ValueError("Use an IANA timezone identifier") from None
    return name


def minute_time(value: time) -> time:
    if value.tzinfo or value.second or value.microsecond:
        raise ValueError("Use local times with minute precision")
    return value


Clock = Annotated[time, AfterValidator(minute_time)]
Day = Annotated[int, Field(ge=0, le=6, strict=True)]
Description = Annotated[str, Field(max_length=2000, pattern=r"^[^\x00]*$")]
Label = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00]+$")]


class Profile(Payload):
    occupation: str = Field(min_length=1, max_length=120, pattern=r"^[^\x00]+$")
    timezone: Annotated[str, Field(max_length=128), AfterValidator(valid_zone)]
    preferred_language: str = Field(min_length=1, max_length=50, pattern=r"^[^\x00]+$")
    description: Description | None = None


class ProfileView(Profile):
    full_name: str
    email: str
    onboarding_completed: bool


def minute(t: time) -> int:
    return t.hour * 60 + t.minute


def span(start: time, end: time) -> range:
    first = minute(start)
    length = (minute(end) - first) % 1440
    if not length:
        raise ValueError("Start and end must differ")
    return range(first, first + length)


class Interval(Payload):
    start: Clock
    end: Clock

    def minutes(self) -> set[int]:
        return {m % 1440 for m in span(self.start, self.end)}


class Activity(Interval):
    kind: Literal["work", "college", "breakfast", "lunch", "dinner", "exercise",
                  "leisure", "rest", "productive"]


def unique_minutes(periods: list) -> set[int]:
    result: set[int] = set()
    for period in periods:
        minutes = period.minutes()
        if result & minutes:
            raise ValueError("Intervals overlap")
        result.update(minutes)
    return result


class Preferences(Payload):
    preferred_hours: list[Interval] = Field(default_factory=list, max_length=48)
    distractions: list[Label] = Field(default_factory=list, max_length=50)
    focus_minutes: int = Field(default=25, ge=1, le=240, strict=True)
    break_minutes: int = Field(default=5, ge=1, le=120, strict=True)
    motivation_style: Label = "encouraging"
    notifications: dict[Label, bool] = Field(default_factory=dict, max_length=32)
    autonomy: Literal["manual", "suggest", "internal"] = "manual"
    require_approval: bool = Field(default=True, strict=True)

    @model_validator(mode="after")
    def validate_preferences(self):
        unique_minutes(self.preferred_hours)
        if not self.require_approval and self.autonomy != "internal":
            raise ValueError("Only internal actions may be automated")
        return self

    def needs_approval(self, *, external: bool, sensitive: bool) -> bool:
        return external or sensitive or self.autonomy != "internal" or self.require_approval


class Routine(Payload):
    weekday: Day
    wake_time: Clock
    sleep_time: Clock
    intervals: list[Activity] = Field(default_factory=list, max_length=96)

    @model_validator(mode="after")
    def validate_intervals(self):
        awake = {m % 1440 for m in span(self.wake_time, self.sleep_time)}
        if not unique_minutes(self.intervals) <= awake:
            raise ValueError("Activities must fit inside waking hours")
        return self


class Commitment(Payload):
    title: str = Field(min_length=1, max_length=150, pattern=r"^[^\x00]+$")
    category: Label
    description: Description | None = None
    weekday: Day | None = None
    on_date: date | None = None
    start_time: Clock
    end_time: Clock

    @model_validator(mode="after")
    def validate_schedule(self):
        if (self.weekday is None) == (self.on_date is None):
            raise ValueError("Supply either weekday or on_date")
        span(self.start_time, self.end_time)
        return self


class CommitmentView(Commitment):
    id: int


class Progress(Payload):
    completed: bool
    missing: list[str]


class Window(Payload):
    start: datetime
    end: datetime


class Availability(Payload):
    day: date
    timezone: str
    windows: list[Window]
    total_minutes: int
