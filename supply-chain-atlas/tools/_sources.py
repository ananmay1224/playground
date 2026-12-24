"""Add entries to data/sources.yaml from the fetch scripts, so nobody pastes them by hand.

    from _sources import add_source
    add_source({"id": ..., "title": ..., "url": ..., "publisher": ..., "published": ...})

An id that's already there is left alone (the existing entry may carry hand edits);
the call returns False. Keys are written in the file's usual order. `_comment` becomes
a `# ...` line under the entry (sources have no notes field).
"""
import json
import os
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "sources.yaml")
ORDER = ["id", "title", "url", "publisher", "published", "retrieved", "feed"]


def _ids():
    with open(PATH) as f:
        return set(re.findall(r"^- id: (\S+)", f.read(), re.M))


def _val(v):
    s = str(v)
    # Quote anything YAML could misread: colons, hashes, leading specials, commas in flow.
    if re.search(r"[:#\[\]{},&*!|>'\"%@`]", s) or s != s.strip() or s.lower() in ("yes", "no", "true", "false", "null"):
        return json.dumps(s, ensure_ascii=False)
    return s


def add_source(entry):
    if entry["id"] in _ids():
        return False
    entry = dict(entry)
    entry.setdefault("retrieved", time.strftime("%Y-%m-%d"))
    comment = entry.pop("_comment", None)
    keys = [k for k in ORDER if k in entry] + [k for k in entry if k not in ORDER]
    lines = ["- {}: {}".format(keys[0], _val(entry[keys[0]]))]
    lines += ["  {}: {}".format(k, _val(entry[k])) for k in keys[1:]]
    if comment:
        lines.append("  # " + comment)
    with open(PATH) as f:
        text = f.read()
    with open(PATH, "a") as f:
        f.write(("" if text.endswith("\n\n") else "\n" if text.endswith("\n") else "\n\n") + "\n".join(lines) + "\n")
    return True
