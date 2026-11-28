#!/bin/sh
# Claude Code SessionStart hook: install git hooks and show repo health.
cd "$(dirname "$0")/.." || exit 0
git config core.hooksPath .githooks 2>/dev/null
echo "Playground check (see MANIFESTO.md):"
python3 .playground/validate.py || echo "Fix the errors above before committing."
exit 0
