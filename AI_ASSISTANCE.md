
# AI Assistance and Engineering Audit Log

## BondLens — Yubi Engineering Challenge

## 1. AI Usage Disclosure

ChatGPT was used as an AI-assisted engineering tool throughout the development of BondLens.

AI assistance contributed to:

- Problem statement analysis.
- Architecture exploration.
- Financial feature engineering.
- Machine learning implementation.
- Mathematical uncertainty calibration.
- Python and TypeScript code generation.
- Debugging and error analysis.
- Automated test development.
- Docker configuration.
- Frontend design and implementation.
- Technical documentation.

The project author executed the implementations, inspected intermediate outputs, evaluated experimental results and participated in engineering decisions.

AI-generated suggestions were not treated as automatically correct. Implementations were evaluated using real historical financial observations, quantitative benchmarks and automated invariant checks.

## 2. AI-Assisted Approach That Failed

### Initial Recommendation

The initial AI-assisted valuation architecture used XGBoost regression to directly predict absolute corporate bond prices from 37 historical and market features.

The prediction target was:

$$
y_t=P_t
$$

An adaptive prediction policy subsequently preserved the last observed price for recently traded instruments and applied the model to stale instruments.

The approach initially appeared promising because validation results showed improvements for stale bonds.

### Identified Problem

When evaluated on 2025 historical observations, the absolute-price model performed substantially worse than the last-price baseline for instruments with trading staleness of at least 31 days.

| Metric | Last-price baseline | Original model |
|---|---:|---:|
| MAE | 1.639792 | 2.509141 |
| Relative MAE change | Reference | 53.02% increase |
| Mean signed pricing error | 0.456223 | -1.931921 |

Despite apparently acceptable uncertainty coverage, the underlying point estimates exhibited systematic underpricing.

This demonstrated that prediction interval coverage alone was insufficient to establish valuation quality.

## 3. Root-Cause Investigation

The original model was investigated using:

- Liquidity-specific pricing errors.
- Mean signed prediction error.
- Historical price adjustments.
- Feature importance analysis.
- Chronological performance comparisons.

The diagnostic results showed:

1. Systematic underpricing of stale instruments during 2025.
2. Excessive price adjustments relative to the last observed trade.
3. Strong reliance on historical price-related features.
4. Reduced generalization across changing market conditions.

Approximately 94.23% of the original model's feature importance, measured by gain, was concentrated in three historical price features.

The evidence suggested that directly estimating absolute prices created an unnecessarily difficult learning objective and allowed unstable adjustments.

However, feature importance and retrospective diagnostics do not independently establish a definitive causal explanation.

## 4. Corrective Engineering Decision

The absolute-price formulation was replaced with residual learning.

The revised prediction target became:

$$
r_t=P_t-P_{last}
$$

Instead of estimating the entire bond price, the model estimates a correction relative to the last observed trade.

The revised prediction policy is:

$$
\widehat P =
\begin{cases}
P_{last}, & d\leq7\\
P_{last}+\lambda f_\theta(x), & d>7
\end{cases}
$$

Here:

- d represents days since the last observed trade.
- f represents the trained XGBoost residual model.
- Lambda controls the magnitude of the model adjustment.

Adjustment strengths of 0, 0.25, 0.50, 0.75 and 1.00 were evaluated using 2023 validation observations.

The selected adjustment strength was 0.75.

The corrected architecture additionally incorporated:

- Training focused on stale instruments.
- Controlled model complexity.
- Regularization.
- Early stopping.
- Positive and finite price validation.
- Historical-price fallback for invalid predictions.
- Explicit abstention for insufficient information.

The revised model was recalibrated using 2024 observations.

## 5. Quantitative Verification of the Correction

The following comparison uses observations with trading staleness of at least 31 days.

| Period | Last-price MAE | Original model MAE | Residual model MAE |
|---|---:|---:|---:|
| 2023 | 2.963134 | 2.124420 | 2.075007 |
| 2024 | 1.976171 | 2.307051 | 1.717328 |
| 2025 | 1.639792 | 2.509141 | 1.503140 |

The corrected model improved over the last-price baseline across all three reported periods.

For the 2025 retrospective evaluation:

| Metric | Original approach | Corrected approach |
|---|---:|---:|
| MAE | 2.509141 | 1.503140 |
| Mean signed error | -1.931921 | -0.469152 |
| Performance against baseline | 53.02% worse | 8.33% better |

The residual architecture reduced MAE by approximately 40.09% relative to the original absolute-price model.

The corrected model also reduced systematic underpricing.

### Evaluation Integrity

The initial 2025 diagnostic results influenced the decision to redesign the model.

Consequently, the final 2025 evaluation is retrospective and must not be presented as an untouched independent test set.

The adjustment strength was selected using 2023 validation observations rather than directly optimizing the adjustment against 2025 results.

The 2024 observations were used for conformal calibration and also examined during development.

Independent prospective evaluation remains necessary.

## 6. Uncertainty Calibration Verification

The corrected residual model was independently recalibrated using groupwise split conformal prediction.

Calibration uses absolute pricing errors and finite-sample adjusted order statistics.

For 14,798 retrospective observations with trading staleness of at least 31 days:

| Nominal coverage | Empirical coverage |
|---|---:|
| 90% | 92.19% |
| 95% | 95.99% |
| 99% | 99.30% |

The overall 99% empirical coverage across all supported observations was 98.95%, slightly below the nominal target.

This limitation is explicitly retained rather than concealed.

Conformal coverage arguments depend on exchangeability assumptions. Financial observations may exhibit temporal dependence and market-regime changes, so nominal coverage is not guaranteed.

## 7. Additional AI-Assisted Engineering Decisions

### 7.1 Historical Feature Integrity

Risk:

Accidentally including the target bond's valuation-date observation would introduce target leakage.

Mitigation:

- Historical lag features use strictly prior observations.
- Historical rolling windows exclude the valuation date.
- Treasury joins prohibit future observations.
- Comparable-bond calculations exclude the target instrument.

Verification:

Historical feature validation and dynamic feature consistency tests.

Same-day peer observations remain intentional because the application performs historical end-of-day valuation rather than intraday forecasting.

### 7.2 Concurrent Inference

Initial implementation:

A shared valuation service protected by a global lock.

Limitation:

Concurrent requests were serialized.

Correction:

A bounded pool containing two independent valuation services.

Observed results at eight concurrent clients:

| Metric | Sequential | Pooled |
|---|---:|---:|
| Throughput | 1.78 req/s | 2.81 req/s |
| p95 latency | 4,574.91 ms | 2,974.83 ms |

These results reflect a specific development-machine workload. Thread configurations, cache effects and execution order were not fully controlled.

The measured differences cannot be attributed exclusively to the service pool.

### 7.3 Docker Dependency Optimization

Initial implementation:

The standard XGBoost distribution was used during container dependency installation.

Problem:

The Linux build introduced unnecessary GPU-related dependencies despite the application requiring only CPU inference.

Correction:

The Docker dependency configuration was changed to the CPU-only XGBoost distribution.

Verification:

The combined uncached application build, startup and demonstration completed successfully in 101.66 seconds with Docker base images already available.

### 7.4 Demonstration Dataset Optimization

Problem:

Distributing the complete historical research dataset would increase repository size and evaluator setup requirements.

Correction:

A compact demonstration dataset was constructed from selected real historical observations while retaining the market context required for feature extraction.

Verification:

- 22 feature-comparison cases.
- 814 individual feature comparisons.
- 66 valuation comparisons.
- Maximum observed price difference between full and demo evaluations: zero.

The resulting demonstration dataset is approximately 5.85 MiB.

No synthetic financial observations were substituted for the historical market data.

## 8. Supporting Implementation Evidence

### Original Model and Diagnostics

- scripts/train_model.py
- scripts/evaluate_model.py
- scripts/diagnose_model.py
- src/predictor.py
- benchmarks/model_diagnostics.csv
- benchmarks/final_model_comparison.csv

### Corrected Residual Model

- scripts/train_residual_model.py
- scripts/evaluate_residual_model.py
- src/residual_predictor.py
- benchmarks/residual_adjustment_experiment.csv
- benchmarks/residual_model_comparison.csv
- benchmarks/residual_final_comparison.csv

### Uncertainty Calibration and Final Evaluation

- scripts/calibrate_residual.py
- scripts/evaluate_final.py
- models/residual_calibration.json
- benchmarks/residual_final_evaluation.json
- benchmarks/residual_final_pricing.csv
- benchmarks/residual_final_intervals.csv
- benchmarks/residual_primary_intervals.csv

### Engineering and Deployment

- src/service_pool.py
- src/feature_engine.py
- src/valuation_service.py
- scripts/benchmark_api.py
- scripts/build_demo_dataset.py
- scripts/verify_demo_dataset.py
- benchmarks/api_performance_sequential.csv
- benchmarks/api_performance_pooled.csv
- Dockerfile
- frontend/Dockerfile
- compose.yaml
- requirements.txt
- frontend/package-lock.json

### Automated Verification

- tests/test_predictor.py
- tests/test_valuation_service.py
- tests/test_api.py
- tests/test_service_pool.py
- tests/test_demo_api.py

## 9. Final Verification Summary

| Verification | Result |
|---|---|
| Full local automated tests | 83 passed |
| Portable Docker tests | 47 passed |
| Sample valuations | 12 completed |
| Failed demonstration invariant checks | 0 |
| Clean-clone deployment | Passed |
| Frontend HTTP route checks | 6/6 passed |
| Uncached application build and demonstration | 101.66 seconds |

The portable tests do not replace all full-data integration tests, and successful frontend HTTP responses do not establish exhaustive browser interaction coverage.

## 10. Technical Ownership Statement

AI assistance accelerated the development process, including substantial implementation and documentation work.

The project author executed the system, reviewed experimental outputs, identified unsuccessful approaches through testing, participated in corrective decisions and verified the revised implementation.

The original absolute-price model and its benchmark evidence are retained to demonstrate the engineering iteration rather than presenting only successful results.

The final submission acknowledges both the contributions of AI-assisted development and the statistical and engineering limitations of the resulting system.

The project author remains responsible for understanding, verifying and defending the submitted implementation.
