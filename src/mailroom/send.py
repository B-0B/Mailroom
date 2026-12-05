import json
import os

from datetime import date

from pydantic import ValidationError

from mailroom.models import Subscriber, Issue, Problem, PlanEntry, PlanProblem
from mailroom.checks import check_issue_lines


def build_plan(subscribers: list[Subscriber], issue: Issue, company_address: str, unsubscribe_url: str) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for sub in subscribers:
        text = issue.personalize(sub.first_name)
        text = text.replace("{{company_address}}", company_address)
        text = text.replace("{{unsubscribe_url}}", unsubscribe_url)
        entries.append({
            "to": sub.email,
            "subject": issue.subject,
            "text": text,
        })
    return entries


def check_and_write_plan(issue: Issue, subscribers: list[Subscriber], run_date: str, company_address: str, unsubscribe_url: str, outbox: str) -> list[Problem]:
    problems = check_issue_lines(issue)
    if len(problems) > 0:
        return problems
    entries = build_plan(subscribers, issue, company_address, unsubscribe_url)
    write_plan(entries, run_date, outbox)
    return []


def check_plan(path: str) -> tuple[int, list[PlanProblem]]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    problems: list[PlanProblem] = []
    run_date_str = data["run_date"]
    try:
        date.fromisoformat(run_date_str)
    except ValueError:
        problems.append(PlanProblem(entry=0, address="", field="run_date", message="invalid date: " + run_date_str))
    entries = data["entries"]
    for i in range(len(entries)):
        entry = entries[i]
        address = entry["to"]
        try:
            PlanEntry(
                to=entry["to"],
                subject=entry["subject"],
                text=entry["text"],
            )
        except ValidationError as e:
            for error in e.errors():
                field = str(error["loc"][0])
                msg = str(error["msg"])
                if msg.startswith("Value error, "):
                    msg = msg[len("Value error, "):]
                problems.append(PlanProblem(entry=i + 1, address=address, field=field, message=msg))
    return len(entries), problems


def write_plan(entries: list[dict[str, str]], run_date: str, outbox: str) -> None:
    os.makedirs(outbox, exist_ok=True)
    path = outbox + "/plan.json"
    plan = {"run_date": run_date, "entries": entries}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)
