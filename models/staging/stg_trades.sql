-- Preserve all source events; resolve the active version deterministically.
with ranked as (
    select *, row_number() over (partition by trade_id order by version desc) as rn
    from {{ ref('raw_trade_events') }}
)
select trade_id, portfolio_id, security_id, trade_date, side, quantity, price_cents,
       fee_cents, version, event_at, trade_day_deadline, expected_settlement_date,
       case when side = 'BUY' then quantity else -quantity end as signed_qty,
       case when side = 'BUY' then -quantity * price_cents - fee_cents
            else quantity * price_cents - fee_cents end as trade_cash_delta
from ranked where rn = 1 and event_type <> 'CANCEL'
