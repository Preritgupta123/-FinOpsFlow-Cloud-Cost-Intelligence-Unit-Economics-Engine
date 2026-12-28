{{ config(materialized='view') }}

WITH baseline AS (

    SELECT
        *,

        COUNT(*) OVER history AS history_days,

        MIN(charge_date) OVER history
            AS history_start,

        AVG(
            CAST(total_billed_cost AS DOUBLE)
        ) OVER history AS rolling_mean,

        STDDEV_SAMP(
            CAST(total_billed_cost AS DOUBLE)
        ) OVER history AS rolling_stddev

    FROM {{ ref('mart_daily_cost') }}

    WINDOW history AS (

        PARTITION BY
            provider,
            billing_currency,
            billing_start,
            billing_end

        ORDER BY charge_date

        ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING

    )

),

scored AS (

    SELECT
        *,

        CASE

            WHEN history_days = 7

             AND DATE_DIFF(
                 'day',
                 history_start,
                 charge_date
             ) = 7

             AND rolling_stddev > 0

            THEN (
                CAST(total_billed_cost AS DOUBLE)
                - rolling_mean
            ) / rolling_stddev

            ELSE NULL

        END AS z_score

    FROM baseline

)

SELECT
    *,

    CASE

        WHEN history_days < 7

          OR DATE_DIFF(
              'day',
              history_start,
              charge_date
          ) <> 7

            THEN 'INSUFFICIENT_HISTORY'

        WHEN rolling_stddev = 0

            THEN 'ZERO_VARIANCE'

        WHEN z_score >= 3

            THEN 'HIGH_COST_SPIKE'

        WHEN z_score <= -3

            THEN 'LOW_COST_DROP'

        ELSE 'NORMAL'

    END AS anomaly_status

FROM scored