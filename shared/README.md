# shared

Code used by **two or more** projects (MANIFESTO P2).

- Move code here only when a second project actually needs it. Until then, copy it.
- One subfolder per library, e.g. `shared/fetch-retry/`, with its own README saying
  which projects use it.
- Code here must never reference a project folder. The checker enforces this.
- Changing something here can break the projects that use it. Check them before merging.
