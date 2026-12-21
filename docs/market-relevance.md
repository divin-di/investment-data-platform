# Why this stack for investment data engineering

Research on December 21, 2026 identified these public role descriptions as examples, not a comprehensive survey or a claim that every firm uses the same stack.

- [Verition Fund Management, Senior Data Engineer](https://www.builtinnyc.com/job/senior-data-engineer/7050512): Snowflake, Python, SQL, Airflow, cloud platform, dimensional models, portfolio/risk analytics, and software delivery controls.
- [Capital Group, Lead Data & AI Engineer](https://www.builtinnyc.com/job/data-engineer-lead/11885940): AWS Databricks, Spark, Delta, Airflow and dbt for investment research and portfolio construction.
- [Brown Advisory, Senior Integration Engineer](https://www.linkedin.com/jobs/view/senior-integration-engineer-at-brown-advisory-4433508703): Snowflake, Python, dbt, integrations, investment operations and reporting.

The chosen Snowflake + AWS + dbt + Airflow stack is coherent for an end-of-day asset-management warehouse; Databricks is a reasonable alternative for high-volume research/lakehouse workloads, not an additional tool needed for this simulation. Python owns ingestion and validation, SQL/dbt owns set-based financial modeling, Terraform describes the cloud boundary, CI tests control behavior. The project targets the overlap between investment operations, investment technology, and institutional reporting, rather than a retail-trading bot.
