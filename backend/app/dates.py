from calendar import monthrange
from datetime import date as Date


def on_day(year: int, month: int, day: int) -> Date:
    return Date(year, month, min(day, monthrange(year, month)[1]))


def next_date(due: Date, due_day: int) -> Date:
    """Same day next month. A payment due on the 31st returns to it after February."""
    return on_day(due.year + due.month // 12, due.month % 12 + 1, due_day)


def add_months(day: Date, count: int) -> Date:
    month = day.month - 1 + count
    return on_day(day.year + month // 12, month % 12 + 1, day.day)


def month_end(day: Date) -> Date:
    return day.replace(day=monthrange(day.year, day.month)[1])
