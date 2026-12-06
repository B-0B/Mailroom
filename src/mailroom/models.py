from dataclasses import dataclass, field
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


def check_subject_length(subject: str) -> str:
    if len(subject) > 50:
        return "Subject is longer than 50 characters"
    return ""


@dataclass
class SendResult:
    message: str
    exit_code: int
    retries: list[str] = field(default_factory=list)


class PostEmailResponse(BaseModel):
    id: str


class GetEmailResponse(BaseModel):
    status: str
    created_at: str


class PlanEntry(BaseModel):
    to: EmailStr
    subject: str
    text: str

    @field_validator("subject")
    @classmethod
    def subject_max_50(cls, v: str) -> str:
        problem = check_subject_length(v)
        if problem != "":
            raise ValueError(problem)
        return v


class Plan(BaseModel):
    run_date: str
    entries: list[PlanEntry]

    @field_validator("run_date")
    @classmethod
    def run_date_valid(cls, v: str) -> str:
        try:
            date.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError("invalid date: " + v)


@dataclass
class PlanProblem:
    entry: int
    address: str
    field: str
    message: str
