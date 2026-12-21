"""Airflow 3 DAG for a manifest-driven close. Worker requires persistent artifact storage."""
from datetime import datetime, timedelta
from airflow.sdk import dag, task, get_current_context

@dag(schedule=None,start_date=datetime(2026,12,17),catchup=False,
     max_active_runs=1,default_args={"retries":1,"retry_delay":timedelta(minutes=3)},
     tags=["investment","data-quality","close"])
def investment_close():
    @task
    def validate_request():
        import re
        ctx=get_current_context()
        conf=ctx["dag_run"].conf
        key=conf["manifest_key"]
        if not re.fullmatch(r"landing/[a-f0-9]{64}/manifest\.json",key):
            raise ValueError("Expected immutable manifest key")
        return key

    @task
    def transform(key):
        import os
        import tempfile
        from pathlib import Path
        import boto3
        from investment_platform.s3_landing import download
        from investment_platform.cloud_run import cloud_build
        root=Path(tempfile.mkdtemp(prefix="close-",dir=os.environ["INVESTMENT_ARTIFACT_ROOT"]))
        download(boto3.client("s3"),os.environ["INVESTMENT_BUCKET"],key,root/"landing")
        report=cloud_build(root/"landing",root/"build")
        return {"schema":report["schema"],"status":report["release_status"],"report_path":str(root/"build"/"report.json")}

    @task(retries=0)
    def gate(result):
        if result["status"]!="READY_FOR_REVIEW":
            raise RuntimeError("Close held; investigate private run schema "+result["schema"])
        # Human review is still required; no automatic grant or client distribution.
        return result

    gate(transform(validate_request()))
investment_close()
