
import { useState } from 'react'

import {
  Activity,
  AlertTriangle,
  ArrowDownUp,
  ChartNoAxesCombined,
  Database,
  Download,
  Gauge,
  LoaderCircle,
  ShieldCheck,
  Target,
} from 'lucide-react'

import { useQuery } from '@tanstack/react-query'

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { getAnalytics } from '../api/analytics'

import {
  formatNumber,
  formatPrice,
} from '../utils/formatters'

import MetricCard from '../components/ui/MetricCard'
import ChartPanel from '../components/ui/ChartPanel'

import './ModelAnalytics.css'

type AnalyticsTab =
  | 'accuracy'
  | 'calibration'
  | 'uncertainty'
  | 'performance'

const tabs: {
  id: AnalyticsTab
  label: string
}[] = [
  {
    id: 'accuracy',
    label: 'Model accuracy',
  },
  {
    id: 'calibration',
    label: 'Calibration',
  },
  {
    id: 'uncertainty',
    label: 'Uncertainty efficiency',
  },
  {
    id: 'performance',
    label: 'API performance',
  },
]

const colours = {
  baseline: '#94a3b8',
  original: '#d97706',
  residual: '#2563eb',
  nominal: '#94a3b8',
  empirical: '#0d9488',
}

const groupLabels: Record<string, string> = {
  overall: 'Overall',
  recent: 'Recent',
  moderately_stale: 'Moderately stale',
  illiquid: 'Illiquid',
  highly_stale: 'Highly stale',
}

const groupOrder = [
  'recent',
  'moderately_stale',
  'illiquid',
  'highly_stale',
]

const tooltipStyle = {
  background: 'var(--surface)',
  border: '1px solid var(--border)',
  borderRadius: '8px',
  color: 'var(--text-primary)',
  fontSize: '12px',
}

const axisStyle = {
  fill: 'var(--text-secondary)',
  fontSize: 11,
}

function signedNumber(
  value: number,
  digits = 4,
) {
  return `${value > 0 ? '+' : ''}${value.toFixed(digits)}`
}

function percent(value: number) {
  return `${value.toFixed(2)}%`
}

function downloadReport(filename: string) {
  const link = document.createElement('a')

  link.href =
    `${import.meta.env.BASE_URL}benchmarks/${filename}`

  link.download = filename

  document.body.appendChild(link)
  link.click()
  link.remove()
}

export default function ModelAnalytics() {
  const [tab, setTab] =
    useState<AnalyticsTab>('accuracy')

  const [coverage, setCoverage] =
    useState<90 | 95 | 99>(95)

  const analytics = useQuery({
    queryKey: ['model-analytics'],
    queryFn: getAnalytics,
    staleTime: Infinity,
    retry: 1,
  })

  if (analytics.isPending) {
    return (
      <section
        className="panel flex min-h-80 flex-col items-center justify-center gap-4"
        role="status"
      >
        <LoaderCircle
          size={30}
          className="animate-spin text-blue-500"
        />

        <p className="text-sm">
          Loading historical benchmark reports...
        </p>
      </section>
    )
  }

  if (analytics.isError || !analytics.data) {
    return (
      <section className="valuation-warning" role="alert">
        <AlertTriangle size={22} />

        <div>
          <h2 className="font-semibold">
            Benchmark reports unavailable
          </h2>

          <p className="mt-2 text-sm">
            {analytics.error?.message ??
              'Unable to load analytics data.'}
          </p>

          <button
            className="valuation-secondary-button mt-4"
            onClick={() => analytics.refetch()}
          >
            Retry
          </button>
        </div>
      </section>
    )
  }

  const data = analytics.data
  const evaluation = data.evaluation

  const primary95 = data.primaryIntervals.find(
    (item) => item.nominal_coverage === 95,
  )

  const pricingChart = groupOrder.flatMap(
    (group) => {
      const item = data.pricing.find(
        (row) => row.liquidity_group === group,
      )

      return item
        ? [{
            ...item,
            group: groupLabels[group],
          }]
        : []
    },
  )

  const developmentChart =
    data.modelComparison.map((item) => ({
      model: item.model,
      mae: item.primary_illiquid_mae,
    }))

  const calibrationChart =
    data.primaryIntervals
      .map((item) => ({
        coverage: `${item.nominal_coverage}%`,
        nominal: item.nominal_coverage,
        empirical: item.empirical_coverage,
      }))
      .sort((a, b) => a.nominal - b.nominal)

  const groupCoverage = [
    'overall',
    ...groupOrder,
  ].flatMap((group) => {
    const item = data.intervals.find(
      (row) =>
        row.liquidity_group === group &&
        row.nominal_coverage === coverage,
    )

    return item
      ? [{
          ...item,
          group: groupLabels[group],
        }]
      : []
  })

  const uncertaintyChart =
    groupOrder.flatMap((group) => {
      const item = data.uncertainty.find(
        (row) =>
          row.liquidity_group === group &&
          row.nominal_coverage === coverage,
      )

      return item
        ? [{
            ...item,
            group: groupLabels[group],
          }]
        : []
    })

  const performanceChart =
    data.sequential.flatMap((sequential) => {
      const pooled = data.pooled.find(
        (row) =>
          row.concurrency === sequential.concurrency,
      )

      return pooled
        ? [{
            concurrency: sequential.concurrency,
            sequentialThroughput:
              sequential.requests_per_second,
            pooledThroughput:
              pooled.requests_per_second,
            sequentialLatency:
              sequential.p95_latency_ms,
            pooledLatency:
              pooled.p95_latency_ms,
            sequential,
            pooled,
          }]
        : []
    }).sort(
      (a, b) => a.concurrency - b.concurrency,
    )

  const sequentialPeak = Math.max(
    ...data.sequential.map(
      (row) => row.requests_per_second,
    ),
  )

  const pooledPeak = Math.max(
    ...data.pooled.map(
      (row) => row.requests_per_second,
    ),
  )

  const peakImprovement =
    sequentialPeak > 0
      ? (
          (pooledPeak - sequentialPeak) /
          sequentialPeak
        ) * 100
      : 0

  const successfulRequests =
    [...data.sequential, ...data.pooled]
      .reduce(
        (total, row) => total + row.successful,
        0,
      )

  const totalRequests =
    [...data.sequential, ...data.pooled]
      .reduce(
        (total, row) => total + row.requests,
        0,
      )

  const overall99 = data.intervals.find(
    (row) =>
      row.liquidity_group === 'overall' &&
      row.nominal_coverage === 99,
  )

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-3 text-xs font-semibold tracking-widest text-blue-600">
            QUANTITATIVE INTELLIGENCE
          </div>

          <h1 className="text-3xl font-semibold tracking-tight">
            Model Analytics
          </h1>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Historical model accuracy, uncertainty
            calibration and engineering performance.
          </p>
        </div>

        <button
          className="valuation-secondary-button"
          onClick={() =>
            downloadReport(
              'residual_final_evaluation.json',
            )
          }
        >
          <Download size={17} />
          Evaluation report
        </button>
      </section>

      <section className="analytics-context">
        <div>
          <span>Evaluation period</span>
          <strong>{evaluation.evaluation_period}</strong>
        </div>

        <div>
          <span>Evaluation methodology</span>
          <strong className="capitalize">
            {evaluation.evaluation_type}
          </strong>
        </div>

        <div>
          <span>Primary evaluation scope</span>
          <strong>31+ days stale</strong>
        </div>

        <div>
          <span>Data source</span>
          <strong>Recorded benchmark artifacts</strong>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Supported valuations"
          value={formatNumber(
            evaluation.supported_valuations,
          )}
          description="Historical evaluation records"
          icon={Database}
        />

        <MetricCard
          label="Illiquid MAE improvement"
          value={percent(
            evaluation.illiquid_improvement_percent,
          )}
          description="31+ days stale vs last-price baseline"
          icon={Target}
          tone="positive"
        />

        <MetricCard
          label="Empirical 95% coverage"
          value={
            primary95
              ? percent(primary95.empirical_coverage)
              : '—'
          }
          description={`${formatNumber(evaluation.illiquid_records)} illiquid and highly stale observations`}
          icon={ShieldCheck}
        />

        <MetricCard
          label="Overall RMSE"
          value={formatNumber(
            evaluation.model_metrics.rmse,
            4,
          )}
          description="USD per $100 face value"
          icon={Gauge}
        />
      </section>

      <nav
        className="analytics-tabs"
        aria-label="Model analytics sections"
      >
        {tabs.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-pressed={tab === item.id}
            className={
              tab === item.id
                ? 'analytics-tab active'
                : 'analytics-tab'
            }
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      {tab === 'accuracy' && (
        <>
          <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <ChartPanel
              title="Accuracy by liquidity"
              description="2025 mean absolute error. Lower is better."
              note="Recent observations intentionally retain the last-price baseline."
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={pricingChart}>
                  <CartesianGrid
                    vertical={false}
                    stroke="var(--border)"
                    strokeDasharray="3 3"
                  />

                  <XAxis
                    dataKey="group"
                    tick={axisStyle}
                    tickLine={false}
                    interval={0}
                  />

                  <YAxis
                    tick={axisStyle}
                    tickLine={false}
                    domain={[0, 'auto']}
                  />

                  <Tooltip
                    contentStyle={tooltipStyle}
                    formatter={(value) =>
                      formatPrice(Number(value), 4)
                    }
                  />

                  <Legend />

                  <Bar
                    dataKey="baseline_mae"
                    name="Last-price baseline"
                    fill={colours.baseline}
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={false}
                  />

                  <Bar
                    dataKey="model_mae"
                    name="Residual XGBoost"
                    fill={colours.residual}
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Model development comparison"
              description="2023 validation MAE for bonds with 31+ days of staleness."
              note="This is the model-development comparison, not the 2025 retrospective evaluation."
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={developmentChart}>
                  <CartesianGrid
                    vertical={false}
                    stroke="var(--border)"
                    strokeDasharray="3 3"
                  />

                  <XAxis
                    dataKey="model"
                    tick={axisStyle}
                    interval={0}
                    tickLine={false}
                  />

                  <YAxis
                    tick={axisStyle}
                    domain={[0, 'auto']}
                  />

                  <Tooltip
                    contentStyle={tooltipStyle}
                    formatter={(value) =>
                      formatPrice(Number(value), 4)
                    }
                  />

                  <Bar
                    dataKey="mae"
                    name="Illiquid MAE"
                    fill={colours.residual}
                    radius={[5, 5, 0, 0]}
                    maxBarSize={65}
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>
          </section>

          <section className="panel overflow-hidden">
            <div className="analytics-panel-heading">
              <h2>Quantitative performance</h2>
              <p>
                Full retrospective evaluation compared
                with the last-price baseline.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Overall baseline</th>
                    <th>Overall model</th>
                    <th>Illiquid baseline</th>
                    <th>Illiquid model</th>
                  </tr>
                </thead>

                <tbody>
                  {([
                    ['mae', 'Mean absolute error'],
                    ['rmse', 'Root mean squared error'],
                    ['r2', 'R²'],
                    ['signed_bias', 'Signed bias'],
                  ] as const).map(([key, label]) => (
                    <tr key={key}>
                      <td className="font-medium">
                        {label}
                      </td>

                      {[
                        evaluation.baseline_metrics[key],
                        evaluation.model_metrics[key],
                        evaluation.illiquid_baseline_metrics[key],
                        evaluation.illiquid_metrics[key],
                      ].map((value, index) => (
                        <td key={index}>
                          {formatNumber(value, 6)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel overflow-hidden">
            <div className="analytics-panel-heading">
              <h2>Liquidity-specific performance</h2>
              <p>
                Error and improvement across historical
                liquidity categories.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Liquidity</th>
                    <th>Records</th>
                    <th>Baseline MAE</th>
                    <th>Model MAE</th>
                    <th>Model RMSE</th>
                    <th>Improvement</th>
                  </tr>
                </thead>

                <tbody>
                  {pricingChart.map((item) => (
                    <tr key={item.liquidity_group}>
                      <td className="font-medium">
                        {item.group}
                      </td>

                      <td>
                        {formatNumber(item.records)}
                      </td>

                      <td>
                        {formatNumber(item.baseline_mae, 4)}
                      </td>

                      <td>
                        {formatNumber(item.model_mae, 4)}
                      </td>

                      <td>
                        {formatNumber(item.model_rmse, 4)}
                      </td>

                      <td
                        style={{
                          color:
                            item.improvement_percent > 0
                              ? 'var(--positive)'
                              : item.improvement_percent < 0
                                ? 'var(--negative)'
                                : 'var(--text-secondary)',
                        }}
                      >
                        {percent(item.improvement_percent)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <MetricCard
              label="Overall MAE improvement"
              value={percent(
                evaluation.overall_improvement_percent,
              )}
              icon={Target}
              description="Across all supported valuations"
            />

            <MetricCard
              label="Unsupported valuations"
              value={formatNumber(
                evaluation.unsupported_valuations,
              )}
              icon={AlertTriangle}
              description={`${percent(evaluation.abstention_rate * 100)} abstention rate`}
            />

            <MetricCard
              label="Invalid predictions"
              value={evaluation.invalid_predictions}
              icon={ShieldCheck}
              description="Recorded in retrospective evaluation"
            />
          </section>

          <section className="panel p-6">
            <h2 className="text-lg font-semibold">
              Model interpretation
            </h2>

            <div className="mt-4 space-y-3 text-sm leading-6 text-[var(--text-secondary)]">
              <p>
                The final residual model predicts changes
                from the last observed price rather than
                predicting an absolute bond price directly.
              </p>

              <p>
                Recent bonds retain the historical price,
                while stale bonds receive a learned price
                adjustment with strength{' '}
                <strong className="text-[var(--text-primary)]">
                  {evaluation.adjustment_strength}
                </strong>.
              </p>

              <p>
                Lower absolute errors do not imply lower
                directional bias. Overall signed bias is{' '}
                {signedNumber(
                  evaluation.model_metrics.signed_bias,
                )}{' '}
                compared with{' '}
                {signedNumber(
                  evaluation.baseline_metrics.signed_bias,
                )}{' '}
                for the baseline.
              </p>
            </div>
          </section>
        </>
      )}

      {tab === 'calibration' && (
        <>
          <ChartPanel
            title="Nominal vs empirical coverage"
            description="2025 retrospective coverage for bonds with 31+ days of staleness."
            note="Empirical coverage measures the percentage of observed trade prices contained in the prediction intervals."
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={calibrationChart}>
                <CartesianGrid
                  vertical={false}
                  stroke="var(--border)"
                  strokeDasharray="3 3"
                />

                <XAxis
                  dataKey="coverage"
                  tick={axisStyle}
                />

                <YAxis
                  domain={[0, 100]}
                  tick={axisStyle}
                  tickFormatter={(value) => `${value}%`}
                />

                <Tooltip
                  contentStyle={tooltipStyle}
                  formatter={(value) =>
                    percent(Number(value))
                  }
                />

                <Legend />

                <Bar
                  dataKey="nominal"
                  name="Nominal coverage"
                  fill={colours.nominal}
                  radius={[4, 4, 0, 0]}
                  maxBarSize={65}
                  isAnimationActive={false}
                />

                <Bar
                  dataKey="empirical"
                  name="Empirical coverage"
                  fill={colours.empirical}
                  radius={[4, 4, 0, 0]}
                  maxBarSize={65}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </ChartPanel>

          <section className="panel overflow-hidden">
            <div className="analytics-panel-heading">
              <h2>Primary calibration statistics</h2>
              <p>
                Combined illiquid and highly stale group.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Nominal coverage</th>
                    <th>Empirical coverage</th>
                    <th>Coverage gap</th>
                    <th>Mean interval width</th>
                  </tr>
                </thead>

                <tbody>
                  {data.primaryIntervals.map((item) => (
                    <tr key={item.nominal_coverage}>
                      <td>
                        {item.nominal_coverage}%
                      </td>

                      <td>
                        {percent(item.empirical_coverage)}
                      </td>

                      <td>
                        {signedNumber(
                          item.empirical_coverage -
                          item.nominal_coverage,
                          3,
                        )} pp
                      </td>

                      <td>
                        {formatPrice(
                          item.mean_interval_width,
                          4,
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel overflow-hidden">
            <div className="analytics-panel-heading flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2>Calibration by liquidity</h2>
                <p>
                  Group-level empirical coverage
                  and interval efficiency.
                </p>
              </div>

              <div className="confidence-selector">
                {([90, 95, 99] as const).map((level) => (
                  <button
                    key={level}
                    aria-pressed={coverage === level}
                    className={
                      coverage === level
                        ? 'confidence-active'
                        : ''
                    }
                    onClick={() => setCoverage(level)}
                  >
                    {level}%
                  </button>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Liquidity</th>
                    <th>Records</th>
                    <th>Empirical coverage</th>
                    <th>Coverage gap</th>
                    <th>Mean width</th>
                    <th>Winkler score</th>
                  </tr>
                </thead>

                <tbody>
                  {groupCoverage.map((item) => (
                    <tr key={item.liquidity_group}>
                      <td>{item.group}</td>

                      <td>
                        {formatNumber(item.records)}
                      </td>

                      <td>
                        {percent(item.empirical_coverage)}
                      </td>

                      <td
                        style={{
                          color:
                            item.coverage_gap < 0
                              ? 'var(--warning)'
                              : 'var(--text-primary)',
                        }}
                      >
                        {signedNumber(
                          item.coverage_gap,
                          3,
                        )} pp
                      </td>

                      <td>
                        {formatPrice(item.mean_interval_width)}
                      </td>

                      <td>
                        {formatNumber(item.winkler_score, 4)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {overall99 &&
            overall99.empirical_coverage < 99 && (
              <div className="valuation-warning">
                <AlertTriangle size={20} />

                <div>
                  <h3 className="font-semibold">
                    Observed undercoverage
                  </h3>

                  <p className="mt-2 text-sm">
                    At 99% nominal coverage, overall
                    empirical coverage was{' '}
                    {percent(overall99.empirical_coverage)}.
                    Historical calibration does not guarantee
                    future coverage under market shifts.
                  </p>
                </div>
              </div>
            )}
        </>
      )}

      {tab === 'uncertainty' && (
        <>
          <section className="panel flex flex-wrap items-center justify-between gap-4 p-5">
            <div>
              <h2 className="font-semibold">
                Uncertainty efficiency comparison
              </h2>

              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Original model vs final residual model.
              </p>
            </div>

            <div className="confidence-selector">
              {([90, 95, 99] as const).map((level) => (
                <button
                  key={level}
                  aria-pressed={coverage === level}
                  className={
                    coverage === level
                      ? 'confidence-active'
                      : ''
                  }
                  onClick={() => setCoverage(level)}
                >
                  {level}%
                </button>
              ))}
            </div>
          </section>

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <ChartPanel
              title="Prediction interval width"
              description={`${coverage}% nominal coverage · USD per $100 face value`}
              note="Narrower intervals are desirable only when appropriate empirical coverage is maintained."
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={uncertaintyChart}>
                  <CartesianGrid
                    vertical={false}
                    stroke="var(--border)"
                    strokeDasharray="3 3"
                  />

                  <XAxis
                    dataKey="group"
                    tick={axisStyle}
                    interval={0}
                  />

                  <YAxis
                    tick={axisStyle}
                    domain={[0, 'auto']}
                  />

                  <Tooltip
                    contentStyle={tooltipStyle}
                    formatter={(value) =>
                      formatPrice(Number(value), 4)
                    }
                  />

                  <Legend />

                  <Bar
                    dataKey="mean_interval_width_original"
                    name="Original model"
                    fill={colours.original}
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={false}
                  />

                  <Bar
                    dataKey="mean_interval_width_residual"
                    name="Residual model"
                    fill={colours.residual}
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Interval score comparison"
              description="Winkler score penalizes interval width and missed observations."
              note="Lower Winkler scores indicate better combined interval sharpness and coverage performance."
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={uncertaintyChart}>
                  <CartesianGrid
                    vertical={false}
                    stroke="var(--border)"
                    strokeDasharray="3 3"
                  />

                  <XAxis
                    dataKey="group"
                    tick={axisStyle}
                    interval={0}
                  />

                  <YAxis
                    tick={axisStyle}
                    domain={[0, 'auto']}
                  />

                  <Tooltip
                    contentStyle={tooltipStyle}
                    formatter={(value) =>
                      formatNumber(Number(value), 4)
                    }
                  />

                  <Legend />

                  <Bar
                    dataKey="winkler_score_original"
                    name="Original model"
                    fill={colours.original}
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={false}
                  />

                  <Bar
                    dataKey="winkler_score_residual"
                    name="Residual model"
                    fill={colours.residual}
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>
          </section>

          <section className="panel overflow-hidden">
            <div className="analytics-panel-heading">
              <h2>Uncertainty improvement details</h2>

              <p>
                Changes in interval width and empirical
                coverage after residual learning.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Liquidity</th>
                    <th>Original width</th>
                    <th>Final width</th>
                    <th>Width reduction</th>
                    <th>Original coverage</th>
                    <th>Final coverage</th>
                  </tr>
                </thead>

                <tbody>
                  {uncertaintyChart.map((item) => (
                    <tr key={item.liquidity_group}>
                      <td className="font-medium">
                        {item.group}
                      </td>

                      <td>
                        {formatPrice(
                          item.mean_interval_width_original,
                        )}
                      </td>

                      <td>
                        {formatPrice(
                          item.mean_interval_width_residual,
                        )}
                      </td>

                      <td>
                        {percent(
                          item.width_reduction_percent,
                        )}
                      </td>

                      <td>
                        {percent(
                          item.empirical_coverage_original,
                        )}
                      </td>

                      <td>
                        {percent(
                          item.empirical_coverage_residual,
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {tab === 'performance' && (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Sequential peak throughput"
              value={`${formatNumber(sequentialPeak, 2)}`}
              description="Requests per second"
              icon={Activity}
            />

            <MetricCard
              label="Pooled peak throughput"
              value={`${formatNumber(pooledPeak, 2)}`}
              description="Requests per second"
              icon={Gauge}
            />

            <MetricCard
              label="Peak throughput improvement"
              value={percent(peakImprovement)}
              description="Observed benchmark difference"
              icon={ArrowDownUp}
              tone="positive"
            />

            <MetricCard
              label="Successful requests"
              value={`${successfulRequests} / ${totalRequests}`}
              description="Combined API benchmark runs"
              icon={ShieldCheck}
            />
          </section>

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <ChartPanel
              title="API throughput"
              description="Completed requests per second across concurrency levels."
            >
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={performanceChart}>
                  <CartesianGrid
                    stroke="var(--border)"
                    strokeDasharray="3 3"
                  />

                  <XAxis
                    dataKey="concurrency"
                    tick={axisStyle}
                  />

                  <YAxis
                    tick={axisStyle}
                    domain={[0, 'auto']}
                  />

                  <Tooltip
                    contentStyle={tooltipStyle}
                    formatter={(value) =>
                      `${Number(value).toFixed(3)} req/s`
                    }
                  />

                  <Legend />

                  <Line
                    type="linear"
                    dataKey="sequentialThroughput"
                    name="Sequential"
                    stroke="#94a3b8"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                    isAnimationActive={false}
                  />

                  <Line
                    type="linear"
                    dataKey="pooledThroughput"
                    name="Pooled"
                    stroke="#2563eb"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Tail latency"
              description="95th-percentile request latency in milliseconds. Lower is better."
            >
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={performanceChart}>
                  <CartesianGrid
                    stroke="var(--border)"
                    strokeDasharray="3 3"
                  />

                  <XAxis
                    dataKey="concurrency"
                    tick={axisStyle}
                  />

                  <YAxis
                    tick={axisStyle}
                    domain={[0, 'auto']}
                  />

                  <Tooltip
                    contentStyle={tooltipStyle}
                    formatter={(value) =>
                      `${Number(value).toFixed(2)} ms`
                    }
                  />

                  <Legend />

                  <Line
                    type="linear"
                    dataKey="sequentialLatency"
                    name="Sequential"
                    stroke="#94a3b8"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                    isAnimationActive={false}
                  />

                  <Line
                    type="linear"
                    dataKey="pooledLatency"
                    name="Pooled"
                    stroke="#2563eb"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </ChartPanel>
          </section>

          <section className="panel overflow-hidden">
            <div className="analytics-panel-heading">
              <h2>API benchmark statistics</h2>

              <p>
                Recorded full-mode service performance.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Concurrency</th>
                    <th>Sequential req/s</th>
                    <th>Pooled req/s</th>
                    <th>Sequential P95</th>
                    <th>Pooled P95</th>
                    <th>Throughput change</th>
                  </tr>
                </thead>

                <tbody>
                  {performanceChart.map((item) => (
                    <tr key={item.concurrency}>
                      <td>{item.concurrency}</td>

                      <td>
                        {formatNumber(
                          item.sequentialThroughput,
                          3,
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          item.pooledThroughput,
                          3,
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          item.sequentialLatency,
                          2,
                        )} ms
                      </td>

                      <td>
                        {formatNumber(
                          item.pooledLatency,
                          2,
                        )} ms
                      </td>

                      <td>
                        {item.sequentialThroughput > 0
                          ? percent(
                              (
                                item.pooledThroughput /
                                item.sequentialThroughput -
                                1
                              ) * 100,
                            )
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel p-6">
            <div className="flex items-center gap-3">
              <ChartNoAxesCombined
                size={22}
                className="text-blue-500"
              />

              <h2 className="text-lg font-semibold">
                Offline batch evaluation
              </h2>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-5 sm:grid-cols-3">
              <div>
                <p className="text-xs text-[var(--text-secondary)]">
                  Batch prediction time
                </p>

                <p className="financial-number mt-2 text-2xl font-semibold">
                  {formatNumber(
                    evaluation.prediction_time_seconds,
                    4,
                  )} s
                </p>
              </div>

              <div>
                <p className="text-xs text-[var(--text-secondary)]">
                  Batch predictions per second
                </p>

                <p className="financial-number mt-2 text-2xl font-semibold">
                  {formatNumber(
                    evaluation.batch_throughput,
                  )}
                </p>
              </div>

              <div>
                <p className="text-xs text-[var(--text-secondary)]">
                  Interval evaluation time
                </p>

                <p className="financial-number mt-2 text-2xl font-semibold">
                  {formatNumber(
                    evaluation.interval_evaluation_time_seconds,
                    3,
                  )} s
                </p>
              </div>
            </div>

            <p className="mt-5 text-xs leading-5 text-[var(--text-secondary)]">
              Batch throughput uses precomputed features
              and includes the recent-bond last-price
              policy. It excludes dynamic feature
              extraction and HTTP overhead and must
              not be interpreted as API throughput.
            </p>
          </section>

          <section className="panel p-5">
            <h2 className="font-semibold">
              Benchmark limitations
            </h2>

            <p className="mt-3 text-sm leading-6 text-[var(--text-secondary)]">
              API results represent recorded runs using
              one repeated historical valuation request,
              with 20 requests per concurrency level.
              Thread allocation and cache conditions may
              differ between implementations. These
              results do not establish production-wide
              throughput or isolate the causal effect
              of service pooling.
            </p>
          </section>
        </>
      )}

      <section className="panel p-5">
        <h2 className="font-semibold">
          Evaluation methodology
        </h2>

        <p className="mt-3 text-sm leading-6 text-[var(--text-secondary)]">
          The 2025 results are retrospective because
          this period was examined during model
          development. Observed transaction prices
          serve as evaluation targets rather than
          directly observed fair values for non-trading
          instruments. Prediction coverage is empirical
          and does not guarantee future coverage.
        </p>

        <p className="mt-3 text-xs text-[var(--text-secondary)]">
          Source: original project benchmark reports.
          These are recorded offline results, not live
          performance measurements of the active
          demonstration environment.
        </p>
      </section>
    </div>
  )
}
