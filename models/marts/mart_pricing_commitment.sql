{{ config(materialized='view') }}

SELECT
    Provider AS provider,

    BillingCurrency AS billing_currency,

    CAST(BillingPeriodStart AS DATE) AS billing_start,

    CAST(BillingPeriodEnd AS DATE) AS billing_end,

    COALESCE(
        PricingCategory,
        'Unclassified'
    ) AS pricing_category,

    ChargeCategory AS charge_category,

    COALESCE(
        CommitmentDiscountType,
        'Not reported'
    ) AS commitment_type,

    COALESCE(
        CommitmentDiscountStatus,
        'Not reported'
    ) AS commitment_status,

    COUNT(*) AS total_records,

    SUM(BilledCost) AS total_billed_cost,

    SUM(ListCost) AS known_list_cost,

    SUM(ContractedCost) AS known_contracted_cost,

    SUM(EffectiveCost) AS known_effective_cost,

    CASE
        WHEN COUNT(*) = COUNT(EffectiveCost)
        THEN SUM(EffectiveCost)
        ELSE NULL
    END AS total_effective_cost,

    COUNT(*) - COUNT(ListCost)
        AS unresolved_list_cost_records,

    COUNT(*) - COUNT(ContractedCost)
        AS unresolved_contracted_cost_records,

    COUNT(*) - COUNT(EffectiveCost)
        AS unresolved_effective_records

FROM {{ ref('fct_billing') }}

GROUP BY 1, 2, 3, 4, 5, 6, 7, 8