select * from {{ ref('mart_portfolio_nav') }}
where (missing_prices>0 and closing_nav_cents is not null)
   or (missing_prices=0 and closing_nav_cents is null)
