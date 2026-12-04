
export interface PricingMetrics {
  mae: number
  rmse: number
  r2: number
  signed_bias: number
}

export interface PrimaryInterval {
  nominal_coverage: number
  empirical_coverage: number
  mean_interval_width: number
}

export interface EvaluationReport {
  evaluation_period: string
  evaluation_type: string
  model: string
  adjustment_strength: number
  total_requests: number
  supported_valuations: number
  unsupported_valuations: number
  abstention_rate: number

  baseline_metrics: PricingMetrics
  model_metrics: PricingMetrics

  overall_improvement_percent: number
  illiquid_records: number

  illiquid_metrics: PricingMetrics
  illiquid_baseline_metrics: PricingMetrics

  illiquid_improvement_percent: number
  illiquid_intervals: PrimaryInterval[]

  invalid_predictions: number
  prediction_time_seconds: number
  interval_evaluation_time_seconds: number
  batch_throughput: number
}

export interface ModelComparison {
  model: string
  mae: number
  rmse: number
  r2: number
  signed_bias: number
  primary_illiquid_mae: number
}

export interface GroupPricing {
  liquidity_group: string
  records: number
  baseline_mae: number
  model_mae: number
  model_rmse: number
  signed_bias: number
  improvement_percent: number
}

export interface GroupInterval extends PrimaryInterval {
  liquidity_group: string
  records: number
  coverage_gap: number
  winkler_score: number
}

export interface UncertaintyComparison {
  liquidity_group: string
  records_original: number
  nominal_coverage: number
  empirical_coverage_original: number
  coverage_gap_original: number
  mean_interval_width_original: number
  winkler_score_original: number

  records_residual: number
  empirical_coverage_residual: number
  coverage_gap_residual: number
  mean_interval_width_residual: number
  winkler_score_residual: number
  width_reduction_percent: number
}

export interface ApiBenchmark {
  concurrency: number
  requests: number
  successful: number
  failed: number
  success_rate_percent: number
  mean_latency_ms: number
  p50_latency_ms: number
  p95_latency_ms: number
  max_latency_ms: number
  requests_per_second: number
  total_time_seconds: number
}

export interface AnalyticsData {
  evaluation: EvaluationReport
  modelComparison: ModelComparison[]
  pricing: GroupPricing[]
  intervals: GroupInterval[]
  primaryIntervals: PrimaryInterval[]
  uncertainty: UncertaintyComparison[]
  sequential: ApiBenchmark[]
  pooled: ApiBenchmark[]
}
