from datetime import date, timedelta


def next_send_date(run_date: date) -> date:
    if run_date.month == 12:
        first_of_next = date(run_date.year + 1, 1, 1)
    else:
        first_of_next = date(run_date.year, run_date.month + 1, 1)
    day = first_of_next
    while day.weekday() != 0:
        day = day + timedelta(days=1)
    return day
