"""End-to-end local workflow: verified landing, dbt build, gate and audit record."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .generate import generate
from .ingest import prepare

PROJECT=Path(__file__).resolve().parents[1]

def write_json(path,payload):
    path.write_text(json.dumps(payload,indent=2,sort_keys=True,default=str)+"\n")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build(landing,work):
    import duckdb
    work=Path(work).resolve()
    work.mkdir(parents=True,exist_ok=False)
    project=work/"dbt"
    project.mkdir()
    for name in ("models","tests_dbt"):
        shutil.copytree(PROJECT/name,project/name)
    for name in ("dbt_project.yml","profiles.yml"):
        shutil.copy2(PROJECT/name,project/name)
    try:
        audit=prepare(landing,project/"seeds")
        write_json(work/"ingestion.json",audit)
        env=dict(os.environ,INVESTMENT_DB_PATH=str(work/"investment.duckdb"),DBT_SEND_ANONYMOUS_USAGE_STATS="false")
        cmd=[sys.executable,"-m","dbt.cli.main","build","--project-dir",str(project),"--profiles-dir",str(project),"--target","local"]
        with (work/"dbt-build.log").open("w") as f:
            result=subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,check=False)
        if result.returncode:
            raise RuntimeError("dbt build failed; inspect "+str(work/"dbt-build.log"))
        with duckdb.connect(str(work/"investment.duckdb"),read_only=True) as conn:
            def query(sql):
                r=conn.execute(sql)
                cols=[d[0] for d in r.description]
                return [dict(zip(cols,row)) for row in r.fetchall()]
            gate=query("select * from analytics.mart_release_gate")[0]
            exception_counts=query("select control_id,count(*) as count from analytics.mart_exceptions group by 1 order by 1")
            counts={t:query(f"select count(*) as n from analytics.{t}")[0]["n"] for t in (
                "stg_trades","fct_trade_controls","fct_positions","fct_cash","mart_portfolio_nav","mart_sector_exposure","mart_risk_summary")}
            status=query("select settlement_status,count(*) as count from analytics.fct_trade_controls group by 1 order by 1")
            report={"gate":gate,"exceptions":exception_counts,"rows":counts,"settlement_counts":status,
                    "duplicate_event_retries":audit["feeds"]["trade_events"]["duplicate_retries"]}
            # Exception evidence is available even when release is held.
            def export(table,name):
                rows=query("select * from analytics."+table+" order by 1,2,3")
                if not rows:
                    return
                with (work/name).open("w",newline="") as f:
                    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
                    writer.writeheader();writer.writerows(rows)
            export("mart_exceptions","exceptions.csv")
            if gate["release_status"]=="READY_FOR_REVIEW":
                export("mart_portfolio_nav","nav_candidate.csv")
                export("mart_sector_exposure","exposure_candidate.csv")
                export("mart_risk_summary","risk_candidate.csv")
        results=json.loads((project/"target"/"run_results.json").read_text())
        report["dbt_tests"]={"pass":sum(r["status"]=="pass" for r in results["results"]),
                             "failure":sum(r["status"] in ("fail","error") for r in results["results"])}
        write_json(work/"report.json",report)
        artifacts=[p for p in work.iterdir() if p.is_file() and p.suffix in (".json",".csv",".log")]
        write_json(work/"evidence_manifest.json",{p.name:sha(p) for p in sorted(artifacts)})
        return report
    except Exception:
        write_json(work/"run_failure.json",{"status":"FAILED","release_status":"HELD"})
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    g=sub.add_parser("generate");g.add_argument("--out",required=True);g.add_argument("--trades",type=int,default=12000);g.add_argument("--scenario",choices=["clean","breaks"],default="clean")
    b=sub.add_parser("build");b.add_argument("--landing",required=True);b.add_argument("--out",required=True);b.add_argument("--require-ready",action="store_true")
    a=p.parse_args()
    if a.command=="generate":
        m=generate(a.out,a.trades,a.scenario)
        print(json.dumps(m,indent=2))
    else:
        report=build(a.landing,a.out);print(json.dumps(report,indent=2,default=str))
        if a.require_ready and report["gate"]["release_status"]!="READY_FOR_REVIEW":
            return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())
