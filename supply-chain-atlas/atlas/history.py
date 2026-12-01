"""Numbers are added, never edited. See docs/model/observations.md.

`changed_numbers(ref)` compares the release files under data/obs/ with the same
files at a git ref (usually `main`) and reports any number that changed or
disappeared. A source revising its figures is a new file with a newer source,
not an edit. An edit is only right when we mistyped what the source said.
"""
from __future__ import annotations

import os
import subprocess
from typing import List

import yaml

from .load import DATA_DIR, OBS_FIELDS


def _rows(doc):
    out = {}
    for row in (doc or {}).get("rows") or []:
        for f in OBS_FIELDS:
            if f in row:
                v = row[f]
                out[(row.get("from"), f)] = v.get("value") if isinstance(v, dict) else v
    return out


def changed_numbers(ref: str, data_dir: str = DATA_DIR) -> List[str]:
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=data_dir,
                          capture_output=True, text=True, check=True).stdout.strip()
    obs = os.path.join(data_dir, "obs")
    rel = os.path.relpath(obs, root)
    listed = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref, "--", rel], cwd=root,
                            capture_output=True, text=True)
    if listed.returncode:
        raise RuntimeError("git couldn't read {}: {}".format(ref, listed.stderr.strip()))
    out = []
    for path in listed.stdout.split():
        if not path.endswith(".yaml"):
            continue
        old = yaml.safe_load(subprocess.run(["git", "show", "{}:{}".format(ref, path)], cwd=root,
                                            capture_output=True, text=True, check=True).stdout)
        here = os.path.join(root, path)
        new = yaml.safe_load(open(here)) if os.path.exists(here) else None
        if new is None:
            out.append("{}: file removed (it was in {})".format(path, ref))
            continue
        if (old or {}).get("source") != new.get("source") or \
                str((old or {}).get("period")) != str(new.get("period")):
            out.append("{}: source or period changed since {}".format(path, ref))
        a, b = _rows(old), _rows(new)
        for key, v in a.items():
            if key not in b:
                out.append("{}: {} {} removed".format(path, *key))
            elif _num(b[key]) != _num(v):
                out.append("{}: {} {} changed from {} to {}".format(path, key[0], key[1], v, b[key]))
    return out


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return v
