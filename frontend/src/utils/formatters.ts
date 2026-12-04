
import type { LiquidityGroup } from '../types/api'

export function formatPrice(
  value: number | null | undefined,
  digits = 2,
): string {
  if (value == null || !Number.isFinite(value)) {
    return '—'
  }

  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value)
}

export function formatNumber(
  value: number | null | undefined,
  digits = 0,
): string {
  if (value == null || !Number.isFinite(value)) {
    return '—'
  }

  return value.toLocaleString('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}

export function formatYield(
  value: number | null | undefined,
): string {
  if (value == null || !Number.isFinite(value)) {
    return '—'
  }

  return `${(value * 100).toFixed(4)}%`
}

export function formatSpread(
  value: number | null | undefined,
): string {
  if (value == null || !Number.isFinite(value)) {
    return '—'
  }

  return `${(value * 10000).toFixed(2)} bps`
}

export function formatDate(value?: string): string {
  if (!value) return '—'

  const date = new Date(
    `${value.slice(0, 10)}T00:00:00Z`,
  )

  if (Number.isNaN(date.getTime())) return '—'

  return new Intl.DateTimeFormat('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date)
}

export const liquidityLabels:
  Record<LiquidityGroup, string> = {
    recent: 'Recent',
    moderately_stale: 'Moderately stale',
    illiquid: 'Illiquid',
    highly_stale: 'Highly stale',
  }

export function formatMethod(method: string): string {
  const methods: Record<string, string> = {
    last_price: 'Last traded price',
    residual_xgboost: 'Residual XGBoost',
    fallback: 'Historical price fallback',
  }

  return methods[method] ?? method
}
