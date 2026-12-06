Step 0: Newsletter name: Aqura Solutions Newsletter, for Aqura Solutions software house.
Step 1: Total:24, daily-drinkers:8, gift-buyers:8, tea-curious:8, consent:24
Step 2: 21 October is included in the last 30 days because 20 Nov - 30 days is 21 Oct which is the 1st day of the window. 7 people are included. 1st Mondays are on 7th December and 4th January.
Step 2 (Modify): --since 2026-10-01, run date 2026-11-19, both days included: 12 people.
Step 3: Will crash, telling of a date that does not exist. Subscribers from function.
Step 3 (Modified): Will crash, telling of "joined_on" error not found.Subscribers since function, line 34.
Step 4: Total: 8; total subscribers: 1, group count: 3, consent: redundant as only who give consent are to be recorded, run date oct 25th: 1, run date oct 1st to nov 19th: 1, run date nov 20th: redundant, 2 next send dates: 2.
Step 4 (Modify): pytest message will be that assert of function test_total_is_24 failed. Expeceted 25 got 24.
Step 5: 
        Case 1; Aqura Solutions is starting a web service. | Expectation; No problems
        Case 2; Aqura Solutions is starting a web creation service | Expectation; no problems (50 is allowed)
        Case 3; Aqura Solutions is starting a web creation service. | Expectation; one problem (too long)
        Case 4; Empty subject, 'Subject:' with nothing after it. | Expectation; one problem (empty)
        Case 5; A subject of only spaces, 'Subject:            ' | Expectation; one problem (empty)
        Case 6; No 'Subject:' line at all | Expectation; one problem (missing)
Step 5 (Modify): 
        Case 7; Two Subject lines: 'Subject: Aqura Solutions is starting a web service.' then 'Subject: Aqura Solutions now builds websites' | Expectation; one problem ("More than one Subject line")
        Case 8; 'Subject:' inside the subject text 'Aqura Solutions Subject: is starting a web service.' instead of before it | Expectation; one problem (Subject line is missing at the start, the same message as case 6.)
I think the test for case 7 fails because the code stops at the first Subject line it finds and never sees the second one, so it will say no problems
Step 6:
        Case 1; issues/issue-01.md exactly as it is | Expectation; no problems
        Case 2; Preview of exactly 90 characters: 'Fast, modern websites for small businesses. Founding clients get the first month free now.' | Expectation; no problems
        Case 3; Preview of exactly 91 characters: 'Fast, modern websites for small businesses. Founding clients get the first month free, now.' | Expectation; one problem ("Preview is longer than 90 characters")
        Case 4; Greeting 'Hi {{first_name}},' (as in issue-01) | Expectation; no problems
        Case 5; Greeting 'Hi there,' with no {{first_name}} anywhere | Expectation; one problem ("Greeting with {{first_name}} is missing")
        Case 6; One link: [Book a free call](https://aqura.example/web-service) | Expectation; no problems
        Case 7; Two links: the one above plus [Our work](http://aqura.example/portfolio) | Expectation; one problem ("More than one link")
        Case 8; Footer lines removed (no "You're getting this because" line, no "Unsubscribe: {{unsubscribe_url}}" line) | Expectation; one problem ("Footer is missing")
        Case 9; No greeting AND no footer | Expectation; two problems, in this order ("Greeting with {{first_name}} is missing", "Footer is missing")
        Decisions: a link starting http:// still counts as a link. {{unsubscribe_url}} is not a link. A missing footer is one problem, not two.
Step 7: A reader sees 20 characters. Python's len() will say 21.
Step 7 (Modify): seven decisions. Base issue for every case (14 lines): line 1 Subject, 2 Preview, 3 blank, 4 "Hi {{first_name}},", 5 blank, 6 "Body.", 7 blank, 8 the one link, 9 blank, 10 "Best regards,", 11 "The Aqura Solutions team", 12 blank, 13-14 the footer. Each case changes one thing.
        Case 7a; No link: line 8 is "Call us any time." | Expectation; one problem, Line 13 ("No link")
        Case 7b; Two links on one line: line 8 is "[Book a free call](https://aqura.example/web-service) or [Our work](http://aqura.example/portfolio)" | Expectation; one problem, Line 8 ("More than one link")
        Case 7c; No Preview line: line 2 removed | Expectation; one problem, Line 2 ("Preview line is missing")
        Case 7d; Subject not first: lines 1 and 2 swapped (Preview first, Subject second) | Expectation; one problem, Line 2 ("Subject must be the first line")
        Case 7e; Preview not second: a blank line added between Subject and Preview, so Preview is on line 3 | Expectation; one problem, Line 3 ("Preview must be the second line")
        Case 7f; No sign-off: lines 10-12 removed, so the link is the last line above the footer | Expectation; one problem, Line 10 ("Sign-off is missing")
        Case 7g; Footer not at the end: "P.S. Reply any time." added as line 15, after the footer | Expectation; one problem, Line 13 ("Footer must be at the end")
        Case 7h; Greeting line does not start with "Hi ": line 4 is "Hello there," | Expectation; one problem, Line 4 ("Greeting with {{first_name}} is missing")
        Case 7i; issues/issue-01.md exactly as it is | Expectation; no problems
        Decisions: A problem about something missing, with no fixed place, points to the first footer line, because it belongs before the footer (7a, 7f). If Subject is not first, only "Subject must be the first line" is reported, not the Preview problem too. A sign-off is the nearest non-blank line above the footer, and it must not be the link line. The footer is at the end when its two lines are the last non-blank lines. The greeting line is the first non-blank line after the Preview line.
        Decision about old tests: the Step 6 test texts have no sign-off, so the sign-off rule would add a problem to them. Add "Best regards," and "The Aqura Solutions team" to those test texts. Their expected answers do not change.
Step 7 (Fix): Subject not first must not hide other problems. Text: "\nSubject: Aqura Solutions now builds websites\nPreview: Short.\n\nHello there,\n\nBody.\n\n[Book a free call](https://aqura.example/web-service) or [Our work](http://aqura.example/portfolio)\n" | Expectation; four problems in this order: Line 2 "Subject must be the first line", Line 5 "Greeting with {{first_name}} is missing", Line 9 "More than one link", Line 10 "Footer is missing"
Step 7 (Fix 2): Subject not first must only skip the Preview-position check. Every text starts with a blank line, so Subject is on line 2.
  Case A; Subject of 58 characters: "\nSubject: Aqura Solutions now builds fast, modern websites for teams\nPreview: Short.\n" + standard tail | Expectation; Line 2 "Subject must be the first line", Line 2 "Subject is longer than 50 characters"
  Case B; Preview of 95 characters: "\nSubject: Aqura Solutions now builds websites\nPreview: Fast, modern websites for small businesses. Founding clients get the first month free this year\n" + standard tail | Expectation; Line 2 "Subject must be the first line", Line 3 "Preview is longer than 90 characters"
  Case C; No Preview line: "\nSubject: Aqura Solutions now builds websites\n" + standard tail | Expectation; Line 2 "Subject must be the first line", Line 3 "Preview line is missing"
  Standard tail: "\nHi {{first_name}},\n\nBody.\n\n[Book a free call](https://aqura.example/web-service)\n\nBest regards,\nThe Aqura Solutions team\n\nYou're getting this because you joined.\nUnsubscribe: {{unsubscribe_url}}\n"
  Decision: when Subject isn't first, a missing Preview points to the line right after Subject.
Step 8: All 57 tests will break, but only because of the import line, not because of any logic. test_mailroom.py starts with "from mailroom import ...", and after the move the functions live in separate modules inside the src/mailroom package (for example mailroom.subscribers or mailroom.checks), so that import can no longer find them. pytest will fail while collecting the file, so it shows 1 error and runs 0 tests. Once only the import lines are changed to point at the new modules, all 57 tests will pass again with no other change, because the code was moved, not changed.
Step 9: It will crash. The string "2026-11-20" has no .month attribute, so next_send_date crashes with AttributeError. subscribers_since crashes with TypeError because you cannot subtract a timedelta from a string. subscribers_from crashes with TypeError because Python 3 does not allow comparing a date to a string with <= or >=. A wrong answer is worse than a crash. A crash is loud — you see the error immediately and know something is wrong. A wrong answer is silent — you could send the newsletter to the wrong people or on the wrong date and never notice.
Step 10: print(subscriber) will show the dataclass form, the class name and each field as name='value', for example: Subscriber(email='ali@example.com', group='tea-curious', consent='yes', joined_on='2026-10-15')
Step 10: full_name on Subscriber returns first_name + one space + last_name. For Ayesha Khan it returns "Ayesha Khan".
Step 11: The model will accept 5 of the 8 rows in data/new-signups.csv: Maria, Hana, Sara, Tom and Ines. It will reject 3: Omar (no email), Lena (no consent) and Kofi (group "Gift Buyers" is not one of the three groups).
Step 12: The Sara rule (address must be at @example.com) can live in the model, because everything it needs is in the row. The Tom rule (joined after the run date) cannot, because it needs the run date, which comes from outside the row. With both rules and run date 2026-11-20, only Maria and Ines are accepted.
Step 13: Stop everything: no file, wrong columns. Report and carry on: a bad date in one row, a Gmail address, an issue with two links.
Step 13 (Preview fix): Subject first, a blank line, then a Preview of 95 characters on line 3 gives two problems in this order: Line 3 "Preview must be the second line", then Line 3 "Preview is longer than 90 characters".
Step 13 (Modify): import data/new-signups.csv --run-date 2026-11-20 --strict prints only the first problem, "Row 3 (Omar Farooq), email: email must not be empty", no Accepted lines, and exits 1.
Step 14: JSON has no dates, so the run date is written as text in YYYY-MM-DD form, like in the subscribers file: "2026-12-07". {{company_address}} is filled with "14 Sample Street, Example City, EX 00000" and {{unsubscribe_url}} with "https://aqura.example/unsubscribe".
Step 14 (Modify): --from-plan catches my hand-edited 60-character subject in entry 3 and reports it as too long.
Step 15: For a good email the practice server answers with status code 200, and the body is a message saying whether the email was sent.
Step 16: A send with no subject gets 422. Asking for an email id that doesn't exist gets 404. With the server switched off there is no status code.
Step 17: With 0.3 seconds per request, sending to 24 subscribers one by one takes 24 x 0.3 = 7.2 seconds. Five at a time takes 24 / 5 = 4.8, so 5 rounds x 0.3 = 1.5 seconds.
Step 18: If the server doesn't answer, the official SDK will try again 2 or 3 times, then give up. It waits about 10s for each try.
