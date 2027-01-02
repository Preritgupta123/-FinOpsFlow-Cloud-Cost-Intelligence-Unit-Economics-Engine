
WITH daily AS (

    SELECT *
    FROM {{ ref('mart_daily_cost') }}

),

history AS (

    SELECT
        d.provider,
        d.billing_currency,
        d.billing_start,
        d.billing_end,
        d.charge_date,
        d.total_billed_cost,

        COUNT(h.charge_date) AS previous_days,

        AVG(
            CAST(h.total_billed_cost AS DOUBLE)
        ) AS expected_mean,

        STDDEV_SAMP(
            CAST(h.total_billed_cost AS DOUBLE)
        ) AS expected_stddev

    FROM daily AS d

    LEFT JOIN daily AS h

        ON d.provider = h.provider

        AND d.billing_currency = h.billing_currency

        AND d.billing_start = h.billing_start

        AND d.billing_end = h.billing_end

        AND h.charge_date BETWEEN
            d.charge_date - INTERVAL '7 days'
            AND d.charge_date - INTERVAL '1 day'

    GROUP BY 1, 2, 3, 4, 5, 6

),

scored AS (

    SELECT
        *,

        CASE
            WHEN previous_days = 7
             AND expected_stddev > 0

            THEN (
                CAST(total_billed_cost AS DOUBLE)
                - expected_mean
            ) / expected_stddev

            ELSE NULL

        END AS expected_z_score

    FROM history

),

expected AS (

    SELECT
        *,

        CASE

            WHEN previous_days < 7
                THEN 'INSUFFICIENT_HISTORY'

            WHEN expected_stddev = 0
                THEN 'ZERO_VARIANCE'

            WHEN expected_z_score >= 3
                THEN 'HIGH_COST_SPIKE'

            WHEN expected_z_score <= -3
                THEN 'LOW_COST_DROP'

            ELSE 'NORMAL'

        END AS expected_status

    FROM scored

)

SELECT
    e.*,
    a.z_score AS actual_z_score,
    a.anomaly_status AS actual_status

FROM expected AS e

LEFT JOIN {{ ref('mart_cost_anomaly') }} AS a

    ON e.provider = a.provider

    AND e.billing_currency = a.billing_currency

    AND e.billing_start = a.billing_start

    AND e.billing_end = a.billing_end

    AND e.charge_date = a.charge_date

WHERE a.anomaly_status IS DISTINCT FROM e.expected_status

   OR (
       (a.z_score IS NULL)
       IS DISTINCT FROM
       (e.expected_z_score IS NULL)
   )

   OR (
       ABS(a.z_score - e.expected_z_score)

       > 0.000001 * GREATEST(
           1.0,
           ABS(e.expected_z_score)
       )
   )
