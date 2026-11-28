# Playground Manifesto

This is a public sandbox for vibe-coding lots of small, independent projects
to see what works. Speed matters more than polish. The few rules below keep
projects from tangling into each other.

## Principles

**P1. Projects are islands.** Each project lives in its own top-level folder
with its own dependencies, build, and docs. A project never reads, imports, or
links to files in another project. Deleting one project must never break another.

**P2. Share on purpose.** Code that two or more projects actually use can move to
`shared/`. Projects may depend on `shared/`; `shared/` never depends on a project.

**P3. Every project starts with `/new-project`.** Never create a project folder by
hand. The command sets up the project's metadata, its local rules, its learnings
file, and its link on the site index. If you're about to write code for a new idea,
run it first. Claude does this automatically; the checks block it otherwise.

**P4. Names are kebab-case.** Project folders look like `my-cool-app`: lowercase
letters, digits, and single hyphens.

**P5. Write down what you learn.** Each project keeps a `LEARNINGS.md`. When
something looks useful beyond this one project, also drop a note in `for-restroom/`
so the curation repo can pick it up.

**P6. Everything here is public.** No secrets, keys, tokens, `.env` files, or
private material. Nothing gets copied in from private repos.

**P7. Keep the rules light.** Only the rules above are enforced. Everything else is
up to each project.

## Layout

| Path | What goes here |
|---|---|
| `<project-name>/` | One project. Must contain `PROJECT.md` (created by `/new-project`). |
| `shared/` | Libraries and helpers used by 2+ projects (P2). |
| `for-restroom/` | Notes flagged for the curation repo (P5). |
| `index.html` | Site homepage linking to every project. Generated, never edit by hand. |
| `MANIFESTO.md`, `CLAUDE.md`, `README.md`, `LICENSE` | Repo docs. |
| `.playground/` | Checker, scaffolding, and index builder scripts. |
| `.claude/`, `.githooks/`, `.github/` | Enforcement hooks and CI. |

Nothing else goes at the top level.

## How it's enforced

| Rule | Claude hook (as you write) | Git pre-commit | CI on PR |
|---|---|---|---|
| P1/P2 no cross-project references | | ✓ | ✓ |
| P3 project folders need `PROJECT.md` | blocks writes | ✓ | ✓ |
| P4 kebab-case | blocks writes | ✓ | ✓ |
| P6 no secrets | | ✓ | ✓ (+ gitleaks) |
| Layout / generated index is current | blocks stray top-level files | ✓ | ✓ |

The checker is `python3 .playground/validate.py`. Run it any time.

Changing this manifesto is fine, but update `.playground/` checks in the same PR
so the rules and the enforcement stay in sync.
