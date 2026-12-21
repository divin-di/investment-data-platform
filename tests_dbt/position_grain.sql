select portfolio_id,security_id,as_of_date from {{ ref('fct_positions') }}
group by 1,2,3 having count(*)<>1
