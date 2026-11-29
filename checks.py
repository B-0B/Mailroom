from mailroom import load_subscribers, count_by_group

subscribers = load_subscribers("data/subscribers.csv")

assert len(subscribers) == 24, f"Expected 24 total, got {len(subscribers)}"

counts = count_by_group(subscribers)

assert counts["daily-drinkers"] == 8, f"Expected 8 daily-drinkers, got {counts['daily-drinkers']}"
assert counts["gift-buyers"] == 8, f"Expected 8 gift-buyers, got {counts['gift-buyers']}"
assert counts["tea-curious"] == 8, f"Expected 8 tea-curious, got {counts['tea-curious']}"

print("All checks passed!")
