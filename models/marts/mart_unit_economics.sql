{{ config(materialized='view') }}

WITH billing AS (

    SELECT *
    FROM {{ ref('mart_daily_cost') }}

),

telemetry AS (

    SELECT
        provider,
        CAST(charge_date AS DATE) AS charge_date,
        CAST(api_requests AS BIGINT) AS api_requests,
        CAST(transactions AS BIGINT) AS transactions,
        CAST(active_users AS BIGINT) AS active_users,
        telemetry_source

    FROM {{ ref('demo_business_telemetry') }}

)

SELECT
    b.*,

    t.api_requests,
    t.transactions,
    t.active_users,
    t.telemetry_source,

    ROUND(
        b.total_billed_cost / NULLIF(t.transactions, 0),
        8
    ) AS cost_per_transaction,

    ROUND(
        b.total_billed_cost / NULLIF(t.api_requests, 0),
        8
    ) AS cost_per_api_request,

    ROUND(
        1000.0 * b.total_billed_cost
        / NULLIF(t.api_requests, 0),
        8
    ) AS cost_per_1000_requests,

    ROUND(
        b.total_billed_cost / NULLIF(t.active_users, 0),
        8
    ) AS cost_per_active_user

FROM billing AS b

LEFT JOIN telemetry AS t

    ON b.provider = t.provider

    AND b.charge_date = t.charge_date