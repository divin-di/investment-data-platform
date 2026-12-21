"""Deterministic institutional asset manager fixtures. All IDs and quotes are fictional."""
import hashlib
import json
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

AS_OF="2026-12-21"
START="2026-12-17"
CUTOFF="2026-12-22T02:00:00Z"  # 9pm New York standard time
HOLIDAYS={"2026-12-25","2027-01-01"}
SECTORS=("Technology","Healthcare","Financials","Industrials","Utilities")

def next_business_day(day):
    day=date.fromisoformat(day)+timedelta(days=1)
    while day.weekday()>=5 or day.isoformat() in HOLIDAYS:
        day+=timedelta(days=1)
    return day.isoformat()

def ts(day, hour, minute=0):
    return f"{day}T{hour:02d}:{minute:02d}:00Z"

def write_feed(root,name,rows):
    payload="".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n" for r in rows).encode()
    path=root/(name+".jsonl")
    path.write_bytes(payload)
    return {"feed":name,"file":path.name,"sha256":hashlib.sha256(payload).hexdigest(),"rows":len(rows)}

def generate(root, trades=12000, scenario="clean", seed=42):
    if trades<10:
        raise ValueError("Generate at least 10 trades")
    if scenario not in ("clean","breaks"):
        raise ValueError("scenario")
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    rng=random.Random(seed)
    portfolios=[{"portfolio_id":f"FUND{i:03d}","strategy":("US Core" if i%2 else "US Growth"),"opening_cash_cents":2_000_000_000} for i in range(12)]
    securities=[{"security_id":f"EQ{i:04d}","sector":SECTORS[i%5],"currency":"USD","opening_price_cents":rng.randint(2500,25000)} for i in range(40)]
    opening=[{"portfolio_id":p["portfolio_id"],"security_id":s["security_id"],"opening_qty":50000} for p in portfolios for s in securities]
    prices=[{"security_id":s["security_id"],"price_date":AS_OF,"price_cents":round(s["opening_price_cents"]*(1+rng.uniform(-.03,.03))),"received_at":ts(AS_OF,22)} for s in securities]
    events=[]
    stages=[]
    settlements=[]
    pos={(o["portfolio_id"],o["security_id"]):o["opening_qty"] for o in opening}
    cash={p["portfolio_id"]:p["opening_cash_cents"] for p in portfolios}
    for i in range(trades):
        tid=f"TRD{i:07d}"
        p=rng.choice(portfolios)["portfolio_id"]
        s=rng.choice(securities)
        sid=s["security_id"]
        day=rng.choice(["2026-12-17","2026-12-18",AS_OF])
        side=rng.choice(["BUY","SELL"])
        quantity=rng.randint(1,99)
        price=s["opening_price_cents"]+rng.randint(-50,50)
        base={"trade_id":tid,"portfolio_id":p,"security_id":sid,"trade_date":day,"side":side,
              "quantity":quantity,"price_cents":price,"fee_cents":125,"version":1,
              "event_type":"NEW","event_at":ts(day,16),"received_at":ts(day,16,1),"event_id":tid+"-1"}
        events.append(base)
        active=base
        # Amend or cancel before downstream lifecycle records arrive.
        if i%29==0:
            active=dict(base,version=2,event_type="AMEND",quantity=quantity+1,event_at=ts(day,17),received_at=ts(day,17,1),event_id=tid+"-2")
            events.append(active)
        if i%47==0:
            active=dict(active,version=active["version"]+1,event_type="CANCEL",event_at=ts(day,18),received_at=ts(day,18,1),event_id=tid+"-C")
            events.append(active)
        if i%101==0:
            events.append(dict(base))  # exact delivery retry
        if active["event_type"]=="CANCEL":
            continue
        for j,stage in enumerate(("ALLOCATED","CONFIRMED","AFFIRMED")):
            if scenario=="breaks" and i==1 and stage=="AFFIRMED":
                continue
            stages.append({"trade_id":tid,"version":active["version"],"stage":stage,
                           "event_at":ts(day,19,j),"received_at":ts(day,19,j+5),
                           "event_id":f"{tid}-{stage}"})
        due=next_business_day(day)
        q=active["quantity"]*(1 if side=="BUY" else -1)
        delta=-q*price-active["fee_cents"]
        if due<=AS_OF:
            if scenario=="breaks" and i==2:
                continue
            settlements.append({"trade_id":tid,"version":active["version"],"settlement_date":due,
                                "quantity":q,"cash_delta_cents":delta,"received_at":ts(due,21)})
            pos[p,sid]+=q
            cash[p]+=delta
    custody=[{"portfolio_id":p,"security_id":s,"as_of_date":AS_OF,"shares":q,"received_at":ts(AS_OF,23)} for (p,s),q in pos.items()]
    custody_cash=[{"portfolio_id":p,"as_of_date":AS_OF,"cash_cents":v,"received_at":ts(AS_OF,23)} for p,v in cash.items()]
    if scenario=="breaks":
        custody[0]["shares"]+=7
        custody_cash[0]["cash_cents"]+=1250
        prices[0]["price_date"]="2026-12-18"  # stale price must not be forward-filled
    feeds={"portfolios":portfolios,"securities":securities,"opening_positions":opening,"trade_events":events,
           "lifecycle_events":stages,"settlements":settlements,"market_prices":prices,
           "custodian_positions":custody,"custodian_cash":custody_cash}
    manifest={"version":1,"scenario":scenario,"as_of_date":AS_OF,"start_date":START,"cutoff":CUTOFF,
              "trades_requested":trades,"seed":seed,"files":[write_feed(root,k,v) for k,v in feeds.items()]}
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
    return manifest
