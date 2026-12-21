-- Illustrative long-only concentration and gross exposure (not VaR).
with holdings as (
  select portfolio_id,as_of_date,
         sum(abs(market_value_cents)) as gross_cents,
         max(market_value_cents) as largest_security_cents
  from {{ ref('fct_positions') }} group by 1,2
), sectors as (
  select portfolio_id,as_of_date,max(nav_weight_pct) as max_sector_weight_pct
  from {{ ref('mart_sector_exposure') }} group by 1,2
)
select n.portfolio_id,n.as_of_date,
       case when n.closing_nav_cents>0 then 100.0*h.gross_cents/n.closing_nav_cents end as gross_exposure_pct,
       case when n.closing_nav_cents>0 then 100.0*h.largest_security_cents/n.closing_nav_cents end as largest_security_weight_pct,
       s.max_sector_weight_pct,
       case when n.closing_nav_cents>0 then 100.0*c.trade_date_cash_cents/n.closing_nav_cents end as cash_weight_pct
from {{ ref('mart_portfolio_nav') }} n
join holdings h on n.portfolio_id=h.portfolio_id and n.as_of_date=h.as_of_date
join sectors s on n.portfolio_id=s.portfolio_id and n.as_of_date=s.as_of_date
join {{ ref('fct_cash') }} c on n.portfolio_id=c.portfolio_id and n.as_of_date=c.as_of_date
