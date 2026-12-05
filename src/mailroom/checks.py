from mailroom.models import Issue, Problem, check_subject_length


def check_subject(issue: Issue) -> list[str]:
    problems: list[str] = []
    lines = issue.lines
    subject_line = ""
    count = 0
    for line in lines:
        if line.startswith("Subject:"):
            subject_line = line
            count = count + 1
    if count == 0:
        problems.append("Subject line is missing")
        return problems
    if count > 1:
        problems.append("More than one Subject line")
        return problems
    subject = subject_line[len("Subject:"):].strip()
    if subject == "":
        problems.append("Subject is empty")
        return problems
    length_problem = check_subject_length(subject)
    if length_problem != "":
        problems.append(length_problem)
    return problems


def check_issue_lines(issue: Issue) -> list[Problem]:
    results: list[Problem] = []
    lines = issue.lines

    subject_line_num = 0
    for i in range(len(lines)):
        if lines[i].startswith("Subject:"):
            subject_line_num = i + 1
            break

    subject_not_first = False
    if subject_line_num > 1:
        results.append(Problem(line=subject_line_num, message="Subject must be the first line"))
        subject_not_first = True

    if subject_line_num == 0:
        subject_line_num = 1
    for problem in check_subject(issue):
        results.append(Problem(line=subject_line_num, message=problem))

    preview_line_num = 0
    for i in range(len(lines)):
        if lines[i].startswith("Preview:"):
            preview_line_num = i + 1
            break

    if preview_line_num == 0:
        if subject_not_first:
            results.append(Problem(line=subject_line_num + 1, message="Preview line is missing"))
        else:
            results.append(Problem(line=2, message="Preview line is missing"))
    else:
        if preview_line_num != 2 and not subject_not_first:
            results.append(Problem(line=preview_line_num, message="Preview must be the second line"))
        preview = lines[preview_line_num - 1][len("Preview:"):].strip()
        if len(preview) > 90:
            results.append(Problem(line=preview_line_num, message="Preview is longer than 90 characters"))

    greeting_line_num = 0
    start_after = preview_line_num if preview_line_num > 0 else 2
    for i in range(start_after, len(lines)):
        if lines[i] != "":
            greeting_line_num = i + 1
            break
    if "{{first_name}}" not in issue.body:
        results.append(Problem(line=greeting_line_num, message="Greeting with {{first_name}} is missing"))

    link_positions: list[int] = []
    for i in range(len(lines)):
        n = lines[i].count("](http")
        for k in range(n):
            link_positions.append(i + 1)

    because_line = 0
    unsubscribe_line = 0
    for i in range(len(lines)):
        if lines[i].startswith("You're getting this because"):
            because_line = i + 1
        if "Unsubscribe: {{unsubscribe_url}}" in lines[i]:
            unsubscribe_line = i + 1
    has_footer = because_line > 0 and unsubscribe_line > 0
    footer_start = because_line

    if len(link_positions) == 0:
        if has_footer:
            results.append(Problem(line=footer_start, message="No link"))
        else:
            results.append(Problem(line=len(lines), message="No link"))
    elif len(link_positions) > 1:
        results.append(Problem(line=link_positions[1], message="More than one link"))

    if has_footer:
        signoff_line = 0
        i = because_line - 2
        while i >= 0:
            if lines[i] != "":
                signoff_line = i + 1
                break
            i = i - 1
        if signoff_line == 0 or "](http" in lines[signoff_line - 1]:
            results.append(Problem(line=footer_start, message="Sign-off is missing"))

    if not has_footer:
        results.append(Problem(line=len(lines), message="Footer is missing"))

    if has_footer:
        last_footer_line = because_line
        if unsubscribe_line > because_line:
            last_footer_line = unsubscribe_line
        has_content_after = False
        for i in range(last_footer_line, len(lines)):
            if lines[i] != "":
                has_content_after = True
                break
        if has_content_after:
            results.append(Problem(line=footer_start, message="Footer must be at the end"))

    return results


def check_issue(issue: Issue) -> list[str]:
    results = check_issue_lines(issue)
    messages: list[str] = []
    for result in results:
        messages.append(result.message)
    return messages
