{{ config(materialized='view') }}

WITH source_data AS (

    SELECT *
    FROM {{ source('cloud_billing', 'billing') }}

)

SELECT
    *,

    CAST(ChargePeriodStart AS DATE) AS charge_date,

    EXTRACT(YEAR FROM ChargePeriodStart) AS charge_year,

    EXTRACT(MONTH FROM ChargePeriodStart) AS charge_month,

    EffectiveCost IS NOT NULL AS effective_cost_resolved

FROM source_data