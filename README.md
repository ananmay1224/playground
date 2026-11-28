# playground

Public playground for vibe-coding independent experiments. Each top-level folder is
its own project; `shared/` holds code used by more than one. Read
[MANIFESTO.md](MANIFESTO.md) for the rules.

## Start a project

```sh
python3 .playground/new_project.py my-idea "One-line summary"
```

In Claude Code, just describe the idea. The `new-project` skill runs automatically.

## Check the repo

```sh
git config core.hooksPath .githooks   # once per clone (Claude sessions do this for you)
python3 .playground/validate.py
```

The site homepage, `index.html`, is generated from each project's `PROJECT.md`.
