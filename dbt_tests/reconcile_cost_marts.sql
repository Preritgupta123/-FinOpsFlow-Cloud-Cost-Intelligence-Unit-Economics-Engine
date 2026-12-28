{% set marts = [
    'mart_provider_cost',
    'mart_daily_cost',
    'mart_service_cost',
    'mart_cost_allocation',
    'mart_pricing_commitment',
    'mart_cost_anomaly'
] %}

WITH source_totals AS (

    SELECT
        Provider AS provider,
        BillingCurrency AS billing_currency,
        CAST(BillingPeriodStart AS DATE) AS billing_start,
        CAST(BillingPeriodEnd AS DATE) AS billing_end,
        COUNT(*) AS records,
        SUM(BilledCost) AS billed_cost,
        SUM(EffectiveCost) AS known_effective_cost,
        COUNT(*) - COUNT(EffectiveCost) AS unresolved

    FROM {{ source('cloud_billing', 'billing') }}

    GROUP BY 1, 2, 3, 4

),

expected AS (

    SELECT
        names.mart,
        source_totals.*

    FROM source_totals

    CROSS JOIN (
        VALUES

        {% for mart in marts %}

            ('{{ mart }}')

            {% if not loop.last %},{% endif %}

        {% endfor %}

    ) AS names(mart)

),

actual AS (

    {% for mart in marts %}

        SELECT
            '{{ mart }}' AS mart,
            provider,
            billing_currency,
            billing_start,
            billing_end,
            SUM(total_records) AS records,
            SUM(total_billed_cost) AS billed_cost,
            SUM(known_effective_cost) AS known_effective_cost,
            SUM(unresolved_effective_records) AS unresolved

        FROM {{ ref(mart) }}

        GROUP BY 2, 3, 4, 5

        {% if not loop.last %}
            UNION ALL
        {% endif %}

    {% endfor %}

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