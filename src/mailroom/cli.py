import sys
from datetime import date

from mailroom.subscribers import load_subscribers, count_by_group, count_consented, subscribers_since, subscribers_from, import_subscribers
from mailroom.dates import next_send_date
from mailroom.checks import check_issue_lines
from mailroom.issues import load_issue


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
            try:
                run_date = date.fromisoformat(sys.argv[i + 1])
            except ValueError:
                print("Run date must be a real date in YYYY-MM-DD form: " + sys.argv[i + 1])
                sys.exit(2)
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
            try:
                since = date.fromisoformat(since_date)
            except ValueError:
                print("Since date must be a real date in YYYY-MM-DD form: " + since_date)
                sys.exit(2)
            subscribers = subscribers_from(subscribers, since, run_date)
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
        try:
            issue = load_issue(sys.argv[2])
        except FileNotFoundError:
            print("File not found: " + sys.argv[2])
            sys.exit(2)
        results = check_issue_lines(issue)
        if len(results) == 0:
            print("OK")
        else:
            for result in results:
                print(f"Line {result.line}: {result.message}")
            sys.exit(1)
    elif command == "import":
        if len(sys.argv) < 3:
            print("Usage: mailroom import <file>")
            sys.exit(1)
        try:
            accepted, problems = import_subscribers(sys.argv[2], run_date)
        except FileNotFoundError:
            print("File not found: " + sys.argv[2])
            sys.exit(2)
        except ValueError as e:
            print(str(e))
            sys.exit(2)
        for sub in accepted:
            print(f"Accepted: {sub.full_name}")
        for problem in problems:
            if problem.name == "":
                print(f"Row {problem.row}, {problem.field}: {problem.message}")
            else:
                print(f"Row {problem.row} ({problem.name}), {problem.field}: {problem.message}")
        if len(problems) > 0:
            sys.exit(1)
    else:
        print(f"Unknown command: {command}")


if __name__ == "__main__":
    main()
