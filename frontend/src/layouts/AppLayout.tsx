
import { useEffect, useState } from 'react'
import { Outlet } from 'react-router-dom'

import Sidebar from '../components/layout/Sidebar'
import Header from '../components/layout/Header'

import './AppLayout.css'

type Theme = 'light' | 'dark'

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  const [theme, setTheme] = useState<Theme>(() => {
    return localStorage.getItem('bondlens-theme') === 'dark'
      ? 'dark'
      : 'light'
  })

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('bondlens-theme', theme)
  }, [theme])

  function toggleTheme() {
    setTheme((previous) =>
      previous === 'light' ? 'dark' : 'light',
    )
  }

  function toggleSidebar() {
    setCollapsed((previous) => !previous)
  }

  return (
    <div className="app-shell">
      {mobileOpen && (
        <button
          className="mobile-overlay"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onToggle={toggleSidebar}
        onClose={() => setMobileOpen(false)}
      />

      <div className="app-main">
        <Header
          theme={theme}
          onThemeToggle={toggleTheme}
          onSidebarToggle={toggleSidebar}
          onMobileOpen={() => setMobileOpen(true)}
        />

        <main className="page-content">
          <Outlet />
        </main>

        <footer className="app-footer">
          <span>
            BondLens · Fixed Income Valuation & Risk
            Intelligence
          </span>

          <span>Yubi Engineering Challenge</span>
        </footer>
      </div>
    </div>
  )
}
