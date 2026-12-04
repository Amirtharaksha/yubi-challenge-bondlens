
import type { ValuationSuccess } from '../../types/api'
import { formatPrice } from '../../utils/formatters'

interface Props {
  results: ValuationSuccess[]
}

const colours: Record<number, string> = {
  90: '#0d9488',
  95: '#2563eb',
  99: '#7c3aed',
}

export default function ConfidenceComparisonChart({
  results,
}: Props) {
  if (results.length === 0) return null

  const minimum = Math.min(
    ...results.map(
      (result) => result.prediction_interval.lower_bound,
    ),
  )

  const maximum = Math.max(
    ...results.map(
      (result) => result.prediction_interval.upper_bound,
    ),
  )

  const padding = Math.max(
    (maximum - minimum) * 0.12,
    0.01,
  )

  const min = Math.max(0, minimum - padding)
  const max = maximum + padding

  const left = 75
  const right = 730

  const position = (price: number) =>
    left + ((price - min) / (max - min)) * (right - left)

  const ticks = Array.from(
    { length: 7 },
    (_, index) => min + ((max - min) * index) / 6,
  )

  return (
    <section className="panel min-w-0 p-6">
      <h2 className="text-lg font-semibold">
        Confidence interval comparison
      </h2>

      <p className="mt-1 text-sm text-[var(--text-secondary)]">
        Estimated price and uncertainty across nominal
        coverage levels.
      </p>

      <div className="mt-6 overflow-x-auto">
        <svg
          viewBox="0 0 780 290"
          className="w-full min-w-[480px]"
          role="img"
          aria-label="Comparison of 90, 95 and 99 percent prediction intervals"
        >
          {ticks.map((tick, index) => (
            <g key={index}>
              <line
                x1={position(tick)}
                x2={position(tick)}
                y1={25}
                y2={240}
                stroke="var(--border)"
                strokeDasharray="4 4"
              />

              <text
                x={position(tick)}
                y={263}
                textAnchor="middle"
                fontSize={11}
                fill="var(--text-secondary)"
              >
                {formatPrice(tick)}
              </text>
            </g>
          ))}

          {results.map((result, index) => {
            const interval = result.prediction_interval
            const level = interval.nominal_coverage
            const y = 55 + index * 75
            const colour = colours[level]

            return (
              <g key={level}>
                <text
                  x={15}
                  y={y + 4}
                  fontSize={13}
                  fontWeight={600}
                  fill="var(--text-primary)"
                >
                  {level}%
                </text>

                <rect
                  x={position(interval.lower_bound)}
                  y={y - 12}
                  width={
                    position(interval.upper_bound) -
                    position(interval.lower_bound)
                  }
                  height={24}
                  rx={5}
                  fill={colour}
                  opacity={0.18}
                />

                <line
                  x1={position(interval.lower_bound)}
                  x2={position(interval.upper_bound)}
                  y1={y}
                  y2={y}
                  stroke={colour}
                  strokeWidth={4}
                />

                {[interval.lower_bound, interval.upper_bound]
                  .map((bound) => (
                    <line
                      key={bound}
                      x1={position(bound)}
                      x2={position(bound)}
                      y1={y - 9}
                      y2={y + 9}
                      stroke={colour}
                      strokeWidth={2}
                    />
                  ))}

                <circle
                  cx={position(result.estimated_price)}
                  cy={y}
                  r={6}
                  fill={colour}
                  stroke="var(--surface)"
                  strokeWidth={2}
                />
              </g>
            )
          })}

          <text
            x={400}
            y={285}
            textAnchor="middle"
            fontSize={11}
            fill="var(--text-secondary)"
          >
            USD per $100 face value
          </text>
        </svg>
      </div>

      <div className="mt-4 flex items-center justify-center gap-2 text-xs text-[var(--text-secondary)]">
        <span className="h-2.5 w-2.5 rounded-full bg-blue-600" />
        Circle indicates estimated price
      </div>

      <p className="mt-5 border-t border-[var(--border)] pt-4 text-xs leading-5 text-[var(--text-secondary)]">
        These are calibrated prediction intervals, not
        probability density distributions. Nominal
        coverage does not guarantee future coverage.
      </p>
    </section>
  )
}
