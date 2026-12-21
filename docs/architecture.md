# Design decisions and engineering workflow

## Business problem

A buy-side firm's front office needs positions, cash and exposures as of the close. The middle office needs to identify outstanding allocations/confirmations/affirmations and settlement breaks. The back office compares actual holdings and cash with the custodian before releasing NAV data. A successful orchestration job is not proof of a successful investment close.

```mermaid
flowchart LR
  OMS["OMS trade events"] --> L["AWS S3 raw landing"]
  BR["Broker lifecycle and settlement"] --> L
  PX["Market prices and security master"] --> L
  CU["Custodian holdings / cash"] --> L
  L --> V["Python: manifest, validation, cutoff, dedup"]
  V --> S["Snowflake run-specific schema"]
  S --> D["dbt staging + marts + tests"]
  D --> G{"Release gate"}
  G -->|exceptions| H["HELD: operations investigation"]
  G -->|clear| R["Ready for human review"]
  A["Airflow 3"] --> V
  A --> D
  G --> E["Audit evidence"]
```

Local mode substitutes a generated file landing and DuckDB for S3/Snowflake; the same dbt SQL is used. The cloud sandbox downloads a content-addressed S3 batch and loads validated CSV seeds via dbt into a separate Snowflake schema. File-based dbt seeds are a deliberate reproducible sandbox approach, not a recommended high-volume production ingestion service. Migrate to a credential-free Snowflake [storage integration and external stage](https://docs.snowflake.com/en/user-guide/data-load-s3-config-storage-integration), then COPY INTO raw event tables using batch IDs, warehouse roles and load history; use dbt sources instead of raw seeds. For genuinely larger or multi-vendor volumes consider partitioned Parquet, explicit source contracts, streaming ingestion only when the SLA justifies it, and incremental MERGE on immutable business keys.

## Point-in-time and replay

- Original feeds use byte-level SHA-256 and record counts. AWS object paths use manifest SHA; conditional writes and a manifest uploaded last reject conflicting retries.
- Each record carries event and/or received timestamps; only visible received records enter the snapshot. Static opening/reference data is fixed by the manifest. A late correction requires a new manifest and close attempt.
- Exact duplicate event IDs collapse; inconsistent duplicates and broken version history fail validation rather than silently selecting a winner.
- Active trade = latest valid version. Cancellation excludes a trade from positions and cash. Historical events remain in the raw feed.
- Local attempts use a fresh output directory and copy dbt project; repeat with another directory for deterministic comparison. Cloud attempts use unique private schemas. Source and output hashes support reproducibility. No mutable cross-run "latest" pointer and no automated distribution.
- Lifecycle, trade date, and actual settlement are separate grains. Settlement creates cash and position movement based on actual settlement records; trade-date holdings reflect active trade economics. PENDING before expected settlement is not a failure.
- Market valuation uses same-date quotes only. Missing/stale quote makes entire NAV null, not zero or partial. Concentration ratios are null when NAV is unavailable.
- Exceptions are data, not dbt job failures; structural SQL tests validate invariants. A separate workflow gate rejects held reports. Original raw events and exception evidence remain inspectable.

## Scope and roadmap

This is one close across three business days, not a full IBOR/ABOR ledger. No corporate actions, dividends, transfers, fees beyond trade fees, FX, short sales, partial settlements, taxes, derivatives, streaming pricing, full holiday calendar, external capital flows, time-weighted return or VaR. In a live platform: retain append-only records by legal class, use a maintained exchange calendar, reconcile broker lots and corporate actions, monitor volume and SLA, handle corrected price vintages, apply instrument/portfolio mandate limits, use entitlement-aware access and integrate operational ticketing. Integrate logs with an approved SIEM, enforce review and access by identity outside the transform role, and test backup/restore and departure scenarios.
