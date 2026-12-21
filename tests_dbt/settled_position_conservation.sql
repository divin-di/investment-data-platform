with actual as (
    select portfolio_id,security_id,sum(coalesce(actual_settled_qty,0)) as qty
    from {{ ref('fct_trade_controls') }} group by 1,2
)
select p.* from {{ ref('fct_positions') }} p left join actual a
 on p.portfolio_id=a.portfolio_id and p.security_id=a.security_id
where p.settled_qty<>p.opening_qty+coalesce(a.qty,0)
