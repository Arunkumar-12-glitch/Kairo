# Frontend architecture and layout system

December 2026. This replaces the "company-colour band" direction in `design-system.md` §2. That direction was
rejected: the coloured band, the wide heavy headlines and the stacked sections had no clear hierarchy and looked
like marketing posters, not a work tool. The colour tokens for status and data stay as they are. Navigation, page
layout, type and code structure are defined here, and every screen follows them.

## 1. Principles

1. **One page template.** Every screen inside the app is built the same way: a page header, then a body. People
   learn where things are once.
2. **Hierarchy comes from size and position, not colour.** The page title is the largest text. Key figures come
   next, then panel titles, then body text. Colour does not carry structure.
3. **Neutral by default.** Grey and white carry the layout. The company's brand colour appears only on the
   primary button, links, the selected navigation item and the focus ring. Status colours (cause, affected,
   resolved) appear only on status badges and chart marks.
4. **Group by job.** Navigation, pages and code are grouped by the job a person is doing, not by technical type.
5. **Few things per screen.** A screen answers one question. Anything else is a link to the screen that answers it.

## 2. Navigation and flow

A fixed left sidebar, 240 px wide, white with a 1 px right border. The company's name and mark are at the top and
the account menu is at the bottom. Links are grouped by job:

| Group | Item | Question it answers |
|---|---|---|
| Monitor | Overview | Is anything wrong right now, and where? |
| | Problems | What is open, who owns it, and what's waiting on me? |
| | Cause map | How do the departments' metrics drive each other? |
| Data | Metrics | What do we measure, and what's its normal range? |
| | Sandbox | (sample companies only) Simulated time, scenarios and faults. |
| Organisation | People | Who has access, in which department, with which role? |

The main flow is **Overview → Problem → cause (metric or cause map) → act** (acknowledge, assign, resolve). Each
step links to the next. Detail pages show a breadcrumb back to their list.

Below 1024 px the sidebar collapses into a top bar with a menu button that opens the same links in a drawer.

## 3. Page template

```
┌──────────┬────────────────────────────────────────────────────────┐
│ Company  │ Breadcrumb (detail pages only)                         │
│          │ Page title                              [Secondary][Primary]
│ Monitor  │ One-line description (optional)                        │
│  Overview│ ───────────────────────────────────── tabs (optional) │
│  Problems│                                                        │
│  Map     │ ┌ KPI ─────┬ KPI ─────┬ KPI ─────┬ KPI ─────┐         │
│ Data     │ └──────────┴──────────┴──────────┴──────────┘         │
│  Metrics │ ┌ Panel title ─────────────┐ ┌ Panel title ─────┐     │
│ Org      │ │                          │ │                  │     │
│  People  │ └──────────────────────────┘ └──────────────────┘     │
│ Account  │                                                        │
└──────────┴────────────────────────────────────────────────────────┘
```

* **Page header** (`ui/PageHeader`): white strip with a bottom border. Contains the breadcrumb, the title, an
  optional description, actions on the right (at most one primary), and optional tabs along its bottom edge.
* **Body** (`ui/PageBody`): light grey plane, 32 px padding, content up to 1200 px wide, left-aligned.
* **KPI row** (`ui/KpiRow`): up to four figures in one bordered strip, divided by 1 px lines. Each has a label, a
  value and an optional change. No icons and no colour washes.
* **Panel** (`ui/Panel`): white, 1 px border, 8 px radius, no shadow. Header row has the title on the left and one
  link or count on the right. Tables sit flush inside the panel.
* **Grid**: panels sit in one column, or in two columns (2:1 or 1:1), with 24 px gaps. No other arrangements.

## 4. Type

One family: Inter (variable). Only weights 400, 500 and 600. Normal width. Sentence case everywhere, with no
all-caps labels.

| Token | Size / line | Weight | Use |
|---|---|---|---|
| `--type-title` | 24 / 32 | 600 | Page title (one per page) |
| `--type-figure-l` | 28 / 34 | 600 | KPI values |
| `--type-heading` | 15 / 22 | 600 | Panel titles, dialog titles |
| `--type-figure-m` | 16 / 22 | 600 | Figures inside lists and tables |
| `--type-body-strong` | 14 / 20 | 500 | Names in rows, button text |
| `--type-body` | 14 / 20 | 400 | Body text, table cells |
| `--type-small` | 13 / 18 | 400 | Meta text, descriptions |
| `--type-label` | 12 / 16 | 500 | Table headers, KPI labels, field labels (`--fg-2`) |

Figures always use tabular numerals (`.num`).

## 5. Colour and space

* **Surfaces.** Sidebar and panels are white (`--bg-surface`). The body is `--bg-plane`. Borders are `--line-1`,
  and `--line-2` where a stronger divider is needed.
* **Text.** `--fg-1` for titles and values, `--fg-2` for descriptions and labels, `--fg-3` for hints.
* **Brand.** `--brand-*` for the primary button, links, the selected nav item (`--brand-subtle` background with
  `--brand-fg` text) and focus.
* **Space.** A 4 px base. 8 between related items, 16 inside panels, 24 between panels, 32 around the page.
* **Radius.** 6 px for controls and 8 px for panels. **Shadow** only on menus, dialogs and the drawer.

## 6. Code structure

Code is grouped by feature. Shared pieces live in `ui/` (no data fetching) and `api/` (no rendering).

```
src/
  app/         router, AppShell (sidebar, bars), error and pending screens
  api/         client, session, query definitions, live updates
  ui/          design-system primitives: Button, PageHeader, PageBody, Panel, KpiRow, Tabs,
               SelectField, TextField, Dialog, Menu, StatusBadge, Skeleton …
  lib/         format helpers (numbers, money, dates)
  theme/       brand ramp, colour mode
  styles/      tokens.css, base.css
  features/
    auth/      sign in, sign up, invitation, password reset, AuthLayout
    overview/  Overview
    problems/  Problems list, Problem page, ProblemList, Trace
    map/       Cause map
    data/      Data (metrics list), Metric page, SeriesChart, Strip
    sandbox/   Sandbox screen, sandbox controls hook
    people/    People tabs (members, departments, roles), Member page, dialogs
```

Rules:
* A feature may import from `ui`, `api`, `lib` and `theme`, but never from another feature's internals. Shared
  domain pieces (for example `ProblemList` used on the Overview) are imported from the owning feature's
  `index.ts`.
* One screen per file. Dialogs and tabs that grow beyond a screenful get their own file.
* CSS modules sit next to their component. Screens use the `ui` layout primitives instead of their own page
  chrome.

## 7. Explaining the product on screen

Nothing should need a manual. Three patterns, used everywhere:

* **Scope note** (`ui/ScopeNote`). Under the page title on Overview, Problems, Cause map and Metrics, when the
  reader's roles don't cover the whole company: "You're seeing Fulfilment (1 of 5 departments), as Manager in
  Fulfilment." The data comes from `scope` on the session, so it's the same rule the server filters by.
* **Term help** (`ui/InfoTip`, `lib/glossary.ts`). A small info button after a KPI label or panel title opens a
  one-paragraph definition: normal range, problem, cause, confidence, connection, sign-off and simulated time.
  Definitions live in one file, so every screen explains a term the same way.
* **Visible flow** (`features/problems/ProblemProgress`). A problem page starts with its progress: Opened →
  Acknowledged → Action approved → Resolved, plus who moves next ("Next: You can acknowledge it"). The page then
  reads in the order of the work: how it travelled, what happened, what to do.
