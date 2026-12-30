import { useEffect, useState } from 'react'
import './App.css'
import CostCharts from './components/CostChart'
import UnitEconomics from './components/UnitEconomics'
import CostAllocation from './components/CostAllocation'
import PricingCommitment from './components/PricingCommitment'
import AnomalyDetection from './components/AnomalyDetection'

function formatCurrency(value, currency = 'USD') {
  if (value === null || value === undefined) {
    return 'Unavailable'
  }

  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
  }).format(Number(value))
}

function formatNumber(value) {
  return value == null
    ? 'Unavailable'
    : Number(value).toLocaleString('en-US')
}

function formatPeriod(value) {
  return new Intl.DateTimeFormat('en-US', {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${value}T00:00:00Z`))
}

function periodKey(row) {
  return [
    row.provider,
    row.billing_currency,
    row.billing_start,
    row.billing_end,
  ].join('|')
}

function KpiCard({ label, value, description }) {
  return (
    <article className="kpi-card">
      <p className="kpi-label">{label}</p>
      <h2>{value}</h2>
      <p className="kpi-description">{description}</p>
    </article>
  )
}

function App() {
  const [health, setHealth] = useState(null)
  const [providers, setProviders] = useState([])
  const [selectedPeriod, setSelectedPeriod] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function loadData() {
      try {
        const [healthResponse, providerResponse] =
          await Promise.all([
            fetch('/api/health'),
            fetch('/api/provider-summary'),
          ])

        if (!healthResponse.ok || !providerResponse.ok) {
          throw new Error('Unable to fetch warehouse data')
        }

        const healthData = await healthResponse.json()
        const providerData = await providerResponse.json()

        setHealth(healthData)
        setProviders(providerData)

        if (providerData.length > 0) {
          setSelectedPeriod(periodKey(providerData[0]))
        }

      } catch (err) {
        setError(err.message)

      } finally {
        setLoading(false)
      }
    }

    loadData()
  }, [])

  if (loading) {
    return <div className="status-screen">Loading FinOpsFlow...</div>
  }

  if (error) {
    return <div className="status-screen">Connection error: {error}</div>
  }

  const selected = providers.find(
    row => periodKey(row) === selectedPeriod
  )

  if (!selected) {
    return <div className="status-screen">No billing data available.</div>
  }

  const currency = selected.billing_currency
  const coverage = Number(selected.effective_cost_coverage)

  return (
    <div className="dashboard">

      <header className="dashboard-header">
        <div>
          <h1>FinOps<span>Flow</span></h1>
          <p>Cloud Cost Intelligence & Unit Economics</p>
        </div>

        <div className="connection-status">
          <span className="status-dot"></span>
          Warehouse connected
        </div>
      </header>

      <main className="dashboard-content">

        <section className="overview-header">
          <div>
            <h2>Cost overview</h2>
            <p>
              {formatNumber(health.billing_records)}
              {' '}unified warehouse records
            </p>
          </div>

          <div className="filter-group">
            <label htmlFor="billing-period">
              Provider and billing period
            </label>

            <select
              id="billing-period"
              value={selectedPeriod}
              onChange={event => setSelectedPeriod(event.target.value)}
            >
              {providers.map(row => (
                <option
                  key={periodKey(row)}
                  value={periodKey(row)}
                >
                  {row.provider} — {formatPeriod(row.billing_start)}
                  {' '}({row.billing_currency})
                </option>
              ))}
            </select>
          </div>
        </section>

        <section className="kpi-grid">

          <KpiCard
            label="Total Billed Cost"
            value={formatCurrency(
              selected.total_billed_cost, currency
            )}
            description="Provider-reported charges"
          />

          <KpiCard
            label="Total Effective Cost"
            value={formatCurrency(
              selected.total_effective_cost, currency
            )}
            description={
              selected.total_effective_cost == null
                ? 'Incomplete effective cost data'
                : 'Complete effective cost coverage'
            }
          />

          <KpiCard
            label="Billing Records"
            value={formatNumber(selected.total_records)}
            description={`${selected.provider} billing line items`}
          />

          <KpiCard
            label="Effective Cost Coverage"
            value={`${coverage.toFixed(2)}%`}
            description="Record-level completeness"
          />

        </section>

        <section className="quality-panel">

          <h3>Financial data quality</h3>

          <div className="coverage-header">
            <span>Effective cost record coverage</span>
            <strong>{coverage.toFixed(2)}%</strong>
          </div>

          <div className="progress-track">
            <div
              className="progress-fill"
              style={{ width: `${coverage}%` }}
            />
          </div>

          <div className="quality-grid">

            <div>
              <p>Known effective cost subtotal</p>
              <strong>
                {formatCurrency(
                  selected.known_effective_cost,
                  currency
                )}
              </strong>
            </div>

            <div>
              <p>Unresolved effective cost records</p>
              <strong>
                {formatNumber(
                  selected.unresolved_effective_records
                )}
              </strong>
            </div>

          </div>

          {selected.unresolved_effective_records > 0 && (
            <div className="warning">
              Total effective cost is unavailable because
              some billing records have unresolved
              effective costs. The known subtotal is
              not a complete total.
            </div>
          )}

        </section>
        
        <CostCharts selected={selected} />
        <UnitEconomics selected={selected} />
        <CostAllocation selected={selected} />
        <PricingCommitment selected={selected} />
        <AnomalyDetection selected={selected} />
        <footer>
          FinOpsFlow · Historical billing data · DuckDB + dbt
        </footer>

      </main>
    </div>
  )
}

export default App