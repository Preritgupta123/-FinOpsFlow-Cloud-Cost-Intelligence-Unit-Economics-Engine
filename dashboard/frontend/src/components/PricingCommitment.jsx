import PlotChart from './PlotChart'
import usePeriodData from '../hooks/usePeriodData'

function money(value, currency) {
  if (value == null) return 'Unavailable'

  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
  }).format(Number(value))
}

export default function PricingCommitment({ selected }) {
  const { rows, loading, error } = usePeriodData(
    '/api/pricing-commitment',
    selected
  )

  if (loading) {
    return <p>Loading pricing analysis...</p>
  }

  if (error) {
    return <p className="warning">{error}</p>
  }

  if (rows.length === 0) {
    return <p>No pricing data available.</p>
  }

  const currency = selected.billing_currency

  const categoryCosts = new Map()

  rows.forEach(row => {
    const category =
      row.pricing_category || 'Unclassified'

    const cost = Number(row.total_billed_cost)

    categoryCosts.set(
      category,
      (categoryCosts.get(category) || 0) + cost
    )
  })

  const preferredOrder = [
    'Standard',
    'Committed',
    'Dynamic',
    'Unclassified',
  ]

  const categories = [
    ...preferredOrder.filter(category =>
      categoryCosts.has(category)
    ),

    ...[...categoryCosts.keys()].filter(category =>
      !preferredOrder.includes(category)
    ),
  ]

  const amounts = categories.map(
    category => categoryCosts.get(category)
  )

  const totalBilled = Number(selected.total_billed_cost)

  const committedCost =
    categoryCosts.get('Committed') || 0

  const standardCost =
    categoryCosts.get('Standard') || 0

  const dynamicCost =
    categoryCosts.get('Dynamic') || 0

  const metrics = [
    {
      label: 'Standard pricing',
      value: money(standardCost, currency),
    },
    {
      label: 'Committed pricing',
      value: money(committedCost, currency),
    },
    {
      label: 'Dynamic pricing',
      value: money(dynamicCost, currency),
    },
    {
      label: 'Net billed cost',
      value: money(totalBilled, currency),
    },
  ]

  return (
    <section className="analytics-section">

      <div className="section-heading">
        <h2>Pricing and commitment analysis</h2>
      </div>

      <p className="section-description">
        Billed expenditure by cloud pricing category.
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

            <h2>{metric.value}</h2>
          </article>
        ))}
      </div>

      <article className="chart-panel">

        <h3>Billed cost waterfall</h3>

        <p className="chart-description">
          Pricing category contributions to net billed cost
        </p>

        <PlotChart
          data={[
            {
              type: 'waterfall',

              orientation: 'v',

              x: [...categories, 'Net billed cost'],

              y: [...amounts, 0],

              measure: [
                ...categories.map(() => 'relative'),
                'total',
              ],

              text: [
                ...amounts.map(value =>
                  money(value, currency)
                ),
                money(totalBilled, currency),
              ],

              textposition: 'outside',

              connector: {
                line: {
                  color: '#64748b',
                  width: 1,
                  dash: 'dot',
                },
              },

              increasing: {
                marker: {
                  color: '#14b8a6',
                },
              },

              decreasing: {
                marker: {
                  color: '#ef4444',
                },
              },

              totals: {
                marker: {
                  color: '#818cf8',
                },
              },

              hovertemplate:
                '%{x}<br>%{text}<extra></extra>',
            },
          ]}

          layout={{
            height: 420,

            margin: {
              l: 85,
              r: 30,
              t: 45,
              b: 70,
            },

            showlegend: false,

            yaxis: {
              title: {
                text: `Billed cost (${currency})`,
              },

              gridcolor: '#263449',

              tickprefix:
                currency === 'USD' ? '$' : '',

              automargin: true,
            },

            xaxis: {
              automargin: true,
            },
          }}
        />

        <p className="chart-description">
          Positive categories increase the running total;
          negative categories reduce it. The final bar
          represents the accumulated billed cost.
        </p>

      </article>

      <article className="chart-panel pricing-detail">

        <h3>Pricing and commitment details</h3>

        <div className="table-wrapper">

          <table className="analytics-table">

            <thead>
              <tr>
                <th>Pricing</th>
                <th>Charge category</th>
                <th>Commitment type</th>
                <th>Commitment status</th>
                <th>Records</th>
                <th>Billed cost</th>
                <th>Known effective cost</th>
                <th>Unresolved records</th>
              </tr>
            </thead>

            <tbody>

              {rows.map((row, index) => (
                <tr key={index}>

                  <td>
                    {row.pricing_category || 'Unclassified'}
                  </td>

                  <td>
                    {row.charge_category || 'Unknown'}
                  </td>

                  <td>
                    {row.commitment_type || '—'}
                  </td>

                  <td>
                    {row.commitment_status || '—'}
                  </td>

                  <td>
                    {Number(row.total_records)
                      .toLocaleString('en-US')}
                  </td>

                  <td>
                    {money(
                      row.total_billed_cost,
                      currency
                    )}
                  </td>

                  <td>
                    {money(
                      row.known_effective_cost,
                      currency
                    )}
                  </td>

                  <td>
                    {Number(
                      row.unresolved_effective_records
                    ).toLocaleString('en-US')}
                  </td>

                </tr>
              ))}

            </tbody>

          </table>

        </div>

        <div className="warning">
          This analysis reports pricing category costs
          and commitment information. It does not
          estimate realized savings because list,
          contracted and effective cost information
          is not fully available across both providers.
        </div>

      </article>

    </section>
  )
}