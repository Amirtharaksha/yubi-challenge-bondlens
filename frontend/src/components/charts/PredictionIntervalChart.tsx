
import type { ValuationSuccess } from '../../types/api'

import {
  formatPrice,
  formatNumber,
} from '../../utils/formatters'

interface Props {
  result: ValuationSuccess
}

export default function PredictionIntervalChart({
  result,
}: Props) {
  const interval = result.prediction_interval

  const lower = interval.lower_bound
  const upper = interval.upper_bound
  const price = result.estimated_price

  const span = Math.max(upper - lower, 0.01)

  const min = Math.max(0, lower - span * 0.15)
  const max = upper + span * 0.15

  const position = (value: number) =>
    ((value - min) / (max - min)) * 100

  return (
    <section className="panel p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">
            Valuation uncertainty
          </h2>

          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Liquidity-aware conformal prediction interval
          </p>
        </div>

        <span className="rounded-md bg-blue-500/10 px-3 py-1.5 text-sm font-semibold text-blue-500">
          {interval.nominal_coverage}% nominal coverage
        </span>
      </div>

      <div
        className="relative mb-12 mt-16 h-12"
        role="img"
        aria-label={`Estimated price ${formatPrice(price)}, prediction interval from ${formatPrice(lower)} to ${formatPrice(upper)}`}
      >
        <div className="absolute inset-x-0 top-5 h-2 rounded-full bg-[var(--border)]" />

        <div
          className="absolute top-1 h-10 rounded-lg border border-blue-500/30 bg-blue-500/15"
          style={{
            left: `${position(lower)}%`,
            width: `${position(upper) - position(lower)}%`,
          }}
        />

        <div
          className="absolute top-5 h-2 rounded-full bg-blue-500"
          style={{
            left: `${position(lower)}%`,
            width: `${position(upper) - position(lower)}%`,
          }}
        />

        <div
          className="absolute top-0 h-12 w-0.5 bg-blue-600"
          style={{ left: `${position(price)}%` }}
        >
          <div className="absolute -top-9 left-1/2 -translate-x-1/2 whitespace-nowrap text-sm font-semibold text-blue-500">
            {formatPrice(price)}
          </div>

          <div className="absolute left-1/2 top-4 h-4 w-4 -translate-x-1/2 rounded-full border-2 border-white bg-blue-600" />
        </div>

        <div
          className="absolute top-12 -translate-x-1/2 text-center"
          style={{ left: `${position(lower)}%` }}
        >
          <div className="text-sm font-semibold tabular-nums">
            {formatPrice(lower)}
          </div>

          <div className="text-xs text-[var(--text-secondary)]">
            Lower bound
          </div>
        </div>

        <div
          className="absolute top-12 -translate-x-1/2 text-center"
          style={{ left: `${position(upper)}%` }}
        >
          <div className="text-sm font-semibold tabular-nums">
            {formatPrice(upper)}
          </div>

          <div className="text-xs text-[var(--text-secondary)]">
            Upper bound
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 border-t border-[var(--border)] pt-5 sm:grid-cols-3">
        <div>
          <p className="text-xs text-[var(--text-secondary)]">
            Interval width
          </p>

          <p className="mt-2 text-xl font-semibold tabular-nums">
            {formatPrice(interval.interval_width)}
          </p>
        </div>

        <div>
          <p className="text-xs text-[var(--text-secondary)]">
            Conformal threshold
          </p>

          <p className="mt-2 text-xl font-semibold tabular-nums">
            {formatPrice(interval.conformal_threshold, 4)}
          </p>
        </div>

        <div>
          <p className="text-xs text-[var(--text-secondary)]">
            Calibration observations
          </p>

          <p className="mt-2 text-xl font-semibold tabular-nums">
            {formatNumber(interval.calibration_samples)}
          </p>
        </div>
      </div>

      <p className="mt-5 text-xs leading-5 text-[var(--text-secondary)]">
        The interval represents nominal prediction coverage.
        It is not a guaranteed price range or a probability
        distribution for this individual instrument.
      </p>
    </section>
  )
}
