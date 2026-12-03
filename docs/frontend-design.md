# Kairo frontend: design direction

## Subject, audience, job
- **Subject:** a company's metrics wired into one cause-and-effect map, with each department owning its part.
- **Audience:** a department manager or the CEO when a number moves, and a hackathon judge watching for 5 minutes.
- **Primary job:** when a KPI moves, show in under 10 seconds what moved, which upstream department caused it, and who acts. Show only what the viewer is allowed to see.

## The one memorable thing
**Department swimlanes.** The graph is laid out in horizontal bands, one per org unit, with the flow running left to right (upstream to downstream). An incident draws a single red line that cuts *across* lanes, so "the cause is in another department" is visible before any text is read. The lane layout also makes access control visible: lanes outside your scope collapse into one quiet band ("Outside your scope: 3 units, 6 metrics"). Everything else stays plain.

## Tokens
| Token | Hex | Role |
|---|---|---|
| paper | `#F3F5F6` | app background (cool grey, not cream) |
| surface | `#FFFFFF` | panels, nodes |
| ink | `#18212B` | primary text |
| ink-2 / ink-3 | `#4A5562` / `#6B7682` | secondary text, captions |
| line | `#DCE1E5` | borders, healthy edges |
| cause | `#B4232A` | root cause and causal path, used for nothing else |
| ripple | `#9A5B12` | metrics affected downstream |
| act | `#24507A` | the only interactive colour (buttons, focus, links) |

**Type:** Instrument Sans for the UI, with tabular numbers for every value. Source Serif 4 is used *only* for the plain-language explanation, so it reads like a note from an analyst rather than a UI label. Scale: 12 / 13 / 15 / 18 / 24.

## Principles (and the psychology behind them)
1. **Calm by default (pre-attentive pop-out, Von Restorff).** Healthy metrics have no status colour (no green). When colour appears, it means something, and red appears only on the cause path.
2. **Proximity = ownership (Gestalt).** Metrics sit in their department's lane, so grouping carries information.
3. **Answer first, evidence second (progressive disclosure).** The Why panel opens with a single sentence. The chain, contributions and action follow in reading order, and the raw z-scores are not shown.
4. **Few choices (Hick's law).** The top bar holds one primary navigation, the View-As control and the user. Demo controls are admin-only, behind one menu.
5. **Mode is always visible.** While viewing as someone else, a full-width band says so and the app is read-only. This avoids mode errors.
6. **One orchestrated motion.** When an explanation arrives, the cause path draws from the root to the target. Nothing else moves except live values. `prefers-reduced-motion` turns the drawing off.
7. **Language of the user.** Write "Supplier delay is up 210%" rather than "z = 27.3". Buttons name their result ("Approve action" leads to "Action approved").

## Rejected defaults
- Dark observability cockpit with neon accents: it is the Datadog/Grafana cliché, tiring on projectors, and red loses meaning on it.
- Identical rounded cards with soft shadows for everything: nodes, panel sections and lanes get different treatments by role.
- Green "healthy" badges: the noise competes with the one signal that matters.

## Screens
- **Sign in:** choose a demo person. Each row shows the role and scope, so judges understand the access model before entering.
- **Overview (home):** the manager's morning page. A greeting and one sentence on the state of the company, the open problems with owner and deadline, then one card per department with its lead and its metrics compared with normal.
- **Cause map:** the lane graph (left) and the incident panel (right, 400 px). The incident inbox becomes a list at the top of the panel when more than one incident is open.
- **Audit:** an append-only log with a hash-chain integrity badge. Admin/export only.

## Critique log (screenshots of the running app)
1. **Pass 1:**
   - The canvas rendered black, so the canvas background is now set explicitly.
   - Lanes were ordered by the smallest rank, which put Operations above Production. They are now ordered by the mean rank of connected metrics.
   - The narrative restated the chain mechanically ("Propagation path: A -> B"). It was rewritten as plain sentences.
2. **Pass 2:**
   - The cause path edges did not render: React Flow v13 drew nothing, and v12 dropped handle positions when nodes were rebuilt each tick. The fix pins v12 and feeds measured sizes back through `onNodesChange`.
   - The headline said 17.8% and the sentence said 18%. Rounding is now the same everywhere.
   - "Fell" appeared next to +16%. The direction now follows the sign of the change.
   - A metric that caused its own change read "affects X directly". It now has its own sentence.
3. **Pass 3:**
   - The graph used about half the canvas. Lane labels moved above the nodes, and the bands now run to both canvas edges.
   - The status and escalation used red, which breaks the "red means cause" rule. Status is now ink and escalation is amber.
   - Visible chain steps were italicised as if hidden.
   - The draw animation restarted every tick. It is now a colour transition that runs only when the path changes.
   - The hidden-units band used a middle dot. It now reads as a sentence.
4. **Pass 4 (mobile, 375 px):**
   - The top bar overflowed, so the tabs now wrap to a second row.
   - The graph was clipped because the minimum zoom was too high.

5. **Pass 5 (it read as a trading screen, not a manager's tool):**
   - Time was shown in seconds ("Opened 6s ago", "Respond within 24s"), but one tick is one business hour. Every duration is now in hours and days, and the top bar shows a business clock ("Day 15, 09:00").
   - Sparklines were scaled to their own range, so ordinary noise looked like market swings. They are now drawn against the metric's normal range (learned once from a week of history), smoothed over four hours, with the normal level as a faint dashed line. A flat line now means "normal".
   - The app opened on the graph, which is an analyst's view. It now opens on an **Overview**: a greeting, one sentence on the state of the company, open problems (cause, owner, deadline, cost so far, "Waiting on you"), and a card per department with its manager, a status line and each metric compared with normal.
   - There were no people in it. Each department has a lead (from `/org`), shown as an avatar on the Overview cards and on the map lanes. Departments get a muted identity colour that stays clear of red, amber and navy.
   - The tab "Monitor" was renamed **Cause map**, which says what it shows.

6. **Pass 6 (scope check: what problem does this solve?):**
   - A round of generic management pages (people directory, access table, metric dashboards) was built and then removed. Every team can show those, and they hid the one thing only Kairo does: finding *why* a number moved, across departments, explained per person.
   - **Clients** stayed, reframed as business impact: which accounts an open problem reaches and what they brought in over the last day.
   - **Compare what each person sees** was added: the same problem side by side for two people. It is the clearest proof of scoped explanations and anchors the demo (see `docs/demo-script.md`).
   - Clicking a metric on the map now opens a full chart against its normal range, with a crosshair and arrow-key reading, instead of a sparkline.
   - The navigation moved to a slim sidebar: Overview, Cause map, Clients, Audit log.

7. **Pass 7 (not one company, any company):**
   - Sign-in starts with the company: Acme Foods and Northstar Cloud are listed with their sector, and an uploaded workspace opens from its private `?workspace=` link.
   - **Try Kairo on your data**: choose a CSV or the sample, check the preview, give each column a department (guessed from its name), mark the money column. Errors say what is wrong with the file and how to fix it.
   - **Connections** shows the map as something people own: what needs your confirmation, what waits on another department, links the data no longer supports, and what is confirmed. A hidden end reads "A metric in Product". Proposed links are dashed navy on the map, because confirming them is an action.
   - Time comes from the workspace: business hours for templates, real dates for uploaded data ("Thu 17 Sept, 15:00").
   - An uploaded workspace waits, paused, until its owner has reviewed the suggested links, then **Start replay**. When the data runs out the top bar says so.
   - Status messages use a neutral notice; amber stays reserved for "affected".
   - Unused styles from earlier passes were removed.

## Ideas worth considering (not built yet)
- **Live connectors:** read metrics from a database or warehouse on a schedule instead of a one-off CSV.
