
import type { ReactNode } from 'react'

interface ChartPanelProps {
  title: string
  description: string
  children: ReactNode
  note?: string
}

export default function ChartPanel({
  title,
  description,
  children,
  note,
}: ChartPanelProps) {
  return (
    <section className="panel min-w-0 p-5 sm:p-6">
      <h2 className="text-lg font-semibold">
        {title}
      </h2>

      <p className="mt-1 text-sm leading-6 text-[var(--text-secondary)]">
        {description}
      </p>

      <div className="mt-6 h-[300px] w-full min-w-0">
        {children}
      </div>

      {note && (
        <p className="mt-5 border-t border-[var(--border)] pt-4 text-xs leading-5 text-[var(--text-secondary)]">
          {note}
        </p>
      )}
    </section>
  )
}
