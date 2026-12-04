
import type {
  AnalyticsData,
  ApiBenchmark,
  EvaluationReport,
  GroupInterval,
  GroupPricing,
  ModelComparison,
  PrimaryInterval,
  UncertaintyComparison,
} from '../types/analytics'

const basePath = `${import.meta.env.BASE_URL}benchmarks/`

type CsvRow = Record<string, string | number>

async function loadText(filename: string) {
  const response = await fetch(
    `${basePath}${filename}`,
  )

  if (!response.ok) {
    throw new Error(
      `Unable to load benchmark: ${filename}`,
    )
  }

  return response.text()
}

async function loadCsv<T>(
  filename: string,
  textColumns: string[],
  numericColumns: string[],
): Promise<T[]> {
  const text = await loadText(filename)

  const lines = text
    .replace(/^\uFEFF/, '')
    .trim()
    .split(/\r?\n/)

  if (lines.length < 2) {
    throw new Error(
      `Benchmark has no records: ${filename}`,
    )
  }

  const headers = lines[0]
    .split(',')
    .map((value) => value.trim())

  const requiredColumns = [
    ...textColumns,
    ...numericColumns,
  ]

  for (const column of requiredColumns) {
    if (!headers.includes(column)) {
      throw new Error(
        `Missing column ${column} in ${filename}`,
      )
    }
  }

  const records = lines
    .slice(1)
    .filter((line) => line.trim() !== '')
    .map((line) => {
      const values = line.split(',')
      const row: CsvRow = {}

      if (values.length !== headers.length) {
        throw new Error(
          `Invalid CSV record in ${filename}`,
        )
      }

      headers.forEach((header, index) => {
        const raw = values[index].trim()

        if (numericColumns.includes(header)) {
          const number = Number(raw)

          if (
            raw === '' ||
            !Number.isFinite(number)
          ) {
            throw new Error(
              `Invalid numeric value for ${header} in ${filename}`,
            )
          }

          row[header] = number
        } else {
          row[header] = raw
        }
      })

      return row
    })

  return records as unknown as T[]
}

async function loadEvaluation():
  Promise<EvaluationReport> {
  const text = await loadText(
    'residual_final_evaluation.json',
  )

  const data = JSON.parse(
    text.replace(/^\uFEFF/, ''),
  ) as EvaluationReport

  if (
    !Number.isFinite(data.supported_valuations) ||
    !Number.isFinite(data.illiquid_records) ||
    !Number.isFinite(data.model_metrics?.mae) ||
    !Number.isFinite(data.baseline_metrics?.mae) ||
    !Array.isArray(data.illiquid_intervals)
  ) {
    throw new Error(
      'Invalid evaluation summary report.',
    )
  }

  return data
}

const apiColumns = [
  'concurrency',
  'requests',
  'successful',
  'failed',
  'success_rate_percent',
  'mean_latency_ms',
  'p50_latency_ms',
  'p95_latency_ms',
  'max_latency_ms',
  'requests_per_second',
  'total_time_seconds',
]

const intervalColumns = [
  'nominal_coverage',
  'empirical_coverage',
  'mean_interval_width',
]

export async function getAnalytics():
  Promise<AnalyticsData> {
  const [
    evaluation,
    modelComparison,
    pricing,
    intervals,
    primaryIntervals,
    uncertainty,
    sequential,
    pooled,
  ] = await Promise.all([
    loadEvaluation(),

    loadCsv<ModelComparison>(
      'residual_model_comparison.csv',
      ['model'],
      [
        'mae',
        'rmse',
        'r2',
        'signed_bias',
        'primary_illiquid_mae',
      ],
    ),

    loadCsv<GroupPricing>(
      'residual_final_pricing.csv',
      ['liquidity_group'],
      [
        'records',
        'baseline_mae',
        'model_mae',
        'model_rmse',
        'signed_bias',
        'improvement_percent',
      ],
    ),

    loadCsv<GroupInterval>(
      'residual_final_intervals.csv',
      ['liquidity_group'],
      [
        ...intervalColumns,
        'records',
        'coverage_gap',
        'winkler_score',
      ],
    ),

    loadCsv<PrimaryInterval>(
      'residual_primary_intervals.csv',
      [],
      intervalColumns,
    ),

    loadCsv<UncertaintyComparison>(
      'final_uncertainty_comparison.csv',
      ['liquidity_group'],
      [
        'records_original',
        'nominal_coverage',
        'empirical_coverage_original',
        'coverage_gap_original',
        'mean_interval_width_original',
        'winkler_score_original',
        'records_residual',
        'empirical_coverage_residual',
        'coverage_gap_residual',
        'mean_interval_width_residual',
        'winkler_score_residual',
        'width_reduction_percent',
      ],
    ),

    loadCsv<ApiBenchmark>(
      'api_performance_sequential.csv',
      [],
      apiColumns,
    ),

    loadCsv<ApiBenchmark>(
      'api_performance_pooled.csv',
      [],
      apiColumns,
    ),
  ])

  return {
    evaluation,
    modelComparison,
    pricing,
    intervals,
    primaryIntervals,
    uncertainty,
    sequential,
    pooled,
  }
}
