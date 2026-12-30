import { useEffect, useState } from 'react'

export default function usePeriodData(endpoint, selected) {
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    const controller = new AbortController()

    async function loadData() {
      try {
        const response = await fetch(endpoint, {
          signal: controller.signal,
        })

        if (!response.ok) {
          throw new Error(`Unable to load ${endpoint}`)
        }

        const result = await response.json()

        if (!controller.signal.aborted) {
          setData(result)
          setError(null)
        }

      } catch (err) {
        if (err.name !== 'AbortError') {
          setError(err.message)
        }

      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    loadData()

    return () => controller.abort()

  }, [endpoint])

  const rows = data.filter(row =>
    row.provider === selected.provider &&
    row.billing_currency === selected.billing_currency &&
    row.billing_start === selected.billing_start &&
    row.billing_end === selected.billing_end
  )

  return { rows, loading, error }
}