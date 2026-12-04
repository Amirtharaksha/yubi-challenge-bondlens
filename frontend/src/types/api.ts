
export interface ServicePool {
  pool_size: number
  available_services: number
}

export interface HealthResponse {
  status: string
  model_loaded: boolean
  calibration_loaded: boolean
  feature_engine_ready: boolean
  execution_mode: string
  dataset_mode: 'full' | 'demo'
  service_pool: ServicePool
}

export interface BondInformation {
  cusip_id: string
  first_observed_date: string
  last_observed_date: string
  observations: number
}

export interface BondSearchResponse {
  count: number
  bonds: BondInformation[]
}

export type ConfidenceLevel = 90 | 95 | 99

export type LiquidityGroup =
  | 'recent'
  | 'moderately_stale'
  | 'illiquid'
  | 'highly_stale'

export interface ValuationRequest {
  cusip_id: string
  valuation_date: string
  confidence: ConfidenceLevel
}

export interface PredictionInterval {
  nominal_coverage: ConfidenceLevel
  lower_bound: number
  upper_bound: number
  interval_width: number
  conformal_threshold: number
  calibration_samples: number
  calibration_period: string
}

export interface HistoricalInformation {
  last_trade_date: string
  last_price: number
  days_since_last_trade: number
  price_adjustment: number
  liquidity_group: LiquidityGroup
  trading_days_30d: number
  trading_days_90d: number
}

export interface MarketInformation {
  remaining_maturity_years: number
  benchmark_yield: number | null
  last_spread: number | null
  treasury_date: string
  treasury_age_days: number
}

export interface ComparableInformation {
  peer_count: number
  peer_mean_spread: number | null
  peer_spread_std: number | null
  peer_estimated_yield: number | null
}

export interface PerformanceInformation {
  feature_extraction_ms: number
  total_latency_ms: number
}

export interface ValuationSuccess {
  status: 'success'
  cusip_id: string
  valuation_date: string
  price_unit: string
  estimated_price: number
  prediction_method: string
  prediction_interval: PredictionInterval
  historical_information: HistoricalInformation
  market_information: MarketInformation
  comparable_information: ComparableInformation
  warnings: string[]
  performance: PerformanceInformation
}

export interface ValuationInsufficientData {
  status: 'insufficient_data'
  cusip_id: string
  valuation_date: string
  estimated_price: null
  prediction_interval: null
  reason: string
  latency_ms: number
}

export type ValuationResponse =
  | ValuationSuccess
  | ValuationInsufficientData

export interface DemoSampleCase {
  cusip_id: string
  valuation_date: string
  liquidity_group: LiquidityGroup
  days_since_last_trade: number
  last_price: number
  peer_count: number
}

export interface MetadataResponse {
  model: string
  prediction_target: string
  adjustment_strength: number
  number_of_features: number
  dataset_mode: 'full' | 'demo'
  supported_start_date: string
  supported_end_date: string
  supported_target_bond_count: number | null
  supported_confidence_levels: ConfidenceLevel[]
  price_unit: string
  calibration_method: string
  calibration_period: string
  training_period: string
  evaluation_type: string
  market_data_type: string
  demo_sample_cases: DemoSampleCase[] | null
}
