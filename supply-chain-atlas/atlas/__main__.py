"""Command line: python -m atlas <command>

  validate [--against REF]     check data/ and print errors and warnings; with --against,
                               also list numbers edited since REF (they should be added)
  due [--today YYYY-MM-DD]     recurring sources (data/feeds.yaml): what's due or overdue
  tree <material>              bill-of-materials tree with producers at each level
  risk [<material>]            concentration (HHI) per material, and who's upstream
  country <CC>                 what a country (ISO code, e.g. TW) makes, as a share of world output,
                               and its share of world exports for each material's HS code
  trade <material>             top exporting countries of the material's HS code (UN Comtrade)
  export                       regenerate web/data.js for index.html
  events                       list shock events in data/events/ and check them
  assemble <material> [--depth N] [--min-share X] [--country CC] [--region R]
           [--include utility|depends_on] [--json]
                               build one supply chain from the store, with a coverage report
  impact <event> [--max-tier N] [--json]
                               what an event hits, how much, and for how long
  ... --as-of YYYY-MM-DD       view the data as it was known on that date
"""
import argparse
import sys

from .graph import Atlas
from .load import load


def _pct(x):
    return "{:5.1f}%".format(x * 100)


def cmd_validate(ds, args):
    from .events import load_events
    from .trade import load_trade
    events, event_errors = load_events(ds)
    trade, trade_errors = load_trade(ds)
    partners, partner_errors = load_trade(ds, scope="partners")
    event_errors = event_errors + trade_errors + partner_errors
    for w in ds.warnings:
        print("warning:", w)
    for e in ds.errors + event_errors:
        print("error:  ", e)
    edited = []
    if getattr(args, "against", None):
        from .history import changed_numbers
        edited = changed_numbers(args.against)
        for line in edited:
            print("edited: ", line)
        if edited:
            print("Numbers are added, not edited. If a source revised them, restore these and add "
                  "a new release file with the newer source. If they were typos, that's fine.")
    print("{} nodes, {} edges, {} sources, {} release files, {} trade files, {} events: {} errors, {} warnings{}".format(
        len(ds.nodes), len(ds.edges), len(ds.sources), len(ds.obs_files),
        sum(len(v) for v in trade.values()) + sum(len(v) for v in partners.values()), len(events),
        len(ds.errors) + len(event_errors),
        len(ds.warnings), ", {} edited numbers".format(len(edited)) if args.against else ""))
    return 1 if ds.errors or event_errors else 0


def cmd_due(ds, args):
    from datetime import date
    from .feeds import due
    today = date.fromisoformat(args.today) if args.today else date.today()
    for r in due(ds, today):
        print("{:<9} {:<30} last {:<8} next {:<11} expected ~{}{}".format(
            r["status"], r["feed"], r["last"] or "-", r["next"], r["expected"],
            "  (typically {:.0f} days after quarter end)".format(r["lag_days"]) if r["lag_days"] else ""))
        if r["status"] != "upcoming":
            print("          find it: {}  {}".format(r["find"], r["url"]))
        if r["gaps"]:
            print("          never captured: {}".format(", ".join(r["gaps"])))
    return 0


def cmd_tree(ds, args):
    atlas = Atlas(ds, args.as_of)

    def show(pid, depth, seen):
        node = ds.nodes[pid]
        print("{}{} ({})".format("  " * depth, node.name, pid))
        rows = atlas.producers(pid)
        via, _ = atlas.market_producers(pid)
        if rows and via != pid:
            print("{}  (shares only known for parent '{}')".format("  " * depth, via))
        for p in rows:
            label = _pct(p.share.value) + " " + p.share.basis if p.share else "  share ?"
            extra = " [{}]".format(", ".join(p.facilities)) if p.facilities else ""
            captive = any(e.captive for e in atlas.edges("supplies", src=p.company)
                          if e.material == pid)
            print("{}  · {} {}{}{}".format("  " * depth, label, ds.nodes[p.company].name,
                                          " (in-house)" if captive else "", extra))
        for child in sorted(atlas.inputs(pid)):
            if child in seen:
                print("{}  ↺ {}".format("  " * (depth + 1), child))
            else:
                show(child, depth + 1, seen | {child})

    show(args.material, 0, {args.material})
    return 0


def cmd_risk(ds, args):
    atlas = Atlas(ds, args.as_of)
    materials = [args.material] + atlas.upstream(args.material) if args.material else sorted(
        n.id for n in ds.of_kind("material"))
    print("{:<26}{:>7}{:>10}  {:<22}{}".format("material", "HHI", "coverage", "top producer", "basis"))
    for pid in materials:
        c = atlas.concentration(pid)
        if c:
            print("{:<26}{:>7}{:>10}  {:<22}{} / {} ({}){}".format(
                pid, c["hhi"], _pct(c["coverage"]),
                "{} {}".format(c["top"], _pct(c["top_share"]).strip()),
                c["basis"], c["denominator"], c["period"],
                "  [via parent {}]".format(c["via"]) if c["via"] != pid else ""))
        else:
            print("{:<26}{:>7}{:>10}".format(pid, "-", "no data"))
    if args.material:
        print("\nUpstream producers of {}, by largest share of any input:".format(args.material))
        for r in atlas.exposure(args.material):
            print("  {:<18}{} of {} ({}, {}){}".format(
                r["producer"], _pct(r["share"]), r["input"], r["basis"], r["period"],
                "  [via parent {}]".format(r["via"]) if r["via"] != r["input"] else ""))
    return 0


def cmd_country(ds, args):
    atlas = Atlas(ds, args.as_of)
    code = args.code.upper()
    rows = atlas.countries().get(code) or []
    if not rows:
        print("no plants in {} in this atlas".format(code))
    else:
        print("{:<26}{:>16}  {:>6}  {}".format("material", "share of world", "plants", "companies"))
    for r in rows:
        if r["low"] is None:
            rng = "unknown"
        elif r["high"] is None:
            rng = ">= " + _pct(r["low"]).strip()
        elif r["high"] - r["low"] < 0.0005:
            rng = _pct(r["low"]).strip()
        else:
            rng = "{}-{}".format(_pct(r["low"]).strip(), _pct(r["high"]).strip())
        print("{:<26}{:>16}  {:>6}  {}{}{}".format(
            r["material"], rng, len(r["plants"]), ", ".join(r["companies"]),
            "  [only known producer country]" if r["sole"] else "",
            "  [via parent {}]".format(r["via"]) if r["via"] else ""))
    if rows:
        print("\nLow end: share placed at plants here. High end adds share not yet placed at a plant.")
    from .trade import REEXPORT_HUBS, UNDERREPORTED, export_share, load_trade
    trade, _ = load_trade(ds)
    out = []
    for n in sorted(ds.of_kind("material"), key=lambda n: n.id):
        t = export_share(trade, n.hs_codes, [code], ds, args.as_of) if n.hs_codes else None
        if t and (t["high"] is None or t["high"] > 0):
            out.append("{:<26}{:>16}  HS {} ({}, {})".format(
                n.id, (">= " + _pct(t["low"]).strip()) if t["high"] is None else _pct(t["high"]).strip(), ", ".join(n.hs_codes),
                ", ".join(r["period"] for r in t["releases"]), ", ".join(r["source"] for r in t["releases"])))
    if out:
        print("\n{:<26}{:>16}".format("material", "share of world exports"))
        print("\n".join(out))
        if code in REEXPORT_HUBS:
            print("{} is a re-export hub: {}.".format(code, REEXPORT_HUBS[code]))
        if code in UNDERREPORTED:
            print("{} is under-reported: {}. Shares are floors.".format(code, UNDERREPORTED[code]))
        print("Exports by value of the whole HS code, which is often broader than the material.")
    return 0 if rows or out else 1


def cmd_trade(ds, args):
    from .trade import load_trade, top_exporters
    trade, _ = load_trade(ds)
    codes = ds.nodes[args.material].hs_codes
    if not codes:
        print("{} has no HS code".format(args.material))
        return 1
    for hs in codes:
        t = top_exporters(trade, hs, ds, args.as_of, n=args.top)
        if not t:
            print("HS {}: no trade data{}".format(hs, " as of " + args.as_of if args.as_of else ""))
            continue
        shared = [n.id for n in ds.of_kind("material") if hs in n.hs_codes and n.id != args.material]
        print("HS {}{}: {} exports, world {:.3g} USD from {} reporters ({})".format(
            hs, " " + t["description"] if t["description"] else "", t["period"], t["world"], t["reporters"], t["source"]))
        if shared:
            print("  also the code for: " + ", ".join(shared))
        for r in t["rows"]:
            print("  {}  {:>6}  {:>10.3g} USD{}".format(r["country"], _pct(r["share"]), r["value"],
                                                      "  (re-export hub)" if r["hub"] else
                                                      "  (under-reported: a floor)" if r["underreported"] else ""))
    return 0


def cmd_export(ds, _):
    from .export import DATA_JS, write
    print(("wrote " if write(ds) else "up to date: ") + DATA_JS)
    return 0


def cmd_events(ds, _):
    from .events import load_events
    events, errors = load_events(ds)
    for ev in sorted(events.values(), key=lambda e: e.start):
        print("{}  {:<28} {:<10} {}".format(ev.start, ev.id, ev.status, ev.name))
    for e in errors:
        print("error:  ", e)
    return 1 if errors else 0


def cmd_impact(ds, args):
    import json
    from .events import load_events
    from .impact import impact, report
    events, errors = load_events(ds)
    if errors:
        print("events have {} errors; run `python -m atlas events`".format(len(errors)))
        return 1
    if args.event not in events:
        print("unknown event '{}' (see `python -m atlas events`)".format(args.event))
        return 1
    from .trade import load_trade
    trade, trade_errors = load_trade(ds)
    if trade_errors:
        print("trade files have {} errors; run `python -m atlas validate`".format(len(trade_errors)))
        return 1
    r = impact(events[args.event], Atlas(ds, args.as_of), args.max_tier, trade)
    print(json.dumps(r, indent=1) if args.json else report(r))
    return 0


def cmd_assemble(ds, args):
    import json
    from .assemble import assemble, report, to_dict
    atlas = Atlas(ds, args.as_of)
    for rid in args.region:
        if getattr(ds.nodes.get(rid), "kind", None) != "region":
            print("unknown region '{}' (see data/places/regions.yaml)".format(rid))
            return 1
    for cc in args.country:
        if getattr(ds.nodes.get(cc.upper()), "kind", None) != "country":
            print("unknown country '{}' (see data/places/countries.yaml)".format(cc))
            return 1
    try:
        chain = assemble(atlas, args.material, depth=args.depth, min_share=args.min_share,
                         countries=args.country, regions=args.region, include=args.include)
    except ValueError as e:
        print(e)
        return 1
    print(json.dumps(to_dict(chain), indent=1) if args.json else report(atlas, chain))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="atlas")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("--against", metavar="REF", help="git ref to compare data/obs/ with, e.g. main")
    d = sub.add_parser("due")
    d.add_argument("--today", help="pretend it's this date (YYYY-MM-DD)")
    sub.add_parser("export")
    t = sub.add_parser("tree")
    t.add_argument("material")
    r = sub.add_parser("risk")
    r.add_argument("material", nargs="?")
    c = sub.add_parser("country")
    c.add_argument("code")
    tr = sub.add_parser("trade")
    tr.add_argument("material")
    tr.add_argument("--top", type=int, default=10)
    a = sub.add_parser("assemble")
    a.add_argument("material")
    a.add_argument("--depth", type=int, help="recipe steps to walk up from the material")
    a.add_argument("--min-share", type=float, help="drop inputs below this cost share (0-1)")
    a.add_argument("--country", action="append", default=[], help="keep sites in this country (repeatable)")
    a.add_argument("--region", action="append", default=[], help="keep sites in this region (repeatable)")
    a.add_argument("--include", action="append", default=[], choices=["utility", "depends_on"],
                   help="add what's left out by default (repeatable)")
    a.add_argument("--json", action="store_true")
    sub.add_parser("events")
    im = sub.add_parser("impact")
    im.add_argument("event")
    im.add_argument("--max-tier", type=int, default=3, choices=[0, 1, 2, 3],
                    help="hide evidence above this tier (0 reported .. 3 reasoned)")
    im.add_argument("--json", action="store_true")
    for s in (t, r, c, tr, im, a):
        s.add_argument("--as-of")
    args = p.parse_args(argv)

    ds = load()
    if args.cmd != "validate" and ds.errors:
        print("data has {} errors; run `python -m atlas validate`".format(len(ds.errors)))
        return 1
    if getattr(args, "material", None) and getattr(ds.nodes.get(args.material), "kind", None) != "material":
        print("unknown material '{}'".format(args.material))
        return 1
    return {"validate": cmd_validate, "due": cmd_due, "tree": cmd_tree, "risk": cmd_risk, "country": cmd_country,
            "export": cmd_export, "events": cmd_events, "impact": cmd_impact, "trade": cmd_trade,
            "assemble": cmd_assemble}[args.cmd](ds, args)


if __name__ == "__main__":
    sys.exit(main())
