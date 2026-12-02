# Kairo: pitch and 3-minute demo

## The problem (say this first, 30 seconds)
When a key number drops, say orders down 14%, three things go wrong in a real company:

1. **The person who sees it can't fix it.** Sales sees orders fall, but the cause is a late supplier in Procurement, two departments upstream.
2. **Finding why takes days.** Dashboards show *what* moved, never *why*. People chase it through meetings and chat threads while money leaks.
3. **Not everyone may see everything.** You can't hand every employee every dashboard, so explanations have to respect who is allowed to see what.

**Kairo:** when a number moves, it traces the change back to the department where it started, explains it in plain language, names who should act and how soon, and shows the cost so far. Each person gets the explanation built only from what they are allowed to see.

## Demo (2 minutes 30)
Before you start: backend and frontend running, signed in as **Casey (CEO)**, on **Overview**, nothing open.

1. **Calm by default (15 s).** "This is Acme Foods' morning page. Every department, its manager, each number against normal. Nothing needs Casey right now." Point at the business clock: one business hour passes every second.
2. **Something breaks (20 s).** Simulate, then **Supplier delay**. Within a few seconds a problem opens on Overview: *Orders fell 14%, traced to Supplier delay in Procurement*. Procurement's card says *Source of the orders problem*; Operations and Sales say *Affected*. "No one told Kairo where to look."
3. **Why, in one picture (40 s).** Click **See the cause**. The red line cuts across department lanes from Supplier delay to Orders. Read the explanation panel: the plain sentence, how it spread, what explains the change, the recommended action, the owner (Priya, Procurement), the deadline, the cost so far.
4. **The business impact (15 s).** Open **Clients**: every account is *At risk*, with revenue per account. "This is why it matters today, not next week."
5. **Same problem, two people (40 s).** Back on the map, **Compare what each person sees**. Left: Casey sees the cause and can approve. Right: Asha, a Sales analyst, sees that orders fell and that the cause is in Procurement, *outside her view*, without seeing a single Procurement number, and cannot approve. "One analysis, explained separately to each person."
6. **Act and prove it (20 s).** Close, **Approve action**. Open **Audit log**: the comparison, the approval and every automatic step are there, hash-chained, with the integrity check passing.

## If a judge asks
- **How does it find the cause?** Each metric is checked for anomalies against its own history. When several move, Kairo walks the cause-and-effect map the departments declared, checks the timing and the size of each step, and ranks upstream metrics by how much of the change they explain. Edges are validated against the data at start-up.
- **Is the explanation made up by an AI?** No. The facts (cause, path, contributions, confidence) come from the analysis. A language model may only rephrase those facts; a template is used when no model is configured, and both are checked against the same evidence.
- **What stops someone seeing too much?** Every response is built for the viewer from scratch: hidden metrics are removed and named only as "a metric in Procurement". View as and Compare are admin-only and audited.
- **Does it work beyond this demo company?** The company, its departments, metrics, map and playbooks are one YAML template. Swap the template and the data source (the simulator is a stand-in for a real feed) to run it on another business.
