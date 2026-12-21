select * from {{ ref('mart_risk_summary') }}
where abs(gross_exposure_pct + cash_weight_pct - 100.0) > 0.00001
