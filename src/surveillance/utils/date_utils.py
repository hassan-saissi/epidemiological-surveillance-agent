"""Small helpers for ECDC period codes ("2019-03" monthly, "2019" yearly)."""

from __future__ import annotations

from datetime import date


def period_to_date(period: str) -> date:
    """'2019-03' -> date(2019, 3, 1); '2019' -> date(2019, 1, 1)."""
    parts = period.split("-")
    return date(int(parts[0]), int(parts[1]) if len(parts) > 1 else 1, 1)


def add_months(period: str, months: int) -> str:
    """'2019-11' + 3 -> '2020-02'."""
    y, m = map(int, period.split("-"))
    total = y * 12 + (m - 1) + months
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def months_between(start: str, end: str) -> int:
    """Number of months from start to end ('2019-01' -> '2019-04' = 3)."""
    y1, m1 = map(int, start.split("-"))
    y2, m2 = map(int, end.split("-"))
    return (y2 - y1) * 12 + (m2 - m1)
