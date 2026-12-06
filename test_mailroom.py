import json
import os
import subprocess
import time
from datetime import date

import httpx
from mailroom.subscribers import load_subscribers, count_by_group, count_consented, subscribers_since, subscribers_from, import_subscribers, check_columns
from mailroom.models import RowProblem, SendResult
from mailroom.dates import next_send_date
from mailroom.checks import check_subject, check_issue, check_issue_lines
from mailroom.issues import load_issue, parse_issue
from mailroom.send import build_plan, write_plan, check_and_write_plan, check_plan, read_plan_file, check_send_url, check_recipient, build_single_email, post_email, get_email, make_idempotency_key, send_all


class FakeResponse:
    def __init__(self, status_code: int, body: object) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> object:
        return self._body


class FakeBadJsonResponse:
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code

    def json(self) -> dict[str, str]:
        raise json.JSONDecodeError("bad json", "", 0)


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


def test_subject_ok_42_chars():
    text = "Subject: Aqura Solutions is starting a web service.\nPreview: test\n"
    assert check_subject(parse_issue(text)) == []


def test_subject_ok_at_50_chars():
    text = "Subject: Aqura Solutions is starting a web creation service\nPreview: test\n"
    assert check_subject(parse_issue(text)) == []


def test_subject_too_long_51_chars():
    text = "Subject: Aqura Solutions is starting a web creation service.\nPreview: test\n"
    assert check_subject(parse_issue(text)) == ["Subject is longer than 50 characters"]


def test_subject_empty():
    text = "Subject:\nPreview: test\n"
    assert check_subject(parse_issue(text)) == ["Subject is empty"]


def test_subject_only_spaces():
    text = "Subject:            \nPreview: test\n"
    assert check_subject(parse_issue(text)) == ["Subject is empty"]


def test_subject_missing():
    text = "Preview: test\n"
    assert check_subject(parse_issue(text)) == ["Subject line is missing"]


def test_subject_two_subject_lines():
    text = "Subject: Aqura Solutions is starting a web service.\nSubject: Aqura Solutions now builds websites\nPreview: test\n"
    assert check_subject(parse_issue(text)) == ["More than one Subject line"]


def test_subject_emoji_51_code_points_but_50_visible():
    text = "Subject: 👍🏽 Thanks for joining Aqura Solutions web service!!\nPreview: test\n"
    assert check_subject(parse_issue(text)) == ["Subject is longer than 50 characters"]


def test_subject_not_at_start():
    text = "Aqura Solutions Subject: is starting a web service.\nPreview: test\n"
    assert check_subject(parse_issue(text)) == ["Subject line is missing"]


def test_issue_01_no_problems():
    with open("issues/issue-01.md", encoding="utf-8") as f:
        text = f.read()
    assert check_issue(parse_issue(text)) == []


def test_preview_ok_at_90_chars():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free now.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == []


def test_preview_too_long_91_chars():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free, now.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Preview is longer than 90 characters"]


def test_greeting_ok():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == []


def test_greeting_missing():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Greeting with {{first_name}} is missing"]


def test_one_link_ok():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == []


def test_two_links():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n[Our work](http://aqura.example/portfolio)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["More than one link"]


def test_footer_missing():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n"
    assert check_issue(parse_issue(text)) == ["Footer is missing"]


def test_no_greeting_and_no_footer():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n"
    assert check_issue(parse_issue(text)) == ["Greeting with {{first_name}} is missing", "Footer is missing"]


def test_preview_too_long_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free, now.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 2


def test_greeting_missing_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 4


def test_two_links_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n[Our work](http://aqura.example/portfolio)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 9


def test_footer_missing_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 9


def test_no_greeting_and_no_footer_line_numbers():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Short.\n\nHi there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 4
    assert results[1].line == 9


def test_no_link():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\nCall us any time.\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["No link"]


def test_no_link_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\nCall us any time.\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 13


def test_two_links_one_line():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service) or [Our work](http://aqura.example/portfolio)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["More than one link"]


def test_two_links_one_line_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service) or [Our work](http://aqura.example/portfolio)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 8


def test_preview_missing():
    text = "Subject: Aqura Solutions now builds websites\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Preview line is missing"]


def test_preview_missing_line_number():
    text = "Subject: Aqura Solutions now builds websites\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 2


def test_subject_not_first_line():
    text = "Preview: Fast, modern websites for small businesses. Founding clients get the first month free.\nSubject: Aqura Solutions now builds websites\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Subject must be the first line"]


def test_subject_not_first_line_number():
    text = "Preview: Fast, modern websites for small businesses. Founding clients get the first month free.\nSubject: Aqura Solutions now builds websites\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 2


def test_preview_not_second():
    text = "Subject: Aqura Solutions now builds websites\n\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Preview must be the second line"]


def test_preview_not_second_line_number():
    text = "Subject: Aqura Solutions now builds websites\n\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 3


def test_preview_not_second_and_too_long():
    text = "Subject: Aqura Solutions now builds websites\n\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free this year\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Preview must be the second line", "Preview is longer than 90 characters"]


def test_preview_not_second_and_too_long_line_numbers():
    text = "Subject: Aqura Solutions now builds websites\n\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free this year\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 3
    assert results[0].message == "Preview must be the second line"
    assert results[1].line == 3
    assert results[1].message == "Preview is longer than 90 characters"


def test_signoff_missing():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Sign-off is missing"]


def test_signoff_missing_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 10


def test_footer_not_at_end():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\nP.S. Reply any time.\n"
    assert check_issue(parse_issue(text)) == ["Footer must be at the end"]


def test_footer_not_at_end_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\nP.S. Reply any time.\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 13


def test_greeting_hello_there():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHello there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Greeting with {{first_name}} is missing"]


def test_greeting_hello_there_line_number():
    text = "Subject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free.\n\nHello there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 4


def test_subject_not_first_still_checks_others():
    text = "\nSubject: Aqura Solutions now builds websites\nPreview: Short.\n\nHello there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service) or [Our work](http://aqura.example/portfolio)\n"
    assert check_issue(parse_issue(text)) == ["Subject must be the first line", "Greeting with {{first_name}} is missing", "More than one link", "Footer is missing"]


def test_subject_not_first_still_checks_others_line_numbers():
    text = "\nSubject: Aqura Solutions now builds websites\nPreview: Short.\n\nHello there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service) or [Our work](http://aqura.example/portfolio)\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 2
    assert results[1].line == 5
    assert results[2].line == 9
    assert results[3].line == 10


def test_subject_not_first_long_subject():
    text = "\nSubject: Aqura Solutions now builds fast, modern websites for teams\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Subject must be the first line", "Subject is longer than 50 characters"]


def test_subject_not_first_long_subject_line_numbers():
    text = "\nSubject: Aqura Solutions now builds fast, modern websites for teams\nPreview: Short.\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 2
    assert results[1].line == 2


def test_subject_not_first_long_preview():
    text = "\nSubject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free this year\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Subject must be the first line", "Preview is longer than 90 characters"]


def test_subject_not_first_long_preview_line_numbers():
    text = "\nSubject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free this year\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 2
    assert results[1].line == 3


def test_subject_not_first_no_preview():
    text = "\nSubject: Aqura Solutions now builds websites\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Subject must be the first line", "Preview line is missing"]


def test_subject_not_first_no_preview_line_numbers():
    text = "\nSubject: Aqura Solutions now builds websites\n\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 2
    assert results[1].line == 3


def test_first_name_in_subject_not_greeting():
    text = "Subject: Hi {{first_name}}\nPreview: ok\n\nHello there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    assert check_issue(parse_issue(text)) == ["Greeting with {{first_name}} is missing"]


def test_first_name_in_subject_not_greeting_line_number():
    text = "Subject: Hi {{first_name}}\nPreview: ok\n\nHello there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
    results = check_issue_lines(parse_issue(text))
    assert results[0].line == 4
    assert results[0].message == "Greeting with {{first_name}} is missing"


def test_full_name_ayesha_khan():
    assert subscribers[0].full_name == "Ayesha Khan"


def test_issue_01_check_issue():
    assert check_issue(load_issue("issues/issue-01.md")) == []


def test_issue_01_one_link():
    issue = load_issue("issues/issue-01.md")
    assert issue.links == ["https://aqura.example/web-service"]


def test_personalize_ayesha():
    issue = load_issue("issues/issue-01.md")
    result = issue.personalize("Ayesha")
    assert "Hi Ayesha," in result
    assert "{{first_name}}" not in result
    assert "{{unsubscribe_url}}" in result


def test_import_2_accepted():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert len(accepted) == 2


def test_import_6_rejected():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert len(problems) == 6


def test_import_accepted_maria():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert accepted[0].first_name == "Maria"


def test_import_accepted_ines():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert accepted[1].first_name == "Ines"


def test_import_rejected_omar():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert problems[0].row == 3
    assert problems[0].field == "email"
    assert problems[0].message == "email must not be empty"


def test_import_rejected_lena():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert problems[1].row == 4
    assert problems[1].field == "consent"
    assert problems[1].message == "consent must not be empty"


def test_import_rejected_kofi():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert problems[2].row == 5
    assert problems[2].field == "group"
    assert problems[2].message == "group must be one of: tea-curious, gift-buyers, daily-drinkers"


def test_import_rejected_hana():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert problems[3].row == 6
    assert problems[3].field == "joined_on"
    assert problems[3].message == "invalid date: 21/10/2026"


def test_import_rejected_sara():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert problems[4].row == 7
    assert problems[4].field == "email"
    assert problems[4].message == "email must be at @example.com"


def test_import_rejected_tom():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert problems[5].row == 8
    assert problems[5].field == "joined_on"
    assert problems[5].message == "joined after run date"


def test_not_an_email_rejected():
    from pydantic import ValidationError
    from mailroom.models import Subscriber
    try:
        Subscriber(
            first_name="Test",
            last_name="User",
            email="not-an-email",
            group="tea-curious",
            joined_on="2026-01-01",
            consent="waitlist form",
        )
        assert False, "Should have raised ValidationError"
    except ValidationError:
        pass


def test_import_empty_email_and_consent(tmp_path):
    path = str(tmp_path / "two_problems.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("first_name,last_name,email,group,joined_on,consent\nTest,User,,tea-curious,2026-01-01,\n")
    accepted, problems = import_subscribers(path, date(2026, 11, 20))
    assert len(problems) == 2
    assert problems[0].row == 2
    assert problems[0].field == "email"
    assert problems[0].message == "email must not be empty"
    assert problems[1].row == 2
    assert problems[1].field == "consent"
    assert problems[1].message == "consent must not be empty"


def test_import_gmail_and_after_run_date(tmp_path):
    path = str(tmp_path / "meaning_rules.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("first_name,last_name,email,group,joined_on,consent\nTest,User,test@gmail.com,tea-curious,2027-01-15,waitlist form\n")
    accepted, problems = import_subscribers(path, date(2026, 11, 20))
    assert len(problems) == 2
    assert problems[0].row == 2
    assert problems[0].field == "email"
    assert problems[0].message == "email must be at @example.com"
    assert problems[1].row == 2
    assert problems[1].field == "joined_on"
    assert problems[1].message == "joined after run date"


def test_import_file_not_found():
    try:
        import_subscribers("data/nonexistent.csv", date(2026, 11, 20))
        assert False, "Should have raised FileNotFoundError"
    except FileNotFoundError:
        pass


def test_check_columns_wrong(tmp_path):
    path = str(tmp_path / "wrong.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("name,email\nTest,test@example.com\n")
    assert check_columns(path) == "Wrong columns: expected first_name,last_name,email,group,joined_on,consent"


def test_check_columns_right_order(tmp_path):
    path = str(tmp_path / "right.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("first_name,last_name,email,group,joined_on,consent\nAli,Khan,ali@example.com,tea-curious,2026-01-01,waitlist form\n")
    assert check_columns(path) == ""


def test_check_columns_different_order(tmp_path):
    path = str(tmp_path / "reordered.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("consent,email,first_name,group,joined_on,last_name\nwaitlist form,ali@example.com,Ali,tea-curious,2026-01-01,Khan\n")
    assert check_columns(path) == ""


def test_import_columns_different_order(tmp_path):
    path = str(tmp_path / "reordered.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("consent,email,first_name,group,joined_on,last_name\nwaitlist form,ali@example.com,Ali,tea-curious,2026-01-01,Khan\n")
    accepted, problems = import_subscribers(path, date(2026, 11, 20))
    assert len(accepted) == 1
    assert accepted[0].first_name == "Ali"


def test_import_problem_has_name():
    accepted, problems = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert problems[0].name == "Omar Farooq"
    assert problems[1].name == "Lena Weber"
    assert problems[2].name == "Kofi Mensah"
    assert problems[3].name == "Hana Sato"
    assert problems[4].name == "Sara Ali"
    assert problems[5].name == "Tom Lee"


def test_import_problem_empty_names(tmp_path):
    path = str(tmp_path / "empty_names.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("first_name,last_name,email,group,joined_on,consent\n,,bad-email,tea-curious,2026-01-01,yes\n")
    accepted, problems = import_subscribers(path, date(2026, 11, 20))
    assert problems[0].name == ""


def test_bad_run_date_exit_2():
    result = subprocess.run(
        ["uv", "run", "mailroom", "import", "data/new-signups.csv", "--run-date", "2026-02-30"],
        capture_output=True, text=True
    )
    assert result.returncode == 2
    assert result.stdout.strip() == "Run date must be a real date in YYYY-MM-DD form: 2026-02-30"


def test_bad_run_date_word_exit_2():
    result = subprocess.run(
        ["uv", "run", "mailroom", "import", "data/new-signups.csv", "--run-date", "tomorrow"],
        capture_output=True, text=True
    )
    assert result.returncode == 2
    assert result.stdout.strip() == "Run date must be a real date in YYYY-MM-DD form: tomorrow"


def test_bad_since_date_exit_2():
    result = subprocess.run(
        ["uv", "run", "mailroom", "subscribers", "--since", "not-a-date", "--run-date", "2026-11-20"],
        capture_output=True, text=True
    )
    assert result.returncode == 2
    assert result.stdout.strip() == "Since date must be a real date in YYYY-MM-DD form: not-a-date"


def test_bad_since_days_exit_2():
    result = subprocess.run(
        ["uv", "run", "mailroom", "subscribers", "--since-days", "abc", "--run-date", "2026-11-20"],
        capture_output=True, text=True
    )
    assert result.returncode == 2
    assert "Traceback" not in result.stderr


def test_run_date_no_value_exit_2():
    result = subprocess.run(
        ["uv", "run", "mailroom", "import", "data/new-signups.csv", "--run-date"],
        capture_output=True, text=True
    )
    assert result.returncode == 2
    assert "Traceback" not in result.stderr


def test_import_no_file_exit_2():
    result = subprocess.run(
        ["uv", "run", "mailroom", "import"],
        capture_output=True, text=True
    )
    assert result.returncode == 2
    assert "Traceback" not in result.stderr


def test_import_strict():
    result = subprocess.run(
        ["uv", "run", "mailroom", "import", "data/new-signups.csv", "--run-date", "2026-11-20", "--strict"],
        capture_output=True, text=True
    )
    assert result.returncode == 1
    assert result.stdout.strip() == "Row 3 (Omar Farooq), email: email must not be empty"


def test_import_no_strict_full_output():
    result = subprocess.run(
        ["uv", "run", "mailroom", "import", "data/new-signups.csv", "--run-date", "2026-11-20"],
        capture_output=True, text=True
    )
    assert result.returncode == 1
    lines = result.stdout.strip().split("\n")
    assert lines[0] == "Accepted: Maria Lopez"
    assert lines[1] == "Accepted: Ines Costa"
    assert len(lines) == 8


def test_send_plan_24_entries():
    subs = load_subscribers("data/subscribers.csv")
    issue = load_issue("issues/issue-01.md")
    plan = build_plan(subs, issue, "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe")
    assert len(plan) == 24
    assert plan[0]["to"] == "ayesha.khan@example.com"
    assert "Hi Ayesha," in plan[0]["text"]


def test_send_plan_no_placeholders():
    subs = load_subscribers("data/subscribers.csv")
    issue = load_issue("issues/issue-01.md")
    plan = build_plan(subs, issue, "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe")
    for entry in plan:
        assert "{{" not in entry["to"]
        assert "{{" not in entry["subject"]
        assert "{{" not in entry["text"]


def test_send_bad_issue_no_plan(tmp_path):
    bad_path = str(tmp_path / "bad.md")
    with open(bad_path, "w", encoding="utf-8") as f:
        f.write("Subject: Test\nPreview: Short.\n\nHi there,\n\nBody.\n")
    issue = load_issue(bad_path)
    subs = load_subscribers("data/subscribers.csv")
    outbox = str(tmp_path / "outbox")
    problems = check_and_write_plan(issue, subs, "2026-12-07", "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe", outbox)
    assert len(problems) > 0
    assert not os.path.exists(outbox + "/plan.json")


def test_send_good_issue_writes_plan(tmp_path):
    issue = load_issue("issues/issue-01.md")
    subs = load_subscribers("data/subscribers.csv")
    outbox = str(tmp_path / "outbox")
    problems = check_and_write_plan(issue, subs, "2026-12-07", "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe", outbox)
    assert len(problems) == 0
    with open(outbox + "/plan.json", encoding="utf-8") as f:
        plan = json.load(f)
    assert len(plan["entries"]) == 24


def test_from_plan_good(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump({"run_date": "2026-12-07", "entries": [
            {"to": "ali@example.com", "subject": "Short subject", "text": "Hi Ali,\nBody."},
        ]}, f)
    count, problems = check_plan(plan_path)
    assert count == 1
    assert len(problems) == 0


def test_from_plan_long_subject(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump({"run_date": "2026-12-07", "entries": [
            {"to": "ali@example.com", "subject": "Short", "text": "Body."},
            {"to": "sara@example.com", "subject": "Short", "text": "Body."},
            {"to": "priya@example.com", "subject": "Aqura Solutions is starting a web creation service today ok!", "text": "Body."},
        ]}, f)
    count, problems = check_plan(plan_path)
    assert len(problems) == 1
    assert problems[0].entry == 3
    assert problems[0].address == "priya@example.com"
    assert problems[0].field == "subject"
    assert problems[0].message == "Subject is longer than 50 characters"


def test_from_plan_bad_date(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump({"run_date": "not-a-date", "entries": [
            {"to": "ali@example.com", "subject": "Short", "text": "Body."},
        ]}, f)
    count, problems = check_plan(plan_path)
    assert len(problems) == 1
    assert problems[0].field == "run_date"
    assert problems[0].message == "invalid date: not-a-date"


def test_from_plan_bad_address(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump({"run_date": "2026-12-07", "entries": [
            {"to": "not-an-email", "subject": "Short", "text": "Body."},
        ]}, f)
    count, problems = check_plan(plan_path)
    assert len(problems) == 1
    assert problems[0].entry == 1
    assert problems[0].field == "to"


def test_from_plan_missing_subject(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump({"run_date": "2026-12-07", "entries": [
            {"to": "a@example.com", "text": "Body."},
        ]}, f)
    count, problems = check_plan(plan_path)
    assert len(problems) == 1
    assert problems[0].entry == 1
    assert problems[0].address == "a@example.com"
    assert problems[0].field == "subject"
    assert problems[0].message == "subject is missing"


def test_from_plan_bad_json(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        f.write("not valid json {{{")
    try:
        check_plan(plan_path)
        assert False, "Should have raised json.JSONDecodeError"
    except json.JSONDecodeError:
        pass


def test_read_plan_file_not_object(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump([], f)
    message = read_plan_file(plan_path)
    assert message == "Plan is not valid JSON: " + plan_path


def test_read_plan_file_good(tmp_path):
    plan_path = str(tmp_path / "plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump({"run_date": "2026-12-07", "entries": []}, f)
    message = read_plan_file(plan_path)
    assert message == ""


def test_from_plan_file_not_found():
    try:
        check_plan("nonexistent/plan.json")
        assert False, "Should have raised FileNotFoundError"
    except FileNotFoundError:
        pass


def test_check_send_url_localhost_ok():
    assert check_send_url("http://localhost:4000") == ""


def test_check_send_url_remote_refused():
    assert check_send_url("https://api.resend.com") != ""


def test_check_send_url_tricky_refused():
    assert check_send_url("https://api.resend.com/?next=://localhost/") != ""


def test_check_recipient_example_ok():
    assert check_recipient("ali@example.com") == ""


def test_check_recipient_resend_ok():
    assert check_recipient("delivered@resend.dev") == ""


def test_check_recipient_gmail_refused():
    assert check_recipient("ali@gmail.com") != ""


def test_build_single_email_first_name_is_there():
    issue = load_issue("issues/issue-01.md")
    email = build_single_email(issue, "delivered@resend.dev", "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe")
    assert "Hi there," in email["text"]


def test_build_single_email_no_placeholders():
    issue = load_issue("issues/issue-01.md")
    email = build_single_email(issue, "delivered@resend.dev", "14 Sample Street, Example City, EX 00000", "https://aqura.example/unsubscribe")
    assert "{{" not in email["text"]
    assert email["to"] == "delivered@resend.dev"
    assert email["subject"] == "Aqura Solutions now builds websites"


def test_post_email_422(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(422, {"message": "Missing required field: subject"})
    monkeypatch.setattr(httpx, "post", fake_post)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "", "text": "Hi"})
    assert result.message == "Server refused the email: Missing required field: subject"
    assert result.exit_code == 1


def test_get_email_404(monkeypatch):
    def fake_get(url, headers):
        return FakeResponse(404, {"message": "Email not found"})
    monkeypatch.setattr(httpx, "get", fake_get)
    body, result = get_email("http://localhost:4000", "re_practice", "does-not-exist")
    assert result.message == "Unknown email id: does-not-exist"
    assert result.exit_code == 1


def test_post_email_no_connection(monkeypatch):
    def fake_post(url, headers, json):
        raise httpx.ConnectError("connection refused")
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "The practice server is not running. Start it with: npx emulate@0.12.3 start --service resend"
    assert result.exit_code == 2


def test_get_email_no_connection(monkeypatch):
    def fake_get(url, headers):
        raise httpx.ConnectError("connection refused")
    monkeypatch.setattr(httpx, "get", fake_get)
    body, result = get_email("http://localhost:4000", "re_practice", "some-id")
    assert result.message == "The practice server is not running. Start it with: npx emulate@0.12.3 start --service resend"
    assert result.exit_code == 2


def test_post_email_500(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(500, {"message": "Internal Server Error"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "The server failed (500): Internal Server Error"
    assert result.exit_code == 1


def test_get_email_500(monkeypatch):
    def fake_get(url, headers):
        return FakeResponse(500, {"message": "Internal Server Error"})
    monkeypatch.setattr(httpx, "get", fake_get)
    body, result = get_email("http://localhost:4000", "re_practice", "some-id")
    assert result.message == "The server failed (500): Internal Server Error"
    assert result.exit_code == 1


def test_post_email_400(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(400, {"message": "Bad Request"})
    monkeypatch.setattr(httpx, "post", fake_post)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "Server refused the email (400): Bad Request"
    assert result.exit_code == 1


def test_get_email_401(monkeypatch):
    def fake_get(url, headers):
        return FakeResponse(401, {"message": "Unauthorized"})
    monkeypatch.setattr(httpx, "get", fake_get)
    body, result = get_email("http://localhost:4000", "re_practice", "some-id")
    assert result.message == "Server refused the email (401): Unauthorized"
    assert result.exit_code == 1


def test_post_email_bad_json(monkeypatch):
    def fake_post(url, headers, json):
        return FakeBadJsonResponse(502)
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "The server sent an answer Mailroom can't read (502)"
    assert result.exit_code == 1


def test_get_email_bad_json(monkeypatch):
    def fake_get(url, headers):
        return FakeBadJsonResponse(502)
    monkeypatch.setattr(httpx, "get", fake_get)
    body, result = get_email("http://localhost:4000", "re_practice", "some-id")
    assert result.message == "The server sent an answer Mailroom can't read (502)"
    assert result.exit_code == 1


def test_post_email_timeout(monkeypatch):
    def fake_post(url, headers, json):
        raise httpx.TimeoutException("timed out")
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "The server did not answer in time"
    assert result.exit_code == 2


def test_get_email_timeout(monkeypatch):
    def fake_get(url, headers):
        raise httpx.TimeoutException("timed out")
    monkeypatch.setattr(httpx, "get", fake_get)
    body, result = get_email("http://localhost:4000", "re_practice", "some-id")
    assert result.message == "The server did not answer in time"
    assert result.exit_code == 2


def test_post_email_500_no_message(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(500, {})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "The server failed (500): (no message)"
    assert result.exit_code == 1


def test_post_email_400_wrong_key(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(400, {"error": "x"})
    monkeypatch.setattr(httpx, "post", fake_post)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "Server refused the email (400): (no message)"
    assert result.exit_code == 1


def test_post_email_500_list_body(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(500, ["error"])
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.message == "The server failed (500): (no message)"
    assert result.exit_code == 1


def test_post_email_200_empty_body(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(200, {})
    monkeypatch.setattr(httpx, "post", fake_post)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert body is None
    assert result.message == "The server sent an answer Mailroom can't read (200)"
    assert result.exit_code == 1


def test_get_email_200_no_created_at(monkeypatch):
    def fake_get(url, headers):
        return FakeResponse(200, {"status": "delivered"})
    monkeypatch.setattr(httpx, "get", fake_get)
    body, result = get_email("http://localhost:4000", "re_practice", "some-id")
    assert body is None
    assert result.message == "The server sent an answer Mailroom can't read (200)"
    assert result.exit_code == 1


def test_post_email_401(monkeypatch):
    def fake_post(url, headers, json):
        return FakeResponse(401, {"statusCode": 401, "name": "authentication_error", "message": "API key is invalid"})
    monkeypatch.setattr(httpx, "post", fake_post)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert body is None
    assert result.message == "Server refused the email (401): API key is invalid"
    assert result.exit_code == 1


def test_send_all_results_in_order(monkeypatch):
    from mailroom.send import send_all
    call_count = 0

    class FakeSyncClient:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def post(self, url, **kwargs):
            nonlocal call_count
            fake_id = f"id-{call_count}"
            call_count += 1
            return FakeResponse(200, {"id": fake_id})

    monkeypatch.setattr(httpx, "Client", lambda: FakeSyncClient())
    entries = [
        {"to": "a@example.com", "subject": "S0", "text": "Hi"},
        {"to": "b@example.com", "subject": "S1", "text": "Hi"},
        {"to": "c@example.com", "subject": "S2", "text": "Hi"},
    ]
    results = send_all("http://localhost:4000", "re_practice", entries, 0.0)
    assert len(results) == 3
    assert results[0][0] is not None and results[0][0].id == "id-0"
    assert results[1][0] is not None and results[1][0].id == "id-1"
    assert results[2][0] is not None and results[2][0].id == "id-2"


def test_send_all_async_results_in_order(monkeypatch):
    import asyncio
    from mailroom.send import send_all_async

    class FakeAsyncClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, url, **kwargs):
            json_data = kwargs["json"]
            index = json_data["subject"].split("#")[1]
            await asyncio.sleep(0.01)
            return FakeResponse(200, {"id": f"id-{index}"})

    monkeypatch.setattr(httpx, "AsyncClient", lambda: FakeAsyncClient())
    entries = [{"to": f"u{i}@example.com", "subject": f"Test #{i}", "text": "Hi"} for i in range(10)]
    results = asyncio.run(send_all_async("http://localhost:4000", "re_practice", entries, 0.0, 5))
    assert len(results) == 10
    for i in range(10):
        body = results[i][0]
        assert body is not None
        assert body.id == f"id-{i}"


def test_send_all_async_max_concurrent(monkeypatch):
    import asyncio
    from mailroom.send import send_all_async

    max_running = 0
    running = 0

    class FakeAsyncClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, url, **kwargs):
            nonlocal running, max_running
            running += 1
            if running > max_running:
                max_running = running
            await asyncio.sleep(0.05)
            running -= 1
            return FakeResponse(200, {"id": "id-1"})

    monkeypatch.setattr(httpx, "AsyncClient", lambda: FakeAsyncClient())
    entries = [{"to": f"u{i}@example.com", "subject": "Test", "text": "Hi"} for i in range(10)]
    asyncio.run(send_all_async("http://localhost:4000", "re_practice", entries, 0.0, 5))
    assert max_running <= 5


def test_idempotency_key_deterministic():
    key1 = make_idempotency_key("Test subject", "ali@example.com")
    key2 = make_idempotency_key("Test subject", "ali@example.com")
    assert key1 == key2


def test_idempotency_key_different_recipients():
    key1 = make_idempotency_key("Test subject", "ali@example.com")
    key2 = make_idempotency_key("Test subject", "sara@example.com")
    assert key1 != key2


def test_idempotency_key_different_subjects():
    key1 = make_idempotency_key("Subject A", "ali@example.com")
    key2 = make_idempotency_key("Subject B", "ali@example.com")
    assert key1 != key2


def test_post_email_retries_connect_error_3_times(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        raise httpx.ConnectError("refused")
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert call_count == 3
    assert body is None


def test_post_email_retries_timeout_3_times(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        raise httpx.TimeoutException("timed out")
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert call_count == 3
    assert body is None


def test_post_email_retries_on_500(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        return FakeResponse(500, {"message": "Internal Server Error"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert call_count == 3


def test_post_email_retries_on_429(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        return FakeResponse(429, {"message": "Rate limit exceeded"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert call_count == 3


def test_post_email_no_retry_on_422(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        return FakeResponse(422, {"message": "Missing subject"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert call_count == 1


def test_post_email_no_retry_on_400(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        return FakeResponse(400, {"message": "Bad Request"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert call_count == 1


def test_post_email_succeeds_on_second_try(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return FakeResponse(500, {"message": "Internal Server Error"})
        return FakeResponse(200, {"id": "abc-123"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert call_count == 2
    assert body is not None
    assert body.id == "abc-123"


def test_post_email_growing_waits(monkeypatch):
    waits: list[float] = []
    def fake_post(url, **kwargs):
        raise httpx.ConnectError("refused")
    def fake_sleep(seconds: float) -> None:
        waits.append(seconds)
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", fake_sleep)
    post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert len(waits) == 2
    assert waits[1] > waits[0]


def test_post_email_sends_idempotency_header(monkeypatch):
    sent_headers: dict[str, str] = {}
    def fake_post(url, **kwargs):
        sent_headers.update(kwargs.get("headers", {}))
        return FakeResponse(200, {"id": "abc-123"})
    monkeypatch.setattr(httpx, "post", fake_post)
    post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert "Idempotency-Key" in sent_headers


def test_idempotency_key_same_subject_different_text():
    key1 = make_idempotency_key("Body A.", "ali@example.com")
    key2 = make_idempotency_key("Body B.", "ali@example.com")
    assert key1 != key2


def test_post_email_idempotency_key_uses_text(monkeypatch):
    sent_headers: dict[str, str] = {}
    def fake_post(url, **kwargs):
        sent_headers.update(kwargs.get("headers", {}))
        return FakeResponse(200, {"id": "abc-123"})
    monkeypatch.setattr(httpx, "post", fake_post)
    email = {"to": "a@example.com", "subject": "Test", "text": "Body text here"}
    post_email("http://localhost:4000", "re_practice", email)
    expected_key = make_idempotency_key("Body text here", "a@example.com")
    assert sent_headers["Idempotency-Key"] == expected_key


def test_send_all_retries_on_500(monkeypatch):
    call_count = 0
    class FakeSyncClient:
        def __enter__(self) -> "FakeSyncClient":
            return self
        def __exit__(self, *args: object) -> None:
            pass
        def post(self, url: str, **kwargs: object) -> FakeResponse:
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                return FakeResponse(500, {"message": "error"})
            return FakeResponse(200, {"id": "id-1"})
    monkeypatch.setattr(httpx, "Client", lambda: FakeSyncClient())
    monkeypatch.setattr(time, "sleep", lambda s: None)
    entries = [{"to": "a@example.com", "subject": "Test", "text": "Hi"}]
    results = send_all("http://localhost:4000", "re_practice", entries, 0.0)
    assert call_count == 3
    assert results[0][0] is not None


def test_send_all_no_retry_on_422(monkeypatch):
    call_count = 0
    class FakeSyncClient:
        def __enter__(self) -> "FakeSyncClient":
            return self
        def __exit__(self, *args: object) -> None:
            pass
        def post(self, url: str, **kwargs: object) -> FakeResponse:
            nonlocal call_count
            call_count += 1
            return FakeResponse(422, {"message": "Missing subject"})
    monkeypatch.setattr(httpx, "Client", lambda: FakeSyncClient())
    monkeypatch.setattr(time, "sleep", lambda s: None)
    entries = [{"to": "a@example.com", "subject": "Test", "text": "Hi"}]
    results = send_all("http://localhost:4000", "re_practice", entries, 0.0)
    assert call_count == 1


def test_send_all_async_retries_on_500(monkeypatch):
    import asyncio
    from mailroom.send import send_all_async
    call_count = 0
    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self
        async def __aexit__(self, *args: object) -> None:
            pass
        async def post(self, url: str, **kwargs: object) -> FakeResponse:
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                return FakeResponse(500, {"message": "error"})
            return FakeResponse(200, {"id": "id-1"})
    async def fake_sleep(s: float) -> None:
        pass
    monkeypatch.setattr(httpx, "AsyncClient", lambda: FakeAsyncClient())
    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    entries = [{"to": "a@example.com", "subject": "Test", "text": "Hi"}]
    results = asyncio.run(send_all_async("http://localhost:4000", "re_practice", entries, 0.0, 5))
    assert call_count == 3
    assert results[0][0] is not None


def test_send_all_async_no_retry_on_422(monkeypatch):
    import asyncio
    from mailroom.send import send_all_async
    call_count = 0
    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self
        async def __aexit__(self, *args: object) -> None:
            pass
        async def post(self, url: str, **kwargs: object) -> FakeResponse:
            nonlocal call_count
            call_count += 1
            return FakeResponse(422, {"message": "Missing subject"})
    async def fake_sleep(s: float) -> None:
        pass
    monkeypatch.setattr(httpx, "AsyncClient", lambda: FakeAsyncClient())
    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    entries = [{"to": "a@example.com", "subject": "Test", "text": "Hi"}]
    results = asyncio.run(send_all_async("http://localhost:4000", "re_practice", entries, 0.0, 5))
    assert call_count == 1


def test_post_email_retry_logs_two_500_then_success(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count <= 2:
            return FakeResponse(500, {"message": "Internal Server Error"})
        return FakeResponse(200, {"id": "abc-123"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert body is not None
    assert result.retries == [
        "Retry 1 after 1s: The server failed (500)",
        "Retry 2 after 2s: The server failed (500)",
    ]


def test_post_email_no_retry_no_logs(monkeypatch):
    def fake_post(url, **kwargs):
        return FakeResponse(200, {"id": "abc-123"})
    monkeypatch.setattr(httpx, "post", fake_post)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert result.retries == []


def test_send_all_retry_logs(monkeypatch):
    call_count = 0
    class FakeSyncClient:
        def __enter__(self) -> "FakeSyncClient":
            return self
        def __exit__(self, *args: object) -> None:
            pass
        def post(self, url: str, **kwargs: object) -> FakeResponse:
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                return FakeResponse(500, {"message": "Internal Server Error"})
            return FakeResponse(200, {"id": "id-1"})
    monkeypatch.setattr(httpx, "Client", lambda: FakeSyncClient())
    monkeypatch.setattr(time, "sleep", lambda s: None)
    entries = [{"to": "a@example.com", "subject": "Test", "text": "Hi"}]
    results = send_all("http://localhost:4000", "re_practice", entries, 0.0)
    assert results[0][1].retries == [
        "Retry 1 after 1s: The server failed (500)",
        "Retry 2 after 2s: The server failed (500)",
    ]


def test_send_all_async_retry_logs(monkeypatch):
    import asyncio
    from mailroom.send import send_all_async
    call_count = 0
    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self
        async def __aexit__(self, *args: object) -> None:
            pass
        async def post(self, url: str, **kwargs: object) -> FakeResponse:
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                return FakeResponse(500, {"message": "Internal Server Error"})
            return FakeResponse(200, {"id": "id-1"})
    async def fake_sleep(s: float) -> None:
        pass
    monkeypatch.setattr(httpx, "AsyncClient", lambda: FakeAsyncClient())
    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    entries = [{"to": "a@example.com", "subject": "Test", "text": "Hi"}]
    results = asyncio.run(send_all_async("http://localhost:4000", "re_practice", entries, 0.0, 5))
    assert results[0][1].retries == [
        "Retry 1 after 1s: The server failed (500)",
        "Retry 2 after 2s: The server failed (500)",
    ]


def test_cli_send_one_prints_retry_lines(monkeypatch, capsys):
    from mailroom.cli import main
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        if "/emails/" in url:
            return FakeResponse(200, {"id": "abc-123", "status": "delivered", "created_at": "2026-12-07T00:00:00Z"})
        if call_count <= 2:
            return FakeResponse(500, {"message": "Internal Server Error"})
        return FakeResponse(200, {"id": "abc-123"})
    def fake_get(url, **kwargs):
        return FakeResponse(200, {"id": "abc-123", "status": "delivered", "created_at": "2026-12-07T00:00:00Z"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr("sys.argv", ["mailroom", "send-one", "issues/issue-01.md", "--to", "test@example.com"])
    main()
    output = capsys.readouterr().out
    lines = output.strip().split("\n")
    assert lines[0] == "Retry 1 after 1s: The server failed (500)"
    assert lines[1] == "Retry 2 after 2s: The server failed (500)"
    assert lines[2] == "Status: 200"


def test_cli_send_prints_retry_lines(monkeypatch, capsys):
    from mailroom.cli import main
    from mailroom.models import Subscriber
    call_count = 0
    class FakeSyncClient:
        def __enter__(self) -> "FakeSyncClient":
            return self
        def __exit__(self, *args: object) -> None:
            pass
        def post(self, url: str, **kwargs: object) -> FakeResponse:
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                return FakeResponse(500, {"message": "Internal Server Error"})
            return FakeResponse(200, {"id": "id-1"})
    monkeypatch.setattr(httpx, "Client", lambda: FakeSyncClient())
    monkeypatch.setattr(time, "sleep", lambda s: None)
    one_sub = [Subscriber(first_name="Ali", last_name="Test", email="ali@example.com", group="Daily Drinkers", consent=True, signup_date="2026-10-01")]
    monkeypatch.setattr("mailroom.cli.load_subscribers", lambda path: one_sub)
    monkeypatch.setattr("sys.argv", ["mailroom", "send", "issues/issue-01.md", "--run-date", "2026-12-07"])
    main()
    output = capsys.readouterr().out
    lines = output.strip().split("\n")
    assert lines[0] == "Retry 1 after 1s: The server failed (500)"
    assert lines[1] == "Retry 2 after 2s: The server failed (500)"
    assert "ali@example.com -> id-1" in lines[2]


def test_post_email_retry_log_429_reason(monkeypatch):
    call_count = 0
    def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return FakeResponse(429, {"message": "Rate limit exceeded"})
        return FakeResponse(200, {"id": "abc-123"})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    body, result = post_email("http://localhost:4000", "re_practice", {"to": "a@example.com", "subject": "Test", "text": "Hi"})
    assert body is not None
    assert result.retries == [
        "Retry 1 after 1s: Too many requests (429)",
    ]
