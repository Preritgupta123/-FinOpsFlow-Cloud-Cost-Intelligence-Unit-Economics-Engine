{{ config(materialized='table') }}

SELECT DISTINCT
    Provider,
    ServiceName,
    ServiceCategory

FROM {{ ref('stg_billing') }}