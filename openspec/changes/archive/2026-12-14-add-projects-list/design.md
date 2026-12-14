## Decisions

**Shape.** `[{ id, name, created_at, updated_at, message_count, revision_count }]`, exactly these keys; the web fork codes against it.

**`updated_at`** is the latest of the project's own `created_at` and the `created_at` of its messages, revisions and runs, so an
empty project sorts by creation time and a project with a fresh message moves to the top. All timestamps are UTC ISO strings in one
format, so SQL `MAX` over the text is correct.

**Query.** One `SELECT` with correlated subqueries in `Store.list_projects()`, ordered by `updated_at DESC, rowid DESC`
(`rowid` breaks ties deterministically). shortcut: no pagination; upgrade when a user has hundreds of projects.
