import csv
from datetime import date, timedelta

from pydantic import ValidationError

from mailroom.models import Subscriber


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


def import_subscribers(path: str, run_date: date) -> tuple[list[Subscriber], list[tuple[str, str]]]:
    accepted: list[Subscriber] = []
    rejected: list[tuple[str, str]] = []
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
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
                name = row["first_name"] + " " + row["last_name"]
                msg = str(e.errors()[0]["msg"])
                if msg.startswith("Value error, "):
                    msg = msg[len("Value error, "):]
                rejected.append((name, msg))
                continue
            name = sub.first_name + " " + sub.last_name
            if not sub.email.endswith("@example.com"):
                rejected.append((name, "email must be at @example.com"))
            elif date.fromisoformat(sub.joined_on) > run_date:
                rejected.append((name, "joined after run date"))
            else:
                accepted.append(sub)
    return accepted, rejected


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
