
import { useState } from 'react'
import type { FormEvent } from 'react'

import {
  AlertTriangle,
  ArrowDownUp,
  Calculator,
  CalendarDays,
  ChartNoAxesCombined,
  Clock3,
  Database,
  Download,
  Layers,
  LoaderCircle,
  Play,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react'

import {
  useMutation,
  useQuery,
} from '@tanstack/react-query'

import {
  getApiError,
  getMetadata,
  searchBonds,
  valueBond,
} from '../api/client'

import type {
  ConfidenceLevel,
  ValuationResponse,
} from '../types/api'

import {
  formatDate,
  formatMethod,
  formatNumber,
  formatPrice,
  formatSpread,
  formatYield,
  liquidityLabels,
} from '../utils/formatters'

import MetricCard from '../components/ui/MetricCard'
import DetailPanel from '../components/ui/DetailPanel'
import PredictionIntervalChart from '../components/charts/PredictionIntervalChart'

import './Valuation.css'
import { useSearchParams } from 'react-router-dom'

const confidenceLevels: ConfidenceLevel[] = [
  90,
  95,
  99,
]

export default function Valuation() {
  const [searchParams] = useSearchParams()

  const [cusip, setCusip] = useState(
    (searchParams.get('cusip') ?? '')
      .toUpperCase()
      .replace(/[^A-Z0-9]/g, '')
      .slice(0, 9),
  )

  const [date, setDate] = useState(
    searchParams.get('date') ?? '',
  )
  const [confidence, setConfidence] =
    useState<ConfidenceLevel>(95)

  const [result, setResult] =
    useState<ValuationResponse | null>(null)

  const metadata = useQuery({
    queryKey: ['metadata'],
    queryFn: getMetadata,
    staleTime: 300000,
  })

  const bonds = useQuery({
    queryKey: ['valuation-bonds', cusip],
    queryFn: () => searchBonds(cusip, 100),
    staleTime: 60000,
    enabled: /^[A-Z0-9]{0,9}$/.test(cusip),
  })

  const valuation = useMutation({
    mutationFn: valueBond,

    onSuccess: (data) => {
      setResult(data)
    },
  })

  const samples =
    metadata.data?.demo_sample_cases ?? []

  const selectedDate =
    date || metadata.data?.supported_start_date || ''

  const validInput =
    /^[A-Z0-9]{9}$/.test(cusip) &&
    Boolean(selectedDate) &&
    Boolean(metadata.data) &&
    selectedDate >=
      (metadata.data?.supported_start_date ?? '') &&
    selectedDate <=
      (metadata.data?.supported_end_date ?? '')

  function handleSubmit(event: FormEvent) {
    event.preventDefault()

    if (!validInput || valuation.isPending) {
      return
    }

    setResult(null)

    valuation.mutate({
      cusip_id: cusip,
      valuation_date: selectedDate,
      confidence,
    })
  }

  function resetForm() {
    setCusip('')
    setDate('')
    setConfidence(95)
    setResult(null)
    valuation.reset()
  }

  function loadSample(index: string) {
    if (index === '') return

    const sample = samples[Number(index)]

    if (!sample) return

    setCusip(sample.cusip_id)
    setDate(sample.valuation_date.slice(0, 10))
    setResult(null)
    valuation.reset()
  }

  function exportResult() {
    if (result?.status !== 'success') return

    const blob = new Blob(
      [JSON.stringify(result, null, 2)],
      { type: 'application/json' },
    )

    const url = URL.createObjectURL(blob)

    const link = document.createElement('a')

    link.href = url
    link.download =
      `bondlens-${result.cusip_id}-${result.valuation_date}.json`

    document.body.appendChild(link)
    link.click()
    link.remove()

    window.setTimeout(
      () => URL.revokeObjectURL(url),
      1000,
    )
  }

  const success =
    result?.status === 'success' ? result : null

  const priceChangePercent = success
    ? (
        success.historical_information.price_adjustment /
        success.historical_information.last_price
      ) * 100
    : 0

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-3 text-xs font-semibold tracking-widest text-blue-600">
            FIXED INCOME WORKSPACE
          </div>

          <h1 className="text-3xl font-semibold tracking-tight">
            Bond valuation
          </h1>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Historical price estimation with calibrated
            prediction uncertainty.
          </p>
        </div>

        <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 text-xs font-medium">
          Historical EOD ·{' '}
          {metadata.data?.dataset_mode.toUpperCase() ??
            'Loading'}
        </div>
      </section>

      {metadata.isError && (
        <div role="alert" className="valuation-warning">
          <AlertTriangle size={19} />
          <span>
            {getApiError(metadata.error)}
          </span>
        </div>
      )}

      <section className="panel p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Calculator
              size={22}
              className="text-blue-500"
            />

            <div>
              <h2 className="font-semibold">
                Valuation parameters
              </h2>

              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Configure the target instrument and
                valuation conditions.
              </p>
            </div>
          </div>

          <button
            type="button"
            className="valuation-secondary-button"
            onClick={resetForm}
            disabled={valuation.isPending}
          >
            <RotateCcw size={15} />
            Reset
          </button>
        </div>

        {samples.length > 0 && (
          <div className="mt-6 rounded-lg border border-[var(--border)] bg-[var(--surface-secondary)] p-4">
            <label
              htmlFor="sample"
              className="valuation-label"
            >
              Quick-start historical sample
            </label>

            <select
              id="sample"
              className="valuation-input mt-2"
              defaultValue=""
              disabled={valuation.isPending}
              onChange={(event) => {
                loadSample(event.target.value)
                event.target.value = ''
              }}
            >
              <option value="">
                Select a demonstration bond
              </option>

              {samples.map((sample, index) => (
                <option
                  key={`${sample.cusip_id}-${index}`}
                  value={index}
                >
                  {sample.cusip_id} ·{' '}
                  {liquidityLabels[sample.liquidity_group]}
                  {' · '}
                  {sample.days_since_last_trade} days
                  {' · '}
                  {formatDate(sample.valuation_date)}
                </option>
              ))}
            </select>

            <p className="mt-2 text-xs text-[var(--text-secondary)]">
              Select a verified historical sample or
              enter your own supported bond identifier.
            </p>
          </div>
        )}

        <form
          onSubmit={handleSubmit}
          className="mt-6 space-y-5"
        >
          <fieldset
            disabled={valuation.isPending}
            className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-3"
          >
            <div>
              <label
                htmlFor="cusip"
                className="valuation-label"
              >
                Bond identifier (CUSIP)
              </label>

              <input
                id="cusip"
                list="supported-bonds"
                className="valuation-input"
                value={cusip}
                maxLength={9}
                required
                autoComplete="off"
                placeholder="Enter or select CUSIP"
                onChange={(event) =>
                  setCusip(
                    event.target.value
                      .toUpperCase()
                      .replace(/[^A-Z0-9]/g, ''),
                  )
                }
              />

              <datalist id="supported-bonds">
                {bonds.data?.bonds.map((bond) => (
                  <option
                    key={bond.cusip_id}
                    value={bond.cusip_id}
                  />
                ))}
              </datalist>

              <p className="mt-2 text-xs text-[var(--text-secondary)]">
                {bonds.isError
                  ? 'Bond lookup unavailable'
                  : bonds.isFetching
                    ? 'Searching instruments...'
                    : `${bonds.data?.count ?? 0} matching instruments`}
              </p>
            </div>

            <div>
              <label
                htmlFor="valuation-date"
                className="valuation-label"
              >
                Valuation date
              </label>

              <input
                id="valuation-date"
                type="date"
                className="valuation-input"
                value={selectedDate}
                min={metadata.data?.supported_start_date}
                max={metadata.data?.supported_end_date}
                required
                onChange={(event) =>
                  setDate(event.target.value)
                }
              />

              <p className="mt-2 text-xs text-[var(--text-secondary)]">
                {formatDate(
                  metadata.data?.supported_start_date,
                )}
                {' — '}
                {formatDate(
                  metadata.data?.supported_end_date,
                )}
              </p>
            </div>

            <div>
              <label className="valuation-label">
                Nominal confidence
              </label>

              <div
                role="group"
                aria-label="Nominal confidence"
                className="confidence-selector"
              >
                {confidenceLevels.map((level) => (
                  <button
                    key={level}
                    type="button"
                    aria-pressed={confidence === level}
                    className={
                      confidence === level
                        ? 'confidence-active'
                        : ''
                    }
                    onClick={() => setConfidence(level)}
                  >
                    {level}%
                  </button>
                ))}
              </div>

              <p className="mt-2 text-xs text-[var(--text-secondary)]">
                Higher coverage produces wider intervals.
              </p>
            </div>
          </fieldset>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-5">
            <p className="text-xs text-[var(--text-secondary)]">
              Prices are expressed in USD per $100
              face value.
            </p>

            <button
              type="submit"
              className="primary-action"
              disabled={
                !validInput || valuation.isPending
              }
            >
              {valuation.isPending ? (
                <LoaderCircle
                  size={17}
                  className="animate-spin"
                />
              ) : (
                <Play size={17} />
              )}

              {valuation.isPending
                ? 'Calculating valuation...'
                : 'Run valuation'}
            </button>
          </div>
        </form>
      </section>

      {valuation.isError && (
        <div role="alert" className="valuation-warning">
          <AlertTriangle size={20} />

          <div>
            <p className="font-semibold">
              Valuation request failed
            </p>

            <p className="mt-1 text-sm">
              {getApiError(valuation.error)}
            </p>
          </div>
        </div>
      )}

      {result?.status === 'insufficient_data' && (
        <div role="alert" className="valuation-warning">
          <AlertTriangle size={22} />

          <div>
            <p className="font-semibold">
              Insufficient historical data
            </p>

            <p className="mt-2 text-sm">
              {result.reason}
            </p>

            <p className="mt-2 text-xs">
              The engine has abstained from producing
              an unreliable valuation.
            </p>
          </div>
        </div>
      )}

      {valuation.isPending && (
        <section
          className="panel flex min-h-64 flex-col items-center justify-center p-6 text-center"
          role="status"
        >
          <LoaderCircle
            size={32}
            className="animate-spin text-blue-500"
          />

          <h2 className="mt-4 font-semibold">
            Computing bond valuation
          </h2>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Extracting historical features and evaluating
            calibrated uncertainty.
          </p>
        </section>
      )}

      {!result &&
        !valuation.isPending &&
        !valuation.isError && (
          <section className="panel flex min-h-64 flex-col items-center justify-center p-8 text-center">
            <div className="rounded-xl bg-[var(--surface-secondary)] p-5">
              <ChartNoAxesCombined
                size={34}
                className="text-blue-500"
              />
            </div>

            <h2 className="mt-5 text-lg font-semibold">
              Ready for valuation
            </h2>

            <p className="mt-2 max-w-md text-sm leading-6 text-[var(--text-secondary)]">
              Choose an instrument and valuation date
              to generate a price estimate, prediction
              interval and market analysis.
            </p>
          </section>
        )}

      {success && (
        <>
          <section className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-xl font-semibold">
                  {success.cusip_id}
                </h2>

                <span
                  className={`liquidity-badge liquidity-${success.historical_information.liquidity_group}`}
                >
                  {
                    liquidityLabels[
                      success.historical_information
                        .liquidity_group
                    ]
                  }
                </span>
              </div>

              <p className="mt-2 text-sm text-[var(--text-secondary)]">
                Valuation as of{' '}
                {formatDate(success.valuation_date)}
                {' · '}
                {formatMethod(success.prediction_method)}
              </p>
            </div>

            <button
              type="button"
              className="valuation-secondary-button"
              onClick={exportResult}
            >
              <Download size={17} />
              Export JSON
            </button>
          </section>

          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Estimated price"
              value={formatPrice(success.estimated_price)}
              description="USD per $100 face value"
              icon={ChartNoAxesCombined}
            />

            <MetricCard
              label="Price adjustment"
              value={
                (priceChangePercent > 0 ? '+' : '') +
                formatPrice(
                  success.historical_information
                    .price_adjustment,
                )
              }
              description={
                `${priceChangePercent.toFixed(2)}% vs last trade`
              }
              icon={ArrowDownUp}
              tone={
                priceChangePercent < 0
                  ? 'negative'
                  : priceChangePercent > 0
                    ? 'positive'
                    : 'default'
              }
            />

            <MetricCard
              label="Trading staleness"
              value={
                `${success.historical_information.days_since_last_trade} days`
              }
              description={
                liquidityLabels[
                  success.historical_information
                    .liquidity_group
                ]
              }
              icon={Clock3}
              tone={
                success.historical_information
                  .days_since_last_trade > 30
                  ? 'warning'
                  : 'default'
              }
            />

            <MetricCard
              label="Comparable bonds"
              value={formatNumber(
                success.comparable_information.peer_count,
              )}
              description="Matched peer observations"
              icon={Layers}
            />
          </section>

          <PredictionIntervalChart result={success} />

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <DetailPanel
              title="Trading history"
              description="Historical observations before valuation"
              icon={CalendarDays}
              rows={[
                {
                  label: 'Last traded price',
                  value: formatPrice(
                    success.historical_information.last_price,
                    6,
                  ),
                },
                {
                  label: 'Last trade date',
                  value: formatDate(
                    success.historical_information.last_trade_date,
                  ),
                },
                {
                  label: 'Days since last trade',
                  value: formatNumber(
                    success.historical_information.days_since_last_trade,
                  ),
                },
                {
                  label: 'Trading days — last 30 days',
                  value: success.historical_information.trading_days_30d,
                },
                {
                  label: 'Trading days — last 90 days',
                  value: success.historical_information.trading_days_90d,
                },
              ]}
            />

            <DetailPanel
              title="Market information"
              description="Treasury and maturity conditions"
              icon={ChartNoAxesCombined}
              rows={[
                {
                  label: 'Remaining maturity',
                  value:
                    `${formatNumber(success.market_information.remaining_maturity_years, 2)} years`,
                },
                {
                  label: 'Benchmark yield',
                  value: formatYield(
                    success.market_information.benchmark_yield,
                  ),
                },
                {
                  label: 'Historical credit spread',
                  value: formatSpread(
                    success.market_information.last_spread,
                  ),
                },
                {
                  label: 'Treasury observation',
                  value: formatDate(
                    success.market_information.treasury_date,
                  ),
                },
                {
                  label: 'Treasury data age',
                  value:
                    `${success.market_information.treasury_age_days} days`,
                },
              ]}
            />

            <DetailPanel
              title="Comparable bond analysis"
              description="Market-based peer information"
              icon={Layers}
              rows={[
                {
                  label: 'Matched comparable bonds',
                  value: formatNumber(
                    success.comparable_information.peer_count,
                  ),
                },
                {
                  label: 'Mean comparable spread',
                  value: formatSpread(
                    success.comparable_information.peer_mean_spread,
                  ),
                },
                {
                  label: 'Spread standard deviation',
                  value: formatSpread(
                    success.comparable_information.peer_spread_std,
                  ),
                },
                {
                  label: 'Peer estimated yield',
                  value: formatYield(
                    success.comparable_information.peer_estimated_yield,
                  ),
                },
              ]}
            />

            <DetailPanel
              title="Inference and calibration"
              description="Model transparency and performance"
              icon={ShieldCheck}
              rows={[
                {
                  label: 'Prediction method',
                  value: formatMethod(
                    success.prediction_method,
                  ),
                },
                {
                  label: 'Calibration period',
                  value:
                    success.prediction_interval.calibration_period,
                },
                {
                  label: 'Calibration samples',
                  value: formatNumber(
                    success.prediction_interval.calibration_samples,
                  ),
                },
                {
                  label: 'Feature extraction',
                  value:
                    `${formatNumber(success.performance.feature_extraction_ms, 2)} ms`,
                },
                {
                  label: 'Total service latency',
                  value:
                    `${formatNumber(success.performance.total_latency_ms, 2)} ms`,
                },
              ]}
            />
          </section>

          {success.warnings.length > 0 && (
            <section className="valuation-warning">
              <AlertTriangle size={22} />

              <div>
                <h2 className="font-semibold">
                  Valuation considerations
                </h2>

                <ul className="mt-3 space-y-2 text-sm">
                  {success.warnings.map((warning) => (
                    <li key={warning}>
                      • {warning}
                    </li>
                  ))}
                </ul>
              </div>
            </section>
          )}

          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <Database size={14} />

            Historical financial data · Experimental
            valuation · Not a live market quote
          </div>
        </>
      )}
    </div>
  )
}
