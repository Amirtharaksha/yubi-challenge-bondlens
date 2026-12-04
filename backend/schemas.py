
from typing import Literal, Annotated

from pydantic import BaseModel, Field


class PredictionInterval(BaseModel):

    nominal_coverage: Literal[90, 95, 99]
    lower_bound: float = Field(ge=0)
    upper_bound: float = Field(gt=0)
    interval_width: float = Field(ge=0)
    conformal_threshold: float = Field(ge=0)
    calibration_samples: int = Field(gt=0)
    calibration_period: str


class HistoricalInformation(BaseModel):

    last_trade_date: str
    last_price: float = Field(gt=0)
    days_since_last_trade: int = Field(gt=0)
    price_adjustment: float

    liquidity_group: Literal[
        "recent",
        "moderately_stale",
        "illiquid",
        "highly_stale"
    ]

    trading_days_30d: int = Field(ge=0)
    trading_days_90d: int = Field(ge=0)


class MarketInformation(BaseModel):

    remaining_maturity_years: float | None
    benchmark_yield: float | None
    last_spread: float | None
    treasury_date: str
    treasury_age_days: int = Field(ge=0)


class ComparableInformation(BaseModel):

    peer_count: int = Field(ge=0)
    peer_mean_spread: float | None
    peer_spread_std: float | None
    peer_estimated_yield: float | None


class PerformanceInformation(BaseModel):

    feature_extraction_ms: float = Field(ge=0)
    total_latency_ms: float = Field(ge=0)


class ValuationSuccess(BaseModel):

    status: Literal["success"]

    cusip_id: str
    valuation_date: str
    price_unit: str

    estimated_price: float = Field(gt=0)

    prediction_method: Literal[
        "last_price",
        "residual_xgboost",
        "fallback"
    ]

    prediction_interval: PredictionInterval

    historical_information: HistoricalInformation

    market_information: MarketInformation

    comparable_information: ComparableInformation

    warnings: list[str]

    performance: PerformanceInformation


class ValuationInsufficientData(BaseModel):

    status: Literal["insufficient_data"]

    cusip_id: str
    valuation_date: str

    estimated_price: None
    prediction_interval: None

    reason: str

    latency_ms: float = Field(ge=0)


ValuationResponse = Annotated[
    ValuationSuccess | ValuationInsufficientData,
    Field(discriminator="status")
]


class BondInformation(BaseModel):

    cusip_id: str
    first_observed_date: str
    last_observed_date: str
    observations: int = Field(gt=0)


class BondSearchResponse(BaseModel):

    count: int = Field(ge=0)
    bonds: list[BondInformation]


class ServicePoolInformation(BaseModel):

    pool_size: int = Field(gt=0)
    available_services: int = Field(ge=0)


class HealthResponse(BaseModel):
    
    status: str

    model_loaded: bool

    calibration_loaded: bool

    feature_engine_ready: bool

    execution_mode: str

    dataset_mode: Literal["full", "demo"]

    service_pool: ServicePoolInformation


class ErrorResponse(BaseModel):

    detail: str
