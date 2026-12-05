import json
import os

from mailroom.models import Subscriber, Issue, Problem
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


def write_plan(entries: list[dict[str, str]], run_date: str, outbox: str) -> None:
    os.makedirs(outbox, exist_ok=True)
    path = outbox + "/plan.json"
    plan = {"run_date": run_date, "entries": entries}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)
