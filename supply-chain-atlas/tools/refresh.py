"""One command to bring the data up to date. Runs every scripted source and prints only
what changed or needs a person.

  .venv/bin/python tools/refresh.py                # quarterly feeds that are due (TrendForce)
  .venv/bin/python tools/refresh.py --year 2025    # also the annual sources for that year:
                                                   #   Comtrade trade, FAOSTAT crops, USGS MCS minerals

Feeds with no script yet (Mercury via press, company 10-Ks) are listed with the
`find it:` hint from data/feeds.yaml, so you know exactly what to look up by hand.
For 10-Ks use tools/sec.py rather than reading the filing.
Exit code 2 means something was written but needs review (a `# CHECK:` line in a file).
"""
import argparse
import os
import subprocess
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)


def run(*args):
    print("$ " + " ".join(os.path.relpath(a, ROOT) if a.startswith(ROOT) else a for a in args), flush=True)
    return subprocess.run([sys.executable, *args], cwd=ROOT).returncode


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--year", type=int, help="also refresh annual sources for this data year")
    a = p.parse_args(argv)
    rc = run(os.path.join(HERE, "trendforce.py"))

    from atlas.feeds import due
    from atlas.load import load
    from trendforce import FEEDS
    for r in due(load(), date.today()):
        if r["feed"] in FEEDS or r["status"] == "upcoming":
            continue
        print("manual  {:30} {} {} (expected ~{})\n        find it: {}".format(
            r["feed"], r["status"], r["next"], r["expected"], r["find"]))

    if a.year:
        rc = max(rc, run(os.path.join(HERE, "comtrade.py"), str(a.year)))
        rc = max(rc, run(os.path.join(HERE, "faostat.py"), str(a.year)))
        from usgs_mcs import EDITIONS
        # MCS edition N carries data years N-2 and N-1.
        ed = next((e for e in sorted(EDITIONS) if a.year in (e - 2, e - 1)), None)
        if ed:
            rc = max(rc, run(os.path.join(HERE, "usgs_mcs.py"), str(ed)))
        else:
            print("usgs_mcs: no MCS edition covering {} in EDITIONS (add its ScienceBase item)".format(a.year))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
