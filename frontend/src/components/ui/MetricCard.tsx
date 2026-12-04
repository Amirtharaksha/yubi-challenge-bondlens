
import type { LucideIcon } from 'lucide-react'

interface MetricCardProps {
  label: string
  value: string | number
  description?: string
  icon: LucideIcon
  tone?: 'default' | 'positive' | 'negative' | 'warning'
}

export default function MetricCard({
  label,
  value,
  description,
  icon: Icon,
  tone = 'default',
}: MetricCardProps) {
  const colours = {
    default: 'var(--text-primary)',
    positive: 'var(--positive)',
    negative: 'var(--negative)',
    warning: 'var(--warning)',
  }

  return (
    <article className="panel min-w-0 p-5">
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm text-[var(--text-secondary)]">
          {label}
        </span>

        <Icon
          size={20}
          className="shrink-0 text-[var(--text-secondary)]"
          strokeWidth={1.7}
        />
      </div>

      <div
        className="financial-number mt-5 break-words text-3xl font-semibold"
        style={{ color: colours[tone] }}
      >
        {value}
      </div>

      {description && (
        <p className="mt-2 text-xs leading-5 text-[var(--text-secondary)]">
          {description}
        </p>
      )}
    </article>
  )
}
