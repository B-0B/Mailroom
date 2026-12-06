import argparse
import asyncio
import json
import os
import sys
import time
from datetime import date

from mailroom.subscribers import load_subscribers, count_by_group, count_consented, subscribers_since, subscribers_from, import_subscribers, check_columns
from mailroom.dates import next_send_date
from mailroom.checks import check_issue_lines
from mailroom.issues import load_issue
from mailroom.send import check_and_write_plan, check_plan, read_plan_file, check_send_url, check_recipient, build_single_email, build_plan, post_email, get_email, send_all, send_all_async


def main() -> None:
    parser = argparse.ArgumentParser(prog="mailroom")
    subs = parser.add_subparsers(dest="command", required=True)

    sub_subscribers = subs.add_parser("subscribers")
    sub_subscribers.add_argument("--run-date", default="")
    sub_subscribers.add_argument("--since-days", type=int, default=0)
    sub_subscribers.add_argument("--since", default="")

    sub_next = subs.add_parser("next-send")
    sub_next.add_argument("--run-date", default="")

    sub_check = subs.add_parser("check")
    sub_check.add_argument("file")
    sub_check.add_argument("--run-date", default="")

    sub_import = subs.add_parser("import")
    sub_import.add_argument("file")
    sub_import.add_argument("--run-date", default="")
    sub_import.add_argument("--strict", action="store_true")

    sub_send = subs.add_parser("send")
    sub_send.add_argument("file", nargs="?", default="")
    sub_send.add_argument("--dry-run", action="store_true")
    sub_send.add_argument("--from-plan", action="store_true")
    sub_send.add_argument("--run-date", default="")
    sub_send.add_argument("--latency", type=float, default=0.0)
    sub_send.add_argument("--at-once", type=int, default=0)

    sub_send_one = subs.add_parser("send-one")
    sub_send_one.add_argument("file")
    sub_send_one.add_argument("--to", required=True)
    sub_send_one.add_argument("--run-date", default="")

    sub_status = subs.add_parser("status")
    sub_status.add_argument("id")

    args = parser.parse_args()

    run_date = date.today()
    if hasattr(args, "run_date") and args.run_date != "":
        try:
            run_date = date.fromisoformat(args.run_date)
        except ValueError:
            print("Run date must be a real date in YYYY-MM-DD form: " + args.run_date)
            sys.exit(2)

    if args.command == "subscribers":
        subscribers = load_subscribers("data/subscribers.csv")
        if args.since != "":
            try:
                since = date.fromisoformat(args.since)
            except ValueError:
                print("Since date must be a real date in YYYY-MM-DD form: " + args.since)
                sys.exit(2)
            subscribers = subscribers_from(subscribers, since, run_date)
            print(f"Since {args.since} (to {run_date}): {len(subscribers)}")
        elif args.since_days > 0:
            subscribers = subscribers_since(subscribers, args.since_days, run_date)
            print(f"Since {args.since_days} days (from {run_date}): {len(subscribers)}")
        else:
            print(f"Total: {len(subscribers)}")
            print(f"Consented: {count_consented(subscribers)}")
            counts = count_by_group(subscribers)
            for group in counts:
                print(f"  {group}: {counts[group]}")
    elif args.command == "next-send":
        print(next_send_date(run_date))
    elif args.command == "check":
        try:
            issue = load_issue(args.file)
        except FileNotFoundError:
            print("File not found: " + args.file)
            sys.exit(2)
        results = check_issue_lines(issue)
        if len(results) == 0:
            print("OK")
        else:
            for result in results:
                print(f"Line {result.line}: {result.message}")
            sys.exit(1)
    elif args.command == "import":
        try:
            column_problem = check_columns(args.file)
        except FileNotFoundError:
            print("File not found: " + args.file)
            sys.exit(2)
        if column_problem != "":
            print(column_problem)
            sys.exit(2)
        accepted, problems = import_subscribers(args.file, run_date)
        if args.strict and len(problems) > 0:
            p = problems[0]
            if p.name == "":
                print(f"Row {p.row}, {p.field}: {p.message}")
            else:
                print(f"Row {p.row} ({p.name}), {p.field}: {p.message}")
            sys.exit(1)
        for sub in accepted:
            print(f"Accepted: {sub.full_name}")
        for problem in problems:
            if problem.name == "":
                print(f"Row {problem.row}, {problem.field}: {problem.message}")
            else:
                print(f"Row {problem.row} ({problem.name}), {problem.field}: {problem.message}")
        if len(problems) > 0:
            sys.exit(1)
    elif args.command == "send":
        if args.from_plan:
            try:
                message = read_plan_file("outbox/plan.json")
            except FileNotFoundError:
                print("File not found: outbox/plan.json")
                sys.exit(2)
            except json.JSONDecodeError:
                print("Plan is not valid JSON: outbox/plan.json")
                sys.exit(2)
            if message != "":
                print(message)
                sys.exit(2)
            count, plan_problems = check_plan("outbox/plan.json")
            if len(plan_problems) > 0:
                for p in plan_problems:
                    if p.entry == 0:
                        print(f"Plan, {p.field}: {p.message}")
                    else:
                        print(f"Entry {p.entry} ({p.address}), {p.field}: {p.message}")
                sys.exit(1)
            print(f"Plan OK: {count} entries")
        else:
            if args.file == "":
                print("Usage: mailroom send <file> --dry-run --run-date <date>")
                sys.exit(2)
            try:
                issue = load_issue(args.file)
            except FileNotFoundError:
                print("File not found: " + args.file)
                sys.exit(2)
            subscribers = load_subscribers("data/subscribers.csv")
            if args.dry_run:
                results = check_and_write_plan(issue, subscribers, str(run_date), "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe", "outbox")
                if len(results) > 0:
                    for result in results:
                        print(f"Line {result.line}: {result.message}")
                    sys.exit(1)
                print(f"Wrote {len(subscribers)} entries to outbox/plan.json")
            else:
                check_results = check_issue_lines(issue)
                if len(check_results) > 0:
                    for result in check_results:
                        print(f"Line {result.line}: {result.message}")
                    sys.exit(1)
                api_url = os.environ.get("RESEND_API_URL", "http://localhost:4000")
                api_key = os.environ.get("RESEND_API_KEY", "re_practice")
                url_problem = check_send_url(api_url)
                if url_problem != "":
                    print(url_problem)
                    sys.exit(2)
                entries = build_plan(subscribers, issue, "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe")
                for entry in entries:
                    recipient_problem = check_recipient(entry["to"])
                    if recipient_problem != "":
                        print(recipient_problem)
                        sys.exit(2)
                start = time.perf_counter()
                if args.at_once > 0:
                    send_results = asyncio.run(send_all_async(api_url, api_key, entries, args.latency, args.at_once))
                else:
                    send_results = send_all(api_url, api_key, entries, args.latency)
                elapsed = time.perf_counter() - start
                had_error = False
                for i, (body, result) in enumerate(send_results):
                    for line in result.retries:
                        print(line)
                    if body is not None:
                        print(f"{i + 1}/{len(entries)}: {entries[i]['to']} -> {body.id}")
                    else:
                        print(f"{i + 1}/{len(entries)}: {entries[i]['to']} FAILED: {result.message}")
                        had_error = True
                print(f"Sent {len(entries)} emails in {elapsed:.1f}s")
                if had_error:
                    sys.exit(1)
    elif args.command == "send-one":
        api_url = os.environ.get("RESEND_API_URL", "http://localhost:4000")
        api_key = os.environ.get("RESEND_API_KEY", "re_practice")
        url_problem = check_send_url(api_url)
        if url_problem != "":
            print(url_problem)
            sys.exit(2)
        recipient_problem = check_recipient(args.to)
        if recipient_problem != "":
            print(recipient_problem)
            sys.exit(2)
        try:
            issue = load_issue(args.file)
        except FileNotFoundError:
            print("File not found: " + args.file)
            sys.exit(2)
        results = check_issue_lines(issue)
        if len(results) > 0:
            for result in results:
                print(f"Line {result.line}: {result.message}")
            sys.exit(1)
        email = build_single_email(issue, args.to, "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe")
        body, result = post_email(api_url, api_key, email)
        for line in result.retries:
            print(line)
        if body is None:
            print(result.message)
            sys.exit(result.exit_code)
        print(f"Status: 200")
        print(f"ID: {body.id}")
        get_body, get_result = get_email(api_url, api_key, body.id)
        if get_body is None:
            print(get_result.message)
            sys.exit(get_result.exit_code)
        print(f"Email status: {get_body.status}")
        print(f"Created: {get_body.created_at}")
    elif args.command == "status":
        api_url = os.environ.get("RESEND_API_URL", "http://localhost:4000")
        api_key = os.environ.get("RESEND_API_KEY", "re_practice")
        url_problem = check_send_url(api_url)
        if url_problem != "":
            print(url_problem)
            sys.exit(2)
        body, result = get_email(api_url, api_key, args.id)
        if body is None:
            print(result.message)
            sys.exit(result.exit_code)
        print(f"Status: {body.status}")
        print(f"Created: {body.created_at}")


if __name__ == "__main__":
    main()
