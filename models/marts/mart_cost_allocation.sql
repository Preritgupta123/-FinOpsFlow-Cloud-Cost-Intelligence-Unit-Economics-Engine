{{ config(materialized='view') }}

WITH billing AS (

    SELECT
        Provider AS provider,
        BillingCurrency AS billing_currency,

        CAST(BillingPeriodStart AS DATE) AS billing_start,

        CAST(BillingPeriodEnd AS DATE) AS billing_end,

        NULLIF(TRIM(x_CostCenter), '') AS cost_center,

        NULLIF(TRIM(x_Department), '') AS department,

        NULLIF(TRIM(x_Environment), '') AS environment,

        NULLIF(TRIM(x_Workload), '') AS workload,

        BilledCost,
        EffectiveCost

    FROM {{ ref('fct_billing') }}

),

classified AS (

    SELECT
        *,

        CASE
            WHEN cost_center IS NOT NULL
                THEN 'Cost Center: ' || cost_center

            WHEN department IS NOT NULL
                THEN 'Department: ' || department

            ELSE 'Unallocated'

        END AS allocation_target,

        CASE
            WHEN cost_center IS NOT NULL
              OR department IS NOT NULL
                THEN 'ATTRIBUTED'

            ELSE 'UNALLOCATED'

        END AS allocation_status

    FROM billing

)

SELECT
    provider,
    billing_currency,
    billing_start,
    billing_end,

    COALESCE(cost_center, 'Unallocated') AS cost_center,

    COALESCE(department, 'Unallocated') AS department,

    COALESCE(environment, 'Unknown') AS environment,

    COALESCE(workload, 'Unknown') AS workload,

    allocation_target,
    allocation_status,

    COUNT(*) AS total_records,

    SUM(BilledCost) AS total_billed_cost,

    SUM(EffectiveCost) AS known_effective_cost,

    CASE
        WHEN COUNT(*) = COUNT(EffectiveCost)
        THEN SUM(EffectiveCost)
        ELSE NULL
    END AS total_effective_cost,

    COUNT(*) - COUNT(EffectiveCost)
        AS unresolved_effective_records

FROM classified

GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10