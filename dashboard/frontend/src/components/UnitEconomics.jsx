import PlotChart from './PlotChart'
import usePeriodData from '../hooks/usePeriodData'

function formatCost(value, currency, digits = 5) {
  if (value == null || !Number.isFinite(Number(value))) {
    return 'Unavailable'
  }

  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Number(value))
}

function chartValue(value) {
  return value == null ? null : Number(value)
}

export default function UnitEconomics({ selected }) {
  const { rows, loading, error } = usePeriodData(
    '/api/unit-economics',
    selected
  )

  if (loading) {
    return <p>Loading unit economics...</p>
  }

  if (error) {
    return <p className="warning">{error}</p>
  }

  if (rows.length === 0) {
    return <p>No unit economics data available.</p>
  }

  const daily = [...rows].sort((a, b) =>
    a.charge_date.localeCompare(b.charge_date)
  )

  const currency = selected.billing_currency

  const totalTransactions = daily.reduce(
    (sum, row) => sum + Number(row.transactions), 0
  )

  const totalRequests = daily.reduce(
    (sum, row) => sum + Number(row.api_requests), 0
  )

  const representedRecords = daily.reduce(
    (sum, row) => sum + Number(row.total_records), 0
  )

  const uniqueDates = new Set(
    daily.map(row => row.charge_date)
  )

  const completeTelemetry =
    representedRecords === Number(selected.total_records) &&
    uniqueDates.size === daily.length &&
    daily.every(row =>
      Number(row.transactions) > 0 &&
      Number(row.api_requests) > 0 &&
      row.telemetry_source === 'SYNTHETIC_DEMO'
    )

  const billedCost = Number(selected.total_billed_cost)

  const costPerTransaction =
    completeTelemetry && totalTransactions > 0
      ? billedCost / totalTransactions
      : null

  const costPerRequest =
    completeTelemetry && totalRequests > 0
      ? billedCost / totalRequests
      : null

  const costPer1000Requests =
    costPerRequest == null
      ? null
      : costPerRequest * 1000

  const metrics = [
    {
      label: 'Cost per transaction',
      value: formatCost(costPerTransaction, currency),
      description:
        `${totalTransactions.toLocaleString('en-US')} transactions`,
    },
    {
      label: 'Cost per API request',
      value: formatCost(costPerRequest, currency, 8),
      description:
        `${totalRequests.toLocaleString('en-US')} API requests`,
    },
    {
      label: 'Cost per 1,000 requests',
      value: formatCost(costPer1000Requests, currency),
      description: 'Weighted period-level cost',
    },
    {
      label: 'Telemetry coverage',
      value: `${daily.length} days`,
      description: 'Observed business activity days',
    },
  ]

  return (
    <section className="analytics-section">

      <div className="section-heading">
        <h2>Unit economics</h2>
        <span className="demo-badge">
          SYNTHETIC DEMO
        </span>
      </div>

      <p className="section-description">
        Historical billed costs divided by simulated
        business activity.
      </p>

      {!completeTelemetry && (
        <p className="warning">
          Telemetry coverage is incomplete.
          Period-level unit costs are unavailable.
        </p>
      )}

      <div className="kpi-grid">
        {metrics.map(metric => (
          <article
            className="kpi-card"
            key={metric.label}
          >
            <p className="kpi-label">
              {metric.label}
            </p>

            <h2>{metric.value}</h2>

            <p className="kpi-description">
              {metric.description}
            </p>
          </article>
        ))}
      </div>

      <div className="chart-grid">

        <article className="chart-panel">
          <h3>Daily cost per transaction</h3>

          <PlotChart
            data={[
              {
                x: daily.map(row => row.charge_date),

                y: daily.map(row =>
                  chartValue(row.cost_per_transaction)
                ),

                type: 'scatter',
                mode: 'lines+markers',
                connectgaps: false,

                line: {
                  color: '#2dd4bf',
                  width: 3,
                },

                hovertemplate:
                  '%{x}<br>Cost: %{y:.6f} ' +
                  currency +
                  '<extra></extra>',
              },
            ]}

            layout={{
              height: 320,

              margin: {
                l: 85, r: 20, t: 20, b: 55,
              },

              xaxis: {
                type: 'date',
                tickformat: '%d %b',
                gridcolor: '#263449',
              },

              yaxis: {
                title: {
                  text: `Cost per transaction (${currency})`,
                },
                gridcolor: '#263449',
                automargin: true,
              },
            }}
          />
        </article>

        <article className="chart-panel">
          <h3>Daily cost per active user</h3>

          <PlotChart
            data={[
              {
                x: daily.map(row => row.charge_date),

                y: daily.map(row =>
                  chartValue(row.cost_per_active_user)
                ),

                type: 'scatter',
                mode: 'lines+markers',
                connectgaps: false,

                line: {
                  color: '#818cf8',
                  width: 3,
                },

                hovertemplate:
                  '%{x}<br>Cost: %{y:.6f} ' +
                  currency +
                  '<extra></extra>',
              },
            ]}

            layout={{
              height: 320,

              margin: {
                l: 85, r: 20, t: 20, b: 55,
              },

              xaxis: {
                type: 'date',
                tickformat: '%d %b',
                gridcolor: '#263449',
              },

              yaxis: {
                title: {
                  text: `Cost per user (${currency})`,
                },
                gridcolor: '#263449',
                automargin: true,
              },
            }}
          />
        </article>

      </div>

      <p className="section-description">
        Business telemetry is synthetic. These metrics
        demonstrate the calculation methodology and do
        not represent measured business performance.
      </p>

    </section>
  )
}