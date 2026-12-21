# Data model and accounting definitions

All records are fictional; no real security identifiers or clients. Amounts are integer USD cents; share quantities are integers.

| Dataset | Grain | Meaning |
|---|---|---|
| portfolios | portfolio_id | 12 fictional funds with opening cash |
| securities | security_id | 40 fictional USD equities, sector and opening quote |
| opening_positions | portfolio_id, security_id | Opening trade-date and settled shares assumed equal |
| trade_events | event_id | NEW/AMEND/CANCEL, trade_id, version, economics, event & received time |
| lifecycle_events | event_id | ALLOCATED, CONFIRMED, AFFIRMED per trade/version with timestamps |
| settlements | trade_id, version | Actual signed shares, net cash movement, settlement date |
| market_prices | security_id, price_date | Closing quotes; no implicit forward-fill |
| custodian_positions | portfolio_id, security_id, as_of_date | Fictional custodian settled positions |
| custodian_cash | portfolio_id, as_of_date | Fictional custodian settled cash |
| raw_run_context | one per build | As-of date, cutoff, source manifest SHA-256 |
| stg_trades | trade_id | Latest noncancelled visible version |
| fct_trade_controls | trade_id | Lifecycle, expected/actual settlement, exceptions |
| fct_positions | portfolio_id, security_id, as_of_date | Opening, trade-date, settled, custody, market value |
| fct_cash | portfolio_id, as_of_date | Trade-date, settled, custody and cash breaks |
| mart_portfolio_nav | portfolio_id, as_of_date | Opening/closing NAV, period P&L, missing price count |
| mart_sector_exposure | portfolio_id, sector, as_of_date | Market value and NAV weight |
| mart_risk_summary | portfolio_id, as_of_date | Gross exposure, largest security/sector weight, cash weight |
| mart_exceptions | control_id, entity_id, portfolio_id | Blocking control observations |
| mart_release_gate | one per run | READY_FOR_REVIEW or HELD plus exception count |

## Formulas

- Signed shares: BUY positive, SELL negative.
- Trade net cash = -signed shares × execution price − fee.
- Trade-date position = opening shares + sum(active trade signed shares).
- Settled position = opening shares + sum(actual settled signed shares).
- Custody break = computed settled quantity minus custodian quantity; cash break analogously.
- Closing NAV = sum(trade-date shares × exact-date price) + trade-date cash.
- Period P&L = closing NAV − opening NAV (assumes no external capital flows; includes trade fees; not time-weighted performance).
- Gross exposure = sum(abs(market value)) / NAV; sector and largest security concentration as percent of NAV.

The generated close is December 21, 2026, with opening balances before December 17. UTC cutoff is December 22 at 02:00, equivalent to December 21 at 9 p.m. ET. Only the bounded mock calendar is supported. Trade-date end (23:59:59 ET) is an illustrative monitoring deadline; the early close gate is a stricter internal operational process, not a claim of rule violation before the legal deadline.
