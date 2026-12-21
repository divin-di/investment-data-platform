select p.portfolio_id,p.as_of_date,p.sector,
       case when count(p.market_value_cents)=count(*) then sum(p.market_value_cents) end as sector_value_cents,
       case when count(p.market_value_cents)=count(*) and n.closing_nav_cents>0
         then 100.0*sum(p.market_value_cents)/n.closing_nav_cents end as nav_weight_pct
from {{ ref('fct_positions') }} p
join {{ ref('mart_portfolio_nav') }} n on p.portfolio_id=n.portfolio_id and p.as_of_date=n.as_of_date
group by p.portfolio_id,p.as_of_date,p.sector,n.closing_nav_cents
