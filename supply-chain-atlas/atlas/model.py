"""Core data model. See docs/model/ for the reasoning behind each field.

Design rules:
- Every number is an *observation*: a value, a period it describes, and the source
  that reported it. One edge can carry many observations over time.
- Risk is never stored. It is computed from these facts (see graph.py).
- Times are strings: periods like "2025-Q4" / "2025" / "2025-10", dates like "2026-02-26".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

CONFIDENCE = ("high", "med", "low")
SHARE_BASES = ("revenue", "units", "volume", "capacity", "bom_cost", "unstated")
NODE_KINDS = ("material", "company", "facility", "site", "country", "region")
CADENCES = ("quarterly", "annual")


# ---------------------------------------------------------------- observations

@dataclass
class Quantity:
    """An absolute amount, e.g. 19.30e9 USD of revenue in 2025-Q4."""
    value: float
    unit: str
    period: Optional[str] = None
    source: Optional[str] = None
    estimated: bool = False
    forecast: bool = False    # a projection, published before the period ended
    quote: str = ""           # the sentence or table row the number came from


@dataclass
class Share:
    """A fraction of some total. The total must be named, because vendors report
    shares on different bases (revenue vs units vs capacity) and they don't mix."""
    value: float          # 0..1
    basis: str            # one of SHARE_BASES
    denominator: str      # what this is a share of, e.g. "global DRAM revenue"
    period: Optional[str] = None
    source: Optional[str] = None
    estimated: bool = False
    forecast: bool = False
    quote: str = ""


# ---------------------------------------------------------------- sources

@dataclass
class Source:
    id: str
    title: str
    url: str
    publisher: str
    published: str        # when it became public; backtests must not see it earlier
    retrieved: str
    feed: Optional[str] = None   # the recurring release this is one issue of (data/feeds.yaml)


@dataclass
class Feed:
    """A source that publishes on a schedule, like TrendForce's quarterly DRAM
    ranking. `atlas due` uses these to list releases we haven't captured yet."""
    id: str
    publisher: str
    title: str
    materials: List[str]
    cadence: str              # quarterly | annual
    url: str = ""             # where new issues appear
    find: str = ""            # how to spot the next issue there
    notes: str = ""


# ---------------------------------------------------------------- nodes
# See docs/model/nodes.md. Materials, companies and places are stored on their own;
# a production site is where a company, a material and (optionally) a plant meet.

@dataclass
class Node:
    id: str
    kind: str
    name: str
    notes: str = ""


@dataclass
class Material(Node):
    """A kind of thing, with no maker in it: laptop, DRAM, neon gas, yeast."""
    category: str = ""
    hs_codes: List[str] = field(default_factory=list)
    # A broader material this one is a slice of (leading-edge-logic-wafer -> logic-wafer).
    # Market data is often only reported for the parent; analyses fall back to it
    # and say so.
    parent: Optional[str] = None
    utility: bool = False          # used almost everywhere (electricity, water); assembly skips it
    shelf_life_days: List[Quantity] = field(default_factory=list)
    global_output: List[Quantity] = field(default_factory=list)
    demand_split: List[Share] = field(default_factory=list)   # output by end use


@dataclass
class Listing:
    """Where a company's shares trade, for a time. Prices are fetched by ticker and
    exchange (tools/prices.py); see docs/model/prices.md."""
    ticker: str                   # the exchange's own symbol: CF, YAR, 2330, 285A
    exchange: str                 # ISO 10383 MIC: XNYS, XNAS, XOSL, XTAI ...
    currency: str = ""            # ISO 4217 of the quote
    valid_from: Optional[str] = None   # first trading day under this ticker
    valid_to: Optional[str] = None     # delisted, renamed or moved
    primary: bool = True          # False for a secondary line (ADR, dual listing)
    notes: str = ""


@dataclass
class Company(Node):
    hq_country: str = ""          # ISO 3166-1 alpha-2
    aliases: List[str] = field(default_factory=list)
    valid_from: Optional[str] = None   # when it started existing under this id
    valid_to: Optional[str] = None     # when it stopped (merged, split, renamed)
    parent_company: Optional[str] = None
    external_ids: Dict[str, str] = field(default_factory=dict)   # wikidata, lei
    # Hand-entered "known for" materials, only where the company has no site yet.
    # Everywhere else it's worked out from sites (Atlas.known_for).
    known_for: List[str] = field(default_factory=list)
    listings: List[Listing] = field(default_factory=list)   # empty: private, or not entered


@dataclass
class Operator:
    """One company running a facility, for a time, maybe with a stake."""
    company: str
    share: Optional[float] = None
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None


@dataclass
class Facility(Node):
    # Who runs it, over time. Several at once for a joint venture; the first listed
    # among those valid at a time is the primary operator, whose output it counts as.
    operators: List[Operator] = field(default_factory=list)
    country: str = ""
    city: str = ""
    area: Optional[str] = None    # an `area` region it sits in
    lat: Optional[float] = None
    lon: Optional[float] = None
    location_precision: str = ""  # site | city | country
    sources: List[str] = field(default_factory=list)
    valid_from: Optional[str] = None   # opened
    valid_to: Optional[str] = None     # closed


@dataclass
class Site(Node):
    """One material made by one company, at one plant if we know it. The map's node.

    - company + no facility: the company's total, or what isn't placed at a plant yet
    - facility (+ company optional): one plant; the company defaults to the facility's
      operator at the time viewed
    - country only: a sector-level site ("wheat in France"), for producers with no
      company data
    """
    material: str = ""
    company: Optional[str] = None
    facility: Optional[str] = None
    country: Optional[str] = None
    alt_choice: Optional[str] = None   # which option it uses where the recipe has an alt_group
    sources: List[str] = field(default_factory=list)
    confidence: str = "med"
    estimated: bool = False
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    capacity: List[Quantity] = field(default_factory=list)
    output: List[Quantity] = field(default_factory=list)
    shares: List[Share] = field(default_factory=list)
    # Plant sites only: this plant's fraction of its company's output of the
    # material. Used to split the company's market share across plants.
    share_of_company: List[Share] = field(default_factory=list)


@dataclass
class Country(Node):
    """Keyed by ISO 3166-1 alpha-2."""


@dataclass
class Region(Node):
    type: str = ""                # one of REGION_TYPES: group (of countries) | area (inside a country)
    countries: List[str] = field(default_factory=list)   # group
    boundary: Optional[str] = None                       # area: path under data/places/boundaries/
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None


REGION_TYPES = ("group", "area")


# ---------------------------------------------------------------- edges

@dataclass
class Transport:
    mode: str = ""                # sea | air | rail | road | pipeline
    route: List[str] = field(default_factory=list)   # place ids, in order
    cost_per_unit: Optional[Quantity] = None


@dataclass
class Edge:
    # envelope, shared by every edge type
    id: str
    type: str
    src: str
    dst: str
    sources: List[str] = field(default_factory=list)  # evidence the relationship exists
    confidence: str = "med"
    estimated: bool = False
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    notes: str = ""

    # input_of: material -> material
    qty_per_unit: Optional[Quantity] = None
    cost_share: List[Share] = field(default_factory=list)
    essential: Optional[bool] = None
    alt_group: Optional[str] = None           # inputs that can stand in for each other

    # supplies / qualified_for: for one material
    material: Optional[str] = None
    volume: List[Quantity] = field(default_factory=list)
    share_of_buyer_need: List[Share] = field(default_factory=list)
    share_of_supplier_output: List[Share] = field(default_factory=list)
    contract: Optional[str] = None            # spot | long_term | unknown
    captive: bool = False                     # in-house: supplier and buyer are one company
    # Timing, each a list of Quantity in days (see docs/model/edges.md):
    lead_time_days: List[Quantity] = field(default_factory=list)          # supplier ships -> buyer receives
    buffer_days: List[Quantity] = field(default_factory=list)             # buyer's inventory cover
    shipment_interval_days: List[Quantity] = field(default_factory=list)  # time between shipments
    transport: Optional[Transport] = None
    qualification_time_days: Optional[float] = None

    # substitutes: material -> material
    applies_to: List[str] = field(default_factory=list)
    switch_time_days: Optional[float] = None
    cost_premium: Optional[float] = None
    performance_penalty: str = ""

    # by_product_of: site -> site (by-product per unit of the main product)
    ratio: List[Quantity] = field(default_factory=list)

    # depends_on: site|material -> material|company, not used up
    dependency: Optional[str] = None          # one of DEPENDENCY_KINDS


DEPENDENCY_KINDS = ("equipment", "service", "licence", "utility")
SUPPLY_ENDS = ("company", "facility", "site")

# Which fields each edge type may set, and which node kinds it may connect.
EDGE_TYPES: Dict[str, dict] = {
    "input_of": {
        "src": ("material",), "dst": ("material",),
        "fields": {"qty_per_unit", "cost_share", "essential", "alt_group"},
    },
    "supplies": {
        "src": SUPPLY_ENDS, "dst": SUPPLY_ENDS,
        "fields": {"material", "volume", "share_of_buyer_need", "share_of_supplier_output",
                   "contract", "captive", "lead_time_days", "buffer_days",
                   "shipment_interval_days", "transport"},
        "required": {"material"},
    },
    "qualified_for": {
        "src": SUPPLY_ENDS, "dst": ("company",),
        "fields": {"material", "qualification_time_days"},
        "required": {"material"},
    },
    "substitutes": {
        "src": ("material",), "dst": ("material",),
        "fields": {"applies_to", "switch_time_days", "cost_premium", "performance_penalty"},
    },
    "by_product_of": {
        "src": ("site",), "dst": ("site",),
        "fields": {"ratio"},
    },
    "depends_on": {
        "src": ("site", "material"), "dst": ("material", "company"),
        "fields": {"dependency", "essential"},
        "required": {"dependency"},
    },
}

ENVELOPE = {"id", "type", "src", "dst", "sources", "confidence", "estimated",
            "valid_from", "valid_to", "notes"}
