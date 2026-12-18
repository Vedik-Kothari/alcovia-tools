import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Role = Literal["teen", "parent", "coach"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Call(Model):
    caller_id: str = Field(min_length=1)
    role: Role
    args: dict


class Students(Model):
    name: Text | None = Field(None, description="Optional partial or full student name.")


class Student(Model):
    student_id: str = Field(min_length=1, description="Exact student_id from list_students.")


class Sessions(Student):
    status: Literal["upcoming", "past"] | None = Field(
        None, description="Omit for all, including cancelled bookings."
    )


class Progress(Student):
    start: date | None = Field(None, alias="from", description="Inclusive first day, YYYY-MM-DD.")
    to: date | None = Field(None, description="Inclusive last day, YYYY-MM-DD.")

    @field_validator("start", "to", mode="before")
    @classmethod
    def parse_day(cls, value):
        if value is None:
            return None
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Expected ISO date")
        return date.fromisoformat(value)

    @model_validator(mode="after")
    def ordered(self):
        if self.start and self.to and self.start > self.to:
            raise ValueError("Reversed range")
        return self


class Search(Model):
    query: Text = Field(description="One program policy question or topic, e.g. refund policy.")


class Move(Model):
    session_id: str = Field(
        min_length=1, description="Exact upcoming session_id from list_sessions."
    )
    new_datetime: datetime = Field(
        description="Confirmed ISO time with offset, e.g. 2026-12-28T17:30:00+05:30."
    )

    @field_validator("new_datetime", mode="before")
    @classmethod
    def parse_time(cls, value):
        pattern = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]{1,6})?)?(Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ValueError("Expected offset datetime")
        return datetime.fromisoformat(value)


class Escalation(Student):
    reason: Text = Field(description="Short issue label, e.g. mentor_change.")
    summary: Text = Field(description="Known facts and requested outcome for this student only.")


class Feedback(Student):
    text: Text = Field(description="The caller's feedback or complaint in their own words.")
