with movements as (
    select portfolio_id, security_id, sum(signed_qty) as traded_qty,
           sum(coalesce(actual_settled_qty,0)) as settled_qty
    from {{ ref('fct_trade_controls') }}
    group by portfolio_id,security_id
)
select o.portfolio_id, o.security_id, s.sector, c.as_of_date,
       o.opening_qty, s.opening_price_cents,
       o.opening_qty + coalesce(m.traded_qty,0) as trade_date_qty,
       o.opening_qty + coalesce(m.settled_qty,0) as settled_qty,
       p.price_cents as close_price_cents,
       (o.opening_qty + coalesce(m.traded_qty,0)) * p.price_cents as market_value_cents,
       o.opening_qty * s.opening_price_cents as opening_value_cents,
       u.shares as custody_qty,
       o.opening_qty + coalesce(m.settled_qty,0) - u.shares as position_break_qty
from {{ ref('raw_opening_positions') }} o
join {{ ref('raw_securities') }} s on o.security_id=s.security_id
cross join {{ ref('raw_run_context') }} c
left join movements m on o.portfolio_id=m.portfolio_id and o.security_id=m.security_id
left join {{ ref('raw_market_prices') }} p on o.security_id=p.security_id and p.price_date=c.as_of_date
left join {{ ref('raw_custodian_positions') }} u
  on o.portfolio_id=u.portfolio_id and o.security_id=u.security_id and u.as_of_date=c.as_of_date
