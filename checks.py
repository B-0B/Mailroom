from datetime import date
from mailroom import load_subscribers, count_by_group, count_consented, subscribers_since, subscribers_from, next_send_date

subscribers = load_subscribers("data/subscribers.csv")

assert len(subscribers) == 24, f"Expected 24 total, got {len(subscribers)}"

counts = count_by_group(subscribers)

assert counts["daily-drinkers"] == 8, f"Expected 8 daily-drinkers, got {counts['daily-drinkers']}"
assert counts["gift-buyers"] == 8, f"Expected 8 gift-buyers, got {counts['gift-buyers']}"
assert counts["tea-curious"] == 8, f"Expected 8 tea-curious, got {counts['tea-curious']}"

assert count_consented(subscribers) == 24, f"Expected 24 consented, got {count_consented(subscribers)}"

run_date_oct = date(2026, 10, 25)
recent_oct = subscribers_since(subscribers, 30, run_date_oct)
assert len(recent_oct) == 7, f"Expected 7 since 30 days of Oct 25, got {len(recent_oct)}"

run_date_nov19 = date(2026, 11, 19)
from_oct1 = subscribers_from(subscribers, date(2026, 10, 1), run_date_nov19)
assert len(from_oct1) == 12, f"Expected 12 from Oct 1, got {len(from_oct1)}"

run_date_nov = date(2026, 11, 20)
recent = subscribers_since(subscribers, 30, run_date_nov)
assert len(recent) == 7, f"Expected 7 since 30 days, got {len(recent)}"

assert next_send_date(run_date_nov) == date(2026, 12, 7), f"Expected 2026-12-07, got {next_send_date(run_date_nov)}"

run_date_dec = date(2026, 12, 7)
assert next_send_date(run_date_dec) == date(2027, 1, 4), f"Expected 2027-01-04, got {next_send_date(run_date_dec)}"

print("All checks passed!")
