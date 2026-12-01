"""Periods and dates. See docs/model/time.md.

Times are strings: a year (2025), a quarter (2025-Q4), a month (2025-10) or a date
(2026-02-26). These helpers turn them into dates that sort correctly. They never
invent precision: a quarter stays a quarter until something needs its first or
last day.
"""
from __future__ import annotations

import calendar
import re
from typing import List, Optional

_Q = re.compile(r"(\d{4})-Q([1-4])")


def period_start(p: Optional[str]) -> Optional[str]:
    """'2025-Q4' -> '2025-10-01', '2025' -> '2025-01-01', '2025-10' -> '2025-10-01'."""
    if not p:
        return None
    m = _Q.fullmatch(p)
    if m:
        return "{}-{:02d}-01".format(m.group(1), 3 * int(m.group(2)) - 2)
    if re.fullmatch(r"\d{4}", p):
        return p + "-01-01"
    if re.fullmatch(r"\d{4}-\d{2}", p):
        return p + "-01"
    return p


def period_end(p: Optional[str]) -> Optional[str]:
    """'2025-Q4' -> '2025-12-31', '2025' -> '2025-12-31', '2025-02' -> '2025-02-28'."""
    if not p:
        return None
    m = _Q.fullmatch(p)
    if m:
        y, month = int(m.group(1)), 3 * int(m.group(2))
        return "{}-{:02d}-{:02d}".format(y, month, calendar.monthrange(y, month)[1])
    if re.fullmatch(r"\d{4}", p):
        return p + "-12-31"
    m = re.fullmatch(r"(\d{4})-(\d{2})", p)
    if m:
        y, month = int(m.group(1)), int(m.group(2))
        return "{}-{:02d}".format(p, calendar.monthrange(y, month)[1])
    return p


def quarter_of(date: str) -> str:
    """'2026-02-26' -> '2026-Q1'. Also accepts a period; uses its start."""
    d = period_start(date)
    return "{}-Q{}".format(d[:4], (int(d[5:7]) - 1) // 3 + 1)


def next_quarter(q: str) -> str:
    y, n = int(q[:4]), int(q[-1])
    return "{}-Q{}".format(y + n // 4, n % 4 + 1)


def quarters(first: str, last: str) -> List[str]:
    """Every quarter from `first` to `last`, inclusive."""
    out, q = [], quarter_of(first)
    last = quarter_of(last)
    while q <= last:
        out.append(q)
        q = next_quarter(q)
    return out


def within(at: str, valid_from: Optional[str], valid_to: Optional[str]) -> bool:
    """Is date `at` inside [valid_from, valid_to]? Both ends inclusive, so
    `valid_to: 2025-02` still holds on 2025-02-28."""
    if valid_from and period_start(valid_from) > at:
        return False
    if valid_to and period_end(valid_to) < at:
        return False
    return True
