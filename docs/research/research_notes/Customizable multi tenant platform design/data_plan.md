# Data Plan: Realistic Data for Building, Demoing and Testing a Business Decision-Intelligence Platform (no real customer data)

Research date: 2026-12-03. Scope: open datasets, synthetic generators with causal structure, a "paper trading"-style live replay feed, connectors for real customer data later, and the metric definition / semantic layer. Licence facts are flagged where only secondary sources were found.

## Open datasets of business metrics for seeding realistic demos (retail, SaaS, supply chain, web analytics, IT ops): licences, metrics, granularity

### Takeaway
Licences sort the candidates into two groups. **Commercially usable with attribution:** UCI Online Retail II (CC BY 4.0), DataCo Supply Chain (CC BY 4.0, versions 4 and 5), RCAEval (MIT) and NAB (MIT upstream, but see the conflict below). **Non-commercial or restricted:** Olist (CC BY-NC-SA 4.0, per a secondary source) and Instacart 2017 (non-commercial only, no redistribution). The GA4 obfuscated sample can be queried in BigQuery for web analytics. M5/Walmart licence terms were not found. A product that ships demo data to customers should build its default "demo tenant" from the permissive group and from its own synthetic generator, and use the NC datasets for internal R&D only.

### Cited Findings
**Retail / e-commerce**
- Olist Brazilian E-commerce (Kaggle `olistbr/brazilian-ecommerce`): about 100k anonymised orders from 2016 to 2018 across Brazilian marketplaces, with customers, sellers, products, payments, reviews (and in the full dataset, geolocation and delivery timestamps). Licence listed as **CC BY-NC-SA 4.0** (non-commercial, share-alike), about 135 MB unzipped. The licence comes from a secondary course page, not the Kaggle page itself. — [Dataset description (secondary)](https://scripts-and-tables.github.io/daa/data/); [GitHub mirror](https://github.com/spdrio/Brazilian-E-Commerce-Public-Dataset-by-Olist)
- UCI Online Retail II (dataset 502): transactional invoice lines from a UK online retailer (the well-known 2009-2011 data). The UCI page lists the licence as **CC BY 4.0**. One OpenML mirror labels it CC0, so cite UCI as authoritative. — [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii); [OpenML mirror](https://api.openml.org/d/43368)
- Instacart Online Grocery Shopping Dataset 2017: the only terms found (in a gist that reproduces them) say "as-is", **non-commercial use only**, and no sharing with third parties. — [Instacart dataset terms (gist)](https://gist.github.com/jeremystan/582eba13d6ee27ed465c43dc78934700)
- M5 Forecasting (Walmart, Kaggle 2020): the only licence found was MIT for the `m5` R helper package. That covers the package code, not the data. — [m5 R package](https://search.r-project.org/CRAN/packages/m5/index.html)

**Web analytics**
- GA4 obfuscated sample e-commerce (`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`): GA4 event-level export from the Google Merchandise Store, covering 2020-11-01 to 2021-01-31. It can be queried in the BigQuery sandbox or free tier. Google warns that obfuscation limits internal consistency and that the data cannot be compared with the GA Demo Account. — [Google Developers: GA4 e-commerce demo dataset](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)

**Supply chain**
- DataCo Smart Supply Chain for Big Data Analysis (Mendeley Data `8gx2fvg2k6`): licence shown as **CC BY 4.0** for versions 4 and 5. Contributors are Constante, Silva and Pereira. — [Mendeley version comparison](https://data.mendeley.com/datasets/compare/8gx2fvg2k6); [Mendeley dataset](https://data.mendeley.com/datasets/8gx2fvg2k6)
- A 2025 paper notes that DataCo "suffers from noise, inconsistencies, and limited coverage". — [SynDelay, arXiv 2509.05325](https://arxiv.org/html/2509.05325v1)

**SaaS metrics**
- No widely used, permissively licensed real SaaS MRR/churn dataset was found. Small synthetic packs exist on Hugging Face:
  - Solstice "SaaS Growth Pack": **CC BY 4.0**, 6 synthetic startups with daily MRR and churn rows.
  - Mindweave "Subscription Billing (Synthetic)": the free sample was relicensed from CC BY 4.0 to **CC BY-NC 4.0**, and the full data is sold separately.
  - — [Solstice SaaS Growth Pack](https://huggingface.co/datasets/solsticestudioai/saas-growth-pack/blob/main/README.md); [Mindweave Subscription Billing](https://huggingface.co/datasets/mindweave/subscription-billing/blob/main/README.md)
- dbt Labs has published a reference approach to modelling subscription revenue (MRR movements: new, expansion, contraction, churn). It is useful as a target schema for a synthetic SaaS generator. — [dbt: Modeling subscription revenue](https://www.getdbt.com/blog/modeling-subscription-revenue)

**IT ops / anomaly and RCA benchmarks**
- RCAEval (WWW 2025 benchmark paper, arXiv 2412.17015):
  - 9 datasets in 3 suites with 735 failure cases from Online Boutique, Sock Shop and Train Ticket, covering 11 fault types.
  - RE1: 375 cases, metrics only, faults cpu/mem/disk/delay/loss.
  - RE2: 270 cases, metrics + logs + traces, adds socket faults.
  - RE3: 90 cases, code-level faults.
  - Each case is annotated with a root-cause service and a root-cause indicator.
  - **MIT licence** for the authors' code and data (third-party baselines are licensed separately).
  - Distributed as Parquet on Hugging Face (3.4 GB) and on Zenodo (about 5.2 GB zipped, about 38 GB extracted). An `rcaeval-convert` tool turns your own telemetry into the case format.
  - — [RCAEval README](https://raw.githubusercontent.com/phamquiluan/RCAEval/main/README.md); [arXiv 2412.17015](https://arxiv.org/abs/2412.17015); [Zenodo](https://zenodo.org/record/14504480)
- Numenta Anomaly Benchmark (NAB): a corpus of 58 labelled time-series files (AWS server metrics, Twitter volume, ad clicks, traffic, plus artificial series), NAB v1.1. The upstream GitHub repo shows an **MIT licence**. Third-party mirrors (CrateDB) and some forks label the data **AGPL-3.0**, likely reflecting an older upstream licence. Maintenance looks dated (references to Python 3.6 and Travis CI). — [numenta/NAB](https://github.com/numenta/NAB); contradicted by [CrateDB mirror README](https://cdn.crate.io/downloads/datasets/cratedb-datasets/timeseries/README.md) and [ecosyste.ms fork record](https://science.ecosyste.ms/projects/114597)
- A dataset artifact for a 2024 study of causal-inference RCA ("How Far Are We?") includes synthetic and real microservice data. — [Zenodo 13305663](https://zenodo.org/records/13305663); [arXiv 2408.13729](https://arxiv.org/pdf/2408.13729)

### Inferences
- **Best seed for a multi-department demo:** UCI Online Retail II (sales) + DataCo (orders, shipping, delivery delay) + GA4 sample (traffic, funnel), joined loosely by date. These cover commercial, operations and marketing departments with permissive or Google-hosted terms.
- **Olist** is the richest cross-department e-commerce set (orders → payments → delivery → reviews, a natural causal chain: late delivery → bad review). Its NC-SA licence makes it risky to ship inside a commercial product. Use it internally to calibrate generator parameters (delivery-delay distributions, review-score response), not as shipped demo data.
- **RCAEval** is the most valuable ground-truth set for testing root-cause tracing, because it is labelled, MIT-licensed and current. It is IT-ops shaped (service metrics), so it tests the RCA engine rather than serving as a business demo.
- **Granularity:** most retail datasets are transaction-level. The platform will aggregate them into daily or hourly metric series. Two years of data (Olist, Online Retail II) gives enough seasonality for baselines.

### Gaps
- Official licence text on the Kaggle Olist page, and the M5 data licence (Kaggle competition rules), were not retrieved directly. Verify before any redistribution.
- The NAB licence conflict (MIT upstream vs AGPL in mirrors) was not resolved through the commit history.
- No reliable, permissively licensed real SaaS metrics dataset was found. SaaS will likely need to be synthetic.
- No HR or finance (GL / budget-vs-actual) open datasets were researched.

## Synthetic data: causal simulators with injected faults, tools, and keeping causal structure realistic

### Takeaway
The RCA research community's de facto approach is simple and directly reusable:
1. Define a DAG.
2. Generate each node as a function of its parents plus noise (often VAR / linear-Gaussian, sometimes nonlinear).
3. Inject faults by changing a node's noise term, constant, or edge coefficients.
4. Keep the fault-free run for learning and the faulty run for evaluation.

A small product should write its own business-SCM generator (orders → revenue, traffic → conversions, delivery delay → reviews → repeat purchases) using this pattern, rather than relying on deep generative models. SDV is source-available (BSL 1.1), not open source, and Gretel was acquired by NVIDIA in March 2025.

### Cited Findings
- A 2024 empirical study of causal-inference RCA uses three synthetic generators from prior work (CIRCA, RCD, CausIL):
  - Faults are injected by altering a node's noise term or conditional distribution.
  - Fault-free data is used for causal discovery and faulty data for RCA evaluation.
  - CIRCA's generator builds a DAG and generates each node's series with a VAR model.
  - — [arXiv 2408.13729](https://arxiv.org/pdf/2408.13729); [Zenodo 13305663](https://zenodo.org/records/13305663)
- A 2024 counterfactual RCA paper injects root causes into synthetic linear and nonlinear dynamical systems by changing structural-equation constants. It also distinguishes parametric root causes from structural ones (parent coefficients set to zero). — [arXiv 2406.08106](https://arxiv.org/pdf/2406.08106)
- RADICE (2025) generates datasets by randomising edge weights on fixed ground-truth graphs, then injects an anomaly at a random root metric that propagates to its descendants. — [arXiv 2501.11545](https://arxiv.org/pdf/2501.11545)
- PyRCA (Salesforce, PyPI `sfr-pyrca`, v1.0.x):
  - Includes a `pyrca.simulation` subpackage for simulated data generation, and graph generation config (`DAGGenConfig`).
  - Demonstrated in a DataGeneration notebook, which is used for its own benchmarks.
  - Builds causal graphs from metrics plus expert knowledge, and scores root causes with methods such as Bayesian inference and random walk.
  - — [PyRCA docs](https://opensource.salesforce.com/PyRCA/latest/index.html); [pyrca.graphs](https://opensource.salesforce.com/PyRCA/latest/pyrca.graphs.html); [Salesforce blog](https://www.salesforce.com/blog/pyrca/); [arXiv 2306.11417](https://ar5iv.labs.arxiv.org/html/2306.11417)
- **Realism caveats:**
  - A 2026 DataTrace paper finds that synthetic injection widens fault coverage but does not match the distribution of real incidents. — [arXiv 2611.18926](https://arxiv.org/pdf/2611.18926)
  - The Fraunhofer causRCA work notes that true causes are often available only in synthetic data, which lacks real-world noise. It pairs real hardware-in-the-loop data with known fault causes. — [Fraunhofer causRCA](https://publica-rest.fraunhofer.de/server/api/core/bitstreams/8388679a-7fc2-4042-b6dc-133b78b4d59a/content)
- **SDV (Synthetic Data Vault, DataCebo):**
  - Generates single-table, multi-table and sequential synthetic data.
  - Licensed under the **Business Source License (BSL 1.1)**, described on PyPI as "free for non-commercial use". Larger-scale features are in SDV Enterprise.
  - — [SDV on PyPI](https://pypi.org/project/sdv/); [SDV docs](https://docs.sdv.dev/); [SDV GitHub](https://github.com/sdv-dev/SDV)
- **Gretel:** NVIDIA reportedly acquired it on 2025-03-19 for a nine-figure sum (above its $320M valuation). Its team of about 80 is folding into NVIDIA's generative AI services. NVIDIA declined to comment. Gretel supported tabular, time-series and text synthesis. — [TechCrunch](https://techcrunch.com/2025/03/19/nvidia-reportedly-acquires-synthetic-data-startup-gretel); [SiliconANGLE](https://siliconangle.com/2025/03/19/nvidia-reportedly-acquires-gretel-320m-strengthen-ai-training-tools/)

### Inferences
- **Recommended generator design: a "business SCM" in Python (numpy/pandas only, no licence burden).**
  1. **Graph:** a YAML DAG per demo tenant, e.g. `marketing_spend → sessions → conversion_rate → orders → revenue`; `inventory_stockouts → orders`; `carrier_delay → delivery_days → review_score → repeat_rate`; `support_tickets ← delivery_days`.
  2. **Baselines:** each root series = trend + weekly/annual seasonality + holiday effects + noise. Calibrate the parameters from real open data (Online Retail II seasonality, Olist delivery and review distributions; calibration only, never shipped).
  3. **Structural equations:** child = f(parents, lags) + noise. Use mostly multiplicative/log-linear funnels, plus a few nonlinear thresholds (e.g. stockouts cap orders).
  4. **Fault library:** level shift, spike, gradual drift, variance change, broken edge (coefficient → 0), lagged effect, data-quality faults (missing day, duplicated load, unit change). Every injection writes a ground-truth record (root node, start, end, magnitude, expected affected descendants). This record serves as the test oracle for detection precision/recall and RCA top-k accuracy.
  5. **Scenarios:** named, reproducible (seeded) stories for demos, e.g. "carrier outage in region X", "pricing bug", "campaign paused", "tracking tag broken". A broken tracking tag is an important decoy: the metric drops but the business did not change.
- **Keep the structure realistic:**
  - Use accounting identities (revenue = orders × AOV exactly).
  - Respect lag structure (marketing → sales takes days).
  - Include confounders (seasonality drives both traffic and orders) so the RCA engine has to cope with correlation that is not causation.
  - Add a few real-data "organic" incidents (RCAEval) so testing isn't only synthetic, per the DataTrace caveat.
- **Deep generative models (TimeGAN, SDV PAR) are poor fits here:** they learn correlations but give no controllable ground-truth causal faults, and SDV's BSL licence complicates commercial embedding.
- **Use PyRCA's simulator (and its CIRCA-style VAR generators) as a cross-check benchmark** for the RCA engine, not as the demo generator.

### Gaps
- PyRCA's licence (believed to be BSD-3) and the exact mechanics of its generator were not verified from the repo.
- TimeGAN's current maintenance status was not researched. No source was retrieved for it.
- No "Synthea for business" (a full open business-world simulator with departments) was found. This looks like a real gap in the ecosystem.

## "Paper trading"-style live simulation: accelerated replay, market-data replay patterns, SaaS sandbox modes, labelling sandbox vs live

### Takeaway
The proven pattern from market-data replay is to store an ordered, timestamped event log and have a replayer emit it at its original inter-event timing times a speed multiplier. The same consumer code runs on replay and live, and the consumer must never see future events. Stripe's model is the reference for labelling: strictly separated environments, API objects that can't cross modes, a `livemode` flag on every object, and test clocks to fast-forward time. Kairo should adopt a per-tenant or per-workspace `mode` (sandbox/live) stamped on every reading, alert and insight, with a simulated clock.

### Cited Findings
- **Replay engines:** take recorded events, normalise them, restore their timing and stream them to a separate consumer as if live. The consumer "should never read ahead from the historical tape". — [freeCodeCamp: market time machine replay](https://www.freecodecamp.org/news/build-a-market-time-machine-replay-trading-sessions-with-python-and-websockets/)
- **Exchange-grade replay** preserves tick sequencing, timestamps and message semantics, and offers configurable replay speeds. — [QuestDB: market data replay system](https://questdb.com/glossary/market-data-replay-system/); [QuestDB: historical data replay](https://questdb.com/glossary/historical-data-replay)
- **Speed trade-off:** higher replay speeds can raise conflation rates, and latency-sensitive logic may need 1.0x. — [dxFeed market replay](https://dxfeed.com/market-replay)
- **Same code for backtest and live:** DolphinDB replays history into stream tables in chronological order so one script serves both backtesting and live trading. — [DZone: backtesting with historical data](https://dzone.com/articles/introduction-to-backtesting-strategy-historical-da)
- **Faster-than-real-time replay:** ReStream (UC Berkeley, SoCC 2016) accelerates backtesting and stream replay with serial-equivalent parallel processing. — [ReStream paper](https://dsf.berkeley.edu/jmh/papers/restream-socc16.pdf)
- **Stripe sandboxes:**
  - Every account has a test-mode sandbox, plus up to five general "Sandboxes". Sandboxes are now the default testing method, and Stripe recommends them for new integrations.
  - Legacy test mode shares some settings with live mode, whereas Sandboxes isolate data and settings.
  - Objects in one mode are not accessible from the other.
  - — [Stripe: test mode vs sandboxes](https://docs.stripe.com/test-mode-sandboxes-comparison); [Stripe Sandboxes](https://docs.stripe.com/sandboxes?locale=en-GB); [Stripe testing use cases](https://docs.stripe.com/testing-use-cases)
- **Stripe test clocks** simulate time moving forward in a sandbox, so Billing objects (subscriptions) change state and fire webhooks. — [Stripe test clocks](https://docs.stripe.com/docs/billing/testing/test-clocks); [Stripe Billing testing guide](https://docs.stripe.com/implementation-guides/billing/testing)
- **Stripe Apps:** for public apps uploaded before 2025-02-03, Stripe automatically created a managed sandbox. This shows that platforms supply sandboxes to integrators. — [Stripe Apps: enable sandbox support](https://docs.stripe.com/stripe-apps/enable-sandbox-support)

### Inferences
- **Replay design for Kairo ("demo feed"):**
  1. **Source:** a finished synthetic scenario run, or an aggregated open dataset, stored as an ordered `(event_time, metric, dims, value)` log. This fits the existing bulk-insert readings store.
  2. **Replayer:** a background task that maps simulated time to wall time using `speed` (e.g. 1 simulated day = 10 s for live demos, 1 day = 1 min for a "watch it unfold" demo, or as fast as possible for CI). It emits only events whose `event_time <= sim_clock`. Support pause, seek and restart (like Stripe test clocks advancing).
  3. **Same pipeline:** the replayer writes through the same ingestion API and storage path as real connectors, so detection and RCA are exercised end to end, mirroring DolphinDB's "same script for backtest and live".
  4. **Scenario injection at runtime:** a presenter can trigger a fault ("start carrier outage now") that the SCM generator applies from the current sim time onwards. This is the "paper trading" moment: the audience watches the anomaly appear, get detected and get traced.
  5. **Determinism:** seed and version every scenario so a demo or CI run is reproducible, and store the ground-truth record alongside it.
- **Labelling sandbox vs live (Stripe-style):**
  - A `mode` / `is_simulated` field on the workspace/tenant and on every record.
  - Sandbox and live data never mix in one workspace (separate tenants, the way Stripe's general Sandboxes isolate data and settings).
  - A persistent UI banner and a distinct colour for sandbox.
  - A "SIMULATED" watermark on exports, emails and alerts.
  - Notifications disabled or redirected in sandbox by default.
  - The simulated clock time shown alongside wall time.
  - Separate API keys (e.g. `sk_test_`-style prefixes) so integrations cannot write sandbox data to live.

### Gaps
- No authoritative source was found for a Kafka-based business-metric replay product. Kafka/Redpanda replay of retained topics is an adjacent option but not documented here.
- Field-level Stripe API reference text for `livemode` was not retrieved (the separation is documented, the field name comes from general knowledge).

## Connectors for real customer data later: Airbyte, Singer/Meltano, dlt, Fivetran-style; embeddability and licences; CSV/Sheets/Postgres/warehouse; incremental sync and schema mapping

### Takeaway
For a Python product, **dlt (Apache 2.0)** is the most embeddable choice: a library you `pip install` and call in-process. It has append/replace/merge write dispositions, cursor-based incremental loading with stored state, and schema evolution and contracts. Airbyte has the biggest catalogue but is under **Elastic License 2.0** (except its MIT protocol). Running it means a platform, or the PyAirbyte wrapper, and ELv2 restricts offering it as a managed service. Meltano/Singer is a project framework and suits an internal ETL team more than an embedded product. Recommendation: build CSV upload + Google Sheets + Postgres + one warehouse natively or via dlt, and keep Airbyte/Fivetran as "bring your own pipeline into our warehouse connector" options.

### Cited Findings
- **dlt:**
  - Released under **Apache 2.0**. Runs "anywhere Python runs" (notebooks, Lambda, Airflow, laptops) and supports Python 3.9-3.14 (3.14 experimental).
  - Automates incremental loading, schema evolution, and schema and data contracts.
  - — [dlt README](https://raw.githubusercontent.com/dlt-hub/dlt/devel/README.md); [dlt GitHub](https://github.com/dlt-hub/dlt); [PyPI](https://pypi.org/project/dlt)
- **dlt incremental loading:**
  - Write dispositions are `replace`, `append` and `merge`. Merge uses `primary_key`/`merge_key` with strategies delete-insert, scd2, upsert, insert-only and cdc.
  - Supports cursor-based incremental loading (timestamp or ID) and lag/attribution windows, with state that tracks loaded increments.
  - Refresh modes: `drop_data`, `drop_resources`, `drop_sources`.
  - Choosing a disposition: stateless events use append; stateful data that can be fetched incrementally uses merge, otherwise replace; SCD2 when history is needed.
  - — [dlt docs: incremental loading](https://dlthub.com/docs/general-usage/incremental-loading)
- **dlt as embeddable ETL:** dltHub's own blog makes the case for portable ETL that runs inside applications. — [dltHub: portable ELT](https://dlthub.com/blog/portable-elt)
- **Airbyte licensing:**
  - Connectors and the public repos are under **Elastic License 2.0 (ELv2)**, except `airbyte-protocol`, which is **MIT**.
  - Airbyte Cloud, Enterprise and Agents require commercial licences.
  - Third-party pages claiming the connectors are MIT appear outdated.
  - — [Airbyte licence docs](https://docs.airbyte.com/community/licenses/); [Airbyte licence FAQ](https://docs.airbyte.com/community/licenses/license-faq); [Airbyte blog: move to ELv2](https://airbyte.com/blog/move-to-elv2)
- **PyAirbyte** runs Airbyte connectors from Python or notebooks. Connector counts differ by source and date: about 350+ in one comparison versus 700+ on a 2026 Airbyte-authored page; dlt had about 33 verified sources at one point. These are vendor or dated figures. — [Estuary: Airbyte vs dlt](https://estuary.dev/etl-tools/airbyte-vs-dlt/); [Airbyte vs dltHub (vendor)](https://airbyte.com/compare/airbyte-vs-dlthub)
- **Meltano** runs Singer taps and targets listed on Meltano Hub. Reviewers call it Python-first and open source but warn of "lots of up-front effort to understand Singer specification". — [Airbyte vs Meltano (vendor)](https://airbyte.com/compare/meltano-vs-airbyte); [DEV: Choosing an ETL tool in 2026](https://dev.to/gjdickens/choosing-an-etl-tool-in-2026-34hp)

### Inferences
- **Connector plan by phase:**
  1. **Phase 1 (pilot customers):**
     - CSV/XLSX upload with a column-mapping UI: map columns to metric, time, dimensions and unit, then save as a reusable mapping.
     - Google Sheets pull on a schedule.
     - Postgres/MySQL read-only pull with a SQL query or table + cursor column.
     - All writes go into the same readings store as the replay feed.
  2. **Phase 2:**
     - Warehouse pull (BigQuery, Snowflake, Postgres-as-warehouse) by running a customer-supplied metric query on a schedule. Most target customers already have Fivetran/Airbyte landing data in a warehouse, so Kairo can read the warehouse instead of hosting 300 connectors.
     - Use dlt (`sql_database`, `rest_api`, filesystem sources) in-process for SaaS APIs such as Stripe, HubSpot and Shopify.
  3. **Phase 3:** optionally host Airbyte OSS or PyAirbyte for the long tail. ELv2 allows self-hosting for your own use, but legal review is needed before exposing it as part of a hosted service.
- **Incremental sync semantics to copy from dlt:**
  - A per-source cursor (`updated_at` or ID) stored as connector state.
  - A lookback/attribution window to re-pull late-arriving data (important for metrics like revenue that get restated).
  - Merge on a primary key `(metric, dims, period)` so restatements overwrite instead of duplicating.
  - A full-refresh option.
- **Schema mapping:** keep a tenant-level "metric mapping" object (source field → canonical metric, aggregation, grain, unit, timezone). Run data contracts that alert on schema drift (column disappears, type change) as data-quality incidents. This also feeds the "tracking tag broken" class of anomaly.
- **Licence summary for embedding in a commercial Python product:**
  - dlt (Apache 2.0): safe.
  - Airbyte protocol (MIT): safe.
  - Airbyte connectors and platform (ELv2): restrictions on providing it as a managed service.
  - Fivetran: commercial SaaS only, not embeddable.

### Gaps
- PyAirbyte's own LICENSE and Meltano/Singer SDK licences (believed MIT) were not verified directly.
- Fivetran's partner and embedded offerings (e.g. "Powered by Fivetran") were not researched.
- dlt's list of verified sources (Google Sheets, filesystem/CSV) was not confirmed on the fetched page, which only showed `sql_database` in examples.

## Data quality and metric definition layers (dbt metrics/MetricFlow, Cube): should a small product have one?

### Takeaway
MetricFlow, the engine behind the dbt Semantic Layer, has been **Apache 2.0 since v0.209.0, announced on 2025-10-14**. It can now be legally embedded to define metrics and compile multi-dialect SQL. The hosted dbt Semantic Layer service and APIs remain proprietary. Cube Core is reportedly Apache-2.0/MIT by directory (secondary source). A small product needs a *lightweight internal metric registry* (definition, grain, aggregation, dimensions, owner, data-quality checks), not a full semantic layer. Import from MetricFlow/dbt YAML or Cube where customers already have them.

### Cited Findings
- **MetricFlow licence history:** AGPL for v0-0.140.0, BSL for 0.150.0-0.208.2, **Apache 2.0 from v0.209.0**. Announced at Coalesce on 2025-10-14 as part of the Open Semantic Interchange (OSI) initiative. — [dbt Labs blog](https://www.getdbt.com/blog/dbt-labs-affirms-commitment-to-open-semantic-interchange-by-open-sourcing-metricflow); [PR Newswire](https://tools.prnewswire.com/en-us/live/20813/release/20251014EN96968); [dbt Licensing FAQ](https://www.getdbt.com/licenses-faq); [metricflow GitHub](https://github.com/dbt-labs/metricflow)
- **What the open code covers:** all code needed to define metrics and calculate them in multi-dialect SQL, plus its metadata representation of semantic constructs. The dbt Semantic Layer's service layer and APIs are not open-sourced. — [dbt blog: open source MetricFlow](https://www.getdbt.com/blog/open-source-metricflow-governed-metrics); [The New Stack](https://thenewstack.io/dbt-labs-open-sources-metricflow-an-independent-schema-for-data-interoperability/)
- **Cube Core** is described as Apache-2.0 and MIT by directory in a 2026 comparison (secondary, possibly AI-generated page). — [Atlan: open source semantic layer](https://atlan.com/know/ai-agent/semantic-layer/open-source-semantic-layer/)

### Inferences
- **Should Kairo have a semantic layer?**
  - **Yes, a minimal one, because detection and RCA depend on it:**
    - Metric definitions determine which aggregations are additive (sum orders across regions) versus ratios (conversion rate must be recomputed from numerator and denominator, not averaged).
    - Root-cause drill-down by dimension requires knowing each metric's valid dimensions.
    - The causal graph between metrics (revenue = orders × AOV) can be partly derived from metric formulas.
  - **No to adopting Cube or full MetricFlow as a runtime dependency on day one.** It adds a SQL-compilation layer over warehouses Kairo may not query directly (data lands in its own readings store).
- **Suggested registry fields:** `name, description, type (simple/ratio/derived), numerator/denominator or expression, aggregation, time grain(s), allowed dimensions, unit, direction-of-good, owner/department, freshness SLA, expected range, parents (for causal graph)`.
- **Interoperability:** a later importer for dbt/MetricFlow semantic-model YAML (now Apache 2.0, and OSI aims at an interchange format) lets warehouse-mature customers bring their existing definitions.
- **Data-quality checks** in the same registry: freshness, completeness (row counts per period), schema drift, duplicates, unit changes. Surface them as a separate anomaly class so the RCA engine can say "this is a data issue, not a business issue". This also gives the synthetic generator a second fault family to inject.

### Gaps
- The Open Semantic Interchange spec's maturity and format were not researched.
- Cube's licence was not verified from Cube's own repository.
- No source compared small-product adoption of semantic layers. The recommendation above is inference.
