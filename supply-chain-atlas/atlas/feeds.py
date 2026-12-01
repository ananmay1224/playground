"""Recurring sources: which issues have we captured, and which are due?

See docs/model/feeds.md. A feed's history tells us its rhythm: for quarterly
feeds, the typical gap between a quarter ending and its release coming out.
`due()` uses that to say when the next issue should appear.
"""
from __future__ import annotations

from datetime import date, timedelta
from statistics import median
from typing import Dict, List, Optional

from .load import Dataset, _observations
from .periods import next_quarter, period_end, period_start

DEFAULT_LAG_DAYS = 75     # quarter end to release, when a feed has no history yet
GRACE_DAYS = 21           # how late an issue can be before we call it overdue
SOON_DAYS = 14


def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def coverage(ds: Dataset, feed_id: str) -> Dict[str, List[str]]:
    """period -> source ids from this feed with numbers for that period. Forecasts
    don't count: a projection isn't the issue that reports the quarter."""
    ids = {s.id for s in ds.sources.values() if s.feed == feed_id}
    out: Dict[str, List[str]] = {}
    for e in ds.with_numbers():
        for _, o in _observations(e):
            if o.source in ids and o.period and not o.forecast:
                out.setdefault(o.period, [])
                if o.source not in out[o.period]:
                    out[o.period].append(o.source)
    return out


def lag_days(ds: Dataset, feed_id: str) -> Optional[float]:
    """Median days from a quarter's end to the first issue that reported it."""
    lags = []
    for period, sids in coverage(ds, feed_id).items():
        if "-Q" not in period:
            continue
        first = min(ds.sources[s].published for s in sids)
        lags.append((_d(first) - _d(period_end(period))).days)
    return median(lags) if lags else None


def due(ds: Dataset, today: date) -> List[Dict]:
    rows = []
    for f in ds.feeds.values():
        issues = [s for s in ds.sources.values() if s.feed == f.id]
        last_pub = max((s.published for s in issues), default=None)
        quarters = sorted((p for p in coverage(ds, f.id) if "-Q" in p), key=period_start)
        lag = lag_days(ds, f.id)
        if f.cadence == "quarterly" and quarters:
            last = quarters[-1]
            nxt = next_quarter(last)
            expected = _d(period_end(nxt)) + timedelta(days=lag if lag is not None else DEFAULT_LAG_DAYS)
            missing = _gaps(quarters)
        else:
            last, nxt, missing = (last_pub[:4] if last_pub else None), "next issue", []
            step = 365 if f.cadence == "annual" else 91
            expected = _d(last_pub) + timedelta(days=step) if last_pub else today
        if today > expected + timedelta(days=GRACE_DAYS):
            status = "overdue"
        elif today >= expected - timedelta(days=SOON_DAYS):
            status = "due"
        else:
            status = "upcoming"
        rows.append({"feed": f.id, "title": f.title, "last": last, "next": nxt,
                     "expected": expected.isoformat(), "status": status, "lag_days": lag,
                     "issues": len(issues), "gaps": missing, "find": f.find, "url": f.url})
    order = {"overdue": 0, "due": 1, "upcoming": 2}
    return sorted(rows, key=lambda r: (order[r["status"]], r["expected"]))


def _gaps(quarters: List[str]) -> List[str]:
    """Quarters between the first and last captured with nothing from this feed."""
    have, out = set(quarters), []
    q = quarters[0]
    while q != quarters[-1]:
        q = next_quarter(q)
        if q not in have:
            out.append(q)
    return out
