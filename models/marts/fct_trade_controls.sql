select t.*, l.allocated_at, l.confirmed_at, l.affirmed_at,
       s.settlement_date as actual_settlement_date,
       s.quantity as actual_settled_qty, s.cash_delta_cents as actual_cash_delta,
       case when l.allocated_at is null or l.confirmed_at is null or l.affirmed_at is null
             then 'MISSING_LIFECYCLE'
            when l.allocated_at < t.event_at or l.confirmed_at < l.allocated_at or l.affirmed_at < l.confirmed_at
             then 'OUT_OF_SEQUENCE'
            when l.allocated_at > t.trade_day_deadline or l.confirmed_at > t.trade_day_deadline or l.affirmed_at > t.trade_day_deadline
             then 'LATE_LIFECYCLE' else 'OK' end as lifecycle_status,
       case when s.trade_id is null and t.expected_settlement_date <= c.as_of_date then 'OVERDUE'
            when s.trade_id is null then 'PENDING'
            when s.quantity <> t.signed_qty or s.cash_delta_cents <> t.trade_cash_delta then 'ECONOMICS_BREAK'
            when s.settlement_date > t.expected_settlement_date then 'LATE_SETTLEMENT'
            else 'SETTLED' end as settlement_status
from {{ ref('stg_trades') }} t
left join {{ ref('stg_lifecycle') }} l on t.trade_id=l.trade_id and t.version=l.version
left join {{ ref('raw_settlements') }} s on t.trade_id=s.trade_id and t.version=s.version
cross join {{ ref('raw_run_context') }} c
