# ADR-005: Pages are versioned JSON documents rendered by a typed block registry

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Vignesh, Bukka

## Context
Tenants must be able to edit every content page, including the ones Kairo ships, add pages and sections, and move
and resize blocks, Power BI-style. Prior art: Grafana schema v2 (elements separate from a typed layout tree, page
variables, schema and save versions, 412/409 on stale saves), Power BI visuals and Backstage extensions (typed config
schemas generating the editor), Appsmith (client-side expression evaluation and client migrations that failed at
scale), Superset (filter scopes by database id that broke on import).

## Decision
* A page document holds `variables`, `blocks` (by stable id, each `{type, version, title, config}`) and a `layout`
  tree of typed nodes (`sections` → `grid` items `{block, x, y, w, h}`).
* Block types are registered once on the server with a Pydantic config model (published as JSON Schema) and once on
  the client with a view component; the settings panel is generated from the schema.
* Data binding is declarative (metric/model keys, `$variable` references). No tenant-written expressions or code.
* Draft and published are separate; saves use optimistic locking (409); publish creates an immutable version;
  restore copies a version into the draft.
* Shipped defaults are code constants; tenants get a copy on first edit and a "Kairo updated this page" prompt later.
* Migrations run on the server per schema version and per block version, with fixture tests.
* Grid editing uses react-grid-layout with a keyboard mode and a move/resize menu (WCAG 2.2 SC 2.5.7).

## Options Considered

### Option A: Document + registry (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Medium |
| Cost | Moderate frontend work (editor) |
| Scalability | Documents are small; versions capped |
| Team familiarity | Medium |

### Option B: Relational layout (rows per block)
**Pros:** queryable. **Cons:** moves and publishes touch many rows; versioning is awkward.

### Option C: Low-code with expressions (Appsmith/Retool style)
**Pros:** maximal flexibility. **Cons:** tenant code execution, migration fragility, support burden.

### Option D: Fixed pages with toggles
**Pros:** simplest. **Cons:** fails the core requirement.

## Trade-off Analysis
A meets the requirement with data-only customisation, which keeps authorization per block, migrations server-side
and security review short. C's extra flexibility is exactly the part that creates sandboxing and upgrade problems.

## Consequences
- Easier: export/import and templates across tenants (ids are document-local); audit of page changes.
- Harder: new block types need server and client changes (by design).
- Revisit: sandboxed iframe blocks for a premium tier; real-time co-editing only if asked.

## Action Items
1. [ ] Document schema + validators + migrations framework.
2. [ ] Block registry (server and client) and the v2.0 block set.
3. [ ] Editor: edit mode, palette, settings panel, keyboard move/resize, publish, versions.
