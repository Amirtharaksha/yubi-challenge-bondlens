
import type { ValuationSuccess } from '../../types/api'

import {
  formatPrice,
  formatDate,
  liquidityLabels,
} from '../../utils/formatters'

interface Props {
  results: ValuationSuccess[]
}

const colours = {
  recent: '#059669',
  moderately_stale: '#2563eb',
  illiquid: '#d97706',
  highly_stale: '#dc2626',
}

export default function LiquidityRiskChart({
  results,
}: Props) {
  if (results.length === 0) return null

  const maximum = Math.max(
    0.01,
    ...results.map(
      (result) => result.prediction_interval.interval_width,
    ),
  )

  return (
    <section className="panel p-6">
      <h2 className="text-lg font-semibold">
        Liquidity-driven uncertainty
      </h2>

      <p className="mt-1 text-sm text-[var(--text-secondary)]">
        Comparison of historical samples at 95%
        nominal coverage.
      </p>

      <div className="mt-7 space-y-6">
        {results.map((result) => {
          const history = result.historical_information
          const group = history.liquidity_group
          const width = result.prediction_interval.interval_width

          return (
            <div key={result.cusip_id}>
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-sm font-semibold">
                    {liquidityLabels[group]}
                  </span>

                  <span className="ml-2 text-xs text-[var(--text-secondary)]">
                    {history.days_since_last_trade} days
                  </span>
                </div>

                <span className="font-semibold tabular-nums">
                  {formatPrice(width)}
                </span>
              </div>

              <div
                className="h-6 overflow-hidden rounded-md bg-[var(--surface-secondary)]"
                role="img"
                aria-label={`${liquidityLabels[group]} interval width ${formatPrice(width)}`}
              >
                <div
                  className="h-full rounded-md"
                  style={{
                    width: `${(width / maximum) * 100}%`,
                    background: colours[group],
                  }}
                />
              </div>

              <div className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-[var(--text-secondary)]">
                <span>
                  {result.cusip_id} ·{' '}
                  {formatDate(result.valuation_date)}
                </span>

                <span>
                  {formatPrice(
                    result.prediction_interval.lower_bound,
                  )}
                  {' — '}
                  {formatPrice(
                    result.prediction_interval.upper_bound,
                  )}
                </span>
              </div>
            </div>
          )
        })}
      </div>

      <p className="mt-6 border-t border-[var(--border)] pt-4 text-xs leading-5 text-[var(--text-secondary)]">
        Each bar represents the prediction interval width
        of one historical sample. These samples illustrate
        the calibration policy and are not population-wide
        average risk estimates.
      </p>
    </section>
  )
}
