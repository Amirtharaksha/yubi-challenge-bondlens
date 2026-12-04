
import {
  Activity,
  Calculator,
  ChartNoAxesCombined,
  ChevronLeft,
  ChevronRight,
  Layers,
  LayoutDashboard,
  ShieldCheck,
  X,
} from 'lucide-react'

import { NavLink } from 'react-router-dom'

interface SidebarProps {
  collapsed: boolean
  mobileOpen: boolean
  onToggle: () => void
  onClose: () => void
}

const workspaceItems = [
  {
    label: 'Overview',
    path: '/',
    icon: LayoutDashboard,
  },
  {
    label: 'Valuation',
    path: '/valuation',
    icon: Calculator,
  },
  {
    label: 'Bond Explorer',
    path: '/bonds',
    icon: Layers,
  },
  {
    label: 'Risk Analysis',
    path: '/risk',
    icon: ShieldCheck,
  },
  {
    label: 'Model Analytics',
    path: '/analytics',
    icon: ChartNoAxesCombined,
  },
]

export default function Sidebar({
  collapsed,
  mobileOpen,
  onToggle,
  onClose,
}: SidebarProps) {
  return (
    <aside
      className={[
        'app-sidebar',
        collapsed ? 'sidebar-collapsed' : '',
        mobileOpen ? 'sidebar-mobile-open' : '',
      ].join(' ')}
    >
      <div className="brand-section">
        <div className="brand-logo">
          <ChartNoAxesCombined size={23} />
        </div>

        <div className="brand-copy">
          <div className="brand-name">BondLens</div>
          <div className="brand-caption">
            FIXED INCOME INTELLIGENCE
          </div>
        </div>

        <button
          className="mobile-close"
          onClick={onClose}
          aria-label="Close navigation"
        >
          <X size={20} />
        </button>
      </div>

      <div className="sidebar-content">
        <div className="nav-group-label">
          WORKSPACE
        </div>

        <nav className="nav-group">
          {workspaceItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              title={item.label}
              onClick={onClose}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'nav-active' : ''}`
              }
            >
              <item.icon size={19} strokeWidth={1.8} />

              <span className="nav-label">
                {item.label}
              </span>
            </NavLink>
          ))}
        </nav>

        <div className="nav-divider" />

        <div className="nav-group-label">
          OPERATIONS
        </div>

        <nav className="nav-group">
          <NavLink
            to="/system"
            title="System Health"
            onClick={onClose}
            className={({ isActive }) =>
              `nav-item ${isActive ? 'nav-active' : ''}`
            }
          >
            <Activity size={19} strokeWidth={1.8} />
            <span className="nav-label">
              System Health
            </span>
          </NavLink>
        </nav>
      </div>

      <div className="sidebar-footer">
        <div className="environment-card">
          <div className="environment-title">
            <span className="environment-dot" />
            Historical environment
          </div>

          <div className="environment-caption">
            Valuation engine v1.2.0
          </div>
        </div>

        <button
          className="collapse-button"
          onClick={onToggle}
          aria-label={
            collapsed
              ? 'Expand sidebar'
              : 'Collapse sidebar'
          }
        >
          {collapsed ? (
            <ChevronRight size={18} />
          ) : (
            <>
              <ChevronLeft size={18} />
              <span>Collapse sidebar</span>
            </>
          )}
        </button>
      </div>
    </aside>
  )
}
