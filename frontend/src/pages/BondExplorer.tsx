
import { useMemo, useState } from 'react'

import {
  ArrowDown,
  ArrowUp,
  ArrowUpRight,
  CalendarDays,
  Database,
  Layers,
  LoaderCircle,
  RefreshCw,
  Search,
  AlertTriangle,
} from 'lucide-react'

import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'

import {
  getMetadata,
  searchBonds,
  getApiError,
} from '../api/client'

import type {
  BondInformation,
  LiquidityGroup,
} from '../types/api'

import {
  formatDate,
  formatNumber,
  liquidityLabels,
} from '../utils/formatters'

import MetricCard from '../components/ui/MetricCard'

import './BondExplorer.css'

type SortField =
  | 'cusip_id'
  | 'observations'
  | 'first_observed_date'
  | 'last_observed_date'

type SortDirection = 'asc' | 'desc'

export default function BondExplorer() {
  const [search, setSearch] = useState('')

  const [liquidity, setLiquidity] =
    useState<LiquidityGroup | 'all'>('all')

  const [sortField, setSortField] =
    useState<SortField>('cusip_id')

  const [sortDirection, setSortDirection] =
    useState<SortDirection>('asc')

  const metadata = useQuery({
    queryKey: ['metadata'],
    queryFn: getMetadata,
    staleTime: 300000,
  })

  const bonds = useQuery({
    queryKey: ['bond-explorer', search],
    queryFn: () => searchBonds(search, 100),
    staleTime: 60000,
  })

  const samples =
    metadata.data?.demo_sample_cases ?? []

  const sampleMap = useMemo(() => {
    const map = new Map<
      string,
      (typeof samples)[number]
    >()

    for (const sample of samples) {
      map.set(sample.cusip_id, sample)
    }

    return map
  }, [samples])

  const filteredBonds = useMemo(() => {
    let records = [...(bonds.data?.bonds ?? [])]

    if (liquidity !== 'all') {
      records = records.filter(
        (bond) =>
          sampleMap.get(bond.cusip_id)
            ?.liquidity_group === liquidity,
      )
    }

    records.sort((a, b) => {
      const first = a[sortField]
      const second = b[sortField]

      const comparison =
        typeof first === 'number' &&
        typeof second === 'number'
          ? first - second
          : String(first).localeCompare(
              String(second),
            )

      return sortDirection === 'asc'
        ? comparison
        : -comparison
    })

    return records
  }, [
    bonds.data,
    liquidity,
    sampleMap,
    sortField,
    sortDirection,
  ])

  function changeSort(field: SortField) {
    if (sortField === field) {
      setSortDirection((previous) =>
        previous === 'asc' ? 'desc' : 'asc',
      )
    } else {
      setSortField(field)
      setSortDirection('asc')
    }
  }

  function valuationLink(bond: BondInformation) {
    const sample = sampleMap.get(bond.cusip_id)

    const params = new URLSearchParams({
      cusip: bond.cusip_id,
    })

    const date =
      sample?.valuation_date.slice(0, 10) ??
      metadata.data?.supported_start_date

    if (date) {
      params.set('date', date)
    }

    return `/valuation?${params.toString()}`
  }

  function sortIndicator(field: SortField) {
    if (sortField !== field) return null

    return sortDirection === 'asc'
      ? <ArrowUp size={13} />
      : <ArrowDown size={13} />
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mb-3 text-xs font-semibold tracking-widest text-blue-600">
            INSTRUMENT DISCOVERY
          </div>

          <h1 className="text-3xl font-semibold tracking-tight">
            Bond Explorer
          </h1>

          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Discover supported fixed-income instruments
            and historical trading observations.
          </p>
        </div>

        <button
          className="valuation-secondary-button"
          disabled={bonds.isFetching}
          onClick={() => bonds.refetch()}
        >
          <RefreshCw
            size={16}
            className={
              bonds.isFetching
                ? 'animate-spin'
                : ''
            }
          />
          Refresh instruments
        </button>
      </section>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <MetricCard
          label="Supported instruments"
          value={
            metadata.data
              ?.supported_target_bond_count == null
              ? '—'
              : formatNumber(
                  metadata.data.supported_target_bond_count,
                )
          }
          description="Target instrument universe"
          icon={Layers}
        />

        <MetricCard
          label="Dataset environment"
          value={
            metadata.data?.dataset_mode.toUpperCase()
              ?? '—'
          }
          description="Historical market data"
          icon={Database}
        />

        <MetricCard
          label="Historical sample cases"
          value={
            metadata.isPending
              ? '—'
              : formatNumber(samples.length)
          }
          description="Liquidity-stratified examples"
          icon={CalendarDays}
        />
      </section>

      <section className="panel overflow-hidden">
        <div className="border-b border-[var(--border)] p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">
                Instrument directory
              </h2>

              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Search and select an instrument for
                historical valuation.
              </p>
            </div>

            <span className="rounded-md bg-[var(--surface-secondary)] px-3 py-2 text-xs font-medium">
              {filteredBonds.length} instruments displayed
            </span>
          </div>

          <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div>
              <label
                htmlFor="bond-search"
                className="valuation-label"
              >
                Search instruments
              </label>

              <div className="explorer-search">
                <Search size={18} />

                <input
                  id="bond-search"
                  value={search}
                  maxLength={9}
                  placeholder="Search by CUSIP identifier..."
                  onChange={(event) =>
                    setSearch(
                      event.target.value
                        .toUpperCase()
                        .replace(/[^A-Z0-9]/g, ''),
                    )
                  }
                />

                {search && (
                  <button
                    onClick={() => setSearch('')}
                    className="explorer-clear"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>

            <div>
              <label
                htmlFor="liquidity-filter"
                className="valuation-label"
              >
                Sample liquidity classification
              </label>

              <select
                id="liquidity-filter"
                className="valuation-input"
                value={liquidity}
                disabled={samples.length === 0}
                onChange={(event) =>
                  setLiquidity(
                    event.target.value as
                      | LiquidityGroup
                      | 'all',
                  )
                }
              >
                <option value="all">
                  All liquidity categories
                </option>

                {Object.entries(liquidityLabels).map(
                  ([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ),
                )}
              </select>
            </div>
          </div>
        </div>

        {bonds.isPending ? (
          <div
            role="status"
            className="flex min-h-64 flex-col items-center justify-center gap-3"
          >
            <LoaderCircle
              size={28}
              className="animate-spin text-blue-500"
            />

            <p className="text-sm text-[var(--text-secondary)]">
              Loading historical instruments...
            </p>
          </div>
        ) : bonds.isError ? (
          <div className="p-6">
            <div role="alert" className="valuation-warning">
              <AlertTriangle size={20} />
              {getApiError(bonds.error)}
            </div>
          </div>
        ) : filteredBonds.length === 0 ? (
          <div className="flex min-h-64 flex-col items-center justify-center p-6 text-center">
            <Search
              size={32}
              className="text-[var(--text-secondary)]"
            />

            <h3 className="mt-4 font-semibold">
              No matching instruments
            </h3>

            <p className="mt-2 text-sm text-[var(--text-secondary)]">
              Try another CUSIP or change the
              liquidity filter.
            </p>

            <button
              className="valuation-secondary-button mt-5"
              onClick={() => {
                setSearch('')
                setLiquidity('all')
              }}
            >
              Reset filters
            </button>
          </div>
        ) : (
          <div className="explorer-table-container">
            <table className="explorer-table">
              <thead>
                <tr>
                  <th>
                    <button
                      onClick={() =>
                        changeSort('cusip_id')
                      }
                    >
                      CUSIP
                      {sortIndicator('cusip_id')}
                    </button>
                  </th>

                  <th>Sample liquidity</th>

                  <th>
                    <button
                      onClick={() =>
                        changeSort('first_observed_date')
                      }
                    >
                      First observation
                      {sortIndicator(
                        'first_observed_date',
                      )}
                    </button>
                  </th>

                  <th>
                    <button
                      onClick={() =>
                        changeSort('last_observed_date')
                      }
                    >
                      Last observation
                      {sortIndicator(
                        'last_observed_date',
                      )}
                    </button>
                  </th>

                  <th>
                    <button
                      onClick={() =>
                        changeSort('observations')
                      }
                    >
                      Observations
                      {sortIndicator('observations')}
                    </button>
                  </th>

                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {filteredBonds.map((bond) => {
                  const sample = sampleMap.get(
                    bond.cusip_id,
                  )

                  return (
                    <tr key={bond.cusip_id}>
                      <td>
                        <span className="font-semibold tracking-wide">
                          {bond.cusip_id}
                        </span>
                      </td>

                      <td>
                        {sample ? (
                          <div>
                            <span
                              className={`liquidity-badge liquidity-${sample.liquidity_group}`}
                            >
                              {
                                liquidityLabels[
                                  sample.liquidity_group
                                ]
                              }
                            </span>

                            <div className="mt-1.5 text-xs text-[var(--text-secondary)]">
                              {formatDate(
                                sample.valuation_date,
                              )}
                            </div>
                          </div>
                        ) : (
                          <span className="text-[var(--text-secondary)]">
                            Not classified
                          </span>
                        )}
                      </td>

                      <td>
                        {formatDate(
                          bond.first_observed_date,
                        )}
                      </td>

                      <td>
                        {formatDate(
                          bond.last_observed_date,
                        )}
                      </td>

                      <td className="tabular-nums">
                        {formatNumber(bond.observations)}
                      </td>

                      <td>
                        <Link
                          to={valuationLink(bond)}
                          className="explorer-action"
                        >
                          Value bond
                          <ArrowUpRight size={15} />
                        </Link>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        <div className="space-y-2 border-t border-[var(--border)] p-5 text-xs leading-5 text-[var(--text-secondary)]">
          <p>
            Showing {filteredBonds.length} of{' '}
            {bonds.data?.count ?? 0} returned instruments.
            Search returns up to 100 matches.
          </p>

          <p>
            Liquidity classifications apply only to the
            displayed historical sample dates. They are
            not permanent instrument classifications.
          </p>

          <p>
            Observation counts describe records available
            in the active dataset. Valuation availability
            depends on sufficient historical information.
          </p>
        </div>
      </section>
    </div>
  )
}
