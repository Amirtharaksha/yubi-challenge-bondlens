
# Data Sources and Attribution

## 1. Corporate Bond Dataset

Dataset: Open Source Bond Asset Pricing (OSBAP)

Authors:
- Alexander Dickerson
- Cesare Robotti
- Giulio Rossetti

Release: 2026 vintage

License: Creative Commons Attribution 4.0 International
(CC BY 4.0)

Official website:
https://openbondassetpricing.com/data/

Dataset repository:
https://huggingface.co/datasets/OpenBondAssetPricing/CorporateBonds

Reference repository revision:
a287eef0d09d12bd37d9d176fb9e39d6389b6e8a

Reference source file:
daily/daily_panel/stage1_daily_panel_2026.parquet

Reference upstream SHA-256:
1972c1be8c717b1234412175ea90cbfb5e7c1d01375e0956585e5cc4568beb29

License:
https://creativecommons.org/licenses/by/4.0/

### Research Citation

Dickerson, Alexander, Cesare Robotti, and Giulio Rossetti
(2026). The Corporate Bond Factor Replication Crisis.

https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6088966

### Modifications

The corporate bond data used in this project has been
transformed through:

- Historical date filtering.
- Column selection and data preprocessing.
- Treasury yield curve integration.
- Historical trading feature extraction.
- Comparable bond spread aggregation.
- Liquidity group classification.
- Compact demonstration dataset extraction.

The demonstration dataset contains modified and selected
historical observations rather than the complete original
dataset.

The OSBAP-derived dataset components retain the applicable
CC BY 4.0 attribution requirements.

The reference upstream hash identifies the published source
file, not the locally filtered Parquet files.

No endorsement by the original dataset authors is implied.

## 2. Treasury Yield Dataset

Source:
Board of Governors of the Federal Reserve System (US),
Selected Interest Rates (H.15).

Retrieved through:
FRED, Federal Reserve Bank of St. Louis.

Website:
https://fred.stlouisfed.org/

Series:

- DGS3MO
- DGS6MO
- DGS1
- DGS2
- DGS3
- DGS5
- DGS7
- DGS10
- DGS20
- DGS30

Modifications:

- Conversion from percentage yields to decimal yields.
- Date normalization.
- Historical date filtering.
- As-of joining with corporate bond observations.
- Maturity-based benchmark yield interpolation.

## 3. Demonstration Dataset

Location: data/demo/

The demonstration dataset contains real historical financial
observations and derived financial features.

Supported target bonds: 21

Supported valuation dates:
2025-04-01 to 2025-04-04

Approximate dataset size: 5.85 MiB

Files:

- bonds_merged.parquet
- valuation_features.parquet
- treasury_clean.parquet
- manifest.json

No synthetic financial observations are used.

The complete raw and processed datasets are excluded from
the repository to reduce distribution size.

## 4. Model Artifacts

The residual XGBoost model and conformal calibration
parameters were developed by the project author using
historical financial data.

These artifacts are included to support reproducible
inference without requiring model retraining.

## 5. Intended Use

This project is developed for the Yubi Engineering Challenge.

The valuation outputs are experimental estimates.
Prediction intervals represent nominal statistical coverage
and do not guarantee future coverage or investment returns.
