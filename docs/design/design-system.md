# Kairo design system

Version 2.0, December 2026. Replaces the v1 styles entirely. Implementation lives in `frontend/src/ui/` (components)
and `frontend/src/styles/` (tokens). Evidence: research report §"Tenants choose one colour" and the data-viz method
(categorical palette validated with `validate_palette.js` on Kairo's own surfaces).

## 1. Brief

**Subject.** An operating platform for companies: leaders and managers see what changed in their numbers, why,
and who should act; analysts build their own pages; admins run people, access and data. White-label: each company
puts its name, logo and colour on it.

**Audience.** People who open it every morning and during incidents: a CEO scanning for trouble, a department
manager deciding whether a problem is theirs, an analyst arranging a page for their team. Not designers; many not
technical.

**Primary job.** Make the state of the company and the reason behind a change legible in seconds, then get out of
the way of the work.

**What follows from that.**
* The platform's own identity must be quiet so the tenant's brand can sit on top without clashing.
* Meaning lives in fixed colours the tenant cannot change: cause, affected, resolved.
* Numbers are the main content: they need excellent figures, alignment and hierarchy.
* One memorable element, used everywhere a cause is explained: the **trace** (see §7.3), a vertical spine that shows
  how a change travelled from its origin to the number someone noticed.

## 2. Design plan and review

### First draft
* Colour: warm off-white page, charcoal ink, one indigo accent.
* Type: a geometric sans for UI, a serif for headlines.
* Layout: left sidebar, cards for each department, big KPI numbers with gradient sparkline areas.

### Review against generic defaults
Run the same brief without thinking and this is what comes out: warm off-white + serif display is the most common
generated look; department cards with soft shadows and gradient sparklines are the SaaS-card kit. v1 had exactly
that and read as a mock-up. Revised:

* **Colour.** Cool, very low-chroma graphite neutrals (hue 250) on a near-white plane; no warm tint. The platform's
  default accent is a deep cobalt that tenants replace. No gradients anywhere.
* **Type.** One family, Atkinson Hyperlegible Next, chosen for its job: designed for legibility (distinct 1/l/I,
  0/O), has tabular figures, variable weight 200–800. Headlines are the same family at weight 650 with tight
  tracking; no serif, no display face.
* **Layout.** Departments are rows in a list with aligned columns (status, owner, numbers against normal), not
  cards. Surfaces are separated by hairlines and space, with a single elevation level reserved for overlays.
  Cards exist only as blocks on custom pages, and they share one frame.
* **Boldness spent once.** The trace. Everything else is disciplined.

### Final tokens at a glance

| Name | Light | Dark | Role |
|---|---|---|---|
| Plane | `oklch(0.975 0.003 250)` | `oklch(0.18 0.008 250)` | Page background |
| Surface | `oklch(1 0 0)` | `oklch(0.215 0.009 250)` | Content panels, chart surface |
| Ink | `oklch(0.25 0.015 250)` | `oklch(0.93 0.006 250)` | Primary text |
| Cobalt (default brand seed) | `oklch(0.49 0.17 268)` | generated ramp | Actions, focus, selection |
| Cause | `oklch(0.55 0.19 25)` | `oklch(0.68 0.17 25)` | Origin of a problem |
| Affected (marks) | `oklch(0.67 0.15 62)` (3.1:1 on white; 0.70 measured 2.8:1) | `oklch(0.76 0.14 70)` | Metrics a problem reached |

## 3. Tokens

Three tiers. Components use only semantic (and rarely component) tokens. Tokens are CSS custom properties defined in
`styles/tokens.css`; brand, colour mode and density are scoped by attributes on `<html>`:
`data-color-mode="light|dark"` (default follows the OS), `data-density="comfortable|compact"`, and a generated
`<style id="brand">` block with the tenant ramp.

### 3.1 Primitive colour
* **Neutral** (platform-owned): 12 steps, hue 250, chroma 0.003–0.02, L from 0.99 to 0.16.
* **Brand** (tenant-owned seed → generated): 12 steps at the seed's hue and chroma, L from 0.97 to 0.25, chroma
  tapered at both ends so light steps stay clean and dark steps stay in gamut.
* **Status** (platform-owned, never themed): red (cause/critical), amber (affected/warning), green (resolved/good),
  each with `bg`, `border`, `fg` steps for light and dark.
* **Data viz** (platform-owned): the validated 8-slot categorical palette, the blue sequential ramp, and blue↔red
  diverging with a neutral midpoint (§8).

### 3.2 Semantic colour

| Token | Use |
|---|---|
| `--bg-plane`, `--bg-surface`, `--bg-sunken`, `--bg-hover`, `--bg-selected` | Backgrounds |
| `--fg-1`, `--fg-2`, `--fg-3`, `--fg-disabled`, `--fg-on-brand` | Text: primary, secondary, tertiary (≥ 4.5:1 for 1–2, ≥ 4.5:1 for 3 at ≥ 14px) |
| `--line-1`, `--line-2`, `--line-strong` | Hairlines, input borders (≥ 3:1), dividers |
| `--brand-bg`, `--brand-bg-hover`, `--brand-fg`, `--brand-subtle`, `--focus-ring` | Interactive accent |
| `--cause-bg`, `--cause-fg`, `--cause-line` | Cause: tint background, text (≥ 4.5:1), marks (≥ 3:1) |
| `--affected-bg`, `--affected-fg`, `--affected-line` | Affected: same three roles; text never uses the mark colour (amber fg is `oklch(0.47 0.11 60)`) |
| `--good-bg`, `--good-fg` | Resolved, healthy |
| `--sandbox-bg`, `--sandbox-fg` | Sandbox banner (striped neutral, not a status hue) |

### 3.3 Brand ramp generation (tenant seed)
1. Parse the seed to OKLCH. Reject values with chroma < 0.04 (looks grey) with a message.
2. Generate 12 steps at the seed hue: L = [0.98, 0.95, 0.91, 0.86, 0.79, 0.71, 0.63, 0.56, 0.49, 0.43, 0.36, 0.28],
   chroma scaled by a bell curve peaking at step 8, clamped to sRGB gamut.
3. Pick `--brand-bg` as the step closest to the seed's L whose contrast with white text is ≥ 4.5:1 (if white fails
   at every step from 7 up, use dark text and pick the step with ≥ 4.5:1 against `--fg-1`).
4. Pick `--focus-ring` as the first step with ≥ 3:1 against both plane and surface.
5. Dark mode: repeat against dark surfaces (usually one or two steps lighter).
6. The branding screen shows the live preview, the chosen steps and the measured ratios; if the seed was adjusted it
   says so in one sentence ("Darkened slightly so white text on buttons stays readable").
Brand never appears in charts, status or problem marks.

### 3.4 Typography
Family: `"Atkinson Hyperlegible Next Variable", system-ui, sans-serif` (self-hosted via Fontsource, latin and
latin-ext subsets). Numbers in tables, axes and inline comparisons use `font-variant-numeric: tabular-nums`; large
standalone figures keep proportional figures.

| Token | Size / line | Weight | Tracking | Use |
|---|---|---|---|---|
| `--type-display` | 30 / 36 | 650 | -0.02em | Page title on overview-style pages |
| `--type-title` | 22 / 28 | 650 | -0.015em | Page title, dialog title |
| `--type-heading` | 17 / 24 | 620 | -0.005em | Section heading |
| `--type-body` | 15 / 22 | 420 | 0 | Default text |
| `--type-body-strong` | 15 / 22 | 600 | 0 | Emphasis |
| `--type-small` | 13 / 18 | 450 | 0.005em | Secondary text, table meta, captions |
| `--type-figure-l` | 32 / 36 | 600 | -0.02em | KPI value |
| `--type-figure-m` | 20 / 24 | 600 | -0.01em | Inline figures in lists |

Sentence case everywhere. No all-caps labels. Line length ≤ 72ch for prose.

### 3.5 Space, size, radius, elevation, motion
* Space scale (px): 2, 4, 8, 12, 16, 20, 24, 32, 40, 56, 72. Names `--space-1` … `--space-11`.
* Control heights: 32 (comfortable) / 28 (compact); touch targets never below 24×24 (WCAG 2.5.8), 40 on coarse pointers.
* Radius: `--radius-s` 4 (inputs, buttons, chips), `--radius-m` 8 (blocks, menus, popovers), `--radius-l` 12 (dialogs).
  Different radii signal different object kinds; tables and the app frame have none.
* Elevation: none for in-flow content (hairline borders instead); one shadow `--shadow-overlay` for menus,
  popovers, dialogs, drawers, toasts.
* Motion: 120 ms (hover, press), 200 ms (open/close), standard easing `cubic-bezier(.2,0,0,1)`. Motion only answers
  an action or announces a new problem (the problem row slides in once). `prefers-reduced-motion` removes movement
  and keeps opacity changes.

### 3.6 Density
`comfortable` (default) and `compact` (tables 32→28 px rows, block padding 16→12). Per-user setting.

## 4. Layout

```
┌──────────────┬───────────────────────────────────────────────────────────────┐
│ [logo] Name  │ Sandbox · simulated 14 Sep 10:00 · Paused  [controls]          │ ← only in sandbox
│              ├───────────────────────────────────────────────────────────────┤
│ Overview     │ Breadcrumb / Page title                    [Edit page] [⋯]     │ ← page header
│ Problems  3  │                                                                │
│ Cause map    │  content: max-width 1280, gutters 24 (16 on phones)            │
│ Sales board  │                                                                │
│ + New page   │                                                                │
│              │                                                                │
│ ──────────── │                                                                │
│ Data         │                                                                │
│ People       │                                                                │
│ Settings     │                                                                │
│ [avatar] Me  │                                                                │
└──────────────┴───────────────────────────────────────────────────────────────┘
```

* Sidebar 248 px, collapsible to 56 px icons; on < 768 px it becomes a drawer opened from a top bar.
* Upper nav group: the tenant's pages in their chosen order (editable). Lower group: system screens (Data,
  People, Settings) shown only if the user has a permission inside them.
* Page header: title, optional description, primary action right-aligned; at most one primary button per screen.
* Content is left-aligned; reading width capped for prose; tables and page grids use full content width.
* Breakpoints: 1280, 1024, 768, 480. Page grids have 12 columns ≥ 1024, stack in reading order below.

## 5. Components (`frontend/src/ui/`)

All interactive components wrap React Aria Components for keyboard, focus and ARIA behaviour. Every component has
default, hover, focus-visible, active, disabled and (where relevant) loading, invalid and read-only states.

| Component | Variants / notes | Accessibility |
|---|---|---|
| `Button` | `primary` (brand), `secondary` (surface + line), `quiet` (text), `danger` (destructive confirms only); sizes s/m; `isPending` shows a spinner and keeps width | Native button; pending announced via `aria-busy`; never icon-only without `aria-label` |
| `IconButton` | quiet; 32×32 hit area minimum | Tooltip with the same label |
| `Link` | inline, quiet | Underlined in prose |
| `TextField`, `NumberField`, `PasswordField`, `SearchField` | label above, description, error below | Label always visible; error linked by `aria-describedby` |
| `Select`, `ComboBox` | single; ComboBox for long lists (metrics, people) | Typeahead, Escape closes |
| `Checkbox`, `Switch`, `RadioGroup` | Switch for immediate settings, Checkbox inside forms | Group labels |
| `Tabs` | underline style; used for sibling views of one object | Arrow keys between tabs |
| `Table` | sortable headers, row selection with bulk bar, sticky header, empty and loading rows, numeric columns right-aligned with tabular figures | React Aria Table semantics; sort state announced |
| `Menu`, `MenuTrigger` | actions per object (⋯) | Arrow keys, typeahead |
| `Dialog` | confirm, form; destructive confirms name the object and consequence | Focus trapped, returned on close; `Escape` closes unless unsaved |
| `Drawer` | right side, 480 px; detail without leaving the list | Same as dialog |
| `Toast` | neutral; success uses a check icon, not green fill; actions ("Undo") when reversible | `role=status`; never the only place an error appears |
| `Badge` | count (nav), status (with icon) | Status never colour-only |
| `StatusLabel` | cause, affected, resolved, healthy, sandbox; icon + text | — |
| `Avatar` | initials on a neutral tint derived from the person id; image if provided | Name as accessible text |
| `EmptyState` | title, one sentence on what to do, one action | — |
| `InlineAlert` | info (neutral), warning, error; inside forms and pages | `role=alert` for errors |
| `Skeleton` | lines and blocks, no shimmer under reduced motion | `aria-busy` on container |
| `PageHeader` | title, description, actions, optional tabs | `h1` once per screen |
| `AppShell` | sidebar, sandbox bar, content outlet | Skip link to main; landmark roles |

## 6. Patterns

* **Forms.** One column; labels above; required fields unmarked, optional ones say "(optional)"; validate on blur
  and on submit; the submit button names the outcome ("Invite 3 people", "Save role").
* **Destructive actions.** Confirm dialog with the object named and what is lost; type-to-confirm only for
  deleting the company.
* **Lists to detail.** Tables open a drawer for quick detail and a full page for deep work (problems).
* **Empty states.** Say what will appear here and how to make it happen, with the one action that does it.
* **Errors.** Say what happened and what to do, in Kairo's voice, never apologising, never "Something went
  wrong" alone. Field errors next to the field.
* **Loading.** Skeletons in the shape of the content for first load; existing content stays visible during refetch.
* **Permissions.** Controls the user cannot use are hidden, not disabled, unless seeing them helps ("Only admins
  can change branding" next to a read-only preview).
* **Live updates.** New problems slide into lists once; numbers update in place without animation.

## 7. Domain components

### 7.1 Block frame
Every block on a custom page sits in one frame: title (editable), optional subtitle, a ⋯ menu (View as table,
Download CSV, and in edit mode Configure, Duplicate, Move, Resize, Remove), content area, and footer for
"Updated …" or a stale warning. States: loading (skeleton), empty (says why), error (says what failed, retry),
no access ("You can't see Procurement's numbers"), unsupported block type (keeps config, tells the editor).

### 7.2 Chart frame
Wraps every chart: title, legend (for ≥ 2 series; direct labels for ≤ 4 series), the chart, and a "Table" toggle
that swaps in an accessible table of the same data. Hover shows a crosshair and a tooltip with all series at that
time; arrow keys move the crosshair when the chart has focus. Normal range drawn as a light band; the current value
labelled at the line end.

### 7.3 Trace (signature element)
Shows how a problem travelled. A vertical spine with a node per metric from the cause (top, red filled dot) through
each affected metric (amber rings) to the noticed metric (bottom, amber filled). Each node: metric name, department,
change versus normal, time it started relative to the cause ("+2 h"). Hidden steps render as "A metric in
Procurement" with a dashed segment. Segment height follows lag, clamped to 24–72 px, with the lag printed as text. It appears in the problem
page, the problem drawer, the Compare view and the `problem_detail` block, and is the only place colour is used
expressively.

### 7.4 Department row
Status (healthy / cause / affected, icon + text; colour only on the label and the cause metric, never the whole
row), department name, lead avatar, then up to four featured metrics (admins mark metrics as featured; default the
first four) as
`value · change vs normal` with a 64×20 sparkline against the normal band. Rows, not cards.

### 7.5 Editor chrome
* Edit mode toggled from the page header; a bar replaces the header with: page title (editable), Undo, Redo,
  Discard, "Save draft" status ("Saved" / "Saving…" / "Couldn't save — retry"), Publish.
* Left: block palette (searchable list grouped by Numbers, Charts, Problems, Structure, Text).
* Right: settings panel for the selected block, section or page, generated from the block schema.
* Canvas: 12-column grid with visible column guides only in edit mode; selected block has a 2 px brand outline
  and resize handles; drag to move.
* Keyboard: Tab selects blocks in reading order; Enter enters move mode (arrows move by one column/row, Shift+arrows
  resize, Enter confirms, Escape cancels) with `aria-live` announcements ("Revenue moved to column 4, row 2"); the
  block menu offers Move up / down / to section and size presets for pointer users who cannot drag.

## 8. Data visualisation

* Categorical (platform-owned, order fixed): blue `#257de0`, orange `#f47230`, aqua `#00b894`, yellow `#f2a600`,
  magenta `#ee7fac`, green `#008a17`, violet `#6a4ce2`, red `#ec4647`; dark steps `#338ced`, `#e76624`, `#00a888`,
  `#d28e05`, `#e24d8b`, `#0aac23`, `#9887ef`, `#eb6263`. Validated: light on `#ffffff` passes all checks with a contrast
  warning for slots 2–5 (relief: direct labels or table view, which the chart frame provides); dark on `#16191e`
  passes all checks.
* Max 6 series per chart; more fold into "Other" or small multiples. Scatter-like forms: 3 series.
* Colour follows the entity, never its rank; a filter that removes series does not repaint the rest.
* Lines 2 px; markers ≥ 8 px; bars with 2 px gaps and 4 px rounded data ends; gridlines hairline; one y-axis.
* Status and problem colours are never series colours; when a chart marks a problem window it uses a hatched cause
  band with a label, not a coloured line.
* Text in charts uses text tokens, never series colours.

## 9. Accessibility checklist (WCAG 2.2 AA)

* Contrast: text 4.5:1 (3:1 at ≥ 24 px or 19 px bold); UI boundaries and focus 3:1; verified for every theme and
  for generated brand ramps.
* Focus: visible 2 px ring (`--focus-ring`) with 2 px offset; never removed; not obscured by sticky bars (2.4.11).
* Keyboard: everything reachable and operable; editor move/resize without dragging (2.5.7); shortcuts single-key
  only inside lists and can be turned off (2.1.4).
* Targets: ≥ 24×24 px (2.5.8).
* Structure: landmarks, one `h1`, headings in order, skip link, tables with headers, charts with table views.
* Forms: visible labels, errors in text, no time limits on form completion, accessible authentication with
  password managers allowed (3.3.8).
* Motion: respects reduced motion; nothing flashes.
* Language and reading: plain language, sentence case, numbers formatted per locale.

## 10. Writing

Name things by what people do, not how the system works: "Connections" not "edges", "Problems" not "incidents",
"People" not "users". Buttons say what happens. The same action keeps its name through a flow ("Publish" →
"Published"). Errors explain and direct. Empty states invite the one action. No filler, no exclamation marks.
