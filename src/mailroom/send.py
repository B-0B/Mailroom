import asyncio
import hashlib
import json
import os
import time
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

from mailroom.models import Subscriber, Issue, Problem, Plan, PlanProblem, SendResult, PostEmailResponse, GetEmailResponse
from mailroom.checks import check_issue_lines


def check_send_url(url: str) -> str:
    if urlparse(url).hostname != "localhost":
        return "Sending is only allowed to localhost"
    return ""


def check_recipient(to: str) -> str:
    if not to.endswith("@example.com") and not to.endswith("@resend.dev"):
        return "Recipient must be at @example.com or @resend.dev"
    return ""


RETRY_WAITS = [1, 2]


def _should_retry(response: httpx.Response) -> bool:
    if response.status_code == 429:
        return True
    if response.status_code >= 500:
        return True
    return False


def make_idempotency_key(subject: str, to: str) -> str:
    return hashlib.sha256((subject + ":" + to).encode()).hexdigest()


def build_single_email(issue: Issue, to: str, company_address: str, unsubscribe_url: str) -> dict[str, str]:
    text = issue.personalize("there")
    text = text.replace("{{company_address}}", company_address)
    text = text.replace("{{unsubscribe_url}}", unsubscribe_url)
    return {
        "to": to,
        "subject": issue.subject,
        "text": text,
    }


def build_plan(subscribers: list[Subscriber], issue: Issue, company_address: str, unsubscribe_url: str) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for sub in subscribers:
        text = issue.personalize(sub.first_name)
        text = text.replace("{{company_address}}", company_address)
        text = text.replace("{{unsubscribe_url}}", unsubscribe_url)
        entries.append({
            "to": sub.email,
            "subject": issue.subject,
            "text": text,
        })
    return entries


def check_and_write_plan(issue: Issue, subscribers: list[Subscriber], run_date: str, company_address: str, unsubscribe_url: str, outbox: str) -> list[Problem]:
    problems = check_issue_lines(issue)
    if len(problems) > 0:
        return problems
    entries = build_plan(subscribers, issue, company_address, unsubscribe_url)
    write_plan(entries, run_date, outbox)
    return []


def read_plan_file(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        return "Plan is not valid JSON: " + path
    return ""


def check_plan(path: str) -> tuple[int, list[PlanProblem]]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    problems: list[PlanProblem] = []
    try:
        plan = Plan(**data)
        return len(plan.entries), problems
    except ValidationError as e:
        for error in e.errors():
            loc = error["loc"]
            if error["type"] == "missing":
                msg = str(loc[len(loc) - 1]) + " is missing"
            else:
                msg = str(error["msg"])
                if msg.startswith("Value error, "):
                    msg = msg[len("Value error, "):]
            if len(loc) >= 3 and str(loc[0]) == "entries":
                entry_num = int(loc[1]) + 1
                field = str(loc[2])
                address = ""
                if "entries" in data:
                    raw_index = int(loc[1])
                    if raw_index < len(data["entries"]) and "to" in data["entries"][raw_index]:
                        address = str(data["entries"][raw_index]["to"])
                problems.append(PlanProblem(entry=entry_num, address=address, field=field, message=msg))
            elif len(loc) >= 1:
                field = str(loc[0])
                problems.append(PlanProblem(entry=0, address="", field=field, message=msg))
        if "entries" in data:
            entry_count = len(data["entries"])
        else:
            entry_count = 0
        return entry_count, problems


NOT_RUNNING = "The practice server is not running. Start it with: npx emulate@0.12.3 start --service resend"


def _network_error(exc: httpx.ConnectError | httpx.TimeoutException) -> SendResult:
    if isinstance(exc, httpx.ConnectError):
        return SendResult(message=NOT_RUNNING, exit_code=2)
    return SendResult(message="The server did not answer in time", exit_code=2)


def _get_server_message(body: object) -> str:
    if isinstance(body, dict) and "message" in body:
        return str(body["message"])
    return "(no message)"


def _handle_post_response(response: httpx.Response) -> tuple[PostEmailResponse | None, SendResult]:
    try:
        body = response.json()
    except json.JSONDecodeError:
        return None, SendResult(message="The server sent an answer Mailroom can't read (" + str(response.status_code) + ")", exit_code=1)
    msg = _get_server_message(body)
    if response.status_code >= 500:
        return None, SendResult(message="The server failed (" + str(response.status_code) + "): " + msg, exit_code=1)
    if response.status_code == 422:
        return None, SendResult(message="Server refused the email: " + msg, exit_code=1)
    if response.status_code >= 400:
        return None, SendResult(message="Server refused the email (" + str(response.status_code) + "): " + msg, exit_code=1)
    try:
        validated = PostEmailResponse(**body)
    except (ValidationError, TypeError):
        return None, SendResult(message="The server sent an answer Mailroom can't read (" + str(response.status_code) + ")", exit_code=1)
    return validated, SendResult(message="", exit_code=0)


def post_email(api_url: str, api_key: str, email: dict[str, str]) -> tuple[PostEmailResponse | None, SendResult]:
    key = make_idempotency_key(email["subject"], email["to"])
    headers = {"Authorization": "Bearer " + api_key, "Idempotency-Key": key}
    json_body = {"from": "onboarding@resend.dev", "to": email["to"], "subject": email["subject"], "text": email["text"]}
    last_exc: httpx.ConnectError | httpx.TimeoutException | None = None
    last_response: httpx.Response | None = None
    for attempt in range(3):
        try:
            last_response = httpx.post(api_url + "/emails", headers=headers, json=json_body)
            last_exc = None
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            last_exc = exc
            last_response = None
            if attempt < len(RETRY_WAITS):
                time.sleep(RETRY_WAITS[attempt])
                continue
            break
        if _should_retry(last_response) and attempt < len(RETRY_WAITS):
            time.sleep(RETRY_WAITS[attempt])
            continue
        break
    if last_exc is not None:
        return None, _network_error(last_exc)
    if last_response is not None:
        return _handle_post_response(last_response)
    return None, SendResult(message="Send failed", exit_code=1)


def get_email(api_url: str, api_key: str, email_id: str) -> tuple[GetEmailResponse | None, SendResult]:
    try:
        response = httpx.get(
            api_url + "/emails/" + email_id,
            headers={"Authorization": "Bearer " + api_key},
        )
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        return None, _network_error(exc)
    try:
        body = response.json()
    except json.JSONDecodeError:
        return None, SendResult(message="The server sent an answer Mailroom can't read (" + str(response.status_code) + ")", exit_code=1)
    msg = _get_server_message(body)
    if response.status_code >= 500:
        return None, SendResult(message="The server failed (" + str(response.status_code) + "): " + msg, exit_code=1)
    if response.status_code == 404:
        return None, SendResult(message="Unknown email id: " + email_id, exit_code=1)
    if response.status_code >= 400:
        return None, SendResult(message="Server refused the email (" + str(response.status_code) + "): " + msg, exit_code=1)
    try:
        validated = GetEmailResponse(**body)
    except (ValidationError, TypeError):
        return None, SendResult(message="The server sent an answer Mailroom can't read (" + str(response.status_code) + ")", exit_code=1)
    return validated, SendResult(message="", exit_code=0)


def send_all(api_url: str, api_key: str, entries: list[dict[str, str]], latency: float) -> list[tuple[PostEmailResponse | None, SendResult]]:
    results: list[tuple[PostEmailResponse | None, SendResult]] = []
    with httpx.Client() as client:
        for entry in entries:
            time.sleep(latency)
            key = make_idempotency_key(entry["subject"], entry["to"])
            headers = {"Authorization": "Bearer " + api_key, "Idempotency-Key": key}
            json_body = {"from": "onboarding@resend.dev", "to": entry["to"], "subject": entry["subject"], "text": entry["text"]}
            last_exc: httpx.ConnectError | httpx.TimeoutException | None = None
            last_response: httpx.Response | None = None
            for attempt in range(3):
                try:
                    last_response = client.post(api_url + "/emails", headers=headers, json=json_body)
                    last_exc = None
                except (httpx.ConnectError, httpx.TimeoutException) as exc:
                    last_exc = exc
                    last_response = None
                    if attempt < len(RETRY_WAITS):
                        time.sleep(RETRY_WAITS[attempt])
                        continue
                    break
                if _should_retry(last_response) and attempt < len(RETRY_WAITS):
                    time.sleep(RETRY_WAITS[attempt])
                    continue
                break
            if last_exc is not None:
                results.append((None, _network_error(last_exc)))
            elif last_response is not None:
                results.append(_handle_post_response(last_response))
    return results


async def post_email_async(client: httpx.AsyncClient, api_url: str, api_key: str, email: dict[str, str]) -> tuple[PostEmailResponse | None, SendResult]:
    key = make_idempotency_key(email["subject"], email["to"])
    headers = {"Authorization": "Bearer " + api_key, "Idempotency-Key": key}
    json_body = {"from": "onboarding@resend.dev", "to": email["to"], "subject": email["subject"], "text": email["text"]}
    last_exc: httpx.ConnectError | httpx.TimeoutException | None = None
    last_response: httpx.Response | None = None
    for attempt in range(3):
        try:
            last_response = await client.post(api_url + "/emails", headers=headers, json=json_body)
            last_exc = None
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            last_exc = exc
            last_response = None
            if attempt < len(RETRY_WAITS):
                await asyncio.sleep(RETRY_WAITS[attempt])
                continue
            break
        if _should_retry(last_response) and attempt < len(RETRY_WAITS):
            await asyncio.sleep(RETRY_WAITS[attempt])
            continue
        break
    if last_exc is not None:
        return None, _network_error(last_exc)
    if last_response is not None:
        return _handle_post_response(last_response)
    return None, SendResult(message="Send failed", exit_code=1)


async def send_all_async(api_url: str, api_key: str, entries: list[dict[str, str]], latency: float, at_once: int) -> list[tuple[PostEmailResponse | None, SendResult]]:
    sem = asyncio.Semaphore(at_once)
    async def send_one(entry: dict[str, str]) -> tuple[PostEmailResponse | None, SendResult]:
        async with sem:
            await asyncio.sleep(latency)
            return await post_email_async(client, api_url, api_key, entry)
    async with httpx.AsyncClient() as client:
        tasks = [send_one(entry) for entry in entries]
        results = await asyncio.gather(*tasks)
    return list(results)


def write_plan(entries: list[dict[str, str]], run_date: str, outbox: str) -> None:
    os.makedirs(outbox, exist_ok=True)
    path = outbox + "/plan.json"
    plan = {"run_date": run_date, "entries": entries}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)
