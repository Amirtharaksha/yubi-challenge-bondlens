
import type { LucideIcon } from 'lucide-react'

interface DetailPanelProps {
  title: string
  description?: string
  icon: LucideIcon
  rows: {
    label: string
    value: string | number
  }[]
}

export default function DetailPanel({
  title,
  description,
  icon: Icon,
  rows,
}: DetailPanelProps) {
  return (
    <section className="panel min-w-0 p-5">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-[var(--surface-secondary)] p-2.5">
          <Icon size={20} className="text-blue-500" />
        </div>

        <div>
          <h2 className="font-semibold">{title}</h2>

          {description && (
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              {description}
            </p>
          )}
        </div>
      </div>

      <dl className="mt-5 divide-y divide-[var(--border)]">
        {rows.map((row) => (
          <div
            key={row.label}
            className="flex flex-wrap items-center justify-between gap-3 py-3.5 text-sm"
          >
            <dt className="text-[var(--text-secondary)]">
              {row.label}
            </dt>

            <dd className="break-words text-right font-medium tabular-nums">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
