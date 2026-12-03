import csv
from datetime import date, timedelta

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
