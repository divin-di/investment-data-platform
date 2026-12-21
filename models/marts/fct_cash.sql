with cash_movements as (
    select portfolio_id, sum(trade_cash_delta) as trade_delta,
           sum(coalesce(actual_cash_delta,0)) as settled_delta
    from {{ ref('fct_trade_controls') }} group by portfolio_id
)
select p.portfolio_id,c.as_of_date,p.opening_cash_cents,
       p.opening_cash_cents+coalesce(m.trade_delta,0) as trade_date_cash_cents,
       p.opening_cash_cents+coalesce(m.settled_delta,0) as settled_cash_cents,
       u.cash_cents as custody_cash_cents,
       p.opening_cash_cents+coalesce(m.settled_delta,0)-u.cash_cents as cash_break_cents
from {{ ref('raw_portfolios') }} p
cross join {{ ref('raw_run_context') }} c
left join cash_movements m on p.portfolio_id=m.portfolio_id
left join {{ ref('raw_custodian_cash') }} u on p.portfolio_id=u.portfolio_id and u.as_of_date=c.as_of_date
