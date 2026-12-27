{{ config(materialized='table') }}

SELECT DISTINCT
    Provider,

    CASE
        WHEN Provider = 'AWS'
            THEN 'Amazon Web Services'
        WHEN Provider = 'Azure'
            THEN 'Microsoft Azure'
        ELSE Provider
    END AS provider_name

FROM {{ ref('stg_billing') }}