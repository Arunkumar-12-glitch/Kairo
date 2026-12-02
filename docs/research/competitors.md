# Competitors to a source-agnostic AI decision-intelligence platform (anomaly detection + cross-department RCA via dependency graph + recommendations + org-hierarchy scoping)

Research date: 2026-12-01. Findings come from web searches. Many are snippet-level, and some came from vendor or aggregator pages, so each one is flagged with its source. Search budget was limited, so items that could not be verified are listed under Gaps instead of being stated as fact.

## Augmented analytics / metric anomaly + RCA vendors: who exists, who died or was acquired, and why

### Takeaway
Standalone "metric anomaly + automated why" startups have mostly been absorbed or shut down, not grown into big independent companies. Sisu went to Snowflake (2023). Outlier reportedly went to DataRobot (2021, single-source). Anodot went to Glassbox (Nov 2025). Pyramid Analytics went to ServiceNow (closed Mar 2026). AWS shut Lookout for Metrics (Oct 2025). The capability is now sold as a feature inside large BI, warehouse or workflow platforms: Tableau Pulse, ThoughtSpot SpotIQ/Spotter, Power BI, Snowflake ML functions, ServiceNow. Tellius is the main independent survivor. It is enterprise-priced and quote-based.

### Cited Findings
**Shut down / acquired**
- Amazon Lookout for Metrics: closed to new sign-ups first, then fully discontinued. AWS's transition post gives Oct 10, 2025. The AWS landing page says 10/09/2025, a one-day discrepancy. After that date the console, resources and API calls stop working, and AWS deletes the resources it created internally. AWS pointed customers to OpenSearch, CloudWatch, Redshift ML, QuickSight, Glue Data Quality, and a beta anomaly feature in SageMaker Canvas — [AWS blog](https://aws.amazon.com/blogs//machine-learning/transitioning-off-amazon-lookout-for-metrics); [AWS Full Shutdown list](https://docs.aws.amazon.com/general/latest/gr/full_shutdown_services.html); [AWS product page](https://aws.amazon.com/lookout-for-metrics)
- Sisu Data (automated "why did the metric change" analysis, a16z-backed) joined Snowflake in October 2023. Sisu's site cited Snowflake's ML-powered functions as the strategic reason — [sisudata.com](https://www.sisudata.com); [a16z](https://a16z.com/sisu/); [CB Insights](https://www.cbinsights.com/company/sisu-data/financials). The claim that the standalone product was discontinued comes only from a low-authority source — [YesPress](https://yespress.io/sisu-data). VentureBeat lists Sisu among Snowflake's nine 2023 acquisitions — [VentureBeat](https://venturebeat.com/business/snowflake-makes-ninth-acquisition-of-2023-samooha-a-data-clean-room-maker)
- Outlier.ai (automated business analysis that pushes daily "stories" to managers): reportedly acquired by DataRobot in July 2021 and folded in as "Automated Business Monitoring". UNVERIFIED, single aggregator source — [YesPress](https://yespress.io/outlier-ai). The original product launch PR — [PR Newswire](https://www.prnewswire.com/news-releases/outlier-introduces-ai-powered-automated-business-analysis-platform-300728413.html)
- Anodot (real-time ML anomaly detection on business KPIs; raised about $72.5M; founded 2014): acquired by Glassbox, a digital experience analytics company, on Nov 4, 2025. Terms were not disclosed. Glassbox will embed Anodot's engine for user-behavior, performance and business anomalies — [BusinessWire](https://www.businesswire.com/news/home/20251104734652/en/Glassbox-Strengthens-Anomaly-Detection-With-Acquisition-of-Anodot); [Glassbox](https://glassbox.com/news/glassbox-anodot-acquisition/); [Finovate](https://finovate.com/glassbox-acquires-business-monitoring-and-analytics-specialist-anodot/)
- Pyramid Analytics (decision-intelligence/BI platform): acquired by ServiceNow. The deal closed 10 March 2026 and was reportedly worth "several hundred million dollars" (press report). ServiceNow's stated rationale is to add a semantic layer to its Knowledge Graph — [ServiceNow blog](https://www.servicenow.com/blogs/2026/pyramid-analytics-expanding-data-driven-ai); [CIO.com](https://www.cio.com/article/4132210/servicenow-acquires-pyramid-analytics-to-boost-self-service-analytics.html); [Calcalist](https://www.calcalistech.com/ctechnews/article/r1i55wjpbl); [Gartner abstract](https://www.gartner.com/en/documents/7448826)
- Avora (London augmented analytics/anomaly startup): no acquisition or shutdown found. Its last raise was a $6.5M Series A in Jan 2019. CB Insights lists it as "Alive" with about 24 employees, and Crozdesk shows a falling user trend. It looks dormant or stalled — [CB Insights](https://www.cbinsights.com/company/avora); [PitchBook](https://pitchbook.com/profiles/company/90378-19); [Crozdesk](https://crozdesk.com/analytics-intelligence/analytics-software/avora)

**Alive: features inside big platforms**
- Tableau Pulse is included with all Tableau Cloud and Embedded editions. Advanced add-ons such as Enhanced Q&A across multiple metrics require Tableau+, which has no public price ("Contact Sales"). Creators define metrics; Viewers and Explorers consume digests. Tableau announced capacity-based pricing and new editions in a Sept 30, 2026 blog. I could not read the details — [Tableau Pulse](https://tableau.com/metrics); [Tableau pricing](https://www.tableau.com/pricing/cloud); [Tableau pricing update blog](https://www.tableau.com/blog/tableau-agentic-analytics-pricing-updates)
- ThoughtSpot: SpotIQ does "automated change analysis to understand the root cause of changes", and Spotter is the conversational agent. Essentials is about $25/user/month (annual, roughly 5–50 users, 25M-row cap per third-party sources). Pro pricing is reported inconsistently: per-user at about $50 or credit-based. One source cites a Spotter cap of 25 queries/user/month on Pro/Embedded Pro. Enterprise is quote-only — [ThoughtSpot SpotIQ](https://www.thoughtspot.com/product/analytics/spotiq); [ThoughtSpot pricing](https://thoughtspot.com/pricing); [Luzmo](https://www.luzmo.com/blog/thoughtspot-pricing); [Knowi](https://www.knowi.com/blog/thoughtspot-pricing/)
- Power BI: built-in anomaly detection is still documented. It works only on line charts with a time-series axis and needs at least 4 points. The Key Influencers visual is also still documented. The separate Azure AI Anomaly Detector API is being retired on 1 Oct 2026 (no new resources since 20 Sept 2023), which breaks tutorials that call it from Power BI — [MS Learn anomaly detection](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-anomaly-detection?); [MS Learn Azure Anomaly Detector tutorial](https://learn.microsoft.com/en-gb/azure/ai-services/anomaly-detector/tutorials/batch-anomaly-detection-powerbi); [AI sample](https://learn.microsoft.com/en-gb/power-BI/create-reports/sample-artificial-intelligence)
- Tellius (independent agentic analytics plus automated RCA): paid plans only, with a free trial. Premium is custom and up to 10 users; Enterprise adds SAML SSO. No public dollar prices. Vendor claims RCA drops "from 3–5 days to seconds" and "12x faster" (vendor-only). Gartner Peer Insights rates it 4.0, with the comment "Helpful… once you get past the initial setup" — [Toolradar](https://toolradar.com/tools/tellius); [Gartner Peer Insights](https://www.gartner.com/reviews/product/tellius-774298325); [Tellius CPG](https://www.tellius.com/cpg/agentic-analytics)

**Market framing**
- Gartner published its first(?) Magic Quadrant for Decision Intelligence Platforms on 26 Jan 2026. IBM and SAS publicly claim Leader status. The abstract also mentions ACTICO, Aera Technology and CRIF (their positions are unknown). Gartner frames DI around decision modeling and automation, which is closer to rules engines and optimization than to BI anomaly detection — [Gartner MQ abstract](https://www.gartner.com/en/documents/7363830); [IBM](https://www.ibm.com/forms/mkt-whitepaper-0df40); [SAS](https://www.sas.com/en_gb/news/analyst-viewpoints/gartner-magic-quadrant-decision-intelligence-platforms.html)

### Inferences
- The pattern is "feature, not company". Every standalone metric-RCA vendor I found was acquired by a platform that already owns the data (Snowflake), the workflow (ServiceNow) or the user surface (Glassbox), or else it stalled (Avora). A hackathon team should not pitch "a better Sisu". The pitch should be the parts incumbents structurally lack (see the differentiation section).
- AWS killing Lookout for Metrics while recommending a grab-bag of generic services suggests that standalone managed metric anomaly detection did not find enough paying demand. This is an inference; AWS gave no reason.
- "Decision intelligence" in Gartner's sense (IBM, SAS, Aera, ACTICO) means decision modeling and automation. Using the term for an anomaly+RCA dashboard may confuse judges who know the category. "Augmented analytics" or "metrics observability" is a more accurate label, with "decision intelligence" saved for the recommend-action step.
- On pricing, every serious RCA product is enterprise or quote-based (Tellius, ThoughtSpot Pro/Enterprise, Tableau+, Palantir). Cheap tiers stop at dashboards plus basic anomaly flags. SMBs are underserved, but they are also the segment least likely to have clean, modeled data.

### Gaps
- Exact current Tableau+ and ThoughtSpot list prices: they are not public, and sources conflict.
- Google Looker: I did not research its 2026 anomaly/insight features (e.g., Gemini in Looker, the Conversational Analytics agent). Training knowledge suggests Looker relies on Gemini conversational analytics and a LookML semantic layer rather than dedicated anomaly RCA. UNVERIFIED.
- Aible and Eppo were not researched. Eppo is an experimentation platform (reportedly acquired by Datadog in 2025, per training knowledge, UNVERIFIED) and is not a direct competitor.
- The DataRobot–Outlier acquisition comes from one low-authority source.
- I found no G2 review aggregates specific to the RCA features.

## Industrial/ops analogues (Seeq, Cognite, Uptake, Sight Machine, AWS IoT, Palantir)

### Takeaway
Industrial analytics already does "anomaly + root cause + recommended action" on sensor and process data, using asset hierarchies as the dependency graph. Those vendors are vertical and enterprise-priced, and they are consolidating (Bosch is buying Uptake). AWS is retiring its standalone ML services (Lookout for Equipment, Oct 2026) and folding the capability into IoT SiteWise. Palantir Foundry/AIP is the closest horizontal analogue: an ontology that is effectively a cross-department dependency graph, sold through bootcamps. It is not reachable for SMBs.

### Cited Findings
- Amazon Lookout for Equipment: closed to new customers on 17 Oct 2024; discontinued 7 Oct 2026 (console and resources inaccessible). AWS recommends IoT SiteWise, which since July 2025 has native multivariate anomaly detection, and it publishes migration scripts — [AWS blog](https://aws.amazon.com/blogs/machine-learning/preserve-access-and-explore-alternatives-for-amazon-lookout-for-equipment); [AWS product page](https://aws.amazon.com/lookout-for-equipment)
- Uptake (Chicago, AI predictive maintenance, now focused on fleets): Bosch announced plans to acquire it in March 2026, terms undisclosed — [Dealroom](https://dealroom.co/news/126959-bosch-plans-to-acquire-uptake-technologies-to-add-ai-predictive-maintena/); [Fleet Maintenance](https://www.fleetmaintenance.com/shop-operations/ai-and-software/article/55365401/robert-bosch-llc-bosch-acquires-uptake-to-strengthen-vehicle-health-predictive-maintenance-tools). The earlier layoffs (51 staff) date from about 2017, after Caterpillar exited as an investor — [inkl/Chicago Tribune](https://www.inkl.com/news/uptake-technologies-lays-off-51-employees)
- Seeq launched "Seeq Intelligence" with Agent Q, a natural-language industrial AI analyst, on 3 Mar 2026 — [PR Newswire](https://www.prnewswire.com/news-releases/introducing-seeq-intelligence-bridging-industrial-ai-and-human-expertise-for-smarter-operational-decisions-302702464.html). On 13 Oct 2026 it partnered with Applied Computing (Orbital), combining physics-based AI detection and diagnosis with Seeq for anomaly detection and RCA in energy — [World Oil](https://worldoil.com/news/2026/10/13/seeq-and-applied-computing-partner-on-ai-analytics-for-energy-operations/)
- Cognite focuses on industrial AI and data management (energy, manufacturing). I found no 2026 RCA-specific news — [CB Insights (via Seeq profile)](https://cbinsights.com/company/seeq-corporation)
- Palantir AIP/Foundry: custom, sales-led pricing based on deployment scale and data volume. Its enterprise-focused sales process makes it "inaccessible for most small to mid-size businesses". AIP Bootcamps are about 5-day builds on the prospect's own data. One consultancy (which sells negotiation services) claims about 75% convert to contracts; others describe bootcamps as priced near cost. A claimed "$1M bootcamp" figure is unverified and conflicts with other sources — [Costbench](https://www.costbench.com/software/ai-ml-platforms/palantir-aip/); [Redress Compliance](https://redresscompliance.com/palantir-aip-foundry-guide.html); [Constellation Research](https://www.constellationr.com/index%2ephp/insights/news/palantirs-commercial-business-scales-help-ai-boot-camps)

### Inferences
- Palantir's ontology (objects, links, actions, permissions) is the closest existing realization of "dependency graph + recommended actions + role-scoped visibility". The team should expect a judge to say "isn't this Palantir?" A good reply: Palantir needs forward-deployed engineers and weeks of ontology modeling, while the hackathon pitch is self-serve graph construction for teams without that budget.
- AWS has now retired both Lookout services (Metrics and Equipment) in favor of features inside broader services. That is another data point that standalone anomaly-detection-as-a-service is a hard business.

### Gaps
- Seeq, Cognite and Sight Machine pricing: I found no public data. They are generally believed to be enterprise contracts, which is unverified.
- Sight Machine's 2026 status was not found.

## Observability-style RCA (Datadog Watchdog, Dynatrace Davis) as the technical analogy

### Takeaway
Observability is the one domain where automated RCA works well in production. It works because the dependency graph is discovered automatically from instrumentation (Dynatrace Smartscape from OneAgent; Datadog's from APM traces). Business data has no equivalent auto-discovered topology, and that is the central technical risk for the proposed product.

### Cited Findings
- Dynatrace Davis is built on known dependency information from Smartscape, OneAgent and cloud integrations rather than learning dependencies from scratch. It uses fault-tree analysis across "millions of dependencies" to reach the most probable root cause — [Dynatrace Davis](https://www.dynatrace.com/davis); [Dynatrace docs](https://docs.dynatrace.com/docs/shortlink/next-gen-ai-analytics); [TechTarget](https://www.techtarget.com/it-infrastructure/tip/Dynatrace-bets-on-causal-intelligence-for-AI-observability)
- Datadog Watchdog RCA "identifies interdependencies between application performance anomalies and related components to draw causal relationships between symptoms". It requires APM and is available in Infrastructure Monitoring and APM. Third parties such as Causely do causal RCA on top of Watchdog events — [Datadog Watchdog RCA docs](https://docs.datadoghq.com/ja/watchdog/rca); [Datadog Watchdog](https://www.datadoghq.com/product/watchdog/); [Datadog Causely integration](https://docs.datadoghq.com/es/integrations/causely)
- A competitor (New Relic) argues that an AI correlation engine "can only reason across the data it can see" — [New Relic](https://newrelic.com/blog/observability/datadog-vs-dynatrace)
- Grafana Cloud ML (forecasting, outlier detection across Prometheus, Postgres, Snowflake, Datadog sources, etc.) and Sift (ML incident diagnosis) are free on all Grafana Cloud accounts. Grafana is now steering RCA toward LLM-driven "Assistant Investigations" — [Grafana ML docs](https://grafana.com/docs/grafana-cloud/machine-learning/machine-learning/); [Grafana blog](https://grafana.com/blog/2024/07/02/identify-anomalies-outlier-detection-forecasting-how-grafana-cloud-uses-ai-ml-to-make-observability-easier/)

### Inferences
- The proposed "cross-department dependency graph" is the business-data analogue of Smartscape, and it has to be built by hand or inferred. A credible hackathon story could be: (a) build the graph semi-automatically from the semantic layer (metric = f(sub-metrics)) plus LLM-proposed edges confirmed by a human, then (b) traverse it the way Davis does. Copying the Dynatrace pattern is defensible; claiming "learns causality automatically" is not.
- Grafana giving ML anomaly detection away for free suggests anomaly detection alone is commoditized. Value has to come from explanation and action.

### Gaps
- I did not verify Datadog or Dynatrace pricing for these features (they are usage-based enterprise SKUs).

## Open-source alternatives (Superset, Metabase, Grafana, Lightdash, Cube)

### Takeaway
The open-source stack provides the building blocks: a semantic layer (Cube Core, Apache 2.0, with an MCP interface), dbt-native BI with AI agents (Lightdash), and anomaly and forecasting tooling (Grafana; free in Grafana Cloud). It does not provide cross-domain causal RCA with org-scoped recommendations. That integration layer is the open gap.

### Cited Findings
- Cube Core: Apache 2.0, with governed metrics, access control and SQL/REST/GraphQL/MCP interfaces. Roughly 19–21k GitHub stars. Cube's commercial agentic layer adds Analytics Chat and a Slack agent — [Cube](https://cube.dev/articles/open-source-semantic-layer); [Atlan on Cube](https://atlan.com/know/ai-agent/semantic-layer/cube-semantic-layer/); [GitHub](https://github.com/cube-js/cube); [ThoughtWorks Radar](https://www.thoughtworks.com/radar/tools/cube-core)
- Lightdash is a dbt-native BI tool with a YAML semantic layer. It has added AI agents that answer NL questions against governed metrics and expose MCP — [Atlan on Lightdash](https://atlan.com/know/ai-agent/lightdash-open-source-bi-tool/)
- Other options are MetricFlow (dbt), Malloy and Rill. License terms differ across these projects — [Cube review](https://cube.dev/articles/best-semantic-layer-for-ai-and-bi-2026); [Atlan list](https://atlan.com/know/ai-agent/semantic-layer/open-source-semantic-layer/)
- Grafana ML outlier detection and forecasting are free in Grafana Cloud (see above) — [Grafana ML docs](https://grafana.com/docs/grafana-cloud/machine-learning/machine-learning/)

### Inferences
- Cube's access-control model (row-level security driven by security context) can likely implement "CEO sees all, manager sees their unit" without custom code. This is an inference from "access control" in the sources; the exact mechanism was not verified here. That weakens hierarchy scoping as a differentiator. It is table stakes.
- A free hackathon stack could be Cube Core (semantic layer + RLS + MCP) + a warehouse/DuckDB + a Python anomaly detector + a graph of metric dependencies + an LLM for narrative and recommendations.

### Gaps
- Apache Superset and Metabase were not researched in this pass. Training knowledge says both are open-source BI tools with no native anomaly RCA (Metabase has alerts and "x-rays"; Superset has alerts and reports). UNVERIFIED for 2026.
- I did not verify Lightdash's licence (believed MIT) or whether its AI agents are in the OSS edition or cloud-only.

## Recurring user complaints and why these products struggle (critical counterpoints)

### Takeaway
The failure modes are consistent: alert fatigue from false positives (seasonality, generic models), explanations users do not trust, heavy setup and data-modeling effort before any value, and KPIs specific to each organization that generic detectors misread. Commercially, the category has failed to sustain standalone companies.

### Cited Findings
- Generic monitoring does not catch business-metric anomalies well because "KPIs influencing the metrics are very complex and unique to the organization". One team reported about 90% false alarms initially and fixed it by working top-down from business impact (single company account) — [Last9](https://last9.io/blog/rethinking-anomaly-detection-focus-on-business-outcomes/)
- Static thresholds do not adapt to seasonality, which produces too many false alarms — [Broadcom](https://mainframe.broadcom.com/blog/overcome-alert-fatigue-understanding-mainframe-metrics). Even learned baselines miss weekly and weekend periodicity — [Sumo Logic](https://www.sumologic.com/blog/ai-driven-low-noise-alerts.md)
- There is a sensitivity trade-off: a 1.5σ band is noisy and a 3σ band is late. Even when tuned, complex systems need incident correlation to avoid overload — [New Relic](https://newrelic.com/blog/how-to-relic/intelligent-alerting-with-new-relic-leveraging-ai-powered-alerting-for-anomaly-detection-and-noise)
- Once teams start dismissing alerts, trust takes a long time to rebuild even after the configuration is fixed — [Dynatrace docs](https://docs.dynatrace.com/docs/dynatrace-intelligence/use-cases/avoid-overalerting)
- Setup friction: a Tellius peer review says "helpful… once you get past the initial setup" — [Gartner Peer Insights](https://www.gartner.com/reviews/product/tellius-774298325). A Palantir reviewer says the cost is hard to justify for smaller organizations — [Costbench](https://www.costbench.com/software/ai-ml-platforms/palantir-aip/)
- Vendor noise-reduction claims (e.g., Sumo Logic's "eliminate 60–90% of alerts") have no independent verification — [Sumo Logic](https://www.sumologic.com/blog/ai-driven-low-noise-alerts.md)

### Inferences (counterpoints a judge may raise)
1. **Correlation ≠ causation.** Contribution analysis ("which segment moved the metric", as Sisu, SpotIQ and Pulse do) is tractable. Cross-department causal RCA (marketing spend → pipeline → ops backlog) has lags, confounders and very few events to learn from. Without a hand-curated graph, any "root cause" is a hypothesis. Present outputs as ranked hypotheses with evidence.
2. **Source-agnostic is the costliest promise.** Integration and semantic modeling are where projects die. Observability RCA works because instrumentation creates the topology automatically, and business data has no equivalent.
3. **Recommendations carry liability.** Action recommendations need business context (constraints, costs) the system does not have. Generic LLM advice erodes trust fast.
4. **Org-hierarchy scoping is table stakes** (Cube RLS, BI row-level security). It also creates a real problem: a manager's anomaly may be caused outside their visible scope. Explaining a cause the viewer is not allowed to see is an interesting, rarely discussed design issue, and potentially a differentiator.
5. **Commercial graveyard.** Sisu, Outlier, Anodot, Pyramid and Lookout for Metrics were all absorbed or killed. Incumbents ship the feature "free" inside Tableau, Power BI, ThoughtSpot and Grafana.

### Realistic differentiation a hackathon team could claim
- **An explicit, editable cross-department metric dependency graph** as a first-class object: semantic-layer formulas, LLM-proposed edges and human confirmation. RCA then traverses the graph across departments (Dynatrace-Davis style) instead of slicing one metric's dimensions (Sisu/SpotIQ/Pulse style). The incumbents found do within-metric driver analysis. Cross-metric, cross-department traversal for business KPIs is only clearly offered by Palantir-class custom builds.
- **Hierarchy-aware explanations**: for example, "your unit's KPI dropped; the upstream cause is in a unit you can't see — escalated to X". No source found describes this.
- **Free/OSS, SMB-reachable**: Cube Core + DuckDB + open-source detectors + an LLM, against quote-only enterprise incumbents.
- **Evidence-first, uncertainty-labelled outputs** to address black-box distrust and alert fatigue: alert on graph-root anomalies only and suppress the downstream symptoms (dedupe by graph).
- Avoid claiming novel anomaly detection, NL querying, or role-based visibility alone. All three are commoditized.

### Gaps
- No structured G2 complaint statistics were collected; the complaint themes come from vendor and practitioner blogs.
- No independent study was found on why Sisu or Outlier sold. The reasons given are inferred.
