"""The human review step for drafted events: `python -m atlas review`.

Ingestion (tools/ingest.py) writes drafts to data/events/drafts/. Nothing reads a
draft as a fact until a person accepts it here. Accepting moves the file into
data/events/, moves the draft's own citations into data/sources.yaml, and stamps
`drafted.reviewed`. Every change is printed; nothing is dropped silently. No model is
called here. See docs/model/ingestion.md.
"""
from __future__ import annotations

import os
from datetime import date
from typing import Dict, List, Optional

import yaml

from .events import load_drafts
from .load import DATA_DIR, Dataset
from .model import Source

LEDGER = os.path.join("ingest", "ledger.yaml")   # under data/: feed items already handled


def _drafts_dir(data_dir):
    return os.path.join(data_dir, "events", "drafts")


def _source_yaml(s: Dict) -> str:
    """One sources.yaml entry, in the file's own hand-written style."""
    lines = []
    for i, k in enumerate(f.name for f in Source.__dataclass_fields__.values()):
        v = s.get(k)
        if v is None or v == "":
            continue
        text = yaml.safe_dump(v, default_flow_style=True, allow_unicode=True, width=10 ** 6).strip()
        if text.endswith("\n..."):
            text = text[:-4].strip()
        if text.endswith("..."):
            text = text[:-3].strip()
        lines.append(("- " if not lines else "  ") + "{}: {}".format(k, text))
    return "\n".join(lines) + "\n"


def summary(ds: Dataset, data_dir: str = DATA_DIR) -> List[str]:
    """One block of text per draft: what it says, where it came from, what's wrong."""
    drafts, errors = load_drafts(ds, data_dir)
    out = []
    for ev in sorted(drafts.values(), key=lambda e: (e.start, e.id)):
        d = ev.drafted
        lines = ["{}  {}  ({}, {})".format(ev.start, ev.id, ev.label or "no label", ev.name),
                 "  drafted by {}{} at {}".format(d.by, " with " + d.model if d.model else "", d.at)]
        for fp in ev.footprints:
            what = fp.area and "{:.2f},{:.2f} r={:g} km".format(fp.area.lat, fp.area.lon, fp.area.radius_km) \
                or ", ".join(fp.countries or fp.entities or fp.materials)
            nums = ["{} {:g}-{:g} (tier {})".format(k, r.low, r.high, r.tier) for k, r in
                    (("capacity_loss", fp.capacity_loss), ("duration_days", fp.duration_days),
                     ("substitution_days", fp.substitution_days), ("share_of_world", fp.share_of_world)) if r]
            lines.append("  footprint {}: {}{}{}".format(
                fp.kind, what, " [materials: {}]".format(", ".join(fp.materials)) if fp.kind != "materials" and fp.materials else "",
                "  " + "; ".join(nums) if nums else ""))
        for c in ev.claims:
            lines.append("  claim (tier {}): {}".format(c.tier, c.text))
            if c.quote:
                lines.append('    "{}"'.format(c.quote))
        for o in ev.out_of_model:
            lines.append("  out of model: {} ({})".format(o.name, o.why))
        for s in d.sources:
            lines.append("  source {}: {} <{}>".format(s.get("id"), s.get("title"), s.get("url")))
        for c in d.checks:
            lines.append("  code changed: " + c)
        mine = [e for e in errors if e.startswith("events/drafts/{}.yaml".format(ev.id))]
        for e in mine:
            lines.append("  error: " + e)
        out.append("\n".join(lines))
    shown = {ev.id for ev in drafts.values()}
    for e in errors:
        if not any(e.startswith("events/drafts/{}.yaml".format(i)) for i in shown):
            out.append("error: " + e)
    return out


def accept(ds: Dataset, eid: str, today: Optional[str] = None, data_dir: str = DATA_DIR) -> List[str]:
    """Move a draft into data/events/. Returns the changes made, one line each.

    Raises ValueError, changing nothing, when the draft doesn't validate or an event
    with that id already exists.
    """
    drafts, errors = load_drafts(ds, data_dir)
    path = os.path.join(_drafts_dir(data_dir), eid + ".yaml")
    if eid not in drafts:
        raise ValueError("no draft '{}' in events/drafts/".format(eid))
    mine = [e for e in errors if e.startswith("events/drafts/{}.yaml".format(eid))]
    if mine:
        raise ValueError("draft '{}' has errors; fix or reject it:\n  ".format(eid) + "\n  ".join(mine))
    dest = os.path.join(data_dir, "events", eid + ".yaml")
    if os.path.exists(dest):
        raise ValueError("events/{}.yaml already exists".format(eid))
    with open(path) as f:
        text = f.read()
    raw = yaml.safe_load(text)
    drafted = raw["drafted"]
    moved = drafted.pop("sources", None) or []
    drafted["reviewed"] = today or date.today().isoformat()
    changes = []
    if moved:
        src_path = os.path.join(data_dir, "sources.yaml")
        with open(src_path) as f:
            existing = f.read()
        block = "".join("\n" + _source_yaml(s) for s in moved)
        with open(src_path, "w") as f:
            f.write(existing.rstrip("\n") + "\n" + block)
        for s in moved:
            changes.append("sources.yaml: added {}".format(s["id"]))
    header = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
    with open(dest, "w") as f:
        f.write(header + yaml.safe_dump(raw, sort_keys=False, allow_unicode=True, width=100))
    os.remove(path)
    changes.append("events/drafts/{0}.yaml -> events/{0}.yaml, drafted.reviewed: {1}".format(eid, drafted["reviewed"]))
    changes.append(_ledger_mark(data_dir, eid, "accepted"))
    return [c for c in changes if c]


def reject(ds: Dataset, eid: str, data_dir: str = DATA_DIR) -> List[str]:
    """Delete a draft. Its feed items stay in the ledger, so ingestion won't redraft them."""
    path = os.path.join(_drafts_dir(data_dir), eid + ".yaml")
    if not os.path.exists(path):
        raise ValueError("no draft '{}' in events/drafts/".format(eid))
    os.remove(path)
    return [c for c in ("deleted events/drafts/{}.yaml".format(eid), _ledger_mark(data_dir, eid, "rejected")) if c]


def load_ledger(data_dir: str = DATA_DIR) -> List[Dict]:
    p = os.path.join(data_dir, LEDGER)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return yaml.safe_load(f) or []


def save_ledger(rows: List[Dict], data_dir: str = DATA_DIR):
    p = os.path.join(data_dir, LEDGER)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write("# Feed items tools/ingest.py has handled, so it never reads or pays for them twice.\n"
                "# Written by tools/ingest.py and `atlas review`. See docs/model/ingestion.md.\n")
        f.write(yaml.safe_dump(rows, sort_keys=False, allow_unicode=True, width=200))


def _ledger_mark(data_dir, eid, outcome) -> str:
    rows = load_ledger(data_dir)
    hit = [r for r in rows if r.get("event") == eid]
    for r in hit:
        r["outcome"] = outcome
    if hit:
        save_ledger(rows, data_dir)
        return "ingest/ledger.yaml: {} item(s) marked {}".format(len(hit), outcome)
    return ""
