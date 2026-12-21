-- Each row is a blocking exception. Operational thresholds here are internal demo policy.
select 'LIFECYCLE_' || lifecycle_status as control_id, trade_id as entity_id, portfolio_id
from {{ ref('fct_trade_controls') }} where lifecycle_status <> 'OK'
union all
select 'SETTLEMENT_' || settlement_status, trade_id, portfolio_id
from {{ ref('fct_trade_controls') }} where settlement_status not in ('SETTLED','PENDING')
union all
select 'PRICE_MISSING_OR_STALE',security_id,portfolio_id
from {{ ref('fct_positions') }} where close_price_cents is null
union all
select 'CUSTODY_POSITION_BREAK',security_id,portfolio_id
from {{ ref('fct_positions') }} where custody_qty is null or position_break_qty <> 0
union all
select 'CUSTODY_CASH_BREAK',portfolio_id,portfolio_id
from {{ ref('fct_cash') }} where custody_cash_cents is null or cash_break_cents <> 0
union all
select 'NEGATIVE_POSITION',security_id,portfolio_id
from {{ ref('fct_positions') }} where trade_date_qty < 0 or settled_qty < 0
union all
select 'NONPOSITIVE_NAV',portfolio_id,portfolio_id
from {{ ref('mart_portfolio_nav') }} where closing_nav_cents <= 0
union all
select 'CONCENTRATION_LIMIT',portfolio_id,portfolio_id
from {{ ref('mart_risk_summary') }} where largest_security_weight_pct > 15 or max_sector_weight_pct > 40
