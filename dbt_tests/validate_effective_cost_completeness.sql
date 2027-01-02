
{% set marts = [
    'mart_provider_cost',
    'mart_daily_cost',
    'mart_service_cost',
    'mart_cost_allocation',
    'mart_pricing_commitment',
    'mart_unit_economics',
    'mart_cost_anomaly'
] %}

WITH combined AS (

    {% for mart in marts %}

        SELECT
            '{{ mart }}' AS mart_name,
            provider,
            billing_currency,
            billing_start,
            total_records,
            unresolved_effective_records,
            known_effective_cost,
            total_effective_cost

        FROM {{ ref(mart) }}

        {% if not loop.last %}
            UNION ALL
        {% endif %}

    {% endfor %}

)

SELECT *

FROM combined

WHERE total_records IS NULL

   OR total_records <= 0

   OR unresolved_effective_records IS NULL

   OR unresolved_effective_records < 0

   OR unresolved_effective_records > total_records

   OR (
       unresolved_effective_records = 0

       AND total_effective_cost
           IS DISTINCT FROM known_effective_cost
   )

   OR (
       unresolved_effective_records > 0

       AND total_effective_cost IS NOT NULL
   )

   OR (
       unresolved_effective_records = total_records

       AND known_effective_cost IS NOT NULL
   )

   OR (
       unresolved_effective_records < total_records

       AND known_effective_cost IS NULL
   )
