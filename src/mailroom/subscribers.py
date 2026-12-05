import csv
from datetime import date, timedelta

from pydantic import ValidationError

from mailroom.models import Subscriber, RowProblem

EXPECTED_COLUMNS = ["first_name", "last_name", "email", "group", "joined_on", "consent"]


def load_subscribers(path: str) -> list[Subscriber]:
    with open(path, encoding="utf-8") as f:
        rows = csv.DictReader(f)
        result: list[Subscriber] = []
        for row in rows:
            result.append(Subscriber(
                first_name=row["first_name"],
                last_name=row["last_name"],
                email=row["email"],
                group=row["group"],
                joined_on=row["joined_on"],
                consent=row["consent"],
            ))
        return result


def check_columns(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if set(reader.fieldnames or []) != set(EXPECTED_COLUMNS):
            return "Wrong columns: expected " + ",".join(EXPECTED_COLUMNS)
    return ""


def import_subscribers(path: str, run_date: date) -> tuple[list[Subscriber], list[RowProblem]]:
    accepted: list[Subscriber] = []
    problems: list[RowProblem] = []
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        row_num = 1
        for row in reader:
            row_num = row_num + 1
            row_problems: list[RowProblem] = []
            first = row["first_name"].strip()
            last = row["last_name"].strip()
            if first == "" and last == "":
                name = ""
            else:
                name = row["first_name"] + " " + row["last_name"]
            email_empty = row["email"].strip() == ""
            if email_empty:
                row_problems.append(RowProblem(row=row_num, name=name, field="email", message="email must not be empty"))
            try:
                sub = Subscriber(
                    first_name=row["first_name"],
                    last_name=row["last_name"],
                    email=row["email"],
                    group=row["group"],
                    joined_on=row["joined_on"],
                    consent=row["consent"],
                )
            except ValidationError as e:
                for error in e.errors():
                    field = str(error["loc"][0])
                    if field == "email" and email_empty:
                        continue
                    msg = str(error["msg"])
                    if msg.startswith("Value error, "):
                        msg = msg[len("Value error, "):]
                    row_problems.append(RowProblem(row=row_num, name=name, field=field, message=msg))
                problems = problems + row_problems
                continue
            if not sub.email.endswith("@example.com"):
                row_problems.append(RowProblem(row=row_num, name=name, field="email", message="email must be at @example.com"))
            if date.fromisoformat(sub.joined_on) > run_date:
                row_problems.append(RowProblem(row=row_num, name=name, field="joined_on", message="joined after run date"))
            if len(row_problems) > 0:
                problems = problems + row_problems
            else:
                accepted.append(sub)
    return accepted, problems


def count_by_group(subscribers: list[Subscriber]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for subscriber in subscribers:
        group = subscriber.group
        if group in counts:
            counts[group] = counts[group] + 1
        else:
            counts[group] = 1
    return counts


def count_consented(subscribers: list[Subscriber]) -> int:
    count = 0
    for subscriber in subscribers:
        if subscriber.consent != "":
            count = count + 1
    return count


def subscribers_since(subscribers: list[Subscriber], days: int, run_date: date) -> list[Subscriber]:
    cutoff = run_date - timedelta(days=days)
    result: list[Subscriber] = []
    for subscriber in subscribers:
        joined = date.fromisoformat(subscriber.joined_on)
        if joined >= cutoff and joined <= run_date:
            result.append(subscriber)
    return result


def subscribers_from(subscribers: list[Subscriber], since_date: date, run_date: date) -> list[Subscriber]:
    result: list[Subscriber] = []
    for subscriber in subscribers:
        joined = date.fromisoformat(subscriber.joined_on)
        if joined >= since_date and joined <= run_date:
            result.append(subscriber)
    return result
