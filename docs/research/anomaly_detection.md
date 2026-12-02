# Free/Open-Source Python Time-Series Anomaly Detection Libraries (as of Dec 2026)

Method note: release versions and dates come from the live PyPI JSON API (`https://pypi.org/pypi/<pkg>/json`), queried 2026-12-01. The GitHub API was blocked in this session, so stars and archive status come from the GitHub web pages for a subset of repos only. Items marked "[background knowledge, not re-verified]" come from the researcher's prior knowledge of the libraries' documentation and should be spot-checked.

## Q1. Comparison of the main options (maturity, maintenance, license, streaming, multivariate, ease, compute)

### Takeaway
For a CPU-only hackathon, the actively maintained core is **PyOD (BSD-2, released Nov 2026)**, **River (BSD-3, Nov 2026, the only true online/streaming option)**, **statsmodels (BSD-3, Aug 2026)**, **scikit-learn (BSD-3, Sep 2026)**, **Darts (Apache-2.0, Oct 2026)** and **Prophet (MIT, Oct 2026)**. Avoid Merlion (archived), Kats (last release 2022), ADTK (last release 2020) and Alibi Detect (Business Source License, which is not open source). Foundation models (Chronos-Bolt/Chronos-2, TimesFM 2.5) are optional zero-shot add-ons, and only their small variants are practical on a free CPU.

### Cited Findings

**Release and license table (PyPI, queried 2026-12-01)**

| Library (PyPI name) | Latest version | Release date | License | Python | Status |
|---|---|---|---|---|---|
| PyOD (`pyod`) | 3.6.9 | 2026-11-22 | BSD-2-Clause | >=3.9 | Active |
| River (`river`) | 0.27.0 | 2026-11-13 | BSD-3-Clause | >=3.11 | Active |
| Darts (`darts`) | 0.48.1 | 2026-10-16 | Apache-2.0 | >=3.11 | Active |
| Prophet (`prophet`) | 1.5.0 | 2026-10-05 | MIT | >=3.10 | Active |
| scikit-learn | 1.9.1 | 2026-09-10 | BSD-3-Clause | >=3.11 | Active |
| statsmodels | 0.15.0 | 2026-08-27 | BSD-3-Clause | >=3.10 | Active |
| tsod (DHI) | 0.3.0 | 2026-02-04 | MIT | >=3.10 | Active, small project |
| STUMPY (matrix profile) | 1.14.1 | 2026-02-08 | BSD-3-Clause | >=3.10 | Active |
| PyThresh (thresholding for PyOD) | 1.1.1 | 2026-06-05 | BSD-2-Clause | >=3.8 | Active |
| tsfresh | 0.21.2 | 2026-05-31 | MIT | >=3.9 | Active |
| Alibi Detect | 0.13.0 | 2025-12-11 | **Business Source License 1.1** | >=3.9 | Maintained, but not OSI open source |
| Orion (`orion-ml`) | 0.7.1 | 2025-03-17 | MIT | **>=3.8,<3.12** | Slow, "Pre-Alpha" |
| uni2ts (Moirai) | 2.0.0 | 2025-11-04 | Apache-2.0 | >=3.10 | Moderate |
| momentfm (MOMENT) | 0.1.4 | 2025-03-19 | MIT | >=3.10 | Slow |
| DeepOD | 0.4.1 | 2023-09-06 | MIT | — | Stale |
| salesforce-merlion | 2.0.4 | 2024-06-20 | BSD-3 | >=3.7 | **Archived Mar 2026** |
| Kats (`kats`) | 0.2.0 | **2022-03-15** | MIT | — | Effectively abandoned |
| ADTK (`adtk`) | 0.6.2 | **2020-04-17** | MPL-2.0 | >=3.5 | Abandoned (no release in 6+ years) |
| chronos-forecasting | 2.3.2 | 2026-09-08 | Apache-2.0 | >=3.10 | Active |
| timesfm | 3.0.2 | 2026-09-09 | Apache-2.0 (code) | >=3.10 | Active, but 3.0 weights are non-commercial |
| granite-tsfm (IBM TinyTimeMixer) | 0.3.12 | 2026-10-29 | Apache-2.0 | >=3.11,<3.14 | Active |
| tirex-ts (NX-AI TiRex) | 1.4.2 | 2026-06-09 | NXAI Community License (custom) | >=3.10 | Active, custom license |
| lag-llama | not on PyPI | — | Apache-2.0 | — | README's last dated news is 27 Jun 2024 |

All rows above come from the [PyPI JSON API](https://pypi.org/pypi/pyod/json) (the same endpoint pattern was used for each package).

**Per-library notes**
- **Merlion**: GitHub says it was "archived by the owner on Mar 11, 2026. It is now read-only." About 4.5k stars, BSD-3-Clause — [GitHub salesforce/Merlion](https://github.com/salesforce/Merlion)
- **Kats**: not archived. About 6.5k stars, 59 open issues, MIT. The README says it is "maintained by community," and the changelog's latest entry is 0.2.0. The README warns that the minimal install (`MINIMAL_KATS=1`) disables many features — [GitHub facebookresearch/Kats](https://github.com/facebookresearch/Kats). The last PyPI release was 2022-03-15 — [PyPI](https://pypi.org/pypi/kats/json)
- **ADTK**: not archived, but no release since April 2020. About 1.2k stars, 45 open issues, MPL-2.0 — [GitHub arundo/adtk](https://github.com/arundo/adtk); [PyPI](https://pypi.org/pypi/adtk/json)
- **Alibi Detect**: describes itself as a "source-available Python library." About 2.6k stars, 131 open issues. Version 0.13.0 is dated 2025-12-11 — [GitHub SeldonIO/alibi-detect](https://github.com/SeldonIO/alibi-detect). PyPI lists the license as "Business Source License 1.1" — [PyPI](https://pypi.org/pypi/alibi-detect/json)
- **Orion (MIT DAI Lab / sintel-dev)**: 13 pipelines (AER, TadGAN, LSTM Dynamic Thresholding, LSTM AE, Dense AE, VAE, AnomalyTransformer, LNN, Matrix Profile, UniTS, TimesFM, GANF, Azure). Its own 12-dataset benchmark counts wins over an ARIMA baseline: AER 12/12, LSTM-DT 9, TimesFM 7, Matrix Profile 5, AnomalyTransformer 2. The status badge reads "Pre-Alpha" and Python 3.8–3.11 are supported. About 1.4k stars — [GitHub sintel-dev/Orion](https://github.com/sintel-dev/Orion)
- **River**: the `anomaly` module has GaussianScorer, HalfSpaceTrees, LODA, LocalOutlierFactor, OneClassSVM, PredictiveAnomalyDetection, QuantileFilter, StandardAbsoluteDeviation and ThresholdFilter; each detector exposes `score_one`. The `drift` module has ADWIN, KSWIN, PageHinkley, DriftRetrainingClassifier, plus binary DDM/EDDM/FHDDM/HDDM. The `time_series` module has HoltWinters and SNARIMAX forecasters — [River API overview](https://riverml.xyz/latest/api/overview/)
- **Chronos**: Chronos-2 (released 20 Oct 2025; 120M, plus a 28M "small" variant) supports "zero-shot ... univariate, multivariate, and covariate-informed forecasting." Chronos-Bolt sizes are tiny 9M, mini 21M, small 48M and base 205M. The code is Apache-2.0 — [GitHub amazon-science/chronos-forecasting](https://github.com/amazon-science/chronos-forecasting). Chronos-Bolt is "up to 250 times faster than original Chronos" and can run on CPU — [HF chronos-bolt-base](https://huggingface.co/autogluon/chronos-bolt-base); [AWS blog](https://aws.amazon.com/tw/blogs/machine-learning/fast-and-accurate-zero-shot-forecasting-with-chronos-bolt-and-autogluon/)
- **Chronos-Bolt CPU latency**: one load-forecasting paper reports a median of 1.3 s on CPU vs 0.007 s on GPU per 24-hour forecast. This is a single domain, so treat it as indicative only — [arXiv 2609.18588](https://arxiv.org/pdf/2609.18588)
- **Chronos/Toto on telemetry**: on OpenTelemetry metrics, both models do well on series with clear cycles and degrade on weakly periodic or spiky series such as CPU usage — [DEV/Parseable benchmark](https://dev.to/team-parseable/chronos-vs-toto-zero-shot-forecasting-benchmark-results-1101)
- **TimesFM**: version 3.0 was released Aug 2026 with native multivariate and covariate support. **Its weights use a non-commercial license**; commercial use goes through BigQuery ML. TimesFM 2.5 (Sep 2025) has 200M parameters, up to 16k context, Apache-2.0 weights, and XReg covariates (Oct 2025). The README does not mention anomaly detection — [GitHub google-research/timesfm](https://github.com/google-research/timesfm)
- **Lag-Llama**: Apache-2.0 and not archived. The latest dated README news is 27 Jun 2024, with 62 open issues — [GitHub lag-llama](https://github.com/time-series-foundation-models/lag-llama)

**Capability matrix** [background knowledge, not re-verified, except where cited above]

| Library | Approach | Streaming / online | Multivariate | Ease (hackathon) | Compute |
|---|---|---|---|---|---|
| PyOD | 40+ batch outlier detectors (IForest, ECOD, COPOD, HBOS, LOF, KNN, AutoEncoder…), unified fit/decision_function API | Batch (refit on windows) | Yes (feature vectors) | Very easy | CPU; ECOD/COPOD/HBOS are sub-second on 10^5 rows |
| River | Online learning: HalfSpaceTrees, online forecasters, drift detectors | **Yes, native, one sample at a time** | Yes (dict features) | Easy | Tiny CPU/RAM |
| statsmodels | STL/MSTL decomposition, ETS, SARIMAX; residual thresholding | Batch (refit periodically) | Mostly univariate | Easy | CPU, light |
| scikit-learn | IsolationForest, LOF, OneClassSVM, EllipticEnvelope | Batch | Yes | Very easy | CPU, light |
| Darts | Forecasting zoo plus `darts.ad` (forecasting-residual anomaly models, scorers, detectors) | Batch | Yes | Medium (heavy deps; torch optional) | CPU fine for statistical models |
| Prophet | Additive trend + seasonality + holidays; uncertainty interval as band | Batch | Univariate (+ regressors) | Very easy | CPU; about a second per series fit, so slow for 1000s of series |
| ADTK | Rule/threshold detectors (LevelShiftAD, SeasonalAD, PersistAD), aggregators | Batch | Partial | Easy, but unmaintained | Light |
| Merlion | AutoML, ensembles, calibration, post-rules | Partial | Yes | Medium | Archived |
| Kats | CUSUM, BOCPD, Prophet-based detectors | Batch | Partial | Hard to install | Unmaintained |
| Alibi Detect | Drift, outlier, adversarial detectors (TF/PyTorch) | Some online drift detectors | Yes | Medium | Excluded by license |
| Orion | Deep pipelines (TadGAN, AER, LSTM-DT) | Batch | Partial | Medium | Slow on CPU; Python <3.12 |
| tsod | Simple detectors (range, diff, rolling std, Hampel, etc.) combined via a pipeline | Batch per window | Univariate | Very easy | Trivial |
| Chronos-Bolt / Chronos-2 / TimesFM 2.5 / Moirai | Zero-shot forecasts; flag observations outside predicted quantiles | Batch inference per window | Chronos-2 / TimesFM 3 / Moirai yes | Medium | CPU feasible only with small models (9–48M) |

### Inferences
- Kats, ADTK and Merlion are the "abandoned" group. Merlion is formally archived, while Kats and ADTK are de facto dead (no PyPI release since 2022 and 2020 respectively). Expect dependency conflicts with Python 3.11+, NumPy 2 and pandas 2/3.
- Python-version pins matter. River, Darts and scikit-learn now need >=3.11, while Orion needs <3.12. Pick Python 3.11 or 3.12 and drop Orion.
- Alibi Detect's BSL license makes it a poor default for a "free/open-source only" constraint.
- Among foundation models, Chronos-Bolt tiny/mini/small (Apache-2.0) is the safest choice for CPU and licensing. TimesFM 3.0 weights cannot be used commercially, but 2.5 can. TiRex has a custom license.

### Gaps
- GitHub stars and last-commit dates for PyOD, River, Darts, statsmodels, Prophet, tsod and Moirai were not retrieved (GitHub API blocked).
- I found no head-to-head CPU latency benchmark across these libraries, and no validated paper on Chronos-Bolt used specifically for anomaly detection (search found none).
- The PyOD 3.x changelog (new features since 2.0) was not verified.

## Q2. Which libraries support online/streaming detection with concept drift?

### Takeaway
River is the only library on the list built for true online learning with explicit drift detectors (ADWIN, KSWIN, PageHinkley). Everything else is batch, which works for near-real-time use if you score each new point against a model refit on a sliding window on a schedule.

### Cited Findings
- River provides online anomaly detectors (HalfSpaceTrees, LODA, online LOF/OneClassSVM, PredictiveAnomalyDetection, GaussianScorer), filters (QuantileFilter, ThresholdFilter), drift detectors (ADWIN, KSWIN, PageHinkley, DriftRetrainingClassifier) and online forecasters (HoltWinters, SNARIMAX) — [River API](https://riverml.xyz/latest/api/overview/)
- Alibi Detect includes online drift detectors but is BSL-licensed — [PyPI](https://pypi.org/pypi/alibi-detect/json); [GitHub](https://github.com/SeldonIO/alibi-detect)
- Merlion advertised streaming-style evaluation but is archived — [GitHub](https://github.com/salesforce/Merlion)

### Inferences
- A practical streaming design: for each metric, run a River `PredictiveAnomalyDetection` or a SNARIMAX/HoltWinters forecaster, or a rolling robust z-score, wrapped in `QuantileFilter`, which adapts its threshold continuously. A `PageHinkley`/`ADWIN` on the residual flags regime shifts, so you can reset baselines instead of alerting forever after a legitimate level change.
- Batch libraries (PyOD, statsmodels STL, Prophet) can serve "near real time" with micro-batches, for example refitting every N minutes on the last K periods and scoring incoming points against the fitted band.

### Gaps
- No benchmark specifically comparing River's online detectors against batch methods on business KPIs was found.

## Q3. Benchmark evidence: do complex methods beat simple ones?

### Takeaway
Two major benchmark critiques find that simple statistical methods are competitive with, or better than, deep learning on univariate anomaly detection. Foundation models look promising mainly for point anomalies.

### Cited Findings
- Wu & Keogh find that popular benchmarks (Yahoo, Numenta, NASA) suffer from four flaws: triviality (solvable with one line of MATLAB), unrealistic anomaly density, mislabeled ground truth and run-to-failure bias. "Much of the apparent progress in recent years may be illusionary." They propose the UCR Anomaly Archive instead — [arXiv 2009.13807](https://arxiv.org/abs/2009.13807v5); [IEEE TKDE](https://ieeexplore.ieee.org/document/9835419)
- TSB-AD (NeurIPS 2024 Datasets & Benchmarks track) covers 1,070 curated series from 40 datasets (TSB-AD-U and TSB-AD-M) and about 40 algorithms (18 statistical, 12 neural, 5 foundation). It recommends **VUS-PR** as the most reliable metric. Its finding: "simpler architectures and statistical methods often yield better performance." Neural nets are promising for multivariate data, and foundation models for point anomalies — [TSB-AD README](https://raw.githubusercontent.com/TheDatumOrg/TSB-AD/main/README.md); [NeurIPS paper](https://proceedings.neurips.cc/paper_files/paper/2024/file/c3f3c690b7a99fba16d0efd35cb83b2c-Paper-Datasets_and_Benchmarks_Track.pdf)
- A 2026 arXiv report claims a matrix-profile method (MMPAD) ranks first on both TSB-AD leaderboards by average VUS-PR. This is the report's own claim and is not verified against the official leaderboard — [arXiv 2604.02445](https://arxiv.org/pdf/2604.02445). Matrix profile is available in STUMPY (BSD-3, v1.14.1, Feb 2026) — [PyPI](https://pypi.org/pypi/stumpy/json)
- Orion's own benchmark: Azure's anomaly service won 0/12 and AnomalyTransformer 2/12 against an ARIMA baseline — [GitHub Orion](https://github.com/sintel-dev/Orion)

### Inferences
- For a hackathon, statistical baselines (STL residual + robust z-score/MAD, IsolationForest/ECOD on window features, matrix profile for shape anomalies) are well justified by the benchmark literature. Deep models add cost without reliable gains.

### Gaps
- The exact current TSB-AD leaderboard top-k could not be extracted (the leaderboard is rendered on the project site).

## Q4. Best practices for reducing false alarms

### Takeaway
Model seasonality explicitly, use robust (median/MAD) baselines, require persistence (k-of-n breaches), alert on aggregates, then group co-occurring anomalies into one incident. Production systems report that a post-detection filter stage removes most alerts.

### Cited Findings
- Static thresholds tuned to business hours miss off-hours anomalies, so use a learned seasonal confidence band. Dynatrace falls back to a simpler model when data shows no seasonality, too many gaps or too many outliers — [Dynatrace seasonal baseline](https://docs.dynatrace.com/docs/dynatrace-intelligence/reference/ai-models/seasonal-baseline)
- Debounce: require N violations within a sliding window (not necessarily consecutive) to reduce false positives. A wider "tolerance" gives a broader band and fewer events — [Dynatrace seasonal baseline](https://docs.dynatrace.com/docs/discover-dynatrace/platform/davis-ai/ai-models/seasonal-baseline)
- Alert on aggregated data rather than on every high-cardinality dimension. Flag a detector whose problem events exceed about 0.1% of its history — [Dynatrace: avoid over-alerting](https://docs.dynatrace.com/docs/dynatrace-intelligence/use-cases/avoid-overalerting)
- A two-phase design (detection, then a rules/policy stage that ranks and filters alerts) — [arXiv 2004.02360](https://arxiv.org/pdf/2004.02360)
- Lumos (LinkedIn's metric-regression library) filters out 90–98% of alerts as false positives depending on the metric, and groups multiple daily alerts together for investigation — [Lumos arXiv 2006.12793](https://arxiv.org/pdf/2006.12793)
- Tighter thresholds (±2σ) raise sensitivity and false positives; looser ones (±3σ) reduce noise but miss subtle issues — [USPTO application](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12699623) (a patent filing, not validated practice)
- PyThresh (BSD-2) supplies data-driven thresholding for PyOD scores instead of a fixed contamination rate — [PyPI](https://pypi.org/pypi/pythresh/json)

### Inferences (practitioner recommendations; synthesis, not a single source)
- **Seasonality**: use STL/MSTL (statsmodels) with daily and weekly periods, or compare against the same hour last week, and score the residual.
- **Robust baselines**: compute z-scores from median and MAD (a Hampel filter, available in tsod) so past anomalies don't inflate the baseline. Exclude flagged points when updating baselines.
- **Persistence and hysteresis**: require k-of-n breaches, and use separate open and close thresholds.
- **Magnitude and business gating**: require a minimum absolute or percentage deviation, so tiny-volume metrics don't fire on noise. Add holiday/event calendars (Prophet supports holidays natively).
- **Correlating cascading anomalies**: bucket anomalies into time windows (e.g., 5–15 min). Group by a metric dependency graph or shared dimensions (region, product), or by correlation of residuals. Emit one incident with the earliest or upstream anomaly as the probable root, and list the rest as symptoms.
- **Change-point vs outlier**: use a drift/change-point detector (River PageHinkley/ADWIN; or the `ruptures` library [not verified here]) to tell a sustained level shift (one alert, then re-baseline) from transient spikes.
- **Feedback loop**: let users mark alerts as useful or noise, and tune per-metric thresholds from that feedback.

### Gaps
- No strong primary source found on topology-based alert correlation for business KPIs specifically; the grouping guidance above is synthesis.

## Q5. Recommended simple-but-robust approach for a 24–48h hackathon

### Takeaway
Build a hybrid of (1) per-metric seasonal-robust residual scoring (STL/MSTL or a rolling seasonal median, plus MAD z-score) and (2) River online detectors for streaming and drift. Optionally add (3) PyOD ECOD/IsolationForest across metrics for multivariate "something is off" signals and (4) Chronos-Bolt-tiny/small as a zero-shot forecast band for the demo. Wrap everything in a persistence filter and time-window incident grouping. All of it runs on a free CPU host.

### Cited Findings
- Simple statistical methods often beat complex ones in curated benchmarks — [TSB-AD](https://raw.githubusercontent.com/TheDatumOrg/TSB-AD/main/README.md); [Wu & Keogh](https://arxiv.org/abs/2009.13807v5)
- River's online detectors, drift detectors and QuantileFilter suit streaming — [River API](https://riverml.xyz/latest/api/overview/)
- Chronos-Bolt tiny is 9M parameters, Apache-2.0 and CPU-capable — [GitHub Chronos](https://github.com/amazon-science/chronos-forecasting); [HF](https://huggingface.co/autogluon/chronos-bolt-tiny)
- PyOD, River, statsmodels and scikit-learn all have permissive licenses and releases from Aug–Nov 2026 — [PyPI](https://pypi.org/pypi/river/json)

### Inferences (suggested stack and plan)
- **Stack**: Python 3.11 or 3.12; `pandas`, `statsmodels` (MSTL), `river`, `pyod` (ECOD/IForest), optionally `stumpy` (shape/discord anomalies) and `chronos-forecasting` with the Bolt tiny/small model. Skip Prophet if there are hundreds of series (per-series fit cost); use it only for a few headline KPIs with holidays.
- **Per-point score**: residual = value − seasonal baseline (MSTL fit refreshed hourly, or a median of the same slot over the last 4 weeks). Score = |residual − median| / (1.4826·MAD). Flag when the score exceeds 3.5 **and** the percentage deviation exceeds a business minimum **and** 3 of the last 5 points breach.
- **Streaming**: per metric, `river.anomaly.QuantileFilter(HalfSpaceTrees or PredictiveAnomalyDetection(SNARIMAX))`, plus `river.drift.PageHinkley` on residuals to detect level shifts and trigger a re-baseline.
- **Multivariate**: every few minutes, build a feature vector of current residual z-scores across related metrics and score it with PyOD ECOD (parameter-free, fast, interpretable per-dimension contributions).
- **Incident grouping**: anomalies within a 10-minute window that share a dimension or are linked in a simple metric DAG become one incident. Rank by severity × business weight, and label the earliest-firing or upstream metric as the "likely cause."
- **Explainability for the demo**: show the baseline band, residual and contributing metrics; an LLM narrative can be layered on top.
- **Avoid**: Kats, ADTK, Merlion (dependency rot or archived), Orion (Python <3.12, heavy deep models), Alibi Detect (BSL), TimesFM 3.0 weights (non-commercial), and large foundation models on CPU.

### Gaps
- No measured throughput figures for this exact stack on a specific free host (e.g., a 512MB–1GB RAM tier). Torch alone (needed for Chronos) is large, so check the host's memory and disk limits before including foundation models.
