
WITH expected AS (

    SELECT
        b.provider,
        b.billing_currency,
        b.billing_start,
        b.billing_end,
        b.charge_date,
        b.total_billed_cost,

        CAST(t.transactions AS BIGINT) AS transactions,
        CAST(t.api_requests AS BIGINT) AS api_requests,
        CAST(t.active_users AS BIGINT) AS active_users,

        t.telemetry_source,

        ROUND(
            b.total_billed_cost
            / NULLIF(CAST(t.transactions AS BIGINT), 0),
            8
        ) AS cost_per_transaction,

        ROUND(
            b.total_billed_cost
            / NULLIF(CAST(t.api_requests AS BIGINT), 0),
            8
        ) AS cost_per_api_request,

        ROUND(
            1000.0 * b.total_billed_cost
            / NULLIF(CAST(t.api_requests AS BIGINT), 0),
            8
        ) AS cost_per_1000_requests,

        ROUND(
            b.total_billed_cost
            / NULLIF(CAST(t.active_users AS BIGINT), 0),
            8
        ) AS cost_per_active_user

    FROM {{ ref('mart_daily_cost') }} AS b

    LEFT JOIN {{ ref('demo_business_telemetry') }} AS t

        ON b.provider = t.provider

        AND b.charge_date = CAST(t.charge_date AS DATE)

),

actual AS (

    SELECT
        provider,
        billing_currency,
        billing_start,
        billing_end,
        charge_date,
        total_billed_cost,
        transactions,
        api_requests,
        active_users,
        telemetry_source,
        cost_per_transaction,
        cost_per_api_request,
        cost_per_1000_requests,
        cost_per_active_user

    FROM {{ ref('mart_unit_economics') }}

),

missing AS (

    SELECT * FROM expected
    EXCEPT ALL
    SELECT * FROM actual

),

unexpected AS (

    SELECT * FROM actual
    EXCEPT ALL
    SELECT * FROM expected

)

SELECT * FROM missing

UNION ALL

SELECT * FROM unexpected
