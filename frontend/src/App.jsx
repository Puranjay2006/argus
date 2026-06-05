import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import FleetOverview from './pages/FleetOverview'
import ArgusInvestigation from './pages/ArgusInvestigation'
import Benchmarks from './pages/Benchmarks'
import CostIntelligence from './pages/CostIntelligence'
import ArgusItself from './pages/ArgusItself'

const NAV = [
  { to: '/', label: '⬡ Fleet', end: true },
  { to: '/investigate', label: '⟳ Investigate' },
  { to: '/benchmarks', label: '⚖ Benchmark' },
  { to: '/costs', label: '$ Costs' },
  { to: '/argus', label: '🪞 Argus Self' },
]

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen flex flex-col">
        {/* Top nav */}
        <header className="border-b border-argus-border bg-argus-panel px-6 py-3 flex items-center gap-8">
          <span className="text-argus-accent font-bold text-lg tracking-widest">ARGUS</span>
          <nav className="flex gap-6">
            {NAV.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `text-sm transition-colors ${
                    isActive
                      ? 'text-argus-accent-glow'
                      : 'text-gray-400 hover:text-gray-200'
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
          <span className="ml-auto text-xs text-gray-600">
            AI Agent Observatory · Dynatrace Track
          </span>
        </header>

        {/* Page content */}
        <main className="flex-1 p-6">
          <Routes>
            <Route path="/" element={<FleetOverview />} />
            <Route path="/investigate" element={<ArgusInvestigation />} />
            <Route path="/benchmarks" element={<Benchmarks />} />
            <Route path="/costs" element={<CostIntelligence />} />
            <Route path="/argus" element={<ArgusItself />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}
