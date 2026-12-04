from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, field_validator

VALID_GROUPS = ["tea-curious", "gift-buyers", "daily-drinkers"]


class Subscriber(BaseModel):
    first_name: str
    last_name: str
    email: str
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

    @field_validator("email")
    @classmethod
    def email_not_empty(cls, v: str) -> str:
        if v.strip() == "":
            raise ValueError("email must not be empty")
        return v

    @field_validator("consent")
    @classmethod
    def consent_not_empty(cls, v: str) -> str:
        if v.strip() == "":
            raise ValueError("consent must not be empty")
        return v

    @field_validator("joined_on", mode="before")
    @classmethod
    def joined_on_valid_date(cls, v: str) -> str:
        try:
            date.fromisoformat(v)
            return v
        except ValueError:
            pass
        parts = v.split("/")
        if len(parts) == 3:
            try:
                d = date(int(parts[2]), int(parts[1]), int(parts[0]))
                return d.isoformat()
            except ValueError:
                pass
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
