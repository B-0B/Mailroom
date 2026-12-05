from datetime import date
from mailroom.subscribers import load_subscribers, count_by_group, count_consented, subscribers_since, subscribers_from, import_subscribers
from mailroom.dates import next_send_date
from mailroom.checks import check_subject, check_issue, check_issue_lines
from mailroom.issues import load_issue, parse_issue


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
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert len(accepted) == 2


def test_import_6_rejected():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert len(rejected) == 6


def test_import_accepted_maria():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert accepted[0].first_name == "Maria"


def test_import_accepted_ines():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert accepted[1].first_name == "Ines"


def test_import_rejected_omar():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert rejected[0][0] == "Omar Farooq"


def test_import_rejected_lena():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert rejected[1][0] == "Lena Weber"


def test_import_rejected_kofi():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert rejected[2][0] == "Kofi Mensah"


def test_import_rejected_hana():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert rejected[3][0] == "Hana Sato"


def test_import_rejected_sara():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert rejected[4][0] == "Sara Ali"


def test_import_rejected_tom():
    accepted, rejected = import_subscribers("data/new-signups.csv", date(2026, 11, 20))
    assert rejected[5][0] == "Tom Lee"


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
