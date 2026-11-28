# Playground: instructions for Claude

@MANIFESTO.md

## Before writing any code

1. Figure out which project the work belongs to.
2. If it's a new idea, run the `new-project` skill first (P3). Don't create project
   folders by hand. A hook blocks writes into folders without a `PROJECT.md`.
3. Stay inside that project's folder. Only reach outside it for `shared/`.

## While working

- Need something from another project? Copy it into this one, or promote it to
  `shared/` if both projects really use it (P2). Never reference it across folders.
- When you learn something non-obvious (a gotcha, a prompt that worked, a tool
  that saved time), append it to the project's `LEARNINGS.md`.
- If it would help other projects too, use the `note-for-restroom` skill.
- Change a project's `status` in its `PROJECT.md` when it's paused or archived, then
  run `python3 .playground/build_index.py`.

## The other repo

`restroom` is a private repo that reads this one (read-only) to curate lessons.
Never copy anything from it into this repo. This repo is public (P6).

## Checks

`python3 .playground/validate.py` runs at session start, on commit, and in CI.
Fix any errors your changes caused before finishing a turn.

## Git

Each collaborator has their own integration branch: `dhruva-playground` and
`ananmay-playground`. If you can't tell whose session this is, ask.

1. Branch off your integration branch for each change (e.g. `pixel-weather-api`).
2. Open a PR into your integration branch. CI must pass.
3. When it's ready to go public, open a PR from your integration branch into `main`.
   Either collaborator can merge into `main` without the other's approval.
4. Before starting new work, pull `main` into your integration branch so the two
   branches don't drift apart.

Never push straight to `main` or to the other person's integration branch.
