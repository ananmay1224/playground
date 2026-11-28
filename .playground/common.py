"""Shared constants and helpers for playground tooling. Python 3.9+, stdlib only."""
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# Top-level entries that are not projects.
ALLOWED_TOP_FILES = {
    "README.md", "LICENSE", "MANIFESTO.md", "CLAUDE.md",
    "index.html", ".gitignore", ".nojekyll",
}
RESERVED_DIRS = {
    "shared", "for-restroom",
    ".playground", ".claude", ".githooks", ".github", ".git",
}

PROJECT_FILE = "PROJECT.md"
PROJECT_FIELDS = ("name", "summary", "status", "created")
STATUSES = ("active", "paused", "archived")

REPO_URL = "https://github.com/ananmay1224/playground"


def parse_frontmatter(path):
    """Return a dict from a simple `key: value` frontmatter block, or None."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return None
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    data = {}
    for line in text[4:end].splitlines():
        if ":" in line and not line.startswith((" ", "#")):
            key, _, value = line.partition(":")
            data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def repo_files():
    """Tracked + untracked-but-not-ignored files, relative to ROOT."""
    out = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "-z"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return [p for p in out.split("\0") if p and os.path.lexists(os.path.join(ROOT, p))]


def is_project_name(name):
    return name not in RESERVED_DIRS and name not in ALLOWED_TOP_FILES


def project_dirs():
    """Top-level directories that are (or claim to be) projects."""
    return sorted(
        d for d in os.listdir(ROOT)
        if os.path.isdir(os.path.join(ROOT, d)) and is_project_name(d)
        and not d.startswith(".")
    )
