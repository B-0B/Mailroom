import csv
from datetime import date, timedelta


def load_subscribers(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def count_by_group(subscribers: list[dict]) -> dict:
    counts: dict = {}
    for row in subscribers:
        group = row["group"]
        if group in counts:
            counts[group] = counts[group] + 1
        else:
            counts[group] = 1
    return counts


def count_consented(subscribers: list[dict]) -> int:
    count = 0
    for row in subscribers:
        if row["consent"] != "":
            count = count + 1
    return count


def subscribers_since(subscribers: list[dict], days: int, run_date: date) -> list[dict]:
    cutoff = run_date - timedelta(days=days)
    result: list[dict] = []
    for row in subscribers:
        joined = date.fromisoformat(row["joined_on"])
        if joined >= cutoff and joined <= run_date:
            result.append(row)
    return result


def subscribers_from(subscribers: list[dict], since_date: date, run_date: date) -> list[dict]:
    result: list[dict] = []
    for row in subscribers:
        joined = date.fromisoformat(row["joined_on"])
        if joined >= since_date and joined <= run_date:
            result.append(row)
    return result
