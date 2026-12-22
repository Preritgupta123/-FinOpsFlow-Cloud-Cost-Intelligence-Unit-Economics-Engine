SELECT
    Provider,
    BillingCurrency,
    CAST(BillingPeriodStart AS DATE) AS billing_start,
    CAST(BillingPeriodEnd AS DATE) AS billing_end,
    COUNT(*) AS total_records,
    SUM(BilledCost) AS total_billed_cost,
    SUM(EffectiveCost) AS known_effective_cost,
    COUNT(*) - COUNT(EffectiveCost) AS unresolved_records
FROM staging.billing
GROUP BY
    Provider,
    BillingCurrency,
    billing_start,
    billing_end
ORDER BY Provider;