#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Write/Edit/NotebookEdit.

Blocks (exit 2) writes that would break the layout before they happen:
- stray top-level files
- non-kebab-case project folders
- any file in a project folder that wasn't created with /new-project (no PROJECT.md)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ALLOWED_TOP_FILES, KEBAB, PROJECT_FILE, RESERVED_DIRS, ROOT  # noqa: E402


def block(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not path:
        return 0
    rel = os.path.relpath(os.path.realpath(os.path.abspath(path)), os.path.realpath(ROOT))
    if rel.startswith(".."):
        return 0  # outside this repo

    parts = rel.split(os.sep)
    top = parts[0]
    if len(parts) == 1:
        if top not in ALLOWED_TOP_FILES:
            block("Playground rule: no stray top-level files ('{}'). Put it inside a project "
                  "folder. See MANIFESTO.md.".format(top))
        return 0
    if top in RESERVED_DIRS:
        return 0
    if not KEBAB.match(top):
        block("Playground rule P4: project folder '{}' must be kebab-case.".format(top))
    if not os.path.isfile(os.path.join(ROOT, top, PROJECT_FILE)):
        block("Playground rule P3: '{0}/' isn't a scaffolded project. Run the new-project skill "
              "first: python3 .playground/new_project.py {0} \"<one-line summary>\"".format(top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
