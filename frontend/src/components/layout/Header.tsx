
import {
  ChevronRight,
  Menu,
  Moon,
  PanelLeft,
  Sun,
} from 'lucide-react'

import { useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getHealth } from '../../api/client'

interface HeaderProps {
  theme: 'light' | 'dark'
  onThemeToggle: () => void
  onSidebarToggle: () => void
  onMobileOpen: () => void
}

const pageNames: Record<string, string> = {
  '/': 'Overview',
  '/valuation': 'Valuation',
  '/bonds': 'Bond Explorer',
  '/risk': 'Risk Analysis',
  '/analytics': 'Model Analytics',
  '/system': 'System Health',
}

export default function Header({
  theme,
  onThemeToggle,
  onSidebarToggle,
  onMobileOpen,
}: HeaderProps) {
  const location = useLocation()

  const health = useQuery({
    queryKey: ['health'],
    queryFn: getHealth,
    refetchInterval: 15000,
    retry: 1,
  })

  const online =
    !health.isError &&
    health.data?.status === 'healthy'

  const status = health.isError
    ? 'Offline'
    : health.isPending
      ? 'Connecting'
      : online
        ? 'Operational'
        : 'Degraded'

  return (
    <header className="app-header">
      <div className="header-left">
        <button
          className="icon-button desktop-menu"
          onClick={onSidebarToggle}
          aria-label="Toggle sidebar"
        >
          <PanelLeft size={20} />
        </button>

        <button
          className="icon-button mobile-menu"
          onClick={onMobileOpen}
          aria-label="Open navigation"
        >
          <Menu size={22} />
        </button>

        <div className="header-divider" />

        <div className="breadcrumb">
          <span>Workspace</span>
          <ChevronRight size={14} />
          <strong>
            {pageNames[location.pathname] || 'Workspace'}
          </strong>
        </div>
      </div>

      <div className="header-right">
        <span className="market-label">
          HISTORICAL EOD
        </span>

        <div
          className={`system-status ${
            online ? 'status-online' : 'status-offline'
          }`}
          aria-live="polite"
        >
          <span className="status-dot" />
          <span>{status}</span>
        </div>

        <div className="header-divider" />

        <button
          className="icon-button"
          onClick={onThemeToggle}
          aria-label="Toggle colour theme"
          title="Toggle colour theme"
        >
          {theme === 'light' ? (
            <Moon size={19} />
          ) : (
            <Sun size={19} />
          )}
        </button>
      </div>
    </header>
  )
}
