with holdings as (
    select portfolio_id,as_of_date, sum(opening_value_cents) as opening_holdings_cents,
       case when count(market_value_cents)=count(*) then sum(market_value_cents) end as closing_holdings_cents,
       sum(case when close_price_cents is null then 1 else 0 end) as missing_prices
    from {{ ref('fct_positions') }} group by portfolio_id,as_of_date
)
select h.portfolio_id,h.as_of_date,h.missing_prices,
       h.opening_holdings_cents + c.opening_cash_cents as opening_nav_cents,
       h.closing_holdings_cents + c.trade_date_cash_cents as closing_nav_cents,
       h.closing_holdings_cents + c.trade_date_cash_cents
         - h.opening_holdings_cents - c.opening_cash_cents as period_pnl_cents
from holdings h join {{ ref('fct_cash') }} c on h.portfolio_id=c.portfolio_id and h.as_of_date=c.as_of_date
