from dataclasses import dataclass


@dataclass
class Subscriber:
    first_name: str
    last_name: str
    email: str
    group: str
    joined_on: str
    consent: str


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
