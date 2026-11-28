---
name: new-project
description: Create a new playground project folder. Use this BEFORE writing any code for a new idea, app, experiment, game, or tool in this repo, whenever the work doesn't clearly belong to an existing project folder. Required by MANIFESTO.md P3; writes into unscaffolded folders are blocked.
---

# New project

1. Pick a short kebab-case name (e.g. `pixel-weather`). Check it doesn't already
   exist with `ls`. If the user didn't name it, propose one and continue.
2. Write a one-line summary of what the project is.
3. Run:

   ```sh
   python3 .playground/new_project.py <name> "<summary>"
   ```

4. Fill in the `Goal` section of `<name>/PROJECT.md` from what the user asked for.
5. Do all further work inside `<name>/`. Only use `shared/` for code outside it.

If the project should appear as a live page on the site, give it an `<name>/index.html`
and rerun `python3 .playground/build_index.py`.
