import PlotChart from './PlotChart'
import usePeriodData from '../hooks/usePeriodData'

function money(value, currency) {
  if (value == null) return 'Unavailable'

  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
  }).format(Number(value))
}

export default function AnomalyDetection({ selected }) {
  const { rows, loading, error } = usePeriodData(
    '/api/cost-anomaly',
    selected
  )

  if (loading) {
    return <p>Loading anomaly detection...</p>
  }

  if (error) {
    return <p className="warning">{error}</p>
  }

  if (rows.length === 0) {
    return <p>No anomaly data available.</p>
  }

  const currency = selected.billing_currency

  const daily = [...rows].sort((a, b) =>
    a.charge_date.localeCompare(b.charge_date)
  )

  const spikes = daily.filter(
    row => row.anomaly_status === 'HIGH_COST_SPIKE'
  )

  const drops = daily.filter(
    row => row.anomaly_status === 'LOW_COST_DROP'
  )

  const normal = daily.filter(
    row => row.anomaly_status === 'NORMAL'
  )

  const insufficient = daily.filter(
    row => row.anomaly_status === 'INSUFFICIENT_HISTORY'
  )

  const anomalies = [...spikes, ...drops].sort(
    (a, b) => a.charge_date.localeCompare(b.charge_date)
  )

  const metrics = [
    {
      label: 'High cost spikes',
      value: spikes.length,
      color: '#ef4444',
    },
    {
      label: 'Low cost drops',
      value: drops.length,
      color: '#60a5fa',
    },
    {
      label: 'Normal days',
      value: normal.length,
      color: '#2dd4bf',
    },
    {
      label: 'Insufficient history',
      value: insufficient.length,
      color: '#94a3b8',
    },
  ]

  function anomalyTrace(records, name, color, symbol) {
    return {
      x: records.map(row => row.charge_date),

      y: records.map(row =>
        Number(row.total_billed_cost)
      ),

      customdata: records.map(row =>
        Number(row.z_score)
      ),

      type: 'scatter',
      mode: 'markers',
      name,

      marker: {
        color,
        size: 12,
        symbol,
      },

      hovertemplate:
        '%{x}<br>Billed cost: %{y:,.2f} ' +
        currency +
        '<br>Z-score: %{customdata:.2f}' +
        '<extra></extra>',
    }
  }

  return (
    <section className="analytics-section">

      <div className="section-heading">
        <h2>Cost anomaly detection</h2>
      </div>

      <p className="section-description">
        Statistical cost monitoring using a seven-day
        historical baseline and three-sigma thresholds.
      </p>

      <div className="kpi-grid">

        {metrics.map(metric => (
          <article
            className="kpi-card"
            key={metric.label}
          >
            <p className="kpi-label">
              {metric.label}
            </p>

            <h2 style={{ color: metric.color }}>
              {metric.value}
            </h2>
          </article>
        ))}

      </div>

      <article className="chart-panel">

        <h3>Daily cost anomaly monitoring</h3>

        <PlotChart
          data={[
            {
              x: daily.map(row => row.charge_date),

              y: daily.map(row =>
                Number(row.total_billed_cost)
              ),

              type: 'scatter',
              mode: 'lines+markers',
              name: 'Actual billed cost',

              line: {
                color: '#2dd4bf',
                width: 2,
              },

              marker: {
                size: 5,
              },
            },

            {
              x: daily.map(row => row.charge_date),

              y: daily.map(row =>
                Number(row.history_days) < 7 ||
                row.rolling_mean == null
                  ? null
                  : Number(row.rolling_mean)
              ),

              type: 'scatter',
              mode: 'lines',
              name: 'Historical baseline',
              connectgaps: false,

              line: {
                color: '#94a3b8',
                width: 2,
                dash: 'dash',
              },
            },

            anomalyTrace(
              spikes,
              'High cost spike',
              '#ef4444',
              'triangle-up'
            ),

            anomalyTrace(
              drops,
              'Low cost drop',
              '#60a5fa',
              'triangle-down'
            ),
          ]}

          layout={{
            height: 400,

            margin: {
              l: 85,
              r: 25,
              t: 25,
              b: 90,
            },

            xaxis: {
              type: 'date',
              tickformat: '%d %b',
              gridcolor: '#263449',
            },

            yaxis: {
              title: {
                text: `Billed cost (${currency})`,
              },

              gridcolor: '#263449',
            },

            legend: {
              orientation: 'h',
              x: 0,
              y: -0.22,
            },

            hovermode: 'closest',
          }}
        />

      </article>

      <article className="chart-panel pricing-detail">

        <h3>
          Detected anomalies ({anomalies.length})
        </h3>

        <div className="table-wrapper">

          <table className="analytics-table">

            <thead>
              <tr>
                <th>Date</th>
                <th>Actual cost</th>
                <th>Historical baseline</th>
                <th>Cost deviation</th>
                <th>Z-score</th>
                <th>Status</th>
              </tr>
            </thead>

            <tbody>

              {anomalies.map(row => {
                const isHigh =
                  row.anomaly_status === 'HIGH_COST_SPIKE'

                const deviation =
                  Number(row.total_billed_cost) -
                  Number(row.rolling_mean)

                return (
                  <tr key={row.charge_date}>

                    <td>{row.charge_date}</td>

                    <td>
                      {money(
                        row.total_billed_cost,
                        currency
                      )}
                    </td>

                    <td>
                      {money(row.rolling_mean, currency)}
                    </td>

                    <td>
                      {money(deviation, currency)}
                    </td>

                    <td>
                      {Number(row.z_score).toFixed(2)}
                    </td>

                    <td>
                      <span className={
                        isHigh
                          ? 'anomaly-high'
                          : 'anomaly-low'
                      }>
                        {isHigh
                          ? 'High cost spike'
                          : 'Low cost drop'}
                      </span>
                    </td>

                  </tr>
                )
              })}

            </tbody>

          </table>

          {anomalies.length === 0 && (
            <p className="section-description">
              No anomalies detected in this period.
            </p>
          )}

        </div>

        <div className="warning">
          Statistical anomalies are investigation
          alerts, not confirmed waste or savings.
          Very low historical cost variance can
          produce unusually large Z-scores.
        </div>

      </article>

    </section>
  )
}