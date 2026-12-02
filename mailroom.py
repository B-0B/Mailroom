import csv
import sys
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


def next_send_date(run_date: date) -> date:
    if run_date.month == 12:
        first_of_next = date(run_date.year + 1, 1, 1)
    else:
        first_of_next = date(run_date.year, run_date.month + 1, 1)
    day = first_of_next
    while day.weekday() != 0:
        day = day + timedelta(days=1)
    return day


def check_subject(issue_text: str) -> list[str]:
    problems: list[str] = []
    lines = issue_text.split("\n")
    subject_line = ""
    count = 0
    for line in lines:
        if line.startswith("Subject:"):
            subject_line = line
            count = count + 1
    if count == 0:
        problems.append("Subject line is missing")
        return problems
    if count > 1:
        problems.append("More than one Subject line")
        return problems
    subject = subject_line[len("Subject:"):].strip()
    if subject == "":
        problems.append("Subject is empty")
        return problems
    if len(subject) > 50:
        problems.append("Subject is longer than 50 characters")
    return problems


def check_issue(issue_text: str) -> list[str]:
    problems = check_subject(issue_text)
    lines = issue_text.split("\n")
    preview_found = False
    for line in lines:
        if line.startswith("Preview:"):
            preview = line[len("Preview:"):].strip()
            if len(preview) > 90:
                problems.append("Preview is longer than 90 characters")
            preview_found = True
            break
    if "{{first_name}}" not in issue_text:
        problems.append("Greeting with {{first_name}} is missing")
    link_count = 0
    for line in lines:
        if "](http" in line:
            link_count = link_count + 1
    if link_count > 1:
        problems.append("More than one link")
    has_because = False
    has_unsubscribe = False
    for line in lines:
        if line.startswith("You're getting this because"):
            has_because = True
        if "Unsubscribe: {{unsubscribe_url}}" in line:
            has_unsubscribe = True
    if not has_because or not has_unsubscribe:
        problems.append("Footer is missing")
    return problems


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: mailroom <command>")
        return

    command = sys.argv[1]
    run_date = date.today()
    since_days = 0
    since_date = ""

    i = 2
    while i < len(sys.argv):
        if sys.argv[i] == "--run-date":
            run_date = date.fromisoformat(sys.argv[i + 1])
            i = i + 2
        elif sys.argv[i] == "--since-days":
            since_days = int(sys.argv[i + 1])
            i = i + 2
        elif sys.argv[i] == "--since":
            since_date = sys.argv[i + 1]
            i = i + 2
        else:
            i = i + 1

    if command == "subscribers":
        subscribers = load_subscribers("data/subscribers.csv")
        if since_date != "":
            subscribers = subscribers_from(subscribers, date.fromisoformat(since_date), run_date)
            print(f"Since {since_date} (to {run_date}): {len(subscribers)}")
        elif since_days > 0:
            subscribers = subscribers_since(subscribers, since_days, run_date)
            print(f"Since {since_days} days (from {run_date}): {len(subscribers)}")
        else:
            print(f"Total: {len(subscribers)}")
            print(f"Consented: {count_consented(subscribers)}")
            counts = count_by_group(subscribers)
            for group in counts:
                print(f"  {group}: {counts[group]}")
    elif command == "next-send":
        print(next_send_date(run_date))
    elif command == "check":
        if len(sys.argv) < 3:
            print("Usage: mailroom check <issue-file>")
            sys.exit(1)
        with open(sys.argv[2], encoding="utf-8") as f:
            text = f.read()
        problems = check_issue(text)
        if len(problems) == 0:
            print("OK")
        else:
            for problem in problems:
                print(problem)
            sys.exit(1)
    else:
        print(f"Unknown command: {command}")


if __name__ == "__main__":
    main()
