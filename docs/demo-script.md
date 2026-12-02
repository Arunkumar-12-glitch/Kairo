# Kairo: pitch and 3-minute demo

## The pitch (30 seconds)

When a number a company cares about drops, the person who notices is rarely the person who can fix it, and the
cause usually sits in a department they are not allowed to see. Dashboards show what moved. Finding why takes
days of meetings.

**Kairo traces a change back to the department where it started, explains it to each person using only what they
are allowed to see, and sends the fix to whoever can act.** It works for any company whose numbers cross
departments: a food producer, a software company, or your own data from a spreadsheet export.

What makes it different:

1. **Permission-aware explanations.** One analysis, explained separately to each person. A sales analyst learns
   the cause is in Procurement without seeing a single Procurement number.
2. **A map the departments own.** Kairo suggests cause-and-effect links from the data; each department confirms
   its own side. Causes are traced only along confirmed links, so every explanation rests on something a
   person signed off.
3. **Bring your own data.** Upload a CSV, assign columns to departments, confirm the suggested links, and Kairo
   watches it, no integration project first.

## Demo (2 minutes 30)

Before you start: the app running (`docker compose up`, or backend and frontend dev servers), sign-in page open.

1. **Two companies, one engine (10 s).** The sign-in page lists Acme Foods (a food producer) and Northstar
   Cloud (a B2B software company). "Same product, different businesses. Each is a template: departments,
   people, metrics, map."
2. **Something breaks (25 s).** Sign in to Acme as **Casey (CEO)**. Simulate, then **Supplier delay**. Within
   seconds Overview shows one problem: *Orders fell, traced to Supplier delay in Procurement*, with the owner,
   the deadline and the cost so far. "Nobody pointed Kairo at Procurement. It followed the links the departments
   confirmed, checked the timing and size of each step, and ranked the causes."
3. **Why, in one picture (25 s).** **See the cause**. The red line crosses department lanes from Supplier delay
   to Orders. The panel: a plain sentence, how it spread, what explains the change, confidence, the recommended
   action for Priya in Procurement.
4. **Same problem, two people (35 s).** **Compare what each person sees**. Casey sees the cause and can
   approve. Asha, a Sales analyst, sees that orders fell and that the cause is in Procurement, *outside her
   view*, and cannot approve. "Same analysis. Asha never sees a Procurement number." Close, **Approve action**,
   open **Audit log**: every step hash-chained, integrity check passing.
5. **The map is owned by people (30 s).** Sign out, sign in to Northstar as **Marco (Marketing)**. Open
   **Connections**: Kairo found that *a metric in Product* moves trial signups a day later. Marco confirms
   Marketing's side, without seeing Product's numbers. "Product has to confirm theirs too before Kairo uses it."
6. **Your own data (25 s).** Sign out, **Try Kairo on your data**, **Use the sample**. Kairo guesses a
   department for each column; create the workspace. Connections shows seven suggested links. **Confirm all**,
   **Start replay**. A few seconds later: *Revenue fell, traced to Payment errors in Engineering*, through
   Checkout and Paid orders.

Close: "What changed, why, and who should act, explained to each person within what they are allowed to see."

## If a judge asks

- **How does it find the cause?** Each metric is checked against its own seasonal baseline with a robust
  z-score and a drift detector. When several move, Kairo walks the confirmed map upstream, keeps causes whose
  onset comes first and whose size fits the link, and ranks them by how much of the change they explain. On 100
  injected faults it finds the right origin 97 times; in a harder test where changes overlap it beats ranking
  by size of change (69% vs 54%). Every High or Medium confidence answer was right, every Low one was wrong,
  and there were no false alarms on normal runs (`backend/scripts/benchmark.py`).
- **How are links suggested?** Conditional Granger tests: does one number help predict another a few steps
  later, after accounting for that number's known causes? Results are corrected for testing many pairs at once,
  and links are added one at a time so indirect and shared-cause links drop out. Confirmed links are re-tested,
  and ones the data stops supporting are flagged for review.
- **Is the explanation made up by an AI?** No. The facts (cause, path, contributions, confidence) come from the
  analysis. A language model may only rephrase them, it is checked against the same evidence, and a template is
  used when no model is configured.
- **What stops someone seeing too much?** Every response is built for the viewer: hidden metrics are removed
  and named only by their department, link ids are opaque, and out-of-scope items return 404. View as and
  Compare are admin-only and audited.
- **Is it production-ready?** One container, hashed passwords, throttled sign-in, short-lived stream tickets,
  strict security headers, an audit chain verified at start-up, and CI that builds and boots the image. See
  `docs/deploy.md`. Next steps are live connectors (databases, warehouses) and single sign-on.
- **Is it causal?** It is evidence, not proof. Kairo says how confident it is, shows what share of the change is
  unexplained, and asks whether the cause was right so the map can be corrected.
