import csv
import sys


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


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: mailroom <command>")
        return

    command = sys.argv[1]

    if command == "subscribers":
        subscribers = load_subscribers("data/subscribers.csv")
        print(f"Total: {len(subscribers)}")
        print(f"Consented: {count_consented(subscribers)}")
        counts = count_by_group(subscribers)
        for group in counts:
            print(f"  {group}: {counts[group]}")
    else:
        print(f"Unknown command: {command}")


if __name__ == "__main__":
    main()
