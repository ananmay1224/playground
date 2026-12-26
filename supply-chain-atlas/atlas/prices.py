"""Price series: what a material costs over time, and what a listed company's shares
trade at. See docs/model/prices.md.

Two stores, because they have different rights:

- data/prices/series.yaml + data/prices/<id>.csv: commodity prices we may republish
  (World Bank, BLS). Committed, cited, one series per material and region.
- tools/.cache/prices/<MIC>/<ticker>.csv: daily share prices and each exchange's
  market index, fetched by tools/prices.py. Never committed: free equity sources
  don't allow redistribution, so the repo holds only what's computed from them.

This module only reads. Nothing here fetches, and nothing here calls a model.
"""
from __future__ import annotations

import csv
import os
import re
from dataclasses import dataclass, field, fields
from typing import Dict, List, Optional, Tuple

import yaml

from .load import DATA_DIR, Dataset

PRICE_FREQUENCIES = ("daily", "weekly", "monthly")
# How each value was formed. An average over the period lags a closing price by about
# half a period, which matters when it's compared with month-end share prices.
PRICE_BASES = ("average", "close", "retail_average")
WORLD = "world"

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_DIR = os.path.join(PROJECT, "tools", ".cache", "prices")
MARKET_FILE = "_market.csv"          # an exchange's benchmark index, next to its tickers

_DATE = re.compile(r"\d{4}-\d{2}(-\d{2})?$")

Points = List[Tuple[str, float]]     # (YYYY-MM or YYYY-MM-DD, value), oldest first


@dataclass
class PriceSeries:
    id: str
    name: str
    material: str                 # what it prices (or stands in for: see `proxy`)
    region: str                   # `world`, a country code, or a region group id
    unit: str                     # e.g. USD/mmbtu, USD/t, USD/dozen
    frequency: str                # one of PRICE_FREQUENCIES
    basis: str                    # one of PRICE_BASES
    source: str                   # sources.yaml id of the release the file came from
    licence: str = ""             # the terms we republish it under
    proxy: str = ""               # set when it prices a related good: why it's used anyway
    file: str = ""                # data/prices/<file>, defaults to <id>.csv
    notes: str = ""
    points: Points = field(default_factory=list, repr=False)


def read_points(path: str) -> Points:
    """A date,value CSV (header optional), oldest first."""
    out = []
    with open(path, newline="") as f:
        for row in csv.reader(f):
            if not row or not _DATE.match(row[0]):
                continue
            out.append((row[0], float(row[1])))
    return out


def load_series(ds: Dataset, data_dir: str = DATA_DIR) -> Tuple[Dict[str, PriceSeries], List[str]]:
    """Every committed price series, with its points, and any errors."""
    d = os.path.join(data_dir, "prices")
    path = os.path.join(d, "series.yaml")
    if not os.path.exists(path):
        return {}, []
    with open(path) as f:
        raw = yaml.safe_load(f) or []
    names = {f.name for f in fields(PriceSeries)} - {"points"}
    out, errors = {}, []
    for i, r in enumerate(raw):
        where = "prices/series.yaml[{}]".format(i)
        unknown = set(r) - names
        if unknown:
            errors.append("{}: unknown field(s) {}".format(where, sorted(unknown)))
            continue
        try:
            s = PriceSeries(**{k: (str(v) if v is not None else "") for k, v in r.items()})
        except TypeError as e:
            errors.append("{}: {}".format(where, e))
            continue
        where = "price series '{}'".format(s.id)
        if s.id in out:
            errors.append("{}: duplicate id".format(where))
        if getattr(ds.nodes.get(s.material), "kind", None) != "material":
            errors.append("{}: '{}' isn't a known material".format(where, s.material))
        if not region_known(ds, s.region):
            errors.append("{}: region '{}' isn't `world`, a country or a region group".format(where, s.region))
        if s.frequency not in PRICE_FREQUENCIES:
            errors.append("{}: frequency must be one of {}".format(where, PRICE_FREQUENCIES))
        if s.basis not in PRICE_BASES:
            errors.append("{}: basis must be one of {}".format(where, PRICE_BASES))
        if s.source not in ds.sources:
            errors.append("{}: unknown source '{}'".format(where, s.source))
        if not s.licence:
            errors.append("{}: needs a licence, since the file is republished".format(where))
        fpath = os.path.join(d, s.file or s.id + ".csv")
        if not os.path.exists(fpath):
            errors.append("{}: no file {}".format(where, os.path.relpath(fpath, data_dir)))
        else:
            s.points = read_points(fpath)
            dates = [p[0] for p in s.points]
            if dates != sorted(set(dates)):
                errors.append("{}: dates must be unique and in order".format(where))
            if any(v <= 0 for _, v in s.points):
                errors.append("{}: prices must be positive (returns are log changes)".format(where))
        out[s.id] = s
    return out, errors


def region_known(ds: Dataset, region: str) -> bool:
    n = ds.nodes.get(region)
    return region == WORLD or getattr(n, "kind", None) == "country" or (
        getattr(n, "kind", None) == "region" and getattr(n, "type", "") == "group")


def region_covers(ds: Dataset, region: str, country: Optional[str]) -> bool:
    """Does a price for `region` apply to a plant in `country`?"""
    if region == WORLD:
        return True
    if not country:
        return False
    if region == country:
        return True
    n = ds.nodes.get(region)
    return getattr(n, "kind", None) == "region" and country in getattr(n, "countries", [])


# ---------------------------------------------------------------- local share prices

def local_path(exchange: str, ticker: Optional[str] = None) -> str:
    return os.path.join(LOCAL_DIR, exchange, (ticker + ".csv") if ticker else MARKET_FILE)


def share_prices(exchange: str, ticker: str) -> Optional[Points]:
    """Daily closes, adjusted for splits and dividends, from the local store; None
    when tools/prices.py hasn't fetched them."""
    p = local_path(exchange, ticker)
    return read_points(p) if os.path.exists(p) else None


def market_prices(exchange: str) -> Optional[Points]:
    p = local_path(exchange)
    return read_points(p) if os.path.exists(p) else None


def month_end(points: Points) -> Dict[str, float]:
    """The last value in each month, keyed YYYY-MM. A monthly series passes through."""
    out = {}
    for d, v in points:
        out[d[:7]] = v
    return out


def futures_prices(material: str) -> Optional[Points]:
    """Daily front-month futures closes for a material, from the local store
    (tools/prices.py futures); None if there's no future for it."""
    p = os.path.join(LOCAL_DIR, "futures", material + ".csv")
    return read_points(p) if os.path.exists(p) else None
