{{ config(materialized='view') }}

SELECT
    Provider AS provider,

    BillingCurrency AS billing_currency,

    CAST(BillingPeriodStart AS DATE) AS billing_start,

    CAST(BillingPeriodEnd AS DATE) AS billing_end,

    COUNT(*) AS total_records,

    SUM(BilledCost) AS total_billed_cost,

    SUM(EffectiveCost) AS known_effective_cost,

    CASE
        WHEN COUNT(*) = COUNT(EffectiveCost)
        THEN SUM(EffectiveCost)
        ELSE NULL
    END AS total_effective_cost,

    COUNT(*) - COUNT(EffectiveCost)
        AS unresolved_effective_records,

    ROUND(
        100.0 * COUNT(EffectiveCost) / COUNT(*),
        2
    ) AS effective_cost_coverage

FROM {{ ref('fct_billing') }}

GROUP BY 1, 2, 3, 4