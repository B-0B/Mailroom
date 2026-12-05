from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, EmailStr, field_validator

VALID_GROUPS = ["tea-curious", "gift-buyers", "daily-drinkers"]


class Subscriber(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    group: str
    joined_on: str
    consent: str

    @property
    def full_name(self) -> str:
        return self.first_name + " " + self.last_name

    @field_validator("group")
    @classmethod
    def group_must_be_valid(cls, v: str) -> str:
        if v not in VALID_GROUPS:
            raise ValueError("group must be one of: " + ", ".join(VALID_GROUPS))
        return v

    @field_validator("consent")
    @classmethod
    def consent_not_empty(cls, v: str) -> str:
        if v.strip() == "":
            raise ValueError("consent must not be empty")
        return v

    @field_validator("joined_on")
    @classmethod
    def joined_on_valid_date(cls, v: str) -> str:
        try:
            date.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError("invalid date: " + v)


@dataclass
class Issue:
    subject: str
    preview: str
    body: str
    links: list[str]
    lines: list[str]

    def personalize(self, first_name: str) -> str:
        return self.body.replace("{{first_name}}", first_name)


@dataclass
class Problem:
    line: int
    message: str


@dataclass
class RowProblem:
    row: int
    name: str
    field: str
    message: str


class PlanEntry(BaseModel):
    to: EmailStr
    subject: str
    text: str

    @field_validator("subject")
    @classmethod
    def subject_max_50(cls, v: str) -> str:
        if len(v) > 50:
            raise ValueError("Subject is longer than 50 characters")
        return v


@dataclass
class PlanProblem:
    entry: int
    address: str
    field: str
    message: str
