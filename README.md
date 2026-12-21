# Investment Data Platform | Institutional trade-to-NAV close

[![Investment close controls](https://github.com/divin-di/investment-data-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/divin-di/investment-data-platform/actions/workflows/ci.yml)

A **buy-side investment management data engineering portfolio project**, simulating the daily close of a New York-based institutional asset manager. Not a retail trading bot: the platform ingests trade and broker lifecycle events, constructs portfolio holdings and cash, reconciles custody records, values funds, calculates risk exposure, and holds reports when control exceptions exist.

**Production-oriented stack:** AWS S3, Snowflake, dbt, Apache Airflow 3, Python, SQL, Terraform, GitHub Actions. The complete zero-cloud-cost local implementation uses DuckDB with the same dbt SQL; AWS/Snowflake deployment templates and Airflow DAG are provided but have not been deployed live.

## Measured reference run

| Metric | Verified result |
|---|---:|
| Synthetic trade instructions | 12,000 |
| Active, noncancelled trades | 11,744 |
| Deduplicated retry events | 119 |
| Funds / fictional securities | 12 / 40 |
| Position snapshots | 480 |
| Sector exposure records | 60 |
| Clean close blocking exceptions | 0 |
| Fault-injected close blocking exceptions | 16 |
| Python unit tests | 10 passed |
| dbt data tests | 21 passed in each close |
| Models | 10 |

[Clean close evidence](examples/clean-close.json) · [Held close evidence](examples/held-close.json) · [Exception register](examples/blocking-exceptions.csv) · [Sample valuation](examples/nav-candidate.csv) · [Concentration & risk output](examples/risk-candidate.csv)

## Architecture

```mermaid
flowchart LR
    OMS["OMS: trade events"] --> LAND["S3 immutable-key landing"]
    BROKER["Broker: lifecycle / settlement"] --> LAND
    PRICE["Prices & security master"] --> LAND
    CUST["Custodian: holdings / cash"] --> LAND
    LAND --> PY["Python validation and as-of cutoff"]
    PY --> DB["Snowflake / DuckDB sandbox"]
    DB --> DBT["dbt: staging, facts, marts, tests"]
    DBT --> GATE{"Close gate"}
    GATE -->|Any break| HOLD["HELD — exception register"]
    GATE -->|No breaks| REVIEW["READY_FOR_REVIEW — NAV and risk candidate"]
    AIR["Airflow 3 orchestration"] --> PY
    AIR --> DBT
    GATE --> AUDIT["Audit evidence"]
```

## Business and technical capabilities

| Domain | Engineering implementation |
|---|---|
| Trade lifecycle | NEW/AMEND/CANCEL event history; dedup by event ID; deterministic latest version; allocation/confirmation/affirmation completeness and sequence |
| Post-trade | T+1 expected settlement calendar, pending vs overdue, late and economic breaks; actual settled quantity/cash |
| IBOR-style snapshot | Trade-date vs settled positions and cash from immutable opening balances and current events |
| Reconciliation | Compare to fictional independent custodian feeds; detect position and cash breaks |
| Valuation | Integer-cent trade economics, exact-date pricing, NAV and period P&L (no external flows, simplified scope) |
| Risk | Gross exposure, sector and security concentration, cash weight; internal concentration thresholds |
| Point-in-time | Received timestamps and explicit cutoff; SHA-256 manifest and row count; conflicting duplicates/schema drift fail closed |
| Governance | Source evidence, separate run schema, private candidate outputs, manual review required |
| Cloud delivery | S3 conditional uploads, versioning, KMS encryption, restricted workload policy, dbt Snowflake profile, Airflow Task SDK |
| Quality | Unit tests, dbt structural and accounting invariant tests, fault injection, GitHub Actions |

## Quick start

Python 3.12 is recommended. No paid account, external market data, API key or cloud setup needed.

```bash
git clone https://github.com/divin-di/investment-data-platform.git
cd investment-data-platform
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-local.txt
make test
make clean-demo
make breaks-demo
make verify
```

The demo intentionally uses brand-new input and output folders for each attempt. To repeat, use new directory names (or remove only your own disposable demo outputs).

```bash
python -m investment_platform.run generate --out build/new_input --trades 12000
python -m investment_platform.run build --landing build/new_input --out build/new_run --require-ready
```

Explore `build/new_run/investment.duckdb` using DuckDB or your SQL client:

```sql
SELECT * FROM analytics.mart_release_gate;
SELECT * FROM analytics.fct_trade_controls WHERE settlement_status <> 'SETTLED';
SELECT * FROM analytics.mart_portfolio_nav;
SELECT * FROM analytics.mart_risk_summary;
SELECT control_id, count(*) FROM analytics.mart_exceptions GROUP BY 1;
```

## Fault-injection demo

| Exception | Observed count |
|---|---:|
| Missing/stale price | 12 (one security across the 12 funds) |
| Custody position mismatch | 1 |
| Custody cash mismatch | 1 |
| Missing affirmation | 1 |
| Overdue settlement | 1 |

The clean close passes structural tests and creates candidate files for authorized review. The held close also passes structural tests because it *correctly detects* these business exceptions; it writes only control evidence, not NAV/risk release candidates. A held close with `--require-ready` exits 2. A missing price produces null NAV rather than a falsely complete valuation.

## Regulatory alignment and scope

The project maps technical controls to relevant public regulatory objectives, including SEC settlement rules, adviser books-and-records and compliance-program rules, Regulation S-P, and conditional New York cybersecurity/privacy requirements. See the [control applicability matrix and primary sources](docs/regulatory-control-matrix.md). NYDFS Part 500 is not automatically applicable just because a firm is located in New York. No private firm-specific policies were supplied; this reference does not assert legal compliance or replace legal/compliance review.

The reference case covers only synthetic U.S. equities in USD, a bounded business-day calendar, no external flows, and simplified buy-side close accounting. It is not a certified accounting book of record, trading system, regulatory filing, investment recommendation or live deployment.

## Design docs

- [Architecture and production extension](docs/architecture.md)
- [Investment data model and formulas](docs/data-dictionary.md)
- [Regulatory applicability and controls](docs/regulatory-control-matrix.md)
- [AWS, Snowflake and Airflow sandbox deployment](docs/cloud-deployment.md)
- [Investment-industry stack research](docs/market-relevance.md)

## Interview walkthrough

1. Show how a Friday trade settles on Monday: trade-date economics appear immediately, actual settled position changes on settlement.
2. Demonstrate an amendment, cancellation and duplicate replay without double counting.
3. Compare the clean and held reports, explain why tests can pass while business controls hold the close.
4. Explain why no stale quote is carried forward, how integer cents avoid floating-point cash errors, and why a missing quote invalidates aggregate NAV.
5. Discuss role isolation, immutable input keys, evidence retention, manual approval and the limitations of hash-only audit evidence.

**Portfolio resume bullet:** Engineered a Snowflake/dbt-ready institutional investment data platform using Python, SQL, AWS S3 landing patterns and Airflow orchestration, modeling trade lifecycle, T+1 settlement, portfolio holdings, NAV, exposure and custody reconciliation; validated 12,000 synthetic trade instructions with 10 Python and 21 dbt tests and blocked release on 16 injected control exceptions.
