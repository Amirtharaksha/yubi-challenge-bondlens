
# Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration

**Project:** BondLens

**Candidate Name:** AMIRTHARAKSHA PA

**Institution & Roll Identifier:** Madras Institute of Technology, Anna University | 2023503059

**GitHub Repository Link:** https://github.com/Amirtharaksha/yubi-challenge-bondlens

**Target Commit Hash:** 0557582 (verified implementation checkpoint; final frozen submission SHA supplied separately to the coordinator).

## 1. Problem Definition

Infrequently traded corporate bonds lack reliable contemporaneous prices. Last-price valuation ignores changing interest rates, credit conditions and trading staleness.

BondLens combines adaptive residual learning with liquidity-aware conformal prediction to produce price estimates and mathematically calibrated prediction intervals.

The research dataset contains 16.71 million corporate bond observations covering 38,106 instruments, supplemented by US Treasury yields.

## 2. Solution Approach with Usecase

1. Select a bond, valuation date and nominal coverage level.
2. Retrieve historical trading information and comparable-bond statistics.
3. Estimate the price using the adaptive residual model.
4. Calculate liquidity-specific prediction intervals.
5. Display valuation, uncertainty, market information and warnings.
6. Export the valuation as JSON.

Recent bonds retain their last observed price to avoid unnecessary adjustments. Stale instruments receive model-based corrections.

## 3. User Interface Design

React and TypeScript provide six modules: Overview, Valuation, Bond Explorer, Risk Analysis, Model Analytics and System Health.

The interface presents historical benchmarks, prediction intervals, liquidity comparisons, comparable statistics and service availability through responsive dashboards.

## 4. System Architecture & Technical Approach

DuckDB and Parquet enable columnar financial data processing. The feature engine constructs 37 financial features using strictly prior target observations, as-of Treasury joins and target-excluded comparable statistics.

XGBoost learns residual price movements:

$$
r_t=P_t-P_{last}
$$

The adaptive pricing policy is:

$$
\widehat P =
\begin{cases}
P_{last}, & d\leq7\\
P_{last}+0.75f_\theta(x), & d>7
\end{cases}
$$

Adjustment strength was selected using 2023 validation observations.

Groupwise conformal prediction uses absolute nonconformity scores:

$$
s_i=|P_i-\widehat P_i|
$$

For nominal coverage $1-\alpha$, the adjusted calibration rank is:

$$
k=\lceil(n+1)(1-\alpha)\rceil
$$

Prediction interval:

$$
[\max(0,\widehat P-q_k),\widehat P+q_k]
$$

FastAPI exposes typed inference endpoints. Docker Compose integrates backend and Nginx frontend containers.

## 5. Invariants, Concurrency & Edge Conditions

The engine enforces:

- Positive, finite estimated prices.
- Ordered, nested prediction intervals.
- Recent-bond baseline preservation.
- Target exclusion from comparable statistics.
- No future historical features.
- Historical-price fallback for invalid predictions.
- Explicit abstention for insufficient information.

Two independent valuation services use bounded queue-based acquisition. Saturation returns HTTP 503 after the configured acquisition timeout.

Verification includes 83 local tests, 47 portable Docker tests and 12 demonstration valuations with zero failed invariant checks.

## 6. Empirical Benchmarks & Performance Metrics

Training: 2020–2022; validation: 2023; calibration: 2024; retrospective evaluation: 2025.

Primary population: 14,798 observations stale for at least 31 days.

| Metric | Last-price baseline | BondLens |
|---|---:|---:|
| MAE | 1.6398 | 1.5031 |
| RMSE | 2.8251 | 2.4445 |
| R² | 0.8984 | 0.9239 |

MAE improved by 8.33%.

| Nominal coverage | Empirical coverage |
|---|---:|
| 90% | 92.19% |
| 95% | 95.99% |
| 99% | 99.30% |

Overall MAE improved by 1.16% across 2,120,464 supported observations.

At eight concurrent clients, throughput increased from 1.78 to 2.81 requests/second and p95 latency decreased by 34.97%.

Environment: Windows 11, Intel i5-1155G7, four cores/eight threads, 15.79 GiB RAM. Docker Desktop: eight logical CPUs, 7.65 GiB available memory, Engine 29.10.1, Compose 5.8.1.

Clean-clone deployment: 24.24 seconds. Uncached build, startup and demonstration: 101.66 seconds with base images available, before final dependency pinning.

## 7. Trade-Off Analysis & Scalability Limits

Residual learning prioritizes stability. CPU-only inference improves portability. Groupwise calibration trades individual adaptability for interpretability.

At 10× throughput, anticipated bottlenecks are service-pool contention and repeated feature extraction. Proposed remedies include cached market-date aggregates, horizontally scaled workers and bounded admission control.

At 10× data volume, historical scans and rolling aggregations may dominate. Date-partitioned Parquet, incremental feature materialization and indexed historical retrieval are proposed.

These scalability improvements remain untested.

The 2025 evaluation influenced redesign and is retrospective. Transaction prices imperfectly represent fair value. Market dependence can violate conformal exchangeability; nominal coverage is not guaranteed. Overall 99% empirical coverage was 98.95%.

Demo mode restricts instruments and dates. Full retraining and fresh-machine download timing remain unverified.

## 8. AI Assistance Audit Log

ChatGPT supported architecture, implementation, debugging, testing and documentation.

The initial AI-assisted absolute-price model increased 2025 illiquid MAE by 53.02%. Diagnostics revealed systematic underpricing and excessive adjustments.

Residual learning, controlled adjustment strength and recalibration corrected this approach, achieving an 8.33% improvement against the baseline on the same retrospective population.

Supporting evidence, corrective reasoning and additional engineering decisions are documented in AI_ASSISTANCE.md.
