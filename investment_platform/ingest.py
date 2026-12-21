"""Manifest-verified, point-in-time bronze → dbt seeds. Fail closed on invalid data."""
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo
from .generate import next_business_day

FIELDS={
 "portfolios":"portfolio_id strategy opening_cash_cents",
 "securities":"security_id sector currency opening_price_cents",
 "opening_positions":"portfolio_id security_id opening_qty",
 "trade_events":"trade_id portfolio_id security_id trade_date side quantity price_cents fee_cents version event_type event_at received_at event_id",
 "lifecycle_events":"trade_id version stage event_at received_at event_id",
 "settlements":"trade_id version settlement_date quantity cash_delta_cents received_at",
 "market_prices":"security_id price_date price_cents received_at",
 "custodian_positions":"portfolio_id security_id as_of_date shares received_at",
 "custodian_cash":"portfolio_id as_of_date cash_cents received_at",
}
KEYS={"portfolios":("portfolio_id",),"securities":("security_id",),"opening_positions":("portfolio_id","security_id"),
      "trade_events":("event_id",),"lifecycle_events":("event_id",),"settlements":("trade_id","version"),
      "market_prices":("security_id","price_date"),"custodian_positions":("portfolio_id","security_id","as_of_date"),
      "custodian_cash":("portfolio_id","as_of_date")}
INTS={"opening_cash_cents","opening_price_cents","opening_qty","quantity","price_cents","fee_cents","version","cash_delta_cents","shares","cash_cents"}
class DataContractError(ValueError):
    pass

def require(condition,message):
    if not condition:
        raise DataContractError(message)

def instant(value):
    require(isinstance(value,str) and len(value)==20 and value.endswith("Z"),"Expected UTC timestamp")
    try:
        value=datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ")
    except ValueError as e:
        raise DataContractError("Invalid timestamp") from e
    return value

def day(value):
    require(isinstance(value,str) and len(value)==10,"Expected ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as e:
        raise DataContractError("Invalid date") from e

def load(root):
    root=Path(root)
    raw=(root/"manifest.json").read_bytes()
    m=json.loads(raw)
    require(m["version"]==1,"Manifest version")
    require(day(m["start_date"])<=day(m["as_of_date"]),"Invalid window")
    require(m["start_date"]>="2026-12-17" and m["as_of_date"]<="2027-01-01","Outside demo calendar coverage")
    instant(m["cutoff"])
    files=m["files"]
    require(len(files)==len(FIELDS) and {f["feed"] for f in files}==set(FIELDS),"Missing or duplicate feed")
    data={}
    metrics={}
    for entry in files:
        name=entry["feed"]
        require(entry["file"]==name+".jsonl","Unexpected filename")
        path=root/entry["file"]
        require(path.is_file() and not path.is_symlink(),"Missing or invalid feed")
        payload=path.read_bytes()
        require(hashlib.sha256(payload).hexdigest()==entry["sha256"],"SHA256 mismatch: "+name)
        rows=[json.loads(line) for line in payload.splitlines()]
        require(len(rows)==entry["rows"],"Manifest row count mismatch: "+name)
        seen={}
        late=dups=0
        for r in rows:
            require(isinstance(r,dict) and set(r)==set(FIELDS[name].split()),"Schema mismatch: "+name)
            for field,value in r.items():
                if field in INTS:
                    require(type(value) is int and abs(value)<10**12,"Integer range: "+field)
                else:
                    require(isinstance(value,str) and bool(value) and len(value)<=128,"String range: "+field)
                if field.endswith("_date"):
                    day(value)
                if field.endswith("_at"):
                    instant(value)
            if "event_at" in r:
                require(r["event_at"]<=r["received_at"],"Event arrives before occurrence")
            if r.get("received_at","")>m["cutoff"]:
                late+=1
                continue
            key=tuple(r[k] for k in KEYS[name])
            if key in seen:
                require(seen[key]==r,"Conflicting duplicate in "+name)
                dups+=1
            else:
                seen[key]=r
        data[name]=list(seen.values())
        metrics[name]={"input_rows":len(rows),"unique_visible":len(seen),"duplicate_retries":dups,"after_cutoff":late}
    return m,data,metrics,hashlib.sha256(raw).hexdigest()

def prepare(root,out):
    m,d,metrics,digest=load(root)
    ps={r["portfolio_id"] for r in d["portfolios"]}
    ss={r["security_id"] for r in d["securities"]}
    require(bool(ps) and bool(ss),"Empty reference data")
    require(all(r["currency"]=="USD" and r["opening_price_cents"]>0 for r in d["securities"]),"Only USD securities supported")
    require(len(d["opening_positions"])==len(ps)*len(ss),"Opening position grid incomplete")
    for name,rows in d.items():
        for r in rows:
            require("portfolio_id" not in r or r["portfolio_id"] in ps,"Unknown portfolio")
            require("security_id" not in r or r["security_id"] in ss,"Unknown security")
            if name=="opening_positions":
                require(r["opening_qty"]>=0,"Negative opening position")
            if name=="trade_events":
                require(r["side"] in ("BUY","SELL") and r["quantity"]>0 and r["price_cents"]>0 and r["fee_cents"]>=0,"Invalid economics")
                require(m["start_date"]<=r["trade_date"]<=m["as_of_date"] and day(r["trade_date"]).weekday()<5 and r["trade_date"] not in ("2026-12-25","2027-01-01"),"Trade outside covered session")
            if name=="market_prices":
                require(r["price_cents"]>0 and r["price_date"]<=m["as_of_date"],"Invalid quote")
            if name.startswith("custodian_"):
                require(r["as_of_date"]==m["as_of_date"],"Custody snapshot date mismatch")
    versions=defaultdict(list)
    for r in d["trade_events"]:
        versions[r["trade_id"]].append(r)
    active={}
    for trade,rows in versions.items():
        rows.sort(key=lambda r:r["version"])
        require([r["version"] for r in rows]==list(range(1,len(rows)+1)),"Non-contiguous event history: "+trade)
        require(rows[0]["event_type"]=="NEW","First event must be NEW")
        for prev,r in zip(rows,rows[1:]):
            require(prev["event_type"]!="CANCEL" and r["event_type"] in ("AMEND","CANCEL"),"Invalid lifecycle transition")
            require(all(prev[k]==r[k] for k in ("portfolio_id","security_id","trade_date","side")),"Amendment changed immutable fields")
            require(prev["event_at"]<=r["event_at"],"Non-monotonic trade events")
        active[trade]=rows[-1]
        for r in rows:
            deadline=datetime.fromisoformat(r["trade_date"]+"T23:59:59").replace(tzinfo=ZoneInfo("America/New_York"))
            from datetime import timezone
            r["trade_day_deadline"]=deadline.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            r["expected_settlement_date"]=next_business_day(r["trade_date"])
    known_versions={(r["trade_id"],r["version"]) for r in d["trade_events"]}
    for r in d["lifecycle_events"]:
        require((r["trade_id"],r["version"]) in known_versions and r["stage"] in ("ALLOCATED","CONFIRMED","AFFIRMED"),"Unknown trade/version/stage")
    for r in d["settlements"]:
        a=active.get(r["trade_id"])
        require(a is not None and a["event_type"]!="CANCEL" and a["version"]==r["version"],"Settlement for unknown or superseded trade")
        require(a["trade_date"]<=r["settlement_date"]<=m["as_of_date"],"Settlement outside valid date range")
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    require(not any(out.glob("*.csv")),"Seed output must be empty")
    for name,rows in d.items():
        fields=FIELDS[name].split()
        if name=="trade_events":
            fields+=["expected_settlement_date","trade_day_deadline"]
        with (out/("raw_"+name+".csv")).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    with (out/"raw_run_context.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["as_of_date","cutoff","manifest_sha256"])
        w.writeheader();w.writerow({"as_of_date":m["as_of_date"],"cutoff":m["cutoff"],"manifest_sha256":digest})
    return {"manifest_sha256":digest,"as_of_date":m["as_of_date"],"cutoff":m["cutoff"],"feeds":metrics}
