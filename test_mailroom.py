from datetime import date
from mailroom import load_subscribers, count_by_group, count_consented, subscribers_since, subscribers_from, next_send_date


subscribers = load_subscribers("data/subscribers.csv")


def test_total_is_24():
    assert len(subscribers) == 24


def test_daily_drinkers_is_8():
    counts = count_by_group(subscribers)
    assert counts["daily-drinkers"] == 8


def test_gift_buyers_is_8():
    counts = count_by_group(subscribers)
    assert counts["gift-buyers"] == 8


def test_tea_curious_is_8():
    counts = count_by_group(subscribers)
    assert counts["tea-curious"] == 8


def test_all_consented():
    assert count_consented(subscribers) == 24


def test_7_subscribers_since_30_days_of_oct_25():
    recent = subscribers_since(subscribers, 30, date(2026, 10, 25))
    assert len(recent) == 7


def test_12_subscribers_from_oct_1_to_nov_19():
    result = subscribers_from(subscribers, date(2026, 10, 1), date(2026, 11, 19))
    assert len(result) == 12


def test_7_subscribers_since_30_days_of_nov_20():
    recent = subscribers_since(subscribers, 30, date(2026, 11, 20))
    assert len(recent) == 7


def test_next_send_after_nov_20_is_dec_7():
    assert next_send_date(date(2026, 11, 20)) == date(2026, 12, 7)


def test_next_send_after_dec_7_is_jan_4():
    assert next_send_date(date(2026, 12, 7)) == date(2027, 1, 4)
