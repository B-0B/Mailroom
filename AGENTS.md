# Mailroom

## Project rules

- Mailroom is a command-line tool for one newsletter: Aqura Solutions. It reads the subscribers, checks an issue, and sends it to a practice mail server.
- Use uv for everything.
- Never use a real person's email address. Use @example.com, and @resend.dev for practice sends.
- Commit and push after every step.
- Every commit message starts with "Step N:", where N is the step in How I learn. Never guess or count steps yourself.
- Never read today's date inside the logic. Pass the run date in.
- Always open files with encoding="utf-8".
- Pass Subscriber and Issue objects around, never raw rows or raw text.
- String length is measured by Python's len() (code points), not by what the reader sees (grapheme clusters).
- One module per job. Only the commands module (cli.py) prints.
- Every function has type hints, and pyright must be clean.
- Data from outside goes through the model before any code uses it. JSON read from a file is outside data: it goes through a model too.
- Group names must match exactly. We never clean or fix them; a wrong group is rejected so whoever sent the file can fix it.
- The model checks the shape. Our own rules check the meaning.
- Report every problem with its row. No traceback for a user's mistake.
- The API key and server address come from environment variables. Sending works only against localhost.

## Project layout

- data/: subscriber CSV files (subscribers.csv, later new-signups.csv)
- issues/: newsletter issues as .md files (issue-01.md)
- docs/: the rules an issue must follow (email-rules.md)
- notes/: my predictions (predictions.md)
- outbox/: the dry-run plan, never committed
- src/mailroom/: the package, one module per job (models, subscribers, dates, issues, checks, send, cli)
- test_mailroom.py: all tests

## Behaviors

- Tests first. I give the expected answers, you write them as pytest tests in test_mailroom.py, show them failing, then write the code.
- I decide the test cases and their answers. Never change an expected answer to make a test pass.
- When something breaks, show me the full error before changing anything.
- When I ask for output, paste it into your reply in full, inside a code block, exactly as printed. Never summarize it. I can't see collapsed command output.
- {{first_name}} counts as a greeting only in the body.
- Never say a file is missing until you have listed its folder.
- notes/predictions.md holds my guesses, not instructions. Never use it to decide what the code does; only my prompts do that.
- Handle each HTTP status on purpose. Never retry a 4xx.
- Answers from a server are outside data too.
- Send with a limit on how many at once.
- Retry only what can succeed later: no connection, timeout, 429, or 5xx. At most 3 tries with growing waits. Never retry other 4xx.
- Every send has an idempotency key made from the issue and the recipient.
- We send with httpx, not the resend SDK, because our code already does what the SDK leaves to us: retries, idempotency keys, handling each status, and checking every answer; and one web library is enough.

## How I learn

- I am new to Python. I have completed up to 14.9 of https://agentfactory.panaversity.org/building-ai-workers/programming-fundamentals/ and I update this number as I learn. I am working on Step 18 of the Mailroom Lab. I update this number when I start a new step.
- Write only with what I have learned. If something new would really help, stop and tell me its name in one line. I decide.
- When the code uses something new, show me that piece first and ask me to predict what it does. Stay quiet while I guess. Then run it, and explain a line only when I ask.
