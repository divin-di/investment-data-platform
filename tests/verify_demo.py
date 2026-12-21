"""Check observed scenario and candidate-release behavior."""
import json
from pathlib import Path
import sys

def validate(clean,broken):
    a,b=(Path(clean),Path(broken))
    r,s=[json.loads((p/"report.json").read_text()) for p in (a,b)]
    assert r["gate"]["release_status"]=="READY_FOR_REVIEW",r
    assert r["gate"]["blocking_exceptions"]==0
    assert s["gate"]["release_status"]=="HELD",s
    assert s["gate"]["blocking_exceptions"]==16,s
    assert {x["control_id"] for x in s["exceptions"]}=={
        "CUSTODY_CASH_BREAK","CUSTODY_POSITION_BREAK","LIFECYCLE_MISSING_LIFECYCLE",
        "PRICE_MISSING_OR_STALE","SETTLEMENT_OVERDUE"}
    assert r["rows"]["fct_trade_controls"]==s["rows"]["fct_trade_controls"]
    for x in (r,s):assert x["dbt_tests"]["failure"]==0 and x["dbt_tests"]["pass"]>=21
    for name in ("nav_candidate.csv","exposure_candidate.csv","risk_candidate.csv"):
        assert (a/name).is_file() and not (b/name).exists()
    assert (b/"exceptions.csv").exists()
    print("PASS: clean candidate, 16 blocking exceptions, no release files on held run")
if __name__=="__main__":validate(*sys.argv[1:])
