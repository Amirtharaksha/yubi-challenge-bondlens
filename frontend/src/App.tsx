
import {
  Navigate,
  Route,
  Routes,
} from 'react-router-dom'

import AppLayout from './layouts/AppLayout'

import Dashboard from './pages/Dashboard'
import Valuation from './pages/Valuation'
import BondExplorer from './pages/BondExplorer'
import RiskAnalysis from './pages/RiskAnalysis'
import ModelAnalytics from './pages/ModelAnalytics'
import SystemHealth from './pages/SystemHealth'

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>

        <Route
          index
          element={<Dashboard />}
        />

        <Route
          path="/valuation"
          element={<Valuation />}
        />

        <Route
          path="/bonds"
          element={<BondExplorer />}
        />

        <Route
          path="/risk"
          element={<RiskAnalysis />}
        />

        <Route
          path="/analytics"
          element={<ModelAnalytics />}
        />

        <Route
          path="/system"
          element={<SystemHealth />}
        />

        <Route
          path="*"
          element={<Navigate to="/" replace />}
        />

      </Route>
    </Routes>
  )
}
