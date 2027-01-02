
WITH classified AS (

    SELECT
        Provider AS provider,

        BillingCurrency AS billing_currency,

        CAST(BillingPeriodStart AS DATE) AS billing_start,

        CAST(BillingPeriodEnd AS DATE) AS billing_end,

        COALESCE(

            'Cost Center: '
                || NULLIF(TRIM(x_CostCenter), ''),

            'Department: '
                || NULLIF(TRIM(x_Department), ''),

            'Unallocated'

        ) AS allocation_target,

        BilledCost,

        EffectiveCost

    FROM {{ ref('fct_billing') }}

),

expected AS (

    SELECT
        provider,
        billing_currency,
        billing_start,
        billing_end,
        allocation_target,

        CASE

            WHEN allocation_target = 'Unallocated'
                THEN 'UNALLOCATED'

            ELSE 'ATTRIBUTED'

        END AS allocation_status,

        COUNT(*) AS total_records,

        SUM(BilledCost) AS total_billed_cost,

        SUM(EffectiveCost) AS known_effective_cost,

        COUNT(*) - COUNT(EffectiveCost)
            AS unresolved_effective_records

    FROM classified

    GROUP BY 1, 2, 3, 4, 5, 6

),

actual AS (

    SELECT
        provider,
        billing_currency,
        billing_start,
        billing_end,
        allocation_target,
        allocation_status,

        SUM(total_records) AS total_records,

        SUM(total_billed_cost) AS total_billed_cost,

        SUM(known_effective_cost) AS known_effective_cost,

        SUM(unresolved_effective_records)
            AS unresolved_effective_records

    FROM {{ ref('mart_cost_allocation') }}

    GROUP BY 1, 2, 3, 4, 5, 6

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
