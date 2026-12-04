# BondLens

### Fixed Income Valuation & Risk Intelligence

**Yubi Engineering Challenge — Problem Statement 2**

**Illiquid Asset Valuation & Uncertainty Calibration**

---

## 1. Overview

BondLens is a historical fixed-income valuation engine designed to estimate prices of non-actively traded corporate bonds and quantify their uncertainty through liquidity-specific conformal prediction intervals.

Last-traded-price valuation ignores subsequent changes in interest rates and credit conditions. BondLens combines historical trading information, Treasury yield curves, comparable-bond credit spreads and adaptive residual machine learning to estimate prices while explicitly handling insufficient data.

The project includes a FastAPI inference engine, a React financial analytics platform, real historical financial data, quantitative evaluation reports, automated invariant tests and a Docker-based execution environment.

## 2. Quick Start

### Prerequisites

- Git and Docker with the Docker Compose plugin.
- Internet connectivity for initial dependency downloads.
- Available local ports 3000 and 8000 for the web application.

No local Python or Node.js installation, GPU, external API key or full historical dataset is required for the bundled demonstration on the tested x86_64 environment.

### One-Command Demonstration

Execute from the repository root:

```bash
docker compose run --build --rm --no-deps backend python -m scripts.run_demo
```

Expected summary:

```text
Dataset mode: demo
Liquidity groups: 4
Valuations completed: 12
Failed validations: 0
All mathematical invariants: PASSED

DEMONSTRATION COMPLETED SUCCESSFULLY
```

The demonstration computes valuations at three nominal coverage levels across four liquidity groups using the committed dataset and trained model artifacts.

### Launch the Complete Application

```bash
docker compose up --build -d --wait
```

| Service | URL |
|---|---|
| BondLens application | http://localhost:3000 |
| FastAPI interactive documentation | http://localhost:8000/docs |
| API health endpoint | http://localhost:3000/api/health |

Check container status:

```bash
docker compose ps
```

Stop the application:

```bash
docker compose down
```

Model retraining is not required for demonstration or application startup.

## 3. Application Modules

| Module | Description |
|---|---|
| Overview | Historical model performance, liquidity analysis and engine availability |
| Valuation | Price estimation, prediction intervals, market information, comparable statistics and JSON export |
| Bond Explorer | Search, filter and explore supported instruments |
| Risk Analysis | Compare nominal coverage levels and liquidity-aware uncertainty |
| Model Analytics | Pricing accuracy, calibration, uncertainty efficiency and API performance |
| System Health | Service readiness, service-pool availability and observed health-request latency |

The interface includes responsive layouts and light and dark themes.

### Example Use Case

1. Open Bond Explorer and select an instrument, or enter its CUSIP in Valuation.
2. Select a supported historical valuation date and nominal coverage level (90%, 95% or 99%).
3. Request a valuation and inspect the estimated price, prediction interval, trading staleness and comparable-bond information.
4. Review warnings and compare uncertainty levels in Risk Analysis. Export the valuation response as JSON when required.

## 4. System Architecture

```mermaid
flowchart TD
    U[User Browser] --> N[Nginx]
    N --> R[React Analytics Platform]
    R --> B[Historical Benchmark Reports]
    N --> A[FastAPI Gateway]
    A --> S[Bounded Service Pool]
    S --> F[DuckDB Feature Engine]
    D[Corporate Bond Parquet Data] --> F
    T[Treasury Yield Curves] --> F
    F --> P[Adaptive Residual Predictor]
    M[Trained XGBoost Model] --> P
    P --> C[Groupwise Conformal Prediction]
    K[Calibration Artifacts] --> C
    C --> O[Point Estimate and Prediction Interval]
    O --> A
```

The backend uses a bounded pool of independent valuation services. Each service has its own feature engine and model instance, limiting concurrent access to database connections.

The frontend uses a multi-stage Docker build. Nginx serves compiled static assets and proxies API requests to FastAPI through the internal Docker network.

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS, CSS |
| Visualization | Recharts, custom SVG charts |
| Data fetching | TanStack Query, Axios |
| Backend | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data processing | DuckDB, pandas, NumPy, PyArrow |
| Storage | Apache Parquet |
| Machine learning | XGBoost CPU, scikit-learn |
| Uncertainty | Groupwise split conformal prediction |
| Testing | pytest |
| Deployment | Docker, Docker Compose, Nginx |

## 6. Dataset

BondLens uses historical financial observations from Open Source Bond Asset Pricing (OSBAP) and US Treasury constant-maturity yield series retrieved through FRED.

| Parameter | Value |
|---|---:|
| Corporate bond observations | 16,712,551 |
| Distinct corporate bonds | 38,106 |
| Corporate bond history | 2017–2025 |
| Historical feature observations | 11,945,075 |
| Model input features | 37 |
| Demonstration target instruments | 21 |
| Demonstration dataset size | Approximately 5.85 MiB |

Historical observations from 2017–2019 provide initial context for feature construction.

### Demonstration Dataset

```text
data/demo/
├── bonds_merged.parquet
├── valuation_features.parquet
├── treasury_clean.parquet
└── manifest.json
```

Supported valuation dates: **2025-04-01 through 2025-04-04**, inclusive.

The demonstration contains selected real historical observations and derived features, including market context for comparable-bond calculations. No synthetic financial observations are used.

Demo mode restricts the target universe and valuation dates; some instrument/date combinations may lack sufficient historical information. The complete raw and processed datasets are excluded from Git.

Full-data and demo consistency checks covered 22 feature-comparison cases, 814 individual feature comparisons and 66 valuations. The maximum observed valuation difference was zero in those comparisons.

See [DATA_SOURCES.md](DATA_SOURCES.md) for attribution, provenance and transformation details.

## 7. Feature Engineering

The 37 input features include:

- Last observed prices, yields and credit spreads.
- Trading staleness, frequency and volume.
- Rolling historical prices and volatility.
- Remaining maturity, duration and convexity.
- Bond age, industry and issue size.
- Treasury yields, curve slope and benchmark yield movements.
- Comparable-bond counts and credit-spread statistics.

Historical target-bond features use observations strictly before the valuation date. Treasury observations are matched using an as-of join, with a maximum age of seven days, and interpolated within supported maturities.

Comparable bonds are grouped using industry, remaining maturity and historical credit-spread categories. The target instrument is excluded from its own peer statistics. At least five eligible peers are required; unavailable peer statistics are represented as missing features.

Same-day market observations from other instruments are used intentionally for historical end-of-day valuation, not intraday forecasting.

## 8. Valuation Methodology

### 8.1 Adaptive Residual Pricing

Rather than predicting absolute bond prices, the model learns the difference between the observed price and the last observed trade:

$$
r_t=P_t-P_{last}
$$

The adaptive prediction policy is:

$$
\widehat{P}=\begin{cases}
P_{last}, & d\leq7 \\
P_{last}+0.75f_{\theta}(x), & d>7
\end{cases}
$$

Where:

- $P_{last}$ is the last observed price.
- $d$ is the number of calendar days since the last observation.
- $f_{\theta}(x)$ is the XGBoost residual prediction.
- $0.75$ is the adjustment strength selected using 2023 validation observations.

Recent instruments retain the historical-price baseline. Stale instruments receive controlled model-based adjustments. Non-finite or non-positive model prices fall back to a valid historical price. Insufficient historical information triggers explicit abstention.

### 8.2 Liquidity Classification

| Liquidity group | Days since last trade |
|---|---:|
| Recent | 1–7 |
| Moderately stale | 8–30 |
| Illiquid | 31–90 |
| Highly stale | More than 90 |

### 8.3 Groupwise Conformal Prediction

Prediction intervals are calibrated separately for each liquidity category. The nonconformity score is the absolute pricing error:

$$
s_i=|P_i-\widehat{P}_i|
$$

For nominal coverage $1-\alpha$ and $n$ calibration observations, the finite-sample adjusted order-statistic rank is:

$$
k=\lceil(n+1)(1-\alpha)\rceil
$$

Let $q_k$ be the corresponding ordered calibration score. The supported calibration groups have sufficient observations for this rank at all three supported coverage levels.

The prediction interval is:

$$
I_{1-\alpha}(x)=[\max(0,\widehat{P}-q_k),\widehat{P}+q_k]
$$

Supported nominal coverage levels are **90%, 95% and 99%**.

Separate calibration thresholds capture historical differences in uncertainty across liquidity groups. The usual split-conformal coverage argument relies on exchangeability of calibration and future scores. Financial observations exhibit temporal dependence and market shifts, so nominal coverage is not a guaranteed future or instrument-specific probability.

## 9. Experimental Design

| Stage | Period |
|---|---|
| Initial historical feature context | 2017–2019 |
| Model training | 2020–2022 |
| Validation and adjustment selection | 2023 |
| Conformal calibration | 2024 |
| Retrospective evaluation | 2025 |

The initial absolute-price model exhibited systematic underpricing and degraded accuracy for stale instruments in 2025 diagnostics. This motivated residual learning and controlled adjustment strength.

Because earlier 2025 results influenced the model redesign, the final 2025 evaluation is retrospective rather than an untouched independent holdout. The 2024 observations were also examined during development.

## 10. Quantitative Evaluation

Pricing errors and interval widths are expressed in USD per $100 face value. The baseline is the last observed bond price.

### 10.1 Pricing Accuracy

2025 retrospective evaluation:

| Liquidity group | Observations | Baseline MAE | BondLens MAE | Improvement |
|---|---:|---:|---:|---:|
| Recent | 2,054,514 | 0.3407 | 0.3407 | 0.00% |
| Moderately stale | 51,152 | 1.0340 | 0.8970 | 13.25% |
| Illiquid | 10,541 | 1.3857 | 1.2666 | 8.59% |
| Highly stale | 4,257 | 2.2690 | 2.0887 | 7.94% |
| Combined 31+ days stale | 14,798 | 1.6398 | 1.5031 | 8.33% |
| All supported observations | 2,120,464 | 0.3665 | 0.3623 | 1.16% |

For the primary population (31+ days stale), RMSE decreased from 2.8251 to 2.4445 and R² increased from 0.8984 to 0.9239.

Of 2,124,095 evaluation observations, 3,631 were unsupported and excluded from paired pricing metrics (approximately 0.17%).

### 10.2 Uncertainty Calibration

Results for instruments stale for at least 31 days:

| Nominal coverage | Empirical coverage | Mean interval width |
|---|---:|---:|
| 90% | 92.19% | 7.4201 |
| 95% | 95.99% | 10.2154 |
| 99% | 99.30% | 18.6795 |

Across all supported observations, empirical coverage was 95.54% at 95% nominal coverage and 98.95% at 99% nominal coverage. The slight overall undercoverage at the 99% level is retained in the evaluation.

### 10.3 Liquidity and Uncertainty

| Liquidity group | Mean 95% interval width | Empirical 95% coverage |
|---|---:|---:|
| Recent | 2.40 | 95.54% |
| Moderately stale | 5.99 | 95.33% |
| Illiquid | 8.75 | 96.15% |
| Highly stale | 13.86 | 95.61% |

These measurements reflect greater historical valuation uncertainty for less actively traded instruments.

### 10.4 API Performance

Repeated single-bond full-data benchmark at eight concurrent clients:

| Metric | Sequential service | Bounded service pool |
|---|---:|---:|
| Throughput | 1.78 req/s | 2.81 req/s |
| p95 latency | 4,574.91 ms | 2,974.83 ms |

Observed throughput increased by 57.82% and p95 latency decreased by 34.97%.

The benchmark used three warm-up requests and 20 measured requests per concurrency level (1, 2, 4 and 8), repeatedly valuing CUSIP 53117CAT9 for 2025-04-01 at 95% nominal coverage. The sequential and pooled configurations differed in thread allocation; cache effects and execution order were not fully controlled. These measurements do not establish universal throughput or isolate the causal effect of pooling.

### 10.5 Deployment Benchmarks

| Benchmark | Observed result |
|---|---:|
| Cached application startup | 12.13 seconds |
| Clean-clone deployment (partial cache) | 24.24 seconds |
| Uncached combined Docker build | 84.80 seconds |
| Uncached build, startup, health check and demonstration | 101.66 seconds |
| Demonstration execution after uncached build | 1.607 seconds |
| Full local automated tests | 83 passed |
| Portable clean-clone Docker tests | 47 passed |
| Frontend HTTP route checks | 6/6 passed |

The uncached application build and demonstration completed within the three-minute target on the development machine. This timing was measured before the final Dockerfile pinning changes, using the same base-image digests and OpenMP package version subsequently selected for pinning. Previously downloaded base images were available; a completely fresh-machine download benchmark was not performed.

### 10.6 Benchmark Environment

| Parameter | Specification |
|---|---|
| Machine | Lenovo 82H8 |
| Processor | Intel Core i5-1155G7 @ 2.50 GHz |
| Physical cores | 4 |
| Logical processors | 8 |
| System RAM | 15.79 GiB |
| Host operating system | Windows 11 |
| Container environment | Docker Desktop / WSL2 |
| Docker Engine | 29.10.1 |
| Docker Compose | 5.8.1 |
| Docker available CPUs | 8 |
| Docker available memory | Approximately 7.65 GiB |
| Architecture | x86_64 |
| Inference | CPU only |

These specifications describe the development environment as collected during final verification. Peak CPU and memory utilization were not independently measured during benchmarking.

Detailed reports are available in [benchmarks/](benchmarks/), particularly `residual_final_evaluation.json`, `residual_final_pricing.csv`, `residual_final_intervals.csv`, `residual_primary_intervals.csv`, `api_performance_sequential.csv` and `api_performance_pooled.csv`.

## 11. API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Service readiness |
| GET | `/api/metadata` | Model and dataset metadata |
| GET | `/api/bonds` | Search supported instruments |
| POST | `/api/valuation` | Compute price and prediction interval |

### Example Valuation Request

```bash
curl -X POST http://localhost:3000/api/valuation \
  -H "Content-Type: application/json" \
  -d '{"cusip_id":"53117CAT9","valuation_date":"2025-04-01","confidence":95}'
```

PowerShell:

```powershell
Invoke-RestMethod `
    -Uri "http://localhost:3000/api/valuation" `
    -Method Post `
    -ContentType "application/json" `
    -Body '{"cusip_id":"53117CAT9","valuation_date":"2025-04-01","confidence":95}' |
    ConvertTo-Json -Depth 10
```

### Example Response

Selected fields from the verified clean-clone response:

```json
{
  "status": "success",
  "cusip_id": "53117CAT9",
  "valuation_date": "2025-04-01",
  "price_unit": "USD per 100 face value",
  "estimated_price": 91.09029,
  "prediction_method": "residual_xgboost",
  "prediction_interval": {
    "nominal_coverage": 95,
    "lower_bound": 84.162207,
    "upper_bound": 98.018373,
    "interval_width": 13.856165,
    "conformal_threshold": 6.928083,
    "calibration_samples": 4044,
    "calibration_period": "2024"
  },
  "historical_information": {
    "last_price": 92.401604,
    "days_since_last_trade": 812,
    "liquidity_group": "highly_stale"
  },
  "comparable_information": {
    "peer_count": 152
  }
}
```

These values are computed by the valuation engine, not returned from hardcoded example responses. The full response additionally includes historical trading details, market information, warnings and measured engine latency.

### Error Handling

| Condition | Behaviour |
|---|---|
| Invalid request | HTTP 422 |
| Insufficient historical information or unsupported demo request | Explicit insufficient-data response |
| Invalid model prediction | Valid historical-price fallback |
| Service-pool saturation | HTTP 503 |
| Unexpected internal failure | HTTP 500 |

## 12. Automated Testing and Invariants

Run the portable Docker tests:

```bash
docker compose run --build --rm --no-deps backend python -m pytest tests/test_predictor.py tests/test_service_pool.py tests/test_demo_api.py -q
```

Expected result: **47 passed**.

The broader local suite contains 83 tests and requires the full processed dataset for full-data integration tests.

Verification covers:

- Positive, finite successful price estimates.
- Ordered, non-negative prediction interval bounds containing the estimate.
- Nested intervals across supported coverage levels.
- Recent-bond baseline preservation.
- Invalid model prediction fallback and insufficient-data handling.
- Strictly prior target-bond historical features and exclusion from peer statistics.
- Service-pool concurrency, saturation handling and recovery.
- Demo/full-data valuation consistency through separate verification scripts.

The standalone demonstration verifies mathematical invariants across four liquidity groups and three nominal coverage levels. HTTP routing checks do not replace exhaustive browser interaction testing.

## 13. Repository Structure

```text
yubi-challenge/
├── backend/                  # FastAPI application and schemas
├── src/                      # Feature engine, predictors and service pool
├── frontend/
│   ├── public/benchmarks/    # Copies of evaluation reports
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── types/
│   │   └── utils/
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── package-lock.json
├── data/demo/                # Compact real historical dataset
├── models/                   # Trained models and calibration artifacts
├── scripts/                  # Research and demonstration pipeline
├── benchmarks/               # Experimental results
├── tests/                    # Automated verification
├── Dockerfile
├── compose.yaml
├── requirements.txt
├── DATA_SOURCES.md
├── README.md
├── SUBMISSION.md
└── AI_ASSISTANCE.md
```

## 14. Research Pipeline

The committed demonstration reproduces inference without retraining. Full-data research requires separately obtaining the historical corporate bond and Treasury data described in DATA_SOURCES.md and preparing the expected raw inputs:

```text
data/raw/corporate_bonds.parquet
data/raw/treasury_yields.csv
```

The principal research scripts are:

```text
scripts/preprocess_treasury.py
scripts/preprocess_corporate.py
scripts/merge_datasets.py
scripts/build_features.py
scripts/validate_features.py
scripts/build_comparables.py
scripts/train_residual_model.py
scripts/calibrate_residual.py
scripts/evaluate_final.py
scripts/build_demo_dataset.py
scripts/verify_demo_dataset.py
```

The full research workflow requires substantially more storage, computation and time than the bundled demonstration. The default Docker deployment packages inference and portable tests rather than the complete retraining workflow.

The original absolute-price model, diagnostic scripts and experimental reports are retained for transparency. Full retraining from a fresh upstream download was not verified as part of clean-clone testing.

## 15. Engineering Decisions and Reproducibility

### CPU-Only Inference

CPU-only XGBoost avoids unnecessary GPU runtime dependencies and improves deployment portability.

### Compact Real-Data Demonstration

A compact historical dataset reduces setup time and storage requirements while retaining the market context needed for sample inference.

### Bounded Concurrency

The backend uses two independent valuation services, each configured with two DuckDB threads, a 1 GB DuckDB memory limit and two XGBoost threads. Service acquisition has a 30-second timeout; saturation produces an HTTP 503 response rather than allowing unbounded concurrent database access. The acquisition timeout is not an end-to-end latency guarantee.

### Explicit Abstention

Unsupported inputs produce explicit insufficient-data responses instead of fabricated estimates.

### Dependency Management

Python dependencies are version-pinned in `requirements.txt`. Frontend dependencies are resolved through `package-lock.json` and installed using `npm ci`.

The final Docker configuration pins these base images by SHA-256 digest:

| Image | Digest |
|---|---|
| `python:3.11-slim` | `sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34` |
| `node:22-bookworm-slim` | `sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb` |
| `nginx:stable-alpine` | `sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3` |

The Linux OpenMP dependency is pinned to `libgomp1=14.2.0-19`. The tested inference environment uses `xgboost-cpu==3.2.0`.

Model artifacts, calibration thresholds and demonstration datasets are tracked in Git. External package availability, mutable Debian repositories and platform-specific wheels remain reproducibility constraints; builds are not claimed to be bit-for-bit identical across environments.

### Production Frontend

Nginx serves compiled React assets and provides same-origin API proxying. The frontend and backend ports are bound to loopback on the host. This is a local challenge deployment, not an authenticated internet-facing financial service.

## 16. Scalability Limits and Proposed Remediation

The following are architectural projections, not measured results at 10× scale.

| Area | Expected bottleneck | Proposed remediation |
|---|---|---|
| 10× request throughput | Two-service pool saturation and queue latency | Profile resource consumption, batch compatible requests and scale independent worker processes or replicas with bounded admission control |
| 10× historical data volume | Parquet scans, historical windows and comparable-bond aggregation | Partition by date, improve row-group pruning and precompute versioned peer aggregates while preserving target exclusion |
| Larger working sets | Memory pressure and duplicated model/database state | Set resource budgets, profile per-worker memory and tune concurrency against CPU and RAM limits |
| Changing market regimes | Stale calibration scores and degraded coverage | Monitor empirical coverage and introduce temporally separated rolling recalibration with independent prospective evaluation |
| Larger analytics frontend | JavaScript download and parsing overhead | Route-based code splitting and lazy loading of analytics modules |

Any scaling change must preserve historical feature integrity, comparable-bond exclusion, price positivity, interval nesting and insufficient-data behaviour. Additional load tests with diverse instruments and dates are required before setting production capacity targets.

## 17. Limitations and Future Improvements

- The 2025 evaluation is retrospective, not an untouched independent holdout.
- Observed transaction prices are imperfect proxies for unobserved fair value; actual coverage on nontrading dates cannot be directly established from this evaluation.
- Financial observations may violate conformal exchangeability assumptions. Nominal coverage is not guaranteed.
- The dataset lacks complete contractual cash-flow terms and detailed credit ratings; this is a statistical valuation engine rather than a full cash-flow pricing implementation.
- Same-day peer observations restrict the methodology to historical end-of-day valuation. Historical feature chronology alone does not make dates preceding model training or calibration valid prospective forecasts.
- Demo mode restricts instruments and valuation dates; arbitrary external datasets may require schema adaptation and full-data preprocessing.
- Completely fresh-machine download timing and complete upstream retraining remain unverified.
- External package repositories remain mutable despite explicit version and base-image pinning.
- The verified frontend build reports a non-blocking JavaScript chunk-size warning (approximately 917 kB minified, 267 kB gzip).
- A non-blocking Starlette test-client deprecation warning remains in the tested dependency environment.
- Exhaustive browser interaction testing and independent stress testing remain outside the verified scope.

Future extensions include independent prospective validation, rolling recalibration, broader instrument coverage and workload-diverse performance testing.

## 18. Data Attribution

**Corporate bond data:** Open Source Bond Asset Pricing (OSBAP), Alexander Dickerson, Cesare Robotti and Giulio Rossetti. The referenced public dataset advertises a Creative Commons Attribution 4.0 International license.

- https://openbondassetpricing.com/data/
- https://huggingface.co/datasets/OpenBondAssetPricing/CorporateBonds
- https://creativecommons.org/licenses/by/4.0/

**Treasury data:** Board of Governors of the Federal Reserve System (US), Selected Interest Rates (H.15), retrieved through FRED, Federal Reserve Bank of St. Louis.

- https://fred.stlouisfed.org/

See [DATA_SOURCES.md](DATA_SOURCES.md) for references, source revision, upstream hash and transformations. The referenced upstream hash does not verify the exact locally filtered input file. Applicable third-party rights remain relevant. No endorsement by the source authors is implied.

## 19. Submission Documentation

- [SUBMISSION.md](SUBMISSION.md) — Technical submission and engineering rationale.
- [AI_ASSISTANCE.md](AI_ASSISTANCE.md) — AI assistance disclosure, failed approach, diagnostic evidence and corrective engineering decisions.
- [DATA_SOURCES.md](DATA_SOURCES.md) — Dataset attribution and provenance.

## Disclaimer

BondLens is an experimental engineering challenge project. It provides historical statistical valuation estimates and nominal prediction intervals, not live trading prices, executable quotations or investment recommendations.
