
import { useEffect, useState } from 'react'

import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Circle,
  Clock3,
  Database,
  Gauge,
  LoaderCircle,
  RefreshCw,
  Server,
  ShieldCheck,
  ChartNoAxesCombined,
  XCircle,
} from 'lucide-react'

import { useQuery } from '@tanstack/react-query'

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { measureHealth } from '../api/monitoring'
import { getMetadata } from '../api/client'

import {
  formatNumber,
  formatDate,
} from '../utils/formatters'

import MetricCard from '../components/ui/MetricCard'
import ChartPanel from '../components/ui/ChartPanel'
import DetailPanel from '../components/ui/DetailPanel'

import './SystemHealth.css'

interface LatencySample {
  timestamp: string
  time: string
  latency: number
}

export default function SystemHealth() {
  const [samples, setSamples] =
    useState<LatencySample[]>([])

  const monitoring = useQuery({
    queryKey: ['system-monitoring'],
    queryFn: measureHealth,
    refetchInterval: 15000,
    refetchOnWindowFocus: false,
    retry: false,
  })

  const metadata = useQuery({
    queryKey: ['metadata'],
    queryFn: getMetadata,
    staleTime: 300000,
  })

  const measurement = monitoring.data

  useEffect(() => {
    if (!measurement) return

    const sample: LatencySample = {
      timestamp: measurement.timestamp,

      time: new Date(
        measurement.timestamp,
      ).toLocaleTimeString('en-GB'),

      latency: Number(
        measurement.latency_ms.toFixed(2),
      ),
    }

    setSamples((previous) => {
      if (
        previous.some(
          (item) =>
            item.timestamp === sample.timestamp,
        )
      ) {
        return previous
      }

      return [...previous, sample].slice(-20)
    })
  }, [measurement])

  const health = monitoring.isError
    ? undefined
    : measurement?.health

  const poolSize =
    health?.service_pool.pool_size ?? 0

  const available =
    health?.service_pool.available_services ?? 0

  const occupied =
    Math.max(0, poolSize - available)

  const utilization =
    poolSize > 0
      ? (occupied / poolSize) * 100
      : 0

  const online =
    health?.status === 'healthy' &&
    health.model_loaded &&
    health.calibration_loaded &&
    health.feature_engine_ready &&
    poolSize > 0

  const status = monitoring.isError
    ? 'Offline'
    : monitoring.isPending
      ? 'Connecting'
      : online
        ? 'Operational'
        : 'Degraded'

  const averageLatency =
    samples.length > 0
      ? samples.reduce(
          (total, item) =>
            total + item.latency,
          0,
        ) / samples.length
      : null

  const maximumLatency =
    samples.length > 0
      ? Math.max(
          ...samples.map(
            (item) => item.latency,
          ),
        )
      : null

  const components = [
    {
      name: 'Valuation model',
      description:
        'Trained residual XGBoost model',
      ready: health?.model_loaded,
      icon: ChartNoAxesCombined,
    },
    {
      name: 'Uncertainty calibration',
      description:
        'Group-wise conformal calibration',
      ready: health?.calibration_loaded,
      icon: ShieldCheck,
    },
    {
      name: 'Feature extraction engine',
      description:
        'Historical data and comparable bond features',
      ready: health?.feature_engine_ready,
      icon: Database,
    },
    {
      name: 'Valuation service pool',
      description:
        'Bounded concurrent execution',
      ready: health
        ? poolSize > 0
        : undefined,
      icon: Server,
    },
    {
      name: 'API connectivity',
      description:
        'Browser-to-backend communication',
      ready: monitoring.isError
        ? false
        : health
          ? true
          : undefined,
      icon: Activity,
    },
  ]

  return (
    <div className="space-y-6">

      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-3 text-xs font-semibold tracking-widest text-blue-600">
            ENGINE OPERATIONS
          </div>

          <h1 className="text-3xl font-semibold tracking-tight">
            System Health
          </h1>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Monitor valuation engine readiness,
            service availability and API connectivity.
          </p>
        </div>

        <button
          className="valuation-secondary-button"
          disabled={monitoring.isFetching}
          onClick={() => monitoring.refetch()}
        >
          <RefreshCw
            size={17}
            className={
              monitoring.isFetching
                ? 'animate-spin'
                : ''
            }
          />

          Refresh status
        </button>
      </section>

      <section className="panel p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">

          <div className="flex items-center gap-4">

            <div
              className={`health-status-icon ${
                online ? 'health-ready' : 'health-unavailable'
              }`}
            >
              {monitoring.isPending ? (
                <LoaderCircle
                  size={26}
                  className="animate-spin"
                />
              ) : online ? (
                <ShieldCheck size={28} />
              ) : (
                <AlertTriangle size={28} />
              )}
            </div>

            <div>
              <h2 className="text-lg font-semibold">
                {online
                  ? 'All systems operational'
                  : monitoring.isPending
                    ? 'Connecting to valuation engine'
                    : monitoring.isError
                      ? 'Valuation engine unavailable'
                      : 'System readiness degraded'}
              </h2>

              <p className="mt-2 text-sm text-[var(--text-secondary)]">
                {online
                  ? 'Core valuation components are ready.'
                  : 'Verify backend availability and component readiness.'}
              </p>
            </div>
          </div>

          <span
            className={
              online
                ? 'health-indicator health-ready'
                : 'health-indicator health-unavailable'
            }
            role="status"
          >
            <span className="status-dot" />
            {status}
          </span>
        </div>

        <div className="mt-5 flex flex-wrap justify-between gap-3 border-t border-[var(--border)] pt-4 text-xs text-[var(--text-secondary)]">
          <span>
            Automatic health check every 15 seconds
            while the page is active
          </span>

          <span>
            Last successful check:{' '}
            {measurement
              ? new Date(
                  measurement.timestamp,
                ).toLocaleString('en-GB')
              : '—'}
          </span>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">

        <MetricCard
          label="Available services"
          value={
            health
              ? `${available} / ${poolSize}`
              : '—'
          }
          description="Current service pool availability"
          icon={Server}
        />

        <MetricCard
          label="API response time"
          value={
            health && measurement
              ? `${formatNumber(measurement.latency_ms, 2)} ms`
              : '—'
          }
          description="Latest health-check round trip"
          icon={Gauge}
        />

        <MetricCard
          label="Dataset mode"
          value={
            health?.dataset_mode.toUpperCase()
              ?? '—'
          }
          description="Active historical environment"
          icon={Database}
        />

        <MetricCard
          label="Execution mode"
          value={
            health?.execution_mode ===
            'bounded_concurrency'
              ? 'Pooled'
              : health?.execution_mode ?? '—'
          }
          description="Backend request processing"
          icon={Activity}
        />

      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">

        <div className="panel p-6">
          <h2 className="text-lg font-semibold">
            Component readiness
          </h2>

          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Status reported by the valuation engine.
          </p>

          <div className="mt-5 divide-y divide-[var(--border)]">

            {components.map((component) => (
              <div
                key={component.name}
                className="flex items-center justify-between gap-3 py-4"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="shrink-0 rounded-lg bg-[var(--surface-secondary)] p-3">
                    <component.icon
                      size={19}
                      className="text-blue-500"
                    />
                  </div>

                  <div>
                    <p className="text-sm font-semibold">
                      {component.name}
                    </p>

                    <p className="mt-1 text-xs text-[var(--text-secondary)]">
                      {component.description}
                    </p>
                  </div>
                </div>

                <span
                  className="flex shrink-0 items-center gap-2 text-xs font-medium"
                  style={{
                    color:
                      component.ready === true
                        ? 'var(--positive)'
                        : component.ready === false
                          ? 'var(--negative)'
                          : 'var(--text-secondary)',
                  }}
                >
                  {component.ready === true ? (
                    <CheckCircle2 size={16} />
                  ) : component.ready === false ? (
                    <XCircle size={16} />
                  ) : (
                    <Circle size={16} />
                  )}

                  {component.ready === true
                    ? 'Ready'
                    : component.ready === false
                      ? 'Unavailable'
                      : 'Unknown'}
                </span>
              </div>
            ))}

          </div>
        </div>

        <div className="panel p-6">
          <h2 className="text-lg font-semibold">
            Valuation service pool
          </h2>

          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Current aggregate service availability.
          </p>

          {health ? (
            <>
              <div className="mt-8 grid grid-cols-2 gap-4">

                <div className="rounded-lg border border-[var(--border)] p-5">
                  <p className="text-xs text-[var(--text-secondary)]">
                    Available services
                  </p>

                  <p className="financial-number mt-3 text-3xl font-semibold text-[var(--positive)]">
                    {available}
                  </p>
                </div>

                <div className="rounded-lg border border-[var(--border)] p-5">
                  <p className="text-xs text-[var(--text-secondary)]">
                    Occupied services
                  </p>

                  <p className="financial-number mt-3 text-3xl font-semibold text-[var(--warning)]">
                    {occupied}
                  </p>
                </div>

              </div>

              <div className="mt-7">

                <div className="mb-3 flex justify-between text-sm">
                  <span>Pool occupancy</span>

                  <strong>
                    {utilization.toFixed(0)}%
                  </strong>
                </div>

                <div
                  className="pool-track"
                  role="progressbar"
                  aria-label="Service pool occupancy"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={utilization}
                >
                  <div
                    className="pool-occupied"
                    style={{
                      width: `${utilization}%`,
                    }}
                  />
                </div>

                <div className="mt-3 flex justify-between text-xs text-[var(--text-secondary)]">
                  <span>{available} available</span>
                  <span>{occupied} occupied</span>
                </div>
              </div>

              <p className="mt-6 text-sm leading-6 text-[var(--text-secondary)]">
                {available === 0
                  ? 'All service slots are currently occupied.'
                  : 'The service pool currently has capacity to accept additional valuations.'}
              </p>
            </>
          ) : (
            <div className="flex min-h-56 flex-col items-center justify-center gap-3">
              <Server
                size={30}
                className="text-[var(--text-secondary)]"
              />

              <p className="text-sm text-[var(--text-secondary)]">
                Service pool information unavailable
              </p>
            </div>
          )}

          <p className="mt-5 border-t border-[var(--border)] pt-4 text-xs leading-5 text-[var(--text-secondary)]">
            Pool occupancy is a point-in-time snapshot
            of occupied service slots, not CPU or memory
            utilization.
          </p>
        </div>

      </section>

      <ChartPanel
        title="API response time monitoring"
        description="Successful health-check round trips collected during this monitoring session."
        note="Health-check latency includes browser and HTTP overhead. Failed checks are not included in the latency statistics."
      >
        {samples.length > 0 ? (
          <ResponsiveContainer
            width="100%"
            height="100%"
          >
            <LineChart data={samples}>

              <CartesianGrid
                stroke="var(--border)"
                strokeDasharray="3 3"
              />

              <XAxis
                dataKey="time"
                tick={{
                  fontSize: 11,
                  fill: 'var(--text-secondary)',
                }}
              />

              <YAxis
                domain={[0, 'auto']}
                tick={{
                  fontSize: 11,
                  fill: 'var(--text-secondary)',
                }}
                tickFormatter={
                  (value) => `${value} ms`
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
                  `${Number(value).toFixed(2)} ms`
                }
              />

              <Line
                type="linear"
                dataKey="latency"
                name="Health-check latency"
                stroke="#2563eb"
                strokeWidth={2.5}
                dot={{ r: 4 }}
                activeDot={{ r: 6 }}
                isAnimationActive={false}
              />

            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full flex-col items-center justify-center gap-4">
            <Activity
              size={32}
              className="text-[var(--text-secondary)]"
            />

            <p className="text-sm text-[var(--text-secondary)]">
              No successful health measurements yet
            </p>
          </div>
        )}
      </ChartPanel>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">

        <MetricCard
          label="Mean response time"
          value={
            averageLatency === null
              ? '—'
              : `${formatNumber(averageLatency, 2)} ms`
          }
          description="Successful retained measurements"
          icon={Gauge}
        />

        <MetricCard
          label="Maximum response time"
          value={
            maximumLatency === null
              ? '—'
              : `${formatNumber(maximumLatency, 2)} ms`
          }
          description="Current monitoring sample"
          icon={Clock3}
        />

        <MetricCard
          label="Retained measurements"
          value={`${samples.length} / 20`}
          description="Rolling successful check history"
          icon={Activity}
        />

      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">

        <DetailPanel
          title="Engine configuration"
          description="Valuation model metadata"
          icon={Server}
          rows={[
            {
              label: 'Valuation model',
              value: metadata.data?.model ?? '—',
            },
            {
              label: 'Feature dimensions',
              value:
                metadata.data?.number_of_features
                  ?? '—',
            },
            {
              label: 'Adjustment strength',
              value:
                metadata.data?.adjustment_strength
                  ?? '—',
            },
            {
              label: 'Calibration method',
              value:
                metadata.data?.calibration_method
                  ?? '—',
            },
            {
              label: 'Confidence levels',
              value:
                metadata.data
                  ?.supported_confidence_levels
                  .map((value) => `${value}%`)
                  .join(', ') ?? '—',
            },
          ]}
        />

        <DetailPanel
          title="Data environment"
          description="Historical dataset configuration"
          icon={Database}
          rows={[
            {
              label: 'Dataset mode',
              value:
                metadata.data
                  ?.dataset_mode.toUpperCase()
                  ?? '—',
            },
            {
              label: 'Supported instruments',
              value:
                metadata.data
                  ?.supported_target_bond_count
                  ?? '—',
            },
            {
              label: 'Supported start date',
              value: formatDate(
                metadata.data?.supported_start_date,
              ),
            },
            {
              label: 'Supported end date',
              value: formatDate(
                metadata.data?.supported_end_date,
              ),
            },
            {
              label: 'Market data type',
              value:
                metadata.data?.market_data_type
                  ?? '—',
            },
          ]}
        />

      </section>

      {monitoring.isError && (
        <section
          className="valuation-warning"
          role="alert"
        >
          <AlertTriangle size={22} />

          <div>
            <h2 className="font-semibold">
              Backend connection interrupted
            </h2>

            <p className="mt-2 text-sm">
              Verify that Docker Desktop and the
              valuation backend are running.
              Monitoring will retry automatically
              while the page is active.
            </p>
          </div>
        </section>
      )}

      <p className="text-xs leading-5 text-[var(--text-secondary)]">
        Operational measurements are collected through
        the existing health API. This dashboard does
        not measure server CPU, memory, uptime or
        production-wide availability.
      </p>

    </div>
  )
}
