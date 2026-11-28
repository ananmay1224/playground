#!/usr/bin/env python3
"""Scaffold a new project folder (P3).

Usage: python3 .playground/new_project.py <kebab-name> "<one-line summary>"
"""
import datetime
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import KEBAB, ROOT, is_project_name  # noqa: E402

PROJECT_MD = """---
name: {name}
summary: {summary}
status: active
created: {today}
---

# {name}

{summary}

## Goal

What are we trying to build or find out?

## How to run

How to start it. If it has an `index.html`, it's served on the site.
"""

LEARNINGS_MD = """# Learnings: {name}

Things we found out while building this. Newest first. One bullet per insight:
what happened, and what to do next time. The restroom repo harvests this file.

<!-- - {today}: example: asking for a test first made the agent stop guessing at the API. -->
"""

CLAUDE_MD = """# {name}

You're working in the `{name}` project. Rules (see the root MANIFESTO.md):

- Keep every file for this project inside `{name}/`.
- Don't read, import, or link to other top-level project folders. You may use `shared/`.
- Keep dependencies and build config local to this folder.
- Add non-obvious discoveries to `LEARNINGS.md` as you go.
"""


def main(argv):
    if len(argv) < 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    name, summary = argv[1], " ".join(argv[2:]).strip().replace("\n", " ")
    if not KEBAB.match(name):
        print("error: '{}' isn't kebab-case (e.g. my-cool-app)".format(name), file=sys.stderr)
        return 1
    if not is_project_name(name):
        print("error: '{}' is a reserved name".format(name), file=sys.stderr)
        return 1
    path = os.path.join(ROOT, name)
    if os.path.exists(path):
        print("error: {}/ already exists".format(name), file=sys.stderr)
        return 1
    if not summary:
        print("error: give a one-line summary", file=sys.stderr)
        return 1

    today = datetime.date.today().isoformat()
    os.makedirs(path)
    for fname, tpl in (("PROJECT.md", PROJECT_MD), ("LEARNINGS.md", LEARNINGS_MD),
                       ("CLAUDE.md", CLAUDE_MD)):
        with open(os.path.join(path, fname), "w", encoding="utf-8") as f:
            f.write(tpl.format(name=name, summary=summary, today=today))

    subprocess.run([sys.executable, os.path.join(ROOT, ".playground", "build_index.py")], check=True)
    print("created {}/ (PROJECT.md, LEARNINGS.md, CLAUDE.md) and updated index.html".format(name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
