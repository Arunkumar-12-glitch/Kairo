# Design critique 1: the v2 plan, before building

Reviewed: `design-system.md`, `screens-and-flows.md`, `docs/architecture/system-design.md`. Stage: planning.

## Overall impression
The plan finally has a spine: fixed meaning in colour, one memorable element (the trace), pages as documents,
deny-by-default access. The biggest risk is not visual but scope and the decision to make the triage screens
editable pages, which puts the most important flow on the least proven machinery.

## Usability

| Finding | Severity | Recommendation |
|---|---|---|
| Problems and Cause map are "default pages" built from blocks. Triage needs a list with keyboard navigation, a drawer, bulk state and live insertion; doing that inside a generic block makes the core flow depend on the editor and lets a tenant delete their triage screen. | 🔴 Critical | Make **Problems** and **Cause map** fixed screens. Ship **Overview** as the only editable default page, plus page templates. Problem and map *blocks* still exist for custom pages. |
| Sign-in asks for a company slug before email. People don't know their slug. | 🔴 Critical | Email + password first. If the email exists in several companies with that password, ask which company. Slug stays in invitation links only. |
| Setup checklist puts "Invite people" before "Add metrics". Invitees land on an empty Overview. | 🟡 Moderate | Order: departments → data (import or create metrics) → connections → people → branding. |
| Edit mode has two save concepts (autosaved draft, publish) without telling editors that others don't see the draft. | 🟡 Moderate | Edit bar says "Draft · only editors see changes until you publish"; Publish is the only primary button; a page with an unpublished draft shows "Unpublished changes · Continue editing" to editors. |
| Editing on phones is implied by responsive grids. Drag/resize on 375 px is not usable. | 🟡 Moderate | Edit page is available ≥ 1024 px; below, the button explains "Editing needs a wider screen". Viewing works everywhere. |
| Department rows show "up to four metrics" without saying which. | 🟡 Moderate | Metrics have a `featured` flag (admins set it); default the first four by registry order. |
| Sandbox bar is described as persistent; a sticky bar plus sticky page header can cover focused elements (WCAG 2.4.11). | 🟢 Minor | Sandbox bar sits in normal flow at the top of the content column, not sticky. |
| Trace segments proportional to lag can produce extreme gaps. | 🟢 Minor | Clamp segment height to 24–72 px; print the lag as text. |

## Visual hierarchy
- **First thing seen on Overview**: the one-sentence state of the company. Correct — it answers "do I need to do
  anything?". The "Needs you" section must come before "Open problems", as planned.
- **Problem page reading flow**: narrative → trace → contributions → actions on the right. Risk: actions on the right
  column fall below the fold on 1280×720. Put the primary action in the page header, not only the right column.
- **Emphasis**: colour is reserved for cause/affected, and the brand only for actions. Good. Department rows must not
  use the status colour for the whole row — only the status label and the cause metric.

## Consistency

| Element | Issue | Recommendation |
|---|---|---|
| Status colours | Token table gives one value for "Affected" (`L 0.70`), which fails 4.5:1 as text on white. | Each status has `bg` (tint), `line` (marks, ≥ 3:1) and `fg` (text, ≥ 4.5:1, e.g. amber fg `oklch(0.47 0.11 60)`). Text never uses the mark colour. |
| Names | "Problems" in UI, "incidents" in the engine. | Keep the engine name internally; API and UI say problems. |
| Connections | Called links in the API (`/links`) and Connections in UI. | Acceptable (API is for developers) but the UI never shows "link". |
| Radius | Three radii defined; drawers have none specified. | Drawers 0 on the attached edge, 12 on the free edge is fussy — use 0; dialogs 12. |

## Accessibility
- **Colour contrast**: plan specifies measured ramps — good. Must add a CI check that computes contrast for every
  semantic text/background pair in both modes.
- **Targets**: 32 px controls, 24 px floor — passes 2.5.8.
- **Readability**: 15 px body with a hyperlegible face is a good default; 13 px small text should not be used for
  anything people must act on.
- **Editor**: keyboard move mode and the block menu satisfy 2.5.7; announcements must use a single polite live region.

## Feasibility and scope
The system design lists ~80 endpoints, 13 block types, a control plane, lockbox, CSV import, models, sandbox and
dark mode. That is months for three people unless it is sliced so each slice is complete and usable.

| Area | Keep for v2.0 | Move later |
|---|---|---|
| Blocks | `kpi`, `timeseries`, `problems`, `department_status`, `text`, `model_series`, `trace` (problem detail) | `bar`, `table`, `cause_map` block, `clients`, `links_review`, `members` |
| Control plane | Operator sign-in, tenants list, create/suspend, usage aggregates, support request + tenant approval | Plan editor UI beyond limits, deletion workflow UI |
| Data | Push API, CSV import (wide format), simulator feeds | Long-format CSV, connectors |
| Theme | Light and dark tokens, light verified first | High-contrast theme |

## What works well
- Pages as documents with server-validated schemas and no tenant code: right for security and upgrades.
- The trace as the single expressive element gives the product an identity that is about its job.
- Operator access designed as a tenant-approved, audited exception rather than a back door.
- Sandbox feed through the real ingest path makes demos honest and doubles as QA.

## Priority recommendations
1. **Fixed triage screens; one editable default page.** Protects the core flow and halves editor risk.
2. **Email-first sign-in** with company choice only when needed.
3. **Delivery in vertical slices** (below), each shippable, so the platform is usable at every step:
   1. Foundation: database, migrations, tenancy, identity, sessions, access policy, audit; app shell, sign-in,
      sign-up with sample company.
   2. Data and analysis: metrics, readings, simulator feed, worker detection → problems; Overview, Problems, Problem
      page, Cause map, sandbox controls, SSE.
   3. People and access: members, invitations, departments, roles, member access explainer, view-as.
   4. Pages: documents, block registry, editor, publish, versions, templates, sharing.
   5. Data in: CSV import, API sources and keys, connections review, models and predictions.
   6. Settings and control: branding with generated ramp, audit screen, support access, operator console; Docker,
      CI, docs.
