import PlotChart from './PlotChart'
import usePeriodData from '../hooks/usePeriodData'

function money(value, currency) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
  }).format(value)
}

export default function CostAllocation({ selected }) {
  const { rows, loading, error } = usePeriodData(
    '/api/cost-allocation',
    selected
  )

  if (loading) {
    return <p>Loading cost allocation...</p>
  }

  if (error) {
    return <p className="warning">{error}</p>
  }

  if (rows.length === 0) {
    return <p>No allocation data available.</p>
  }

  const currency = selected.billing_currency

  const positiveRows = rows.filter(
    row => Number(row.total_billed_cost) > 0
  )

  const negativeRows = rows.filter(
    row => Number(row.total_billed_cost) < 0
  )

  const positiveCost = positiveRows.reduce(
    (sum, row) => sum + Number(row.total_billed_cost),
    0
  )

  const negativeCost = negativeRows.reduce(
    (sum, row) => sum + Number(row.total_billed_cost),
    0
  )

  const netCost = Number(selected.total_billed_cost)

  const attributedCost = positiveRows
    .filter(row => row.allocation_status === 'ATTRIBUTED')
    .reduce(
      (sum, row) => sum + Number(row.total_billed_cost),
      0
    )

  const attributionRate =
    positiveCost > 0
      ? attributedCost / positiveCost * 100
      : null

  // Sankey nodes and connections
  const nodes = []
  const nodeIndexes = new Map()
  const links = new Map()

  function addNode(key, label, color) {
    if (!nodeIndexes.has(key)) {
      nodeIndexes.set(key, nodes.length)
      nodes.push({ label, color })
    }

    return nodeIndexes.get(key)
  }

  function addLink(source, target, value, color) {
    const key = `${source}|${target}`

    if (links.has(key)) {
      links.get(key).value += value
    } else {
      links.set(key, {
        source,
        target,
        value,
        color,
      })
    }
  }

  const providerNode = addNode(
    `provider:${selected.provider}`,
    selected.provider,
    '#818cf8'
  )

  positiveRows.forEach(row => {
    const cost = Number(row.total_billed_cost)

    const attributed =
      row.allocation_status === 'ATTRIBUTED'

    const status = attributed
      ? 'Attributed'
      : 'Unallocated'

    const target = row.allocation_target || 'Unallocated'

    const nodeColor = attributed
      ? '#14b8a6'
      : '#f59e0b'

    const linkColor = attributed
      ? 'rgba(20,184,166,0.35)'
      : 'rgba(245,158,11,0.35)'

    const statusNode = addNode(
      `status:${status}`,
      status,
      nodeColor
    )

    const targetNode = addNode(
      `target:${status}:${target}`,
      target,
      nodeColor
    )

    addLink(
      providerNode,
      statusNode,
      cost,
      linkColor
    )

    addLink(
      statusNode,
      targetNode,
      cost,
      linkColor
    )
  })

  const flows = [...links.values()]

  const metrics = [
    {
      label: 'Positive allocation groups',
      value: money(positiveCost, currency),
    },
    {
      label: 'Negative allocation groups',
      value: money(negativeCost, currency),
    },
    {
      label: 'Net billed cost',
      value: money(netCost, currency),
    },
    {
      label: 'Positive cost attribution',
      value: attributionRate == null
        ? 'Unavailable'
        : `${attributionRate.toFixed(2)}%`,
    },
  ]

  return (
    <section className="analytics-section">

      <div className="section-heading">
        <h2>Cost allocation</h2>
      </div>

      <p className="section-description">
        Distribution of billed costs by ownership
        and allocation targets.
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

        <h3>Cloud expenditure allocation</h3>

        <p className="chart-description">
          Provider → Allocation status → Allocation target
        </p>

        {flows.length > 0 ? (
          <PlotChart
            data={[
              {
                type: 'sankey',
                orientation: 'h',
                arrangement: 'snap',

                valueformat: ',.2f',
                valuesuffix: ` ${currency}`,

                node: {
                  pad: 22,
                  thickness: 20,

                  label: nodes.map(node => node.label),
                  color: nodes.map(node => node.color),

                  line: {
                    color: '#334155',
                    width: 0.5,
                  },

                  hovertemplate:
                    '%{label}<br>' +
                    '%{value:,.2f} ' +
                    currency +
                    '<extra></extra>',
                },

                link: {
                  source: flows.map(link => link.source),
                  target: flows.map(link => link.target),
                  value: flows.map(link => link.value),
                  color: flows.map(link => link.color),

                  hovertemplate:
                    '%{source.label} → %{target.label}' +
                    '<br>%{value:,.2f} ' +
                    currency +
                    '<extra></extra>',
                },
              },
            ]}

            layout={{
              height: Math.max(400, nodes.length * 24),

              margin: {
                l: 25,
                r: 25,
                t: 25,
                b: 25,
              },

              font: {
                color: '#e2e8f0',
                size: 13,
              },
            }}
          />
        ) : (
          <p>No positive allocation flows available.</p>
        )}

        <p className="chart-description">
          Sankey flows include positive net allocation
          groups only. Negative groups are displayed
          separately above. These are aggregated billing
          amounts, not gross transaction-level charges.
        </p>

        {attributionRate !== null &&
          attributionRate < 100 && (
          <div className="warning">
            Some positive billed costs could not be
            attributed to a cost center or department.
            Missing ownership information has been
            preserved as Unallocated.
          </div>
        )}

      </article>

    </section>
  )
}