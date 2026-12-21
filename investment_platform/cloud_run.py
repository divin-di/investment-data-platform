"""Snowflake sandbox build using validated S3 landing (no automatic consumer grants)."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from .ingest import prepare
from .run import PROJECT, write_json

def cloud_build(landing,work):
    import snowflake.connector
    import uuid
    work=Path(work).resolve()
    work.mkdir(parents=True,exist_ok=False)
    project=work/"dbt";project.mkdir()
    for folder in ("models","tests_dbt"):
        shutil.copytree(PROJECT/folder,project/folder)
    for name in ("dbt_project.yml","profiles.yml"):
        shutil.copy2(PROJECT/name,project/name)
    audit=prepare(landing,project/"seeds")
    write_json(work/"ingestion.json",audit)
    # Isolate each attempt; never replace a previously reviewed run.
    schema="RUN_"+audit["manifest_sha256"][:12].upper()+"_"+uuid.uuid4().hex[:10].upper()
    env=dict(os.environ,SNOWFLAKE_RUN_SCHEMA=schema,DBT_SEND_ANONYMOUS_USAGE_STATS="false")
    cmd=[sys.executable,"-m","dbt.cli.main","build","--project-dir",str(project),"--profiles-dir",str(project),"--target","snowflake"]
    with (work/"dbt-build.log").open("w") as log:
        subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    with snowflake.connector.connect(account=env["SNOWFLAKE_ACCOUNT"],user=env["SNOWFLAKE_USER"],
           private_key_file=env["SNOWFLAKE_PRIVATE_KEY_PATH"],role="INVESTMENT_TRANSFORM",
           warehouse="INVESTMENT_ETL_WH",database="INVESTMENT",schema=schema) as conn:
        with conn.cursor() as c:
            c.execute("SELECT as_of_date,cutoff,manifest_sha256,blocking_exceptions,release_status FROM mart_release_gate")
            fields=[x[0].lower() for x in c.description]
            report=dict(zip(fields,c.fetchone()))
            c.execute("SELECT control_id,COUNT(*) FROM mart_exceptions GROUP BY 1 ORDER BY 1")
            report["exceptions"]=[{"control_id":k,"count":v} for k,v in c.fetchall()]
    report["schema"]=schema
    write_json(work/"report.json",report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--landing",required=True);p.add_argument("--out",required=True)
    a=p.parse_args();r=cloud_build(a.landing,a.out)
    print(json.dumps(r,indent=2,default=str))
    return 0 if r["release_status"]=="READY_FOR_REVIEW" else 2
if __name__=="__main__":
    raise SystemExit(main())
