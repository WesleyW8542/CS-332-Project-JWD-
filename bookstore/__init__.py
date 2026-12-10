"""Local smart bookstore project scaffold."""

from datetime import datetime


def local_date(timestamp: str) -> str:
    """Show a stored UTC timestamp as a YYYY-MM-DD date in the computer's local time."""
    try:
        return datetime.fromisoformat(timestamp).astimezone().strftime("%Y-%m-%d")
    except ValueError:
        return timestamp[:10]


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"{sign}${dollars:,}.{remainder:02d}"
