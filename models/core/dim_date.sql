{{ config(materialized='table') }}

SELECT DISTINCT
    charge_date,

    EXTRACT(YEAR FROM charge_date) AS year,

    EXTRACT(MONTH FROM charge_date) AS month,

    EXTRACT(QUARTER FROM charge_date) AS quarter,

    EXTRACT(DAY FROM charge_date) AS day,

    STRFTIME(charge_date, '%B') AS month_name,

    STRFTIME(charge_date, '%A') AS day_name,

    STRFTIME(charge_date, '%Y-%m') AS year_month

FROM {{ ref('stg_billing') }}