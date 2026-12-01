"""What an event does to the supply chains in the atlas. Plain code: it reads the
event and the graph and never calls a model, so the same files give the same answer.
See docs/model/events.md.

Steps:
  1. match each footprint to production sites (`Atlas.sites`)
  2. per material, the share of world supply lost, as a low-high range
  3. downstream materials (`input_of`) and known buyers (`supplies`)
  4. timing: when it's felt, whether supply can be substituted, and recovery

Unknowns stay unknown. A hit site with no stated loss counts as 0 at the low end
and its whole share at the high end. A missing number is reported as missing,
never filled in.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Dict, List, Optional

from .events import TIERS, Event, Footprint, Range
from .graph import Atlas, _share_key, period_start
from .trade import export_share, load_trade

LOCATED = 1          # tier for anything code matched itself
STATISTICAL = 2      # tier for shares code computed from trade data
# A country whose share of world exports is below this is left out, so a landslide
# in a country that exports a few laptops doesn't read as a laptop shock.
TRADE_MIN_SHARE = 0.001


def _km(lat1, lon1, lat2, lon2):
    """Great-circle distance."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def _matches(fp: Footprint, site: Dict) -> bool:
    if fp.kind == "area":
        return (not site["placeholder"] and site["lat"] is not None and
                _km(fp.area.lat, fp.area.lon, site["lat"], site["lon"]) <= fp.area.radius_km)
    if fp.kind == "countries":
        return not site["placeholder"] and site["country"] in fp.countries
    if fp.kind == "entities":
        # Naming a company covers its unplaced output too.
        return (site["id"] in fp.entities or site["facility"] in fp.entities or
                site["company"] in fp.entities)
    if fp.kind == "materials":
        return True          # every site of the listed materials
    return False


def _all_essential(a: Optional[bool], b: Optional[bool]) -> Optional[bool]:
    """False if either step isn't essential, None if either doesn't say, else True."""
    if a is False or b is False:
        return False
    if a is None or b is None:
        return None
    return True


def _rng(r: Optional[Range]) -> Optional[Dict]:
    if r is None:
        return None
    return {"low": r.low, "high": r.high, "tier": r.tier, "tier_name": TIERS[r.tier],
            "source": r.source, "quote": r.quote, "reason": r.reason}


def _widest(ranges: List[Optional[Dict]]) -> Optional[Dict]:
    """Several footprints hit the same thing: take the largest bounds, and the
    weakest evidence among them."""
    rs = [r for r in ranges if r]
    if not rs:
        return None
    return {"low": max(r["low"] for r in rs), "high": max(r["high"] for r in rs),
            "tier": max(r["tier"] for r in rs), "tier_name": TIERS[max(r["tier"] for r in rs)],
            "from": [r for r in rs]}


class Impact:
    def __init__(self, event: Event, atlas: Atlas, max_tier: int = 3, trade=None):
        self.ev, self.ds, self.max_tier = event, atlas.ds, max_tier
        # The graph as it stood when the event started (who made what, and the shares
        # for that period), as known by the caller's `known_by`. Without this, a 2024
        # earthquake would be judged against 2026 shares, and producers that had
        # exited (Western Digital's NAND) would count as alternatives.
        self.known_by = atlas.known_by
        self.as_of = atlas.as_of
        self.atlas = Atlas(atlas.ds, at=event.start, known_by=atlas.known_by)
        self.trade = trade if trade is not None else load_trade(self.ds)[0]

    def _visible(self, r: Optional[Range]) -> Optional[Range]:
        """A range drops out if its tier is above the cut-off, or (under as_of) its
        source wasn't published yet."""
        if r is None or r.tier > self.max_tier:
            return None
        if self.known_by and r.source and self.ds.sources[r.source].published > self.known_by:
            return None
        return r

    # ------------------------------------------------------------ 1-2: direct hits

    def direct(self) -> Dict[str, Dict]:
        materials = sorted(n.id for n in self.ds.of_kind("material"))
        sites = {m: self.atlas.sites(m) for m in materials}
        hit = defaultdict(lambda: {"loss": [], "duration": [], "substitution": [], "footprints": []})
        stated = defaultdict(list)
        traded = defaultdict(list)
        for i, fp in enumerate(self.ev.footprints):
            loss = _rng(self._visible(fp.capacity_loss))
            dur = _rng(self._visible(fp.duration_days))
            sub = _rng(self._visible(fp.substitution_days))
            matched = set()
            for p in (fp.materials or materials):
                for s in sites[p]:
                    if _matches(fp, s):
                        h = hit[s["id"]]
                        h["site"] = s
                        h["loss"].append(loss)
                        h["duration"].append(dur)
                        h["substitution"].append(sub)
                        h["footprints"].append(i)
                        matched.add(p)
            sw = _rng(self._visible(fp.share_of_world))
            # A stated share stands in for producers the graph doesn't have. Once the
            # graph has them, the sites are used instead, so nothing is counted twice.
            if sw and not matched:
                stated[fp.materials[0]].append({"share": sw, "loss": loss, "duration": dur,
                                               "substitution": sub, "footprint": i})
            # Under that, the country trade layer: the countries' share of world
            # exports, for materials with HS codes that matched no site and have no
            # stated share. See docs/model/trade.md.
            if fp.kind == "countries" and self.max_tier >= STATISTICAL:
                for p in (fp.materials or materials):
                    if p in matched or (sw and p == fp.materials[0]):
                        continue
                    t = self._trade_share(p, fp.countries)
                    if t:
                        traded[p].append(dict(t, loss=loss, duration=dur, substitution=sub,
                                              footprint=i))

        out = {}
        for p in materials:
            rows = [dict(h, site=h["site"]) for h in hit.values() if h["site"]["material"] == p]
            if not rows and not stated[p] and not traded[p]:
                continue
            out[p] = self._material_loss(p, rows, stated[p], sites[p], traded[p])
        return out

    def _trade_share(self, material, countries):
        # Only for materials the graph has no producers for. Where it has them, a
        # country with no plants really has none of this material, and an HS code is
        # far broader (KR exports lots of HS 854231, none of it notebook CPUs).
        if self.atlas.producers(material):
            return None
        codes = self.ds.nodes[material].hs_codes
        t = export_share(self.trade, codes, countries, self.ds, self.known_by,
                         until=self.ev.start[:4]) if codes else None
        if not t or (t["high"] is not None and t["high"] < TRADE_MIN_SHARE):
            return None
        shared = sorted(n.id for n in self.ds.of_kind("material")
                        if n.id != material and set(n.hs_codes) & set(codes))
        rels = t["releases"]
        return {"share": {"low": t["low"], "high": t["high"], "tier": STATISTICAL,
                          "tier_name": TIERS[STATISTICAL],
                          "source": rels[0]["source"] if len(rels) == 1 else None},
                "denominator": "world exports of HS " + ", ".join(r["hs"] for r in rels),
                "period": ", ".join(sorted({r["period"] for r in rels})),
                "sources": sorted({r["source"] for r in rels}),
                "countries": t["countries"], "hubs": t["hubs"], "underreported": t["underreported"],
                "exports": t["exports"],
                "world": t["world"], "unit": t["unit"], "hs_shared_with": shared,
                "reporters_not_yet_released": t["reporters_not_yet_released"]}

    def _material_loss(self, material, rows, stated, all_sites, traded=()):
        lo = hi = 0.0
        share_unknown = False
        loss_unknown = []
        hit_sites = []
        hit_companies = set()
        hit_ids = {h["site"]["id"] for h in rows}
        # A plant whose fraction of its company's output isn't known has no share of
        # its own. Its output sits in the company's placeholder ("plants unknown"), so
        # that placeholder's share goes in the high end, once per company, at the
        # worst loss among the company's unsplit hit plants.
        placeholder = {s["company"]: s for s in all_sites if s["placeholder"]}
        unsplit_worst = {}
        for h in rows:
            s = h["site"]
            loss = _widest(h["loss"])
            hit_companies.add(s["company"])
            share = s["share"]
            l_lo, l_hi = (loss["low"], loss["high"]) if loss else (0.0, 1.0)
            if share is not None:
                lo += share * l_lo
                hi += share * l_hi
            elif not s["placeholder"]:
                ph = placeholder.get(s["company"])
                if ph and ph["share"] is not None and s["facility"] in ph.get("unsplit_plants", []):
                    unsplit_worst[s["company"]] = max(unsplit_worst.get(s["company"], 0.0), l_hi)
                else:
                    share_unknown = True        # the company has no share at all
            else:
                share_unknown = True
            if not loss:
                loss_unknown.append(s["id"])
            hit_sites.append({"site": s["id"], "company": s["company"], "facility": s["facility"],
                              "country": s["country"], "lat": s["lat"], "lon": s["lon"],
                              "share": share, "loss": loss, "duration": _widest(h["duration"]),
                              "footprints": h["footprints"], "tier": LOCATED})
        unplaced = 0.0
        for company, worst in unsplit_worst.items():
            ph = placeholder[company]
            if ph["id"] not in hit_ids:
                unplaced += ph["share"] * worst
        hi += unplaced
        tiers = [LOCATED] if hit_sites else []
        for st in stated:
            loss = st["loss"]
            l_lo, l_hi = (loss["low"], loss["high"]) if loss else (0.0, 1.0)
            lo += st["share"]["low"] * l_lo
            hi += st["share"]["high"] * l_hi
            tiers.append(max(st["share"]["tier"], loss["tier"] if loss else 0))
        for t in traded:
            loss = t["loss"]
            l_lo, l_hi = (loss["low"], loss["high"]) if loss else (0.0, 1.0)
            lo += t["share"]["low"] * l_lo
            if t["share"]["high"] is None:
                share_unknown = True        # an under-reported country: a floor only
            else:
                hi += t["share"]["high"] * l_hi
            tiers.append(max(STATISTICAL, loss["tier"] if loss else 0))
        tiers += [x["loss"]["tier"] for x in hit_sites if x["loss"]]
        tier = max(tiers) if tiers else LOCATED
        return {
            "material": material,
            "world_supply_lost": {"low": round(lo, 4), "high": None if share_unknown else round(min(hi, 1.0), 4),
                                  "tier": tier, "tier_name": TIERS[tier],
                                  "unplaced_share_in_high": round(unplaced, 4),
                                  # shares borrowed from a parent material (see analyses.md)
                                  "via": sorted({h["site"]["via"] for h in rows if h["site"].get("via")}
                                                | {placeholder[c]["via"] for c in unsplit_worst
                                                   if placeholder[c].get("via")})},
            "sites": hit_sites,
            "stated": stated,
            "trade": list(traded),
            "sites_with_unknown_loss": loss_unknown,
            "companies": sorted(hit_companies),
            "recovery_days": _widest([x["duration"] for x in hit_sites] +
                                     [st["duration"] for st in list(stated) + list(traded)]),
            "stated_substitution_days": _widest(
                [r for h in rows for r in h["substitution"]] +
                [st["substitution"] for st in list(stated) + list(traded)]),
        }

    # ------------------------------------------------------------ 3: who's downstream

    def downstream(self, material: str) -> List[Dict]:
        """Materials that use `material`, at any depth. `essential` is True only if every
        step on the path is marked essential, None if any step doesn't say."""
        out, frontier = {}, [(material, [material], True)]
        while frontier:
            cur, path, ess = frontier.pop()
            for e in self.atlas.edges("input_of", src=cur):
                if e.dst in path:
                    continue
                e2 = _all_essential(ess, e.essential)
                prev = out.get(e.dst)
                if prev is None or len(path) + 1 < len(prev["path"]):
                    out[e.dst] = {"material": e.dst, "path": path + [e.dst], "essential": e2,
                                  "tier": LOCATED}
                frontier.append((e.dst, path + [e.dst], e2))
        return sorted(out.values(), key=lambda r: (len(r["path"]), r["material"]))

    def buyers(self, material: str, companies: List[str]) -> List[Dict]:
        """Known `supplies` edges out of a hit company for this material, with when the
        buyer runs out. Goods already shipped keep arriving for the lead time, then
        the buyer lives off its stock:
          - buffer known:            felt = lead + buffer
          - only the interval known: felt = lead + 0 .. lead + interval. The buyer
            could be anywhere in its reorder cycle; this assumes no extra safety stock.
        Otherwise it's unknown, and `missing` says what would fill it in."""
        out = []
        for e in self.atlas.edges("supplies"):
            if e.material != material or self.atlas.company_of(e.src) not in companies:
                continue
            lead, buf, every = (self._latest(e.lead_time_days), self._latest(e.buffer_days),
                                self._latest(e.shipment_interval_days))
            felt, missing = None, []
            if lead is None:
                missing.append("lead_time_days")
            if buf is None and every is None:
                missing.append("buffer_days or shipment_interval_days")
            if not missing:
                used = [lead, buf or every]
                felt = {"low": lead.value + (buf.value if buf else 0),
                        "high": lead.value + (buf or every).value,
                        "from": "buffer" if buf else "shipment interval",
                        "estimated": any(o.estimated for o in used),
                        "sources": sorted({o.source for o in used if o.source})}
            out.append({"supplier": e.src, "buyer": e.dst, "material": material,
                        "captive": e.captive, "edge": e.id,
                        "mode": e.transport.mode if e.transport else None,
                        "shipment_interval_days": every.value if every else None,
                        "felt_after_days": felt, "missing": missing, "tier": LOCATED})
        return out

    # ------------------------------------------------------------ 4: substitution

    def _latest(self, obs):
        seen = [o for o in obs if not (self.known_by and o.source and
                                       self.ds.sources[o.source].published > self.known_by)]
        return max(seen, key=lambda o: period_start(o.period) or "", default=None)

    def substitution(self, material: str, hit: Dict) -> Dict:
        hit_companies = set(hit["companies"])
        # Upper bound on what a hit company loses: its whole output times the worst
        # loss at any of its hit sites (1 if no loss is stated).
        worst = defaultdict(float)
        for s in hit["sites"]:
            worst[s["company"]] = max(worst[s["company"]], s["loss"]["high"] if s["loss"] else 1.0)
        others = [p for p in self.atlas.producers(material) if p.company not in hit_companies]
        # Market shares can come from a parent material (see analyses.md). A company
        # counts as hit if any of its plants is, so its unhit plants aren't counted
        # as an alternative. That makes alternative_share a lower bound.
        via, market = self.atlas.market_producers(material)
        # One basis, denominator and period, like `concentration`: the set covering
        # the most of the market. Shares from different quarters don't add up.
        groups = defaultdict(list)
        for p in market:
            if p.share:
                groups[_share_key(p.share)].append(p)
        best = max(groups.values(), key=lambda g: sum(p.share.value for p in g), default=[])
        market_share = {p.company: p.share.value for p in best}
        alt_share = [market_share[p.company] for p in others if p.company in market_share]
        spare, lost, unit = 0.0, 0.0, None
        complete = bool(others)
        for p in self.atlas.producers(material):
            for st in p.sites:
                cap, out = self._latest(st.capacity), self._latest(st.output)
                if p.company in hit_companies:
                    if not out:
                        complete = False
                        continue
                    unit = unit or out.unit
                    complete &= out.unit == unit
                    lost += out.value * worst[p.company]
                else:
                    if not (cap and out):
                        complete = False
                        continue
                    unit = unit or cap.unit
                    complete &= cap.unit == unit == out.unit
                    spare += max(cap.value - out.value, 0.0)
        if not others and not hit["stated"] and not hit["trade"]:
            feasible, why = "not feasible", "no other known producer"
        elif complete and unit:
            feasible = "feasible" if spare >= lost else "not feasible"
            why = "spare capacity {:.3g} vs lost output {:.3g} {}".format(spare, lost, unit)
        else:
            feasible, why = "unknown", "no spare-capacity data for the other producers"
        return {
            "alternatives": [{"company": p.company, "share": market_share.get(p.company)}
                             for p in others],
            "alternative_share": round(sum(alt_share), 4) if alt_share else None,
            "alternative_share_via": via if via != material else None,
            "feasible": feasible, "why": why,
            "substitutes": [{"material": e.src, "switch_time_days": e.switch_time_days,
                             "cost_premium": e.cost_premium}
                            for e in self.atlas.edges("substitutes", dst=material)],
            "qualified_second_sources": [{"supplier": e.src, "buyer": e.dst,
                                          "qualification_time_days": e.qualification_time_days}
                                         for e in self.atlas.edges("qualified_for")
                                         if e.material == material],
            "stated_days": hit["stated_substitution_days"],
            # Other countries' exports: the rest of world exports, as a range.
            "other_exporters_share": {"low": None if any(t["share"]["high"] is None for t in hit["trade"])
                                      else round(1 - max(t["share"]["high"] for t in hit["trade"]), 4),
                                      "high": round(1 - max(t["share"]["low"] for t in hit["trade"]), 4)}
                                     if hit["trade"] else None,
        }

    # ------------------------------------------------------------ all of it

    def run(self) -> Dict:
        direct = self.direct()
        materials = []
        for p, hit in direct.items():
            materials.append(dict(hit, downstream=self.downstream(p),
                                  buyers=self.buyers(p, hit["companies"]),
                                  substitution=self.substitution(p, hit)))
        # "Material exposure": some supply is (or may be) lost.
        exposed = any((h["world_supply_lost"]["high"] or 0) > 0 or
                      h["world_supply_lost"]["high"] is None for h in materials)
        return {
            "event": self.ev.id, "name": self.ev.name, "start": self.ev.start,
            "as_of": self.as_of, "at": self.ev.start, "max_tier": self.max_tier,
            "exposed": exposed,
            "materials": sorted(materials, key=lambda h: -(h["world_supply_lost"]["high"] or 1)),
            "claims": [{"text": c.text, "tier": c.tier, "tier_name": TIERS[c.tier],
                        "source": c.source, "quote": c.quote, "reason": c.reason}
                       for c in self.ev.claims if self._visible(c)],
            "out_of_model": [{"name": o.name, "why": o.why} for o in self.ev.out_of_model],
        }


def impact(event: Event, atlas: Atlas, max_tier: int = 3, trade=None) -> Dict:
    return Impact(event, atlas, max_tier, trade).run()


# ---------------------------------------------------------------- text report

def _pct(x):
    return "?" if x is None else "{:.1f}%".format(x * 100)


def _days(r):
    if not r:
        return "unknown"
    lo, hi = r["low"], r["high"]
    txt = "{:g} days".format(lo) if lo == hi else "{:g}-{:g} days".format(lo, hi)
    return "{} [tier {} {}]".format(txt, r["tier"], r["tier_name"])


def report(r: Dict) -> str:
    out = ["{} ({}, from {}){}".format(r["name"], r["event"], r["start"],
                                       "  as of " + r["as_of"] if r["as_of"] else ""),
           "evidence shown: tier {} and below".format(r["max_tier"]), ""]
    if not r["exposed"]:
        out.append("No material exposure in this atlas.")
    for p in r["materials"]:
        w = p["world_supply_lost"]
        rng = _pct(w["low"]) if w["low"] == w["high"] else "{} to {}".format(
            _pct(w["low"]), _pct(w["high"]) if w["high"] is not None else "unknown")
        out.append("{}: world supply lost {}  [tier {} {}]{}".format(
            p["material"], rng, w["tier"], w["tier_name"],
            "  (shares via parent {})".format(", ".join(w["via"])) if w["via"] else ""))
        for s in p["sites"]:
            loss = s["loss"]
            out.append("  hit  {:<44} share {:>6}  loss {}".format(
                s["site"], _pct(s["share"]) if s["share"] is not None else "unsplit",
                "{}-{}".format(_pct(loss["low"]), _pct(loss["high"])) if loss else "unknown"))
        for st in p["stated"]:
            out.append("  stated share of world {}-{} [tier {}] ({})".format(
                _pct(st["share"]["low"]), _pct(st["share"]["high"]), st["share"]["tier"],
                st["share"]["source"]))
        for t in p["trade"]:
            out.append("  exports from {}: {} to {} of {} ({}, {}) [tier 2 statistical]".format(
                ", ".join(t["countries"]), _pct(t["share"]["low"]),
                _pct(t["share"]["high"]) if t["share"]["high"] is not None else "unknown",
                t["denominator"], t["period"], ", ".join(t["sources"])))
            if t["hubs"]:
                out.append("    {} re-exports: counted 0 at the low end".format(", ".join(t["hubs"])))
            if t["underreported"]:
                out.append("    {}: under-reported in Comtrade, so this is a floor".format(
                    ", ".join(t["underreported"])))
            if t["hs_shared_with"]:
                out.append("    same HS code as {}: this is the share of the whole code".format(
                    ", ".join(t["hs_shared_with"])))
        if w["unplaced_share_in_high"]:
            out.append("  high end includes {} not yet placed at plants".format(
                _pct(w["unplaced_share_in_high"])))
        out.append("  recovery: " + _days(p["recovery_days"]))
        sub = p["substitution"]
        out.append("  substitution: {} ({}); other producers hold {}; stated: {}".format(
            sub["feasible"], sub["why"], _pct(sub["alternative_share"]), _days(sub["stated_days"])))
        if sub["other_exporters_share"]:
            o = sub["other_exporters_share"]
            out.append("  other countries export {} to {} of world exports".format(_pct(o["low"]), _pct(o["high"])))
        for b in p["buyers"]:
            f = b["felt_after_days"]
            when = "unknown (no {})".format(" or ".join(b["missing"])) if f is None else (
                "{:g}{} days (from {}{})".format(
                    f["low"], "" if f["low"] == f["high"] else "-{:g}".format(f["high"]),
                    f["from"], ", estimated" if f["estimated"] else ""))
            out.append("  buyer {} <- {}{}: felt after {}".format(
                b["buyer"], b["supplier"], " by " + b["mode"] if b["mode"] else "", when))
        if p["downstream"]:
            out.append("  downstream: " + ", ".join(
                "{}{}".format(d["material"], {True: "", None: " (essential?)", False: " (not essential)"}[d["essential"]])
                for d in p["downstream"]))
        out.append("")
    if r["claims"]:
        out.append("Claims:")
        out += ["  [tier {}] {}  ({})".format(c["tier"], c["text"], c["source"] or "reasoned")
                for c in r["claims"]]
    if r["out_of_model"]:
        out.append("Outside this atlas:")
        out += ["  {}: {}".format(o["name"], o["why"]) for o in r["out_of_model"]]
    return "\n".join(out)
