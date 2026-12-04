
import { useState } from 'react'
import type { FormEvent } from 'react'

import {
  AlertTriangle,
  ChartNoAxesCombined,
  Clock3,
  Layers,
  LoaderCircle,
  Play,
  ShieldCheck,
} from 'lucide-react'

import {
  useMutation,
  useQuery,
} from '@tanstack/react-query'

import {
  getMetadata,
  searchBonds,
  valueBond,
  getApiError,
} from '../api/client'

import type {
  ConfidenceLevel,
  LiquidityGroup,
  ValuationRequest,
  ValuationSuccess,
} from '../types/api'

import {
  formatPrice,
  formatNumber,
  formatDate,
  liquidityLabels,
} from '../utils/formatters'

import MetricCard from '../components/ui/MetricCard'

import ConfidenceComparisonChart
  from '../components/charts/ConfidenceComparisonChart'

import LiquidityRiskChart
  from '../components/charts/LiquidityRiskChart'

import './Valuation.css'
import './RiskAnalysis.css'

const confidenceLevels: ConfidenceLevel[] = [
  90,
  95,
  99,
]

const liquidityGroups: LiquidityGroup[] = [
  'recent',
  'moderately_stale',
  'illiquid',
  'highly_stale',
]

async function requireValuation(
  request: ValuationRequest,
): Promise<ValuationSuccess> {
  const response = await valueBond(request)

  if (response.status !== 'success') {
    throw new Error(
      `${response.cusip_id}: ${response.reason}`,
    )
  }

  return response
}

export default function RiskAnalysis() {
  const [cusip, setCusip] = useState('')
  const [date, setDate] = useState('')

  const metadata = useQuery({
    queryKey: ['metadata'],
    queryFn: getMetadata,
    staleTime: 300000,
  })

  const bonds = useQuery({
    queryKey: ['risk-bonds', cusip],
    queryFn: () => searchBonds(cusip, 100),
    staleTime: 60000,
  })

  const samples =
    metadata.data?.demo_sample_cases ?? []

  const selectedDate =
    date || metadata.data?.supported_start_date || ''

  const validInput =
    /^[A-Z0-9]{9}$/.test(cusip) &&
    Boolean(metadata.data) &&
    Boolean(selectedDate) &&
    selectedDate >=
      (metadata.data?.supported_start_date ?? '') &&
    selectedDate <=
      (metadata.data?.supported_end_date ?? '')

  const instrumentAnalysis = useMutation({
    mutationFn: async (
      request: Omit<ValuationRequest, 'confidence'>,
    ) => {
      const results: ValuationSuccess[] = []

      for (const confidence of confidenceLevels) {
        results.push(
          await requireValuation({
            ...request,
            confidence,
          }),
        )
      }

      return results
    },
  })

  const liquidityAnalysis = useMutation({
    mutationFn: async () => {
      const results: ValuationSuccess[] = []

      for (const group of liquidityGroups) {
        const sample = samples.find(
          (item) => item.liquidity_group === group,
        )

        if (!sample) {
          throw new Error(
            `No historical sample for ${group}`,
          )
        }

        const result = await requireValuation({
          cusip_id: sample.cusip_id,
          valuation_date:
            sample.valuation_date.slice(0, 10),
          confidence: 95,
        })

        if (
          result.historical_information.liquidity_group
          !== group
        ) {
          throw new Error(
            `Unexpected liquidity group for ${sample.cusip_id}`,
          )
        }

        results.push(result)
      }

      return results
    },
  })

  function analyseInstrument(event: FormEvent) {
    event.preventDefault()

    if (
      !validInput ||
      instrumentAnalysis.isPending ||
      liquidityAnalysis.isPending
    ) {
      return
    }

    instrumentAnalysis.reset()

    instrumentAnalysis.mutate({
      cusip_id: cusip,
      valuation_date: selectedDate,
    })
  }

  function loadSample(value: string) {
    if (value === '') return

    const sample = samples[Number(value)]

    if (!sample) return

    setCusip(sample.cusip_id)
    setDate(sample.valuation_date.slice(0, 10))
    instrumentAnalysis.reset()
  }

  const results =
    instrumentAnalysis.data ?? []

  const reference = results.find(
    (result) =>
      result.prediction_interval.nominal_coverage === 95,
  )

  const samePrice =
    results.length === 3 &&
    results.every(
      (result) =>
        Math.abs(
          result.estimated_price -
          results[0].estimated_price,
        ) <= 0.000001,
    )

  const nested =
    results.length === 3 &&
    results.every((result, index) => {
      if (index === 0) return true

      const previous =
        results[index - 1].prediction_interval

      const current = result.prediction_interval

      return (
        current.lower_bound <=
          previous.lower_bound + 0.000001 &&
        current.upper_bound >=
          previous.upper_bound - 0.000001
      )
    })

  const busy =
    instrumentAnalysis.isPending ||
    liquidityAnalysis.isPending

  return (
    <div className="space-y-6">
      <section>
        <div className="mb-3 text-xs font-semibold tracking-widest text-blue-600">
          UNCERTAINTY INTELLIGENCE
        </div>

        <h1 className="text-3xl font-semibold tracking-tight">
          Risk & uncertainty analysis
        </h1>

        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Explore calibrated pricing uncertainty across
          confidence levels and liquidity conditions.
        </p>
      </section>

      {metadata.isError && (
        <div className="valuation-warning" role="alert">
          <AlertTriangle size={20} />
          {getApiError(metadata.error)}
        </div>
      )}

      <section className="panel p-6">
        <div className="flex items-center gap-3">
          <ShieldCheck
            size={23}
            className="text-blue-500"
          />

          <div>
            <h2 className="font-semibold">
              Instrument uncertainty analysis
            </h2>

            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Compare all supported confidence levels
              for one instrument.
            </p>
          </div>
        </div>

        {samples.length > 0 && (
          <div className="mt-5">
            <label
              htmlFor="risk-sample"
              className="valuation-label"
            >
              Quick-start historical sample
            </label>

            <select
              id="risk-sample"
              className="valuation-input"
              defaultValue=""
              disabled={busy}
              onChange={(event) => {
                loadSample(event.target.value)
                event.target.value = ''
              }}
            >
              <option value="">
                Select a historical sample
              </option>

              {samples.map((sample, index) => (
                <option key={index} value={index}>
                  {sample.cusip_id} ·{' '}
                  {liquidityLabels[sample.liquidity_group]}
                  {' · '}
                  {sample.days_since_last_trade} days
                </option>
              ))}
            </select>
          </div>
        )}

        <form
          onSubmit={analyseInstrument}
          className="mt-5 space-y-5"
        >
          <fieldset
            disabled={busy}
            className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2"
          >
            <div>
              <label
                htmlFor="risk-cusip"
                className="valuation-label"
              >
                Bond identifier (CUSIP)
              </label>

              <input
                id="risk-cusip"
                value={cusip}
                maxLength={9}
                list="risk-bond-list"
                className="valuation-input"
                placeholder="Enter or select CUSIP"
                required
                onChange={(event) => {
                  setCusip(
                    event.target.value
                      .toUpperCase()
                      .replace(/[^A-Z0-9]/g, ''),
                  )

                  instrumentAnalysis.reset()
                }}
              />

              <datalist id="risk-bond-list">
                {bonds.data?.bonds.map((bond) => (
                  <option
                    key={bond.cusip_id}
                    value={bond.cusip_id}
                  />
                ))}
              </datalist>

              {bonds.isError && (
                <p className="mt-2 text-xs text-[var(--warning)]">
                  Instrument lookup unavailable
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="risk-date"
                className="valuation-label"
              >
                Valuation date
              </label>

              <input
                id="risk-date"
                type="date"
                value={selectedDate}
                min={metadata.data?.supported_start_date}
                max={metadata.data?.supported_end_date}
                className="valuation-input"
                required
                onChange={(event) => {
                  setDate(event.target.value)
                  instrumentAnalysis.reset()
                }}
              />
            </div>
          </fieldset>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-5">
            <p className="text-xs text-[var(--text-secondary)]">
              Confidence levels: 90%, 95% and 99%
            </p>

            <button
              type="submit"
              className="primary-action"
              disabled={!validInput || busy}
            >
              {instrumentAnalysis.isPending ? (
                <LoaderCircle
                  size={17}
                  className="animate-spin"
                />
              ) : (
                <Play size={17} />
              )}

              {instrumentAnalysis.isPending
                ? 'Analysing...'
                : 'Analyse uncertainty'}
            </button>
          </div>
        </form>
      </section>

      {instrumentAnalysis.isError && (
        <div className="valuation-warning" role="alert">
          <AlertTriangle size={20} />
          {getApiError(instrumentAnalysis.error)}
        </div>
      )}

      {instrumentAnalysis.isPending && (
        <section
          className="panel flex min-h-48 flex-col items-center justify-center gap-4 p-6"
          role="status"
        >
          <LoaderCircle
            size={30}
            className="animate-spin text-blue-500"
          />

          <p className="text-sm">
            Computing three calibrated prediction intervals...
          </p>
        </section>
      )}

      {reference && (
        <>
          <section>
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-xl font-semibold">
                {reference.cusip_id}
              </h2>

              <span
                className={`liquidity-badge liquidity-${reference.historical_information.liquidity_group}`}
              >
                {
                  liquidityLabels[
                    reference.historical_information
                      .liquidity_group
                  ]
                }
              </span>
            </div>

            <p className="mt-2 text-sm text-[var(--text-secondary)]">
              Historical analysis as of{' '}
              {formatDate(reference.valuation_date)}
            </p>
          </section>

          <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <MetricCard
              label="Estimated price"
              value={formatPrice(reference.estimated_price)}
              description="USD per $100 face value"
              icon={ChartNoAxesCombined}
            />

            <MetricCard
              label="95% interval width"
              value={formatPrice(
                reference.prediction_interval.interval_width,
              )}
              description="Calibrated pricing uncertainty"
              icon={ShieldCheck}
            />

            <MetricCard
              label="Trading staleness"
              value={`${reference.historical_information.days_since_last_trade} days`}
              description={
                liquidityLabels[
                  reference.historical_information
                    .liquidity_group
                ]
              }
              icon={Clock3}
            />
          </section>

          <ConfidenceComparisonChart results={results} />

          <section className="panel overflow-hidden">
            <div className="p-6">
              <h2 className="text-lg font-semibold">
                Prediction interval statistics
              </h2>

              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Exact comparison of calibrated uncertainty.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="risk-table">
                <thead>
                  <tr>
                    <th>Coverage</th>
                    <th>Lower bound</th>
                    <th>Estimated price</th>
                    <th>Upper bound</th>
                    <th>Interval width</th>
                    <th>Calibration samples</th>
                  </tr>
                </thead>

                <tbody>
                  {results.map((result) => {
                    const interval =
                      result.prediction_interval

                    return (
                      <tr
                        key={interval.nominal_coverage}
                        className={
                          interval.nominal_coverage === 95
                            ? 'risk-highlight-row'
                            : ''
                        }
                      >
                        <td className="font-semibold">
                          {interval.nominal_coverage}%
                        </td>

                        <td>
                          {formatPrice(interval.lower_bound, 4)}
                        </td>

                        <td>
                          {formatPrice(result.estimated_price, 4)}
                        </td>

                        <td>
                          {formatPrice(interval.upper_bound, 4)}
                        </td>

                        <td className="font-medium">
                          {formatPrice(interval.interval_width, 4)}
                        </td>

                        <td>
                          {formatNumber(interval.calibration_samples)}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel p-5">
            <h2 className="font-semibold">
              Mathematical consistency checks
            </h2>

            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {[
                {
                  label: 'Point estimate consistency',
                  passed: samePrice,
                  description:
                    'Estimated price remains unchanged across confidence levels.',
                },
                {
                  label: 'Nested prediction intervals',
                  passed: nested,
                  description:
                    'Higher nominal coverage contains the lower coverage intervals.',
                },
              ].map((check) => (
                <div
                  key={check.label}
                  className="rounded-lg border border-[var(--border)] p-4"
                >
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-sm font-semibold">
                      {check.label}
                    </span>

                    <span
                      className="text-xs font-semibold"
                      style={{
                        color: check.passed
                          ? 'var(--positive)'
                          : 'var(--negative)',
                      }}
                    >
                      {check.passed ? 'PASSED' : 'FAILED'}
                    </span>
                  </div>

                  <p className="mt-2 text-xs leading-5 text-[var(--text-secondary)]">
                    {check.description}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {reference.warnings.length > 0 && (
            <div className="valuation-warning">
              <AlertTriangle size={20} />

              <div>
                <h3 className="font-semibold">
                  Valuation considerations
                </h3>

                {reference.warnings.map((warning) => (
                  <p
                    key={warning}
                    className="mt-2 text-sm"
                  >
                    {warning}
                  </p>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      <section className="panel p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Layers
              size={23}
              className="text-blue-500"
            />

            <div>
              <h2 className="font-semibold">
                Cross-liquidity analysis
              </h2>

              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Compare historical samples across all
                four liquidity categories.
              </p>
            </div>
          </div>

          <button
            className="primary-action"
            disabled={
              busy ||
              !liquidityGroups.every((group) =>
                samples.some(
                  (sample) =>
                    sample.liquidity_group === group,
                ),
              )
            }
            onClick={() => {
              liquidityAnalysis.reset()
              liquidityAnalysis.mutate()
            }}
          >
            {liquidityAnalysis.isPending ? (
              <LoaderCircle
                size={17}
                className="animate-spin"
              />
            ) : (
              <ChartNoAxesCombined size={17} />
            )}

            {liquidityAnalysis.isPending
              ? 'Comparing samples...'
              : 'Compare liquidity groups'}
          </button>
        </div>

        {samples.length === 0 && (
          <p className="mt-4 text-xs text-[var(--text-secondary)]">
            This comparison requires historical sample
            cases supplied by the dataset metadata.
          </p>
        )}
      </section>

      {liquidityAnalysis.isError && (
        <div className="valuation-warning" role="alert">
          <AlertTriangle size={20} />
          {getApiError(liquidityAnalysis.error)}
        </div>
      )}

      {liquidityAnalysis.isPending && (
        <section
          className="panel flex items-center justify-center gap-3 p-8"
          role="status"
        >
          <LoaderCircle
            size={22}
            className="animate-spin text-blue-500"
          />

          <span className="text-sm">
            Evaluating four historical samples...
          </span>
        </section>
      )}

      {liquidityAnalysis.data && (
        <LiquidityRiskChart
          results={liquidityAnalysis.data}
        />
      )}

      <div className="text-xs leading-5 text-[var(--text-secondary)]">
        Historical end-of-day observations. This workspace
        measures valuation uncertainty and is not a
        comprehensive credit, market or portfolio risk model.
      </div>
    </div>
  )
}
