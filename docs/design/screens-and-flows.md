# Kairo screens and flows

Every screen, who sees it, what it is for, and how people move between them. Visual rules are in
`design-system.md`; API in `docs/architecture/system-design.md` §10.

## 1. Information architecture

```
Public            /                     → sign in (or the app if signed in)
                  /signup               → create a company
                  /invite/:token        → accept an invitation
                  /reset/:token         → set a new password

App (tenant)      /p/:slug              → a page (Overview or any custom page)
                  /problems             → problems inbox (fixed screen)
                  /problems/:id         → problem
                  /map                  → cause map (fixed screen)
                  /data                 → metrics, connections, sources, imports, models   (tabs)
                  /data/metrics/:id     → metric
                  /people               → members, units, roles                            (tabs)
                  /people/:id           → member access
                  /settings             → company, branding, security, audit, support access (tabs)
                  /sandbox              → feed controls, faults, ground truth (sandbox tenants)
                  /me                   → profile, password, sessions, density, colour mode

Control (Kairo)   /control              → operator sign in, tenants, tenant detail, support requests
```

The shipped default page (editable, resettable) is **Overview**; new pages start blank or from a template.
**Problems** and **Cause map** are fixed screens: triage needs dependable keyboard behaviour, a drawer and live
insertion, and a tenant must not be able to delete it. Their content is also available as blocks for custom pages.
System screens (Data, People, Settings, Sandbox, Me) are fixed screens because they are forms and administration.
(Changed after critique 1.)

## 2. Screens

### Sign in `/`
* Email and password, "Forgot password". If the credentials match accounts in several companies, a second step
  asks which company. Sign-in errors never reveal which part was wrong.
* Secondary: "Create a company".

### Create a company `/signup`
1. Company name → slug suggestion (editable), your name, work email, password.
2. "How do you want to start?" — **Sample company** (pick retail, software or manufacturing: a sandbox with people,
   departments, 4 weeks of history and a live feed) or **Empty** (live company, guided setup).
3. Lands on Overview (sample) or Setup checklist (empty).

### Setup checklist (empty live tenant, shown on Overview until done)
Steps with state: Add departments → Add data (import CSV or create metrics) → Confirm connections → Invite people
→ Set branding. Each links to its screen; dismissible once three are done.

### Overview `/p/overview` (default page)
For everyone; content scoped to what they can see.
* Header: greeting with the person's name, one sentence on state ("Two problems need attention. Revenue is down
  8% since 09:00, traced to Fulfilment.").
* Section "Needs you": problems the person owns or can act on (problem rows).
* Section "Open problems": the rest in scope.
* Section "Departments": department rows (status, lead, key metrics vs normal).
* Empty/healthy: "Nothing needs attention. 14 metrics within their normal range."

### Problems `/problems` (fixed screen)
Triage list.
* Filters: status (open, acknowledged, actioned, resolved), department, owned by me; sort by opened, cost.
* Row: status label, title ("Orders fell 14%"), cause chip ("Carrier delay · Fulfilment" or "Outside your view ·
  Procurement"), owner, due in, cost so far, confidence.
* Selecting a row opens the problem drawer (trace, summary, actions); "Open" goes to the full page.
* Keyboard: j/k move, Enter open, a acknowledge (if allowed), shortcuts listed in a `?` dialog and switchable off.

### Problem `/problems/:id`
* Header: title, status, opened time, owner, due; the next action for this person is the header's primary button
  (Acknowledge, then Approve action, then Resolve) so it is never below the fold; "Was this right?" feedback.
* Left column: narrative (plain sentences), trace, "What explains it" contributions with unexplained share,
  confidence with the reason ("High: the cause started first and the size of each step fits the links").
* Right column: charts of the cause and the noticed metric with the problem window marked; recommended action;
  timeline of events (opened, escalated, acknowledged, approved, resolved, feedback) with people.
* Admins: "Compare what people see" opens the Compare dialog (two people side by side).
* Out-of-scope cause renders hidden steps and the sentence "The cause is in Procurement, outside your view. Their
  lead, Priya, has been notified."

### Cause map `/map` (fixed screen)
* Lanes per department (only visible ones; others summarised as "3 departments you can't see"), metrics as nodes with
  value vs normal, confirmed links as lines; proposed links dashed.
* During an open problem the trace path is highlighted; selecting a node opens the metric drawer.
* Pan/zoom with buttons and keyboard; a list view toggle gives the same information as a table.

### Custom page `/p/:slug`
* Viewer: page title, variables bar (time range, department) if the page declares variables, then sections with
  blocks.
* Editor (has `pages.edit` and page edit grant): "Edit page" button → edit mode (design-system §7.5).
* Page menu (⋯): Rename, Duplicate, Share, Version history, Reset to Kairo's version (defaults only), Delete.
* "+ New page" at the end of the navigation: name, start from blank or a template (Department board, Executive summary, Model
  monitoring), visibility (only me / specific people or departments / everyone).

### Page editing flow
Editing is available at ≥ 1024 px; on narrower screens the button explains "Editing needs a wider screen".
1. Edit page → canvas with palette and settings panel; the edit bar says "Draft · only editors see changes until you
   publish"; the draft autosaves every change (debounced) with optimistic locking.
2. Add block: click or drag from palette; it lands at the first free slot of the selected section with default size;
   settings panel opens on it.
3. Configure: generated form (metric picker filtered to what the editor can see, range, comparison, title).
4. Arrange: drag/resize or keyboard move mode or block menu.
5. Sections: add, rename, reorder (drag or menu), collapse; delete asks if it contains blocks.
6. Publish → confirmation with a change summary ("3 blocks added, 1 moved") → viewers get the new version; toast
   "Published · Undo" restores the previous version.
7. Conflict: someone else saved → dialog "Elena changed this page 2 minutes ago" with Reload (lose mine), Keep mine
   (overwrite), or Copy mine to a new page.
8. Leaving with unsaved changes is impossible (autosave); leaving with unpublished draft shows a banner on next visit.

### Data `/data`
Tabs:
* **Metrics**: table (name, department, unit, source, last value, freshness, status). New metric dialog. Metric
  page: chart with normal band and range picker, details (unit, direction of good, owner, value per unit),
  connections in and out, problems involving it.
* **Connections**: review list grouped as Needs your confirmation / Waiting on another department / Data no longer
  supports / Confirmed / Rejected; "Suggest from data" button; each card states the link in a sentence with lag
  and evidence, and per-department confirmation.
* **Sources**: API sources with keys (create, copy once, revoke), CSV imports history, simulator (sandbox).
* **Import CSV**: upload → preview (columns, types, sparkline, missing) → map columns to metrics (existing or new,
  department, unit, money) → import with progress → "We found 6 possible connections" → Connections.
* **Models**: registered models (name, kind, target metric, last prediction, version), Register model dialog
  (name, kind, target, owner department) → shows the key once and a copyable curl example and Python snippet;
  model page with predictions vs actuals chart and version history.

### People `/people`
Tabs:
* **Members**: table (name, email, roles with scope chips "Manager · Sales", status, last active), Invite dialog
  (emails, role, department), row menu (change role, view access, disable, remove).
* **Member access** `/people/:id`: assignments (role @ unit), what they can see (units tree with permissions), pages
  shared with them, "Why can they…" explainer (pick permission + object → the rule that allows it, or "No rule
  allows this").
* **Departments**: tree editor (add, rename, move, delete when empty), lead per department.
* **Roles**: built-in roles (read-only, with descriptions) and custom roles (clone, edit permissions grouped by area
  with plain descriptions, see who has it, delete with reassignment).

### Settings `/settings`
Tabs: **Company** (name, slug, time zone, currency), **Branding** (logo upload, colour picker with live preview of
nav, buttons, focus and the adjustment message), **Security** (session lifetime, sign out everyone), **Audit log**
(table with actor, action, object, time; filters; verify chain; export CSV), **Support access** (pending requests
from Kairo with reason and requested duration → Approve for N hours / Deny; active grants with Revoke; history).

### Sandbox `/sandbox` (and the persistent sandbox bar)
* Bar at the top of the content column (in flow, not sticky, so it never covers focus) on every screen: "Sandbox · simulated Mon 14 Sep 10:00 · Running at 1 hour per second" with Pause/Resume and a
  link to controls.
* Screen: clock controls (pause, resume, speed presets, jump ahead 6 h / 1 day), scenario faults (list with
  plain-language label and affected department, "Start now", active faults with "Stop"), ground truth table
  (fault, started, detected after, root cause correct?, confidence, problem link), "Reset sandbox" (regenerates
  history, confirm).

### Me `/me`
Name, title, password change, active sessions with "Sign out other sessions", colour mode, density, keyboard
shortcuts on/off.

### Control console `/control`
* Sign in (operator accounts).
* Tenants table (name, plan, mode, status, members, readings/day, last activity, health).
* Tenant detail: plan and limits editor, suspend/resume, schedule deletion (type-to-confirm), usage charts
  (aggregates), feed health, "Request support access" (reason, duration) → status.
* No screen shows tenant data. A support session (after tenant approval) opens the tenant app read-only with a
  purple "Kairo support · read-only · ends 15:00" bar.

## 3. Key flows

### Problem to resolution
Feed or ingest writes readings → worker detects, groups, traces → problem opens → SSE `problem.opened` → Overview
"Needs you" and Problems list update, nav badge increments → owner opens problem → Acknowledge (status, timeline) →
Approve action (records note) → metric returns to normal → worker resolves automatically after the window, or owner
resolves → feedback prompt "Was the cause right?".

### Two-sided connection confirmation
Import or "Suggest from data" proposes a link → each department lead sees it in Connections "Needs your
confirmation" (count badge on Data) → confirms their side → when all sides confirm, status approved, the cause map
draws it solid and future tracing uses it.

### Invite and first sign-in
Admin invites emails with role and department → invitation links (mail adapter; in development printed in the
log and shown to the admin as copyable links) → invitee sets name and password → lands on Overview scoped to their
unit.

### Customise the workspace
Editor opens Overview → Edit page → removes "Departments", adds a "Revenue vs forecast" timeseries using a model →
Publish → everyone with access sees it; Kairo later ships a new Overview → editor sees "Kairo updated this page:
Preview · Reset · Keep mine".

### Bring a model
Analyst registers "Orders forecast" (forecast, target Orders, Sales) → copies the key and snippet → their job posts
predictions hourly → model page shows predictions vs actuals → they add a `model_series` block to the Sales board →
`model:orders_forecast` can also be watched by detection.

### Support access
Operator requests access to tenant X ("Customer reported missing data on Sales board", 4 hours) → tenant admins see
a banner and Settings › Support access → Approve → operator's read-only session starts, every request audited in
tenant X's log → expires or admin revokes.

## 4. States every screen handles
Loading (skeleton), empty (invitation to act), error (what failed, retry), no permission (hidden or explained),
offline/stream disconnected (subtle "Reconnecting…" in the navigation bar; data refetched on reconnect), sandbox
(bar), view-as (bar "Viewing as Priya · read-only · Stop"), support session (bar).
