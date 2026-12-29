import { useEffect, useState } from 'react'
import PlotChart from './PlotChart'

export default function CostCharts({ selected }) {
  const [dailyCosts, setDailyCosts] = useState([])
  const [serviceCosts, setServiceCosts] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function loadCharts() {
      try {
        const [dailyResponse, serviceResponse] =
          await Promise.all([
            fetch('/api/daily-cost'),
            fetch('/api/service-cost'),
          ])

        if (!dailyResponse.ok || !serviceResponse.ok) {
          throw new Error('Unable to load cost charts')
        }

        setDailyCosts(await dailyResponse.json())
        setServiceCosts(await serviceResponse.json())

      } catch (err) {
        setError(err.message)

      } finally {
        setLoading(false)
      }
    }

    loadCharts()
  }, [])

  if (loading) {
    return <p>Loading cost visualizations...</p>
  }

  if (error) {
    return <p className="warning">{error}</p>
  }

  function matchesPeriod(row) {
    return (
      row.provider === selected.provider &&
      row.billing_currency === selected.billing_currency &&
      row.billing_start === selected.billing_start &&
      row.billing_end === selected.billing_end
    )
  }

  const daily = dailyCosts
    .filter(matchesPeriod)
    .sort((a, b) =>
      a.charge_date.localeCompare(b.charge_date)
    )

  const services = serviceCosts
    .filter(matchesPeriod)
    .sort((a, b) =>
      Number(b.total_billed_cost) -
      Number(a.total_billed_cost)
    )
    .slice(0, 10)
    .reverse()

  const currency = selected.billing_currency

  const currencySymbol =
    currency === 'USD' ? '$' : `${currency} `

  return (
    <section className="chart-grid">

      <article className="chart-panel">

        <h3>Daily cost trend</h3>

        <p className="chart-description">
          {selected.provider} · {daily.length} observed days
        </p>

        <PlotChart
          data={[
            {
              x: daily.map(row => row.charge_date),

              y: daily.map(row =>
                Number(row.total_billed_cost)
              ),

              type: 'scatter',
              mode: 'lines+markers',
              name: 'Billed cost',

              line: {
                color: '#2dd4bf',
                width: 3,
              },

              marker: {
                size: 5,
              },

              hovertemplate:
                `%{x}<br>Billed cost: ${currencySymbol}%{y:,.2f}<extra></extra>`,
            },

            {
              x: daily.map(row => row.charge_date),

              y: daily.map(row =>
                row.total_effective_cost == null
                  ? null
                  : Number(row.total_effective_cost)
              ),

              type: 'scatter',
              mode: 'lines',
              name: 'Effective cost',
              connectgaps: false,

              line: {
                color: '#818cf8',
                width: 2,
                dash: 'dot',
              },

              hovertemplate:
                `%{x}<br>Effective cost: ${currencySymbol}%{y:,.2f}<extra></extra>`,
            },
          ]}

          layout={{
            height: 350,

            margin: {
              l: 75,
              r: 20,
              t: 20,
              b: 70,
            },

            xaxis: {
              type: 'date',
              gridcolor: '#263449',
              tickformat: '%d %b',
            },

            yaxis: {
              title: { text: `Cost (${currency})` },
              gridcolor: '#263449',
              tickprefix: currencySymbol,
            },

            legend: {
              orientation: 'h',
              x: 0,
              y: -0.23,
            },

            hovermode: 'x unified',
          }}
        />

        {selected.unresolved_effective_records > 0 && (
          <p className="chart-description">
            Missing effective costs are shown as gaps,
            not zero. Billed costs remain available.
          </p>
        )}

      </article>

      <article className="chart-panel">

        <h3>Top services by billed cost</h3>

        <p className="chart-description">
          Top {services.length} service and category combinations
        </p>

        <PlotChart

          data={[
            {
              x: services.map(row =>
                Number(row.total_billed_cost)
              ),

              y: services.map(row =>
                `${row.service_name || 'Unknown'} (${row.service_category || 'Unknown'})`
              ),

              type: 'bar',
              orientation: 'h',

              marker: {
                color: '#14b8a6',
              },

              hovertemplate:
                `%{y}<br>Billed cost: ${currencySymbol}%{x:,.2f}<extra></extra>`,
            },
          ]}

          layout={{
            height: 350,

            margin: {
              l: 20,
              r: 25,
              t: 20,
              b: 55,
            },

            xaxis: {
              title: { text: `Billed cost (${currency})` },
              gridcolor: '#263449',
              tickprefix: currencySymbol,
              automargin: true,
            },

            yaxis: {
              automargin: true,
            },
          }}
        />

      </article>

    </section>
  )
}