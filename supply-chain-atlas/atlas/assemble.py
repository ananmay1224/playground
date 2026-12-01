"""Chain assembly: build one supply chain from the shared store, on request.

See docs/model/assembly.md. The store holds materials, companies, plants and sites
with no industry attached. `assemble(atlas, root)` walks the recipe upstream from
`root` and keeps only what that chain needs:

1. Walk the recipe: follow `input_of` upstream, stopping at materials already seen,
   at `depth`, and at inputs whose cost share is below `min_share`. Utility
   materials are left out unless asked for. `alt_group` options are all kept, each
   marked with the sites that use it.
2. Collect sites: every visible production site of a chain material, filtered by
   place, and the `supplies` edges with at least one end among them.
3. Follow coupling: a by-product site in the chain brings in the main product's
   site (`by_product_of`), marked coupled. Its recipe isn't walked.
4. Apply the mask: other uses of a chain material collapse into an "other demand"
   line (the materials outside the chain it goes into, plus `demand_split`).

Then a coverage report per material lists what's known and what's a gap.
Everything respects the Atlas's `as_of`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from .graph import Atlas

INCLUDES = ("utility", "depends_on")
PARTIAL = 0.9     # known shares below this fraction of the market are "partial"


@dataclass
class ChainMaterial:
    id: str
    depth: int                                       # recipe steps from the root
    used_by: List[str] = field(default_factory=list)  # chain materials it goes into
    inputs: List[str] = field(default_factory=list)   # inputs kept in the chain
    alt_group: Optional[str] = None                   # set when it's one of several options
    users: List[str] = field(default_factory=list)    # sites choosing this option
    cut: List[Dict] = field(default_factory=list)     # inputs left out, and why


@dataclass
class Chain:
    root: str
    as_of: Optional[str]
    place: Optional[Dict]                             # {"countries": [...], "area": id}
    materials: Dict[str, ChainMaterial]
    sites: List[str]
    coupled: List[Dict]                               # main-product sites of by-products
    links: List[Dict]                                 # supplies edges touching the chain
    dependencies: List[Dict]                          # depends_on edges (kept or counted)
    other_demand: Dict[str, Dict]
    coverage: Dict[str, Dict]
    left_out: Dict[str, int]                          # what the defaults didn't include
    # With a place filter: sites with no known location, which might be in the place.
    unplaced: Dict[str, List[str]] = field(default_factory=dict)


def _place_filter(atlas: Atlas, countries=(), regions=()):
    """Countries and areas to keep, or None for everywhere."""
    if not countries and not regions:
        return None
    keep = {"countries": set(c.upper() for c in countries), "areas": set()}
    for rid in regions:
        r = atlas.ds.nodes[rid]
        if rid not in atlas.g:
            raise ValueError("region '{}' doesn't exist at {}".format(rid, atlas.at))
        if r.type == "group":
            keep["countries"] |= set(r.countries)
        else:
            keep["areas"].add(rid)
    return keep


def site_place(atlas: Atlas, site):
    """(country, area) where a site produces; (None, None) for a company total."""
    if site.facility:
        f = atlas.ds.nodes[site.facility]
        return f.country or None, f.area
    return site.country, None


def assemble(atlas: Atlas, root: str, depth: Optional[int] = None,
             min_share: Optional[float] = None, countries=(), regions=(),
             include=()) -> Chain:
    ds = atlas.ds
    for i in include:
        if i not in INCLUDES:
            raise ValueError("--include takes {}, not '{}'".format(", ".join(INCLUDES), i))
    if root not in atlas.g:
        raise ValueError("'{}' isn't a material at {}".format(root, atlas.at))
    place = _place_filter(atlas, countries, regions)
    left_out = {"utility": 0, "depends_on": 0, "below_min_share": 0, "beyond_depth": 0,
                "unplaced_sites": 0, "sites_elsewhere": 0}

    # 1. Walk the recipe, breadth first, so each material gets its shortest depth.
    mats: Dict[str, ChainMaterial] = {root: ChainMaterial(root, 0)}
    queue = [root]
    while queue:
        m = queue.pop(0)
        cm = mats[m]
        for e in sorted(atlas.edges("input_of", dst=m), key=lambda e: e.src):
            src = ds.nodes[e.src]
            why = None
            if src.utility and "utility" not in include:
                why, key = "utility", "utility"
            elif depth is not None and cm.depth >= depth:
                why, key = "beyond depth {}".format(depth), "beyond_depth"
            elif min_share is not None:
                s = atlas._latest(e.cost_share)
                if s and s.value < min_share:
                    why, key = "cost share {:.1%} < {:.1%}".format(s.value, min_share), "below_min_share"
            if why:
                cm.cut.append({"input": e.src, "why": why})
                left_out[key] += 1
                continue
            cm.inputs.append(e.src)
            if e.src not in mats:
                mats[e.src] = ChainMaterial(e.src, cm.depth + 1, alt_group=e.alt_group)
                queue.append(e.src)
            mats[e.src].used_by.append(m)

    # 2. Sites, filtered by place.
    def kept(site) -> bool:
        if place is None:
            return True
        country, area = site_place(atlas, site)
        if country is None:
            return False
        return country in place["countries"] or (area is not None and area in place["areas"])

    sites, unplaced = [], {}
    for m in mats:
        all_sites = atlas.site_nodes(m)
        # A company total is placed through its plants when it has any; with none,
        # its output could be anywhere, including the place asked about.
        with_plants = {atlas.company_of(st.id) for st in all_sites if st.facility}
        for st in all_sites:
            if kept(st):
                sites.append(st.id)
            elif site_place(atlas, st)[0] is not None:
                left_out["sites_elsewhere"] += 1
            elif st.company not in with_plants:
                unplaced.setdefault(m, []).append(st.id)
                left_out["unplaced_sites"] += 1
    site_set = set(sites)
    for cm in mats.values():
        if cm.alt_group:
            cm.users = [s for s in sites for u in cm.used_by
                        if ds.nodes[s].material == u and ds.nodes[s].alt_choice == cm.id]

    # 3. Coupling: the main product's site controls a by-product's supply.
    coupled = []
    for e in atlas.edges("by_product_of"):
        if e.src in site_set and e.dst not in site_set:
            coupled.append({"site": e.dst, "by_product_site": e.src,
                            "material": ds.nodes[e.dst].material, "edge": e.id,
                            "ratio": _ratio(atlas, e)})

    # Supply links with at least one end in the chain. The other end may be outside
    # the place filter: imports into "UK bread" matter.
    links = []
    for e in atlas.edges("supplies"):
        if e.material not in mats:
            continue
        users = mats[e.material].used_by or [e.material]
        a = _ends(atlas, e.src, [e.material], site_set)
        b = _ends(atlas, e.dst, users, site_set)
        if a or b:
            links.append({"edge": e.id, "from": e.src, "to": e.dst, "material": e.material,
                          "captive": e.captive, "from_sites": a, "to_sites": b,
                          "outside": [end for end, s in ((e.src, a), (e.dst, b)) if not s]})

    # Dependencies (equipment, services, licences): not consumed, so not recipe.
    deps = []
    for e in atlas.edges("depends_on"):
        if e.src in mats or e.src in site_set:
            deps.append({"edge": e.id, "from": e.src, "to": e.dst,
                         "dependency": e.dependency, "essential": e.essential})
    if "depends_on" not in include:
        left_out["depends_on"] = len(deps)
        deps = []

    # 4. The mask: other uses of each chain material, collapsed to one line.
    other = {}
    for m in mats:
        uses = sorted({e.dst for e in atlas.edges("input_of", src=m) if e.dst not in mats})
        split = _demand_split(atlas, ds.nodes[m])
        if uses or split:
            other[m] = {"uses": uses, "split": split}

    chain = Chain(root, atlas.as_of, _place_out(place), mats, sites, coupled, links,
                  deps, other, {}, left_out, unplaced)
    chain.coverage = {m: _coverage(atlas, chain, m) for m in mats}
    return chain


def _ratio(atlas, e):
    q = atlas._latest(e.ratio)
    return {"value": q.value, "unit": q.unit, "period": q.period, "source": q.source} if q else None


def _ends(atlas: Atlas, nid: str, materials: List[str], site_set: Set[str]) -> List[str]:
    """Chain sites an edge end stands for: the site itself, a plant's site, or a
    company's sites, for any of `materials`."""
    node = atlas.ds.nodes[nid]
    out = []
    for m in materials:
        for st in atlas.site_nodes(m):
            if st.id not in site_set:
                continue
            if node.kind == "site":
                hit = st.id == nid
            elif node.kind == "facility":
                hit = st.facility == nid
            else:
                hit = atlas.company_of(st.id) == nid
            if hit:
                out.append(st.id)
    return out


def _demand_split(atlas: Atlas, material) -> List[Dict]:
    """The latest visible end-use split, one row per end use (the denominator)."""
    best = {}
    for s in material.demand_split:
        if atlas._visible(s):
            k = s.denominator
            if k not in best or atlas._newest([best[k], s]) is s:
                best[k] = s
    return sorted(({"use": s.denominator, "value": s.value, "basis": s.basis,
                    "period": s.period, "source": s.source} for s in best.values()),
                  key=lambda r: -r["value"])


def _place_out(place):
    if place is None:
        return None
    return {"countries": sorted(place["countries"]), "areas": sorted(place["areas"])}


def _coverage(atlas: Atlas, chain: Chain, m: str) -> Dict:
    """What the store knows about one chain material, and the gaps."""
    ds = atlas.ds
    cm = chain.materials[m]
    in_edges = atlas.edges("input_of", dst=m)
    quantified = [e.src for e in in_edges if e.qty_per_unit or e.cost_share]
    sites = [ds.nodes[s] for s in chain.sites if ds.nodes[s].material == m]
    located = [s for s in sites if site_place(atlas, s)[0]]
    conc = atlas.concentration(m)
    gaps = []
    if not in_edges and not cm.cut:
        gaps.append("no inputs recorded")
    elif in_edges and not quantified:
        gaps.append("no input quantities")
    unknown = chain.unplaced.get(m, [])
    if unknown:
        gaps.append("{} producer{} with no known location".format(
            len(unknown), "s" if len(unknown) > 1 else ""))
    elif not sites:
        gaps.append("no producers" + (" in this place" if chain.place else ""))
    elif not located:
        gaps.append("no producer locations")
    if conc is None:
        gaps.append("no market shares")
    elif conc["coverage"] < PARTIAL:
        gaps.append("shares cover {:.0%} of the market".format(conc["coverage"]))
    od = chain.other_demand.get(m)
    if od and od["uses"] and not od["split"]:
        gaps.append("other uses have no demand split")
    return {
        "inputs": len(in_edges),
        "inputs_quantified": len(quantified),
        "sites": len(sites),
        "sites_located": len(located),
        "sites_unplaced": len(unknown),
        "shares": None if conc is None else {
            "coverage": conc["coverage"], "hhi": conc["hhi"], "period": conc["period"],
            "basis": conc["basis"], "via": conc["via"] if conc["via"] != m else None},
        "gaps": gaps,
    }


def to_dict(chain: Chain) -> Dict:
    return {
        "root": chain.root, "as_of": chain.as_of, "place": chain.place,
        "materials": [{"id": cm.id, "depth": cm.depth, "used_by": cm.used_by,
                       "inputs": cm.inputs, "alt_group": cm.alt_group, "users": cm.users,
                       "cut": cm.cut, "coverage": chain.coverage[cm.id],
                       "other_demand": chain.other_demand.get(cm.id)}
                      for cm in chain.materials.values()],
        "sites": chain.sites, "coupled": chain.coupled, "links": chain.links,
        "dependencies": chain.dependencies, "left_out": chain.left_out,
    }


def report(atlas: Atlas, chain: Chain) -> str:
    ds = atlas.ds
    out = []
    head = "Chain for {}".format(ds.nodes[chain.root].name)
    if chain.place:
        head += " in " + ", ".join(chain.place["countries"] + chain.place["areas"])
    if chain.as_of:
        head += " as of " + chain.as_of
    out.append(head)
    out.append("{} materials, {} sites, {} supply links{}".format(
        len(chain.materials), len(chain.sites), len(chain.links),
        ", {} coupled sites".format(len(chain.coupled)) if chain.coupled else ""))
    out.append("")
    out.append("{:<28}{:>6}{:>9}{:>9}  {}".format("material", "sites", "shares", "HHI", "gaps"))
    for cm in chain.materials.values():
        c = chain.coverage[cm.id]
        sh = c["shares"]
        out.append("{:<28}{:>6}{:>9}{:>9}  {}".format(
            "  " * cm.depth + cm.id + (" [{}]".format(cm.alt_group) if cm.alt_group else ""),
            c["sites"],
            "{:.0%}".format(sh["coverage"]) + ("*" if sh["via"] else "") if sh else "-",
            sh["hhi"] if sh else "-",
            "; ".join(c["gaps"]) or "none"))
    if any(chain.coverage[m]["shares"] and chain.coverage[m]["shares"]["via"] for m in chain.materials):
        out.append("* shares only known for a parent material")
    if chain.other_demand:
        out.append("")
        out.append("Other demand (uses outside this chain):")
        for m, od in chain.other_demand.items():
            split = ", ".join("{} {:.0%}".format(r["use"], r["value"]) for r in od["split"])
            out.append("  {:<26}{}{}".format(m, ", ".join(od["uses"]) or "-",
                                             "  (split: {})".format(split) if split else ""))
    if chain.coupled:
        out.append("")
        out.append("Coupled sites (a chain by-product follows their output):")
        for c in chain.coupled:
            out.append("  {} -> {}".format(c["by_product_site"], c["site"]))
    cut = [(cm.id, x) for cm in chain.materials.values() for x in cm.cut]
    notes = [k.replace("_", " ") + ": " + str(v) for k, v in chain.left_out.items() if v]
    if cut or notes:
        out.append("")
        out.append("Left out: " + "; ".join(notes))
        for m, x in cut:
            out.append("  {} -> {}: {}".format(x["input"], m, x["why"]))
    return "\n".join(out)
