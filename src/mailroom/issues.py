from mailroom.models import Issue


def parse_issue(text: str) -> Issue:
    lines = text.split("\n")
    subject = ""
    preview = ""
    body_start = 0

    if len(lines) > 0 and lines[0].startswith("Subject:"):
        subject = lines[0][len("Subject:"):].strip()
        body_start = 1

    if len(lines) > 1 and lines[1].startswith("Preview:"):
        preview = lines[1][len("Preview:"):].strip()
        body_start = 2

    body = "\n".join(lines[body_start:])

    links: list[str] = []
    for line in lines:
        pos = 0
        while pos < len(line):
            marker = line.find("](http", pos)
            if marker == -1:
                break
            url_start = marker + 2
            url_end = line.find(")", url_start)
            if url_end == -1:
                break
            links.append(line[url_start:url_end])
            pos = url_end + 1

    return Issue(subject=subject, preview=preview, body=body, links=links, lines=lines)


def load_issue(path: str) -> Issue:
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return parse_issue(text)
