#!/usr/bin/env python3
"""Check the repo against MANIFESTO.md. Exit 1 on any error.

Usage: python3 .playground/validate.py [--quiet]
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (ALLOWED_TOP_FILES, KEBAB, PROJECT_FIELDS, PROJECT_FILE,  # noqa: E402
                    RESERVED_DIRS, ROOT, STATUSES, parse_frontmatter, repo_files)

MAX_SCAN_BYTES = 1_000_000

# Relative paths that climb out of the current folder, e.g. ../../other-app/x.js
UP_REF = re.compile(r"(?<![\w.])((?:\.\./)+)([A-Za-z0-9_.-]+)")

SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    # Real keys mix in uppercase letters; requiring one avoids flagging lowercase
    # URL slugs like ".../news-...-sk-hynix-wuxi-dalian-hit-trillion-won/".
    ("OpenAI-style API key", re.compile(r"\bsk-(?:proj-)?(?=[a-z0-9_-]*[A-Z])[A-Za-z0-9_-]{32,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,})")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
]
ENV_FILE = re.compile(r"(?:^|/)\.env(?:\.(?!example$|sample$|template$)[^/]+)?$")


def read_text(path):
    try:
        if os.path.getsize(path) > MAX_SCAN_BYTES:
            return None
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, rule, msg):
        self.errors.append("[{}] {}".format(rule, msg))

    def warn(self, rule, msg):
        self.warnings.append("[{}] {}".format(rule, msg))


def check_layout(files, r):
    tops = sorted({f.split("/", 1)[0] for f in files})
    projects = []
    for top in tops:
        is_dir = os.path.isdir(os.path.join(ROOT, top))
        if not is_dir:
            if top not in ALLOWED_TOP_FILES:
                r.error("layout", "stray top-level file '{}'. Move it into a project.".format(top))
            continue
        if top in RESERVED_DIRS:
            continue
        if not KEBAB.match(top):
            r.error("P4", "'{}/' isn't kebab-case. Rename it (e.g. my-cool-app).".format(top))
            continue
        projects.append(top)
        meta = parse_frontmatter(os.path.join(ROOT, top, PROJECT_FILE))
        if meta is None:
            r.error("P3", "'{}/' has no {} with frontmatter. Projects must be created with "
                          "/new-project.".format(top, PROJECT_FILE))
            continue
        missing = [k for k in PROJECT_FIELDS if not meta.get(k)]
        if missing:
            r.error("P3", "{}/{} missing fields: {}".format(top, PROJECT_FILE, ", ".join(missing)))
        if meta.get("name") and meta["name"] != top:
            r.error("P3", "{}/{} name '{}' doesn't match folder".format(top, PROJECT_FILE, meta["name"]))
        if meta.get("status") and meta["status"] not in STATUSES:
            r.error("P3", "{}/{} status must be one of {}".format(top, PROJECT_FILE, ", ".join(STATUSES)))
        if not os.path.isfile(os.path.join(ROOT, top, "LEARNINGS.md")):
            r.warn("P5", "{}/ has no LEARNINGS.md".format(top))
    return projects


def resolve_top(src_dir, ups, name):
    """Top-level folder a ../ reference lands in, or '..' if it leaves the repo."""
    target = os.path.normpath(os.path.join(src_dir, ups, name))
    return target.split(os.sep, 1)[0]


def check_insulation(files, projects, r):
    project_set = set(projects)
    for f in files:
        top = f.split("/", 1)[0]
        if top not in project_set and top != "shared":
            continue
        src_dir = os.path.dirname(f)
        full = os.path.join(ROOT, f)

        targets = []
        if os.path.islink(full):
            link = os.readlink(full)
            if os.path.isabs(link):
                r.error("P1", "{} is a symlink to an absolute path".format(f))
                continue
            dest = os.path.normpath(os.path.join(src_dir, link)).split(os.sep, 1)[0]
            targets.append((dest, "symlink -> " + link, None))
        else:
            text = read_text(full)
            if text is None:
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                for m in UP_REF.finditer(line):
                    dest = resolve_top(src_dir, m.group(1), m.group(2))
                    targets.append((dest, m.group(0), lineno))

        for dest, ref, lineno in targets:
            where = "{}:{}".format(f, lineno) if lineno else f
            if dest == top:
                continue
            if top == "shared":
                if dest in project_set:
                    r.error("P2", "{} shared/ references project '{}' ({})".format(where, dest, ref))
            elif dest == "shared":
                continue
            elif dest in project_set:
                r.error("P1", "{} references another project '{}' ({})".format(where, dest, ref))
            elif dest == "..":
                r.warn("P1", "{} points outside the repo ({})".format(where, ref))
            elif dest not in ALLOWED_TOP_FILES and dest not in RESERVED_DIRS:
                pass  # likely a false positive (string that isn't a path)


def check_secrets(files, r):
    for f in files:
        if ENV_FILE.search(f):
            r.error("P6", "{} looks like an env file. Remove it and add it to .gitignore.".format(f))
            continue
        if f.startswith(".playground/"):
            continue  # pattern definitions live here
        text = read_text(os.path.join(ROOT, f))
        if text is None:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pat in SECRET_PATTERNS:
                if pat.search(line):
                    r.error("P6", "{}:{} looks like a {}. Remove it and rotate the key.".format(
                        f, lineno, label))


def check_restroom_notes(files, r):
    for f in files:
        if not f.startswith("for-restroom/") or not f.endswith(".md") or f.endswith("README.md"):
            continue
        meta = parse_frontmatter(os.path.join(ROOT, f)) or {}
        missing = [k for k in ("source", "date") if not meta.get(k)]
        if missing:
            r.error("P5", "{} missing frontmatter: {}".format(f, ", ".join(missing)))


def check_index(r):
    rc = subprocess.run([sys.executable, os.path.join(ROOT, ".playground", "build_index.py"),
                         "--check"]).returncode
    if rc != 0:
        r.error("layout", "index.html is out of date. Run: python3 .playground/build_index.py")


def main():
    files = repo_files()
    r = Report()
    projects = check_layout(files, r)
    check_insulation(files, projects, r)
    check_secrets(files, r)
    check_restroom_notes(files, r)
    check_index(r)

    quiet = "--quiet" in sys.argv
    for w in r.warnings:
        print("warning: " + w)
    for e in r.errors:
        print("error:   " + e)
    if not r.errors and not quiet:
        print("playground: OK ({} project{}, {} warning{})".format(
            len(projects), "" if len(projects) == 1 else "s",
            len(r.warnings), "" if len(r.warnings) == 1 else "s"))
    return 1 if r.errors else 0


if __name__ == "__main__":
    sys.exit(main())
