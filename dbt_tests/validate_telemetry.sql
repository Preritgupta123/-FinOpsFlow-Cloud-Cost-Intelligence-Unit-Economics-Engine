WITH billing_keys AS (

    SELECT
        provider,
        charge_date,
        COUNT(*) AS billing_rows

    FROM {{ ref('mart_daily_cost') }}

    GROUP BY 1, 2

),

telemetry_keys AS (

    SELECT
        provider,
        CAST(charge_date AS DATE) AS charge_date,

        COUNT(*) AS telemetry_rows,

        COUNT(*) FILTER (
            WHERE api_requests > 0
              AND transactions > 0
              AND active_users > 0
              AND telemetry_source = 'SYNTHETIC_DEMO'
        ) AS valid_rows

    FROM {{ ref('demo_business_telemetry') }}

    GROUP BY 1, 2

)

SELECT
    b.provider AS billing_provider,
    t.provider AS telemetry_provider,
    b.charge_date AS billing_date,
    t.charge_date AS telemetry_date,
    b.billing_rows,
    t.telemetry_rows,
    t.valid_rows

FROM billing_keys AS b

FULL OUTER JOIN telemetry_keys AS t

    ON b.provider = t.provider

    AND b.charge_date = t.charge_date

WHERE COALESCE(b.billing_rows, 0) <> 1

   OR COALESCE(t.telemetry_rows, 0) <> 1

   OR COALESCE(t.valid_rows, 0) <> 1