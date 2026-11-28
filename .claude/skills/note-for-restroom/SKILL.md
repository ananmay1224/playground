---
name: note-for-restroom
description: Flag an insight for the restroom curation repo by writing a note in for-restroom/. Use when you or the user discover something reusable beyond the current project, like a workflow that sped things up, a recurring pitfall, a prompt pattern, or a helper worth turning into a tool.
---

# Note for restroom

`restroom` is a private repo that reads this one and curates lessons from it.
`for-restroom/` is where we flag things for it on purpose.

1. Create `for-restroom/YYYY-MM-DD-<kebab-topic>.md`:

   ```markdown
   ---
   source: <project-folder or "repo">
   date: YYYY-MM-DD
   ---

   ## What happened
   One or two sentences, concrete.

   ## The insight
   What to do (or avoid) next time.

   ## Evidence
   Paths in this repo that show it, e.g. `pixel-weather/src/api.ts`.
   ```

2. Also add a one-line bullet to that project's `LEARNINGS.md` if it isn't there yet.

This folder is **public**. Never include secrets, personal details, or anything
copied from restroom.
