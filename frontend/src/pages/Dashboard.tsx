
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  Calculator,
  ChartNoAxesCombined,
  Database,
  Layers,
  Server,
  ShieldCheck,
  Target,
} from 'lucide-react'

import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { getMetadata } from '../api/client'
import { getAnalytics } from '../api/analytics'
import { measureHealth } from '../api/monitoring'

import {
  formatDate,
  formatNumber,
  formatPrice,
  liquidityLabels,
} from '../utils/formatters'

import MetricCard from '../components/ui/MetricCard'
import ChartPanel from '../components/ui/ChartPanel'
import DetailPanel from '../components/ui/DetailPanel'

import './Valuation.css'
import './Dashboard.css'

const groups = [
  'recent',
  'moderately_stale',
  'illiquid',
  'highly_stale',
] as const

const shortLabels = {
  recent: 'Recent',
  moderately_stale: 'Moderate',
  illiquid: 'Illiquid',
  highly_stale: 'Highly stale',
}

const groupColours = {
  recent: '#059669',
  moderately_stale: '#2563eb',
  illiquid: '#d97706',
  highly_stale: '#dc2626',
}

export default function Dashboard() {
  const metadata = useQuery({
    queryKey: ['metadata'],
    queryFn: getMetadata,
    staleTime: 300000,
  })

  const analytics = useQuery({
    queryKey: ['model-analytics'],
    queryFn: getAnalytics,
    staleTime: Infinity,
    retry: 1,
  })

  const monitoring = useQuery({
    queryKey: ['system-monitoring'],
    queryFn: measureHealth,
    refetchInterval: 15000,
    retry: false,
  })

  const health = monitoring.isError
    ? undefined
    : monitoring.data?.health

  const online =
    health?.status === 'healthy' &&
    health.model_loaded &&
    health.calibration_loaded &&
    health.feature_engine_ready &&
    health.service_pool.pool_size > 0

  const evaluation =
    analytics.data?.evaluation

  const primary95 =
    analytics.data?.primaryIntervals.find(
      (item) => item.nominal_coverage === 95,
    )

  const pricingChart = groups.flatMap((group) => {
    const item = analytics.data?.pricing.find(
      (row) => row.liquidity_group === group,
    )

    return item
      ? [{
          ...item,
          group: shortLabels[group],
        }]
      : []
  })

  const uncertainty = groups.flatMap((group) => {
    const item = analytics.data?.intervals.find(
      (row) =>
        row.liquidity_group === group &&
        row.nominal_coverage === 95,
    )

    return item
      ? [{
          ...item,
          group,
        }]
      : []
  })

  const maximumWidth = Math.max(
    0.01,
    ...uncertainty.map(
      (item) => item.mean_interval_width,
    ),
  )

  const samples =
    metadata.data?.demo_sample_cases ?? []

  const quickSamples = groups.flatMap((group) => {
    const sample = samples.find(
      (item) => item.liquidity_group === group,
    )

    return sample ? [sample] : []
  })

  return (
    <div className="space-y-6">

      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-3 text-xs font-semibold tracking-widest text-blue-600">
            FIXED INCOME INTELLIGENCE
          </div>

          <h1 className="text-3xl font-semibold tracking-tight">
            Overview
          </h1>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Intelligent valuation for illiquid fixed-income
            instruments.
          </p>
        </div>

        <div className="dashboard-environment">
          <Database size={15} />

          {health?.dataset_mode.toUpperCase()
            ?? '—'} environment
        </div>
      </section>

      <section className="dashboard-hero">
        <div className="dashboard-hero-content">

          <div className="dashboard-hero-label">
            <span className="dashboard-hero-dot" />
            BONDLENS VALUATION ENGINE
          </div>

          <h2>
            Price discovery beyond
            <br />
            the last trade.
          </h2>

          <p>
            Historical market intelligence, residual
            machine learning and mathematically
            calibrated prediction intervals for
            non-actively traded bonds.
          </p>

          <div className="dashboard-hero-actions">
            <Link
              to="/valuation"
              className="dashboard-primary"
            >
              <Calculator size={18} />
              Start valuation
              <ArrowRight size={16} />
            </Link>

            <Link
              to="/bonds"
              className="dashboard-secondary"
            >
              Explore instruments
              <ArrowUpRight size={16} />
            </Link>
          </div>

        </div>

        <div className="dashboard-hero-visual">
          <svg
            viewBox="0 0 360 230"
            aria-hidden="true"
          >
            {[35, 75, 115, 155, 195].map((y) => (
              <line
                key={y}
                x1="15"
                x2="345"
                y1={y}
                y2={y}
                stroke="#ffffff"
                opacity=".08"
              />
            ))}

            {[35, 95, 155, 215, 275, 335].map((x) => (
              <line
                key={x}
                x1={x}
                x2={x}
                y1="15"
                y2="215"
                stroke="#ffffff"
                opacity=".08"
              />
            ))}

            {[0, 1, 2].map((index) => {
              const y = 55 + index * 60
              const width = 90 + index * 75

              return (
                <g key={index}>
                  <rect
                    x={180 - width / 2}
                    y={y - 13}
                    width={width}
                    height="26"
                    rx="5"
                    fill="#60a5fa"
                    opacity=".18"
                  />

                  <line
                    x1={180 - width / 2}
                    x2={180 + width / 2}
                    y1={y}
                    y2={y}
                    stroke="#60a5fa"
                    strokeWidth="3"
                  />

                  <circle
                    cx="180"
                    cy={y}
                    r="6"
                    fill="#93c5fd"
                    stroke="#172b49"
                    strokeWidth="2"
                  />
                </g>
              )
            })}
          </svg>

          <div>
            CONCEPTUAL INTERVAL ILLUSTRATION
          </div>
        </div>
      </section>

      {(analytics.isError ||
        metadata.isError ||
        monitoring.isError) && (
        <div className="valuation-warning" role="alert">
          <AlertTriangle size={20} />

          <div>
            <p className="font-semibold">
              Some dashboard information is unavailable
            </p>

            <p className="mt-1 text-sm">
              {monitoring.isError
                ? 'The valuation backend is not responding. '
                : ''}

              {metadata.isError
                ? 'Dataset metadata could not be loaded. '
                : ''}

              {analytics.isError
                ? 'Historical benchmark reports could not be loaded.'
                : ''}
            </p>
          </div>
        </div>
      )}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">

        <MetricCard
          label="Historical valuations"
          value={formatNumber(
            evaluation?.supported_valuations,
          )}
          description="2025 retrospective evaluation"
          icon={Database}
        />

        <MetricCard
          label="Illiquid MAE improvement"
          value={
            evaluation
              ? `${evaluation.illiquid_improvement_percent.toFixed(2)}%`
              : '—'
          }
          description="31+ days stale vs last-price baseline"
          icon={Target}
          tone={
            evaluation &&
            evaluation.illiquid_improvement_percent > 0
              ? 'positive'
              : 'default'
          }
        />

        <MetricCard
          label="Empirical 95% coverage"
          value={
            primary95
              ? `${primary95.empirical_coverage.toFixed(2)}%`
              : '—'
          }
          description="Illiquid and highly stale observations"
          icon={ShieldCheck}
        />

        <MetricCard
          label="Available services"
          value={
            health
              ? `${health.service_pool.available_services} / ${health.service_pool.pool_size}`
              : '—'
          }
          description="Current engine availability"
          icon={Server}
        />

      </section>

      <section className="dashboard-section-heading">
        <div>
          <h2>Historical performance</h2>
          <p>
            Recorded results from the 2025
            retrospective evaluation.
          </p>
        </div>

        <Link
          to="/analytics"
          className="dashboard-text-link"
        >
          Full model analytics
          <ArrowUpRight size={15} />
        </Link>
      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">

        <ChartPanel
          title="Valuation accuracy"
          description="Mean absolute error by liquidity category. Lower is better."
          note="Recent bonds intentionally use the last-price baseline."
        >
          {pricingChart.length > 0 ? (
            <ResponsiveContainer
              width="100%"
              height="100%"
            >
              <BarChart data={pricingChart}>

                <CartesianGrid
                  vertical={false}
                  stroke="var(--border)"
                  strokeDasharray="3 3"
                />

                <XAxis
                  dataKey="group"
                  tick={{
                    fontSize: 11,
                    fill: 'var(--text-secondary)',
                  }}
                  tickLine={false}
                  interval={0}
                />

                <YAxis
                  domain={[0, 'auto']}
                  tick={{
                    fontSize: 11,
                    fill: 'var(--text-secondary)',
                  }}
                  tickFormatter={
                    (value) => `$${value}`
                  }
                />

                <Tooltip
                  contentStyle={{
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 8,
                    color: 'var(--text-primary)',
                  }}
                  formatter={(value) =>
                    formatPrice(Number(value), 4)
                  }
                />

                <Legend />

                <Bar
                  dataKey="baseline_mae"
                  name="Last-price baseline"
                  fill="#94a3b8"
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />

                <Bar
                  dataKey="model_mae"
                  name="Residual XGBoost"
                  fill="#2563eb"
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />

              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="dashboard-empty">
              {analytics.isPending
                ? 'Loading benchmark reports...'
                : 'Benchmark data unavailable'}
            </div>
          )}
        </ChartPanel>

        <section className="panel p-6">

          <h2 className="text-lg font-semibold">
            Liquidity and uncertainty
          </h2>

          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Mean 95% prediction interval width
            by liquidity category.
          </p>

          {uncertainty.length > 0 ? (
            <div className="mt-7 space-y-6">
              {uncertainty.map((item) => (
                <div key={item.group}>

                  <div className="mb-2 flex items-center justify-between gap-3">
                    <span className="text-sm font-medium">
                      {liquidityLabels[item.group]}
                    </span>

                    <strong className="text-sm tabular-nums">
                      {formatPrice(
                        item.mean_interval_width,
                      )}
                    </strong>
                  </div>

                  <div
                    className="dashboard-width-track"
                    role="img"
                    aria-label={`${liquidityLabels[item.group]} mean interval width ${formatPrice(item.mean_interval_width)}`}
                  >
                    <div
                      style={{
                        width:
                          `${item.mean_interval_width / maximumWidth * 100}%`,
                        background:
                          groupColours[item.group],
                      }}
                    />
                  </div>

                  <div className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-[var(--text-secondary)]">
                    <span>
                      {formatNumber(item.records)} observations
                    </span>

                    <span>
                      {item.empirical_coverage.toFixed(2)}%
                      {' '}empirical coverage
                    </span>
                  </div>

                </div>
              ))}
            </div>
          ) : (
            <div className="dashboard-empty">
              {analytics.isPending
                ? 'Loading uncertainty reports...'
                : 'Uncertainty data unavailable'}
            </div>
          )}

          <p className="mt-6 border-t border-[var(--border)] pt-4 text-xs leading-5 text-[var(--text-secondary)]">
            Widths are group-level historical averages
            in USD per $100 face value. Nominal coverage
            is not a guarantee of future coverage.
          </p>

        </section>
      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">

        <section className="panel p-6">

          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">
                Quick-start valuations
              </h2>

              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Explore real historical sample cases.
              </p>
            </div>

            <Layers
              size={22}
              className="text-blue-500"
            />
          </div>

          {quickSamples.length > 0 ? (
            <div className="mt-5 divide-y divide-[var(--border)]">
              {quickSamples.map((sample) => (
                <div
                  key={sample.cusip_id}
                  className="flex flex-wrap items-center justify-between gap-3 py-4"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <strong className="text-sm">
                        {sample.cusip_id}
                      </strong>

                      <span
                        className={`liquidity-badge liquidity-${sample.liquidity_group}`}
                      >
                        {liquidityLabels[sample.liquidity_group]}
                      </span>
                    </div>

                    <p className="mt-2 text-xs text-[var(--text-secondary)]">
                      {formatDate(sample.valuation_date)}
                      {' · '}
                      {sample.days_since_last_trade}
                      {' '}
                      {sample.days_since_last_trade === 1
                        ? 'day'
                        : 'days'}
                      {' since last trade'}
                    </p>
                  </div>

                  <Link
                    to={`/valuation?${new URLSearchParams({
                      cusip: sample.cusip_id,
                      date: sample.valuation_date.slice(0, 10),
                    }).toString()}`}
                    className="dashboard-text-link"
                  >
                    Value bond
                    <ArrowUpRight size={15} />
                  </Link>
                </div>
              ))}
            </div>
          ) : (
            <div className="dashboard-empty">
              No historical sample cases available.
            </div>
          )}

          <Link
            to="/bonds"
            className="valuation-secondary-button mt-4"
          >
            View instrument directory
            <ArrowRight size={15} />
          </Link>

        </section>

        <section className="panel p-6">

          <h2 className="text-lg font-semibold">
            Engine operations
          </h2>

          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Current valuation service readiness.
          </p>

          <div className="dashboard-status-row mt-5">
            <Activity
              size={22}
              style={{
                color: online
                  ? 'var(--positive)'
                  : 'var(--text-secondary)',
              }}
            />

            <div>
              <strong className="text-sm">
                {monitoring.isPending
                  ? 'Connecting to engine'
                  : monitoring.isError
                    ? 'Engine unavailable'
                    : online
                      ? 'All systems operational'
                      : 'System readiness degraded'}
              </strong>

              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Refreshed every 15 seconds
                while active
              </p>
            </div>
          </div>

          <dl className="mt-3 divide-y divide-[var(--border)]">
            {[
              {
                label: 'Supported instruments',
                value: formatNumber(
                  metadata.data?.supported_target_bond_count,
                ),
              },
              {
                label: 'Financial features',
                value: formatNumber(
                  metadata.data?.number_of_features,
                ),
              },
              {
                label: 'Health-check latency',
                value:
                  health && monitoring.data
                    ? `${formatNumber(monitoring.data.latency_ms, 2)} ms`
                    : '—',
              },
              {
                label: 'Execution mode',
                value:
                  health?.execution_mode ===
                  'bounded_concurrency'
                    ? 'Bounded concurrency'
                    : health?.execution_mode ?? '—',
              },
              {
                label: 'Supported valuation dates',
                value: metadata.data
                  ? `${formatDate(metadata.data.supported_start_date)} — ${formatDate(metadata.data.supported_end_date)}`
                  : '—',
              },
            ].map((item) => (
              <div
                key={item.label}
                className="flex flex-wrap justify-between gap-3 py-4 text-sm"
              >
                <dt className="text-[var(--text-secondary)]">
                  {item.label}
                </dt>

                <dd className="font-medium">
                  {item.value}
                </dd>
              </div>
            ))}
          </dl>

          <Link
            to="/system"
            className="valuation-secondary-button mt-4"
          >
            Open system monitoring
            <ArrowRight size={15} />
          </Link>

        </section>

      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">

        <DetailPanel
          title="Valuation methodology"
          description="Model and calibration configuration"
          icon={ChartNoAxesCombined}
          rows={[
            {
              label: 'Model',
              value: metadata.data?.model ?? '—',
            },
            {
              label: 'Prediction target',
              value:
                metadata.data?.prediction_target ?? '—',
            },
            {
              label: 'Training period',
              value:
                metadata.data?.training_period ?? '—',
            },
            {
              label: 'Calibration period',
              value:
                metadata.data?.calibration_period ?? '—',
            },
            {
              label: 'Calibration method',
              value:
                metadata.data?.calibration_method ?? '—',
            },
          ]}
        />

        <section className="panel p-6">

          <h2 className="text-lg font-semibold">
            Understanding uncertainty
          </h2>

          <p className="mt-3 text-sm leading-6 text-[var(--text-secondary)]">
            BondLens provides a point estimate alongside
            90%, 95% and 99% nominal prediction intervals
            calibrated using historical pricing errors.
          </p>

          <div className="mt-5 grid grid-cols-3 gap-3">
            {[90, 95, 99].map((level) => (
              <div
                key={level}
                className="rounded-lg border border-[var(--border)] p-4 text-center"
              >
                <strong className="text-xl">
                  {level}%
                </strong>

                <p className="mt-1 text-xs text-[var(--text-secondary)]">
                  Nominal
                </p>
              </div>
            ))}
          </div>

          <p className="mt-5 text-xs leading-5 text-[var(--text-secondary)]">
            Higher nominal coverage generally requires
            wider intervals. Prediction intervals are not
            individual probability distributions.
          </p>

          <Link
            to="/risk"
            className="valuation-secondary-button mt-5"
          >
            Explore uncertainty
            <ArrowRight size={15} />
          </Link>

        </section>

      </section>

      <div className="dashboard-disclaimer">
        <Database size={17} />

        <p>
          Historical research environment. Model performance
          statistics are retrospective benchmark results,
          while service readiness and health-check latency
          are current operational measurements.
          Valuation estimates are not live market quotations.
        </p>
      </div>

    </div>
  )
}
