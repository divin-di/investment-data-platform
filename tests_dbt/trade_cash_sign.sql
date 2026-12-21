select * from {{ ref('stg_trades') }}
where trade_cash_delta <> -signed_qty*price_cents-fee_cents
