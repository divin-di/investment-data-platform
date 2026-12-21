# Optional AWS + Snowflake + Airflow sandbox

**Cloud resources incur charges. None were created or tested against a live account.** Start locally first. Do not put real investment data or credentials into this portfolio repository.

1. Have an authorized administrator review `infra/main.tf`. Terraform provisions a versioned S3 bucket, KMS encryption, TLS-only policy, public access block and narrowly scoped landing policy. It does **not** set a regulatory retention period, object lock, CloudTrail data events or network perimeter. Set legal retention, immutable archive and monitoring according to approved policy. No delete permission is granted to the example workload policy; privileged admin actions are outside its protection.
2. Run `terraform init`, `terraform plan -var bucket_name=YOUR_UNIQUE_BUCKET` in infra. Only apply after a cost/security review. Attach the generated policy to an approved workload IAM role with appropriate trust/KMS permissions. Never use static AWS credentials in code.
3. Review and run `cloud/snowflake_bootstrap.sql` under an authorized administrator. Create a dedicated service user, register its public key, grant INVESTMENT_TRANSFORM, and configure MFA/network policies for human accounts and resource limits. Keep private key material in a secure secret store and mount it outside this repository; configure passphrase support in your own secret/key-rotation workflow.
4. Install `requirements-cloud.txt` into a separate environment. Set `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PRIVATE_KEY_PATH`. Local dbt profiles use key pair auth for Snowflake. Create a fictional input and upload it:
   ```bash
   python -m investment_platform.run generate --out build/cloud_input
   python -m investment_platform.s3_landing upload --bucket YOUR_BUCKET --landing build/cloud_input
   # Use the returned landing/<manifest-hash>/manifest.json key below.
   python -m investment_platform.s3_landing download --bucket YOUR_BUCKET --key YOUR_MANIFEST_KEY --out build/cloud_download
   python -m investment_platform.cloud_run --landing build/cloud_download --out build/cloud_attempt
   ```
   The Snowflake build seeds validated CSVs into a uniquely named schema, runs dbt models and tests, queries the release gate and writes a local report. It creates no consumer grants. A held close exits 2. Local seed files are temporary artifacts, not the authoritative record archive.
5. For Airflow 3, install the project and cloud requirements onto the worker/venv, configure an approved persistent worker artifact path via INVESTMENT_ARTIFACT_ROOT, set INVESTMENT_BUCKET and secure service credentials, deploy `airflow_dags/investment_close.py`, and trigger with JSON config containing manifest_key. The DAG uses the Airflow 3 public Task SDK. An event-driven trigger is used so missing/late source feeds do not appear as a successful empty scheduled run; production still needs a schedule/SLA monitor for missing manifests.
6. Inspect the run-specific schema, report, and exception rows. An authorized reviewer signs off outside the pipeline. Provision explicit reviewed-object grants separately; do not grant future schemas to consumers. Set warehouse auto-suspend, cost limits, workload-specific access logging, key rotation, backup/restore, long-term retention and approved cleanup.

Official implementation references: [Snowflake S3 integration](https://docs.snowflake.com/en/user-guide/data-load-s3-config-storage-integration), [Airflow Task SDK](https://airflow.apache.org/docs/task-sdk/stable/), [dbt Snowflake configurations](https://docs.getdbt.com/docs/core/connect-data-platform/snowflake-setup). For larger pipelines replace dbt seeds with bulk stage/COPY as explained in the architecture.
