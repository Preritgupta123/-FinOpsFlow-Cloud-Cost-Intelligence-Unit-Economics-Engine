import { useEffect, useRef } from 'react'
import Plotly from 'plotly.js-dist-min'

export default function PlotChart({ data, layout }) {
  const chartRef = useRef(null)

  useEffect(() => {
    const element = chartRef.current

    if (!element) return

    Plotly.react(
      element,
      data,
      {
        autosize: true,
        paper_bgcolor: 'transparent',
        plot_bgcolor: 'transparent',

        font: {
          family: 'Segoe UI, Arial, sans-serif',
          color: '#94a3b8',
          size: 12,
        },

        ...layout,
      },
      {
        responsive: true,
        displaylogo: false,
      }
    )
  }, [data, layout])

  useEffect(() => {
    const element = chartRef.current

    return () => {
      if (element) {
        Plotly.purge(element)
      }
    }
  }, [])

  return (
    <div
      ref={chartRef}
      className="plotly-chart"
    />
  )
}