import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from investment_platform.generate import generate,next_business_day
from investment_platform.ingest import prepare,load,DataContractError
from investment_platform.s3_landing import upload,download

def rewrite(root,feed,change):
    path=root/(feed+".jsonl")
    rows=[json.loads(r) for r in path.read_text().splitlines()]
    change(rows)
    payload="".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n" for r in rows).encode()
    path.write_bytes(payload)
    m=json.loads((root/"manifest.json").read_text())
    for f in m["files"]:
        if f["feed"]==feed:
            f["sha256"]=hashlib.sha256(payload).hexdigest();f["rows"]=len(rows)
    (root/"manifest.json").write_text(json.dumps(m,sort_keys=True))

class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"raw"
        generate(self.root,1000)
    def test_calendar(self):
        self.assertEqual(next_business_day("2026-12-18"),"2026-12-21")
        self.assertEqual(next_business_day("2026-12-24"),"2026-12-28")
    def test_manifest_tamper(self):
        with (self.root/"trade_events.jsonl").open("a") as f:f.write("{}\n")
        with self.assertRaisesRegex(DataContractError,"SHA256"):
            load(self.root)
    def test_duplicate_replay(self):
        m,d,stats,digest=load(self.root)
        self.assertGreater(stats["trade_events"]["duplicate_retries"],0)
        self.assertEqual(len({r["event_id"] for r in d["trade_events"]}),len(d["trade_events"]))
    def test_conflicting_replay(self):
        rewrite(self.root,"trade_events",lambda rows:rows.append(dict(rows[0],quantity=999)))
        with self.assertRaisesRegex(DataContractError,"Conflicting duplicate"):
            load(self.root)
    def test_schema_drift(self):
        rewrite(self.root,"trade_events",lambda rows:rows[0].update(extra="new"))
        with self.assertRaisesRegex(DataContractError,"Schema mismatch"):
            load(self.root)
    def test_after_cutoff(self):
        rewrite(self.root,"market_prices",lambda rows:rows[0].update(received_at="2026-12-22T02:01:00Z"))
        _,d,stats,_=load(self.root)
        self.assertEqual(stats["market_prices"]["after_cutoff"],1)
        self.assertEqual(len(d["market_prices"]),39)
    def test_unknown_reference(self):
        rewrite(self.root,"opening_positions",lambda rows:rows[0].update(security_id="UNKNOWN"))
        with self.assertRaisesRegex(DataContractError,"Unknown security"):
            prepare(self.root,Path(self.temp.name)/"seeds")
    def test_replay_same_data(self):
        a=Path(self.temp.name)/"a"; b=Path(self.temp.name)/"b"
        self.assertEqual(prepare(self.root,a),prepare(self.root,b))
        self.assertEqual({p.name:p.read_bytes() for p in a.glob("*.csv")},
                         {p.name:p.read_bytes() for p in b.glob("*.csv")})
    def test_no_overwrite(self):
        out=Path(self.temp.name)/"out";prepare(self.root,out)
        with self.assertRaisesRegex(DataContractError,"must be empty"):
            prepare(self.root,out)
    def test_s3_round_trip(self):
        class Fake:
            class exceptions:
                class ClientError(Exception):
                    def __init__(self):
                        self.response={"ResponseMetadata":{"HTTPStatusCode":412}}
            def __init__(self):self.store={};self.keys=[]
            def put_object(self,**kw):
                self.assert_conditional=kw["IfNoneMatch"]=="*"
                if kw["Key"] in self.store:raise self.exceptions.ClientError()
                self.store[kw["Key"]]=kw["Body"];self.keys.append(kw["Key"])
            def get_object(self,**kw):
                return {"Body":io.BytesIO(self.store[kw["Key"]])}
        client=Fake()
        key=upload(client,"test",self.root)
        self.assertTrue(client.assert_conditional)
        self.assertEqual(client.keys[-1],key)
        self.assertEqual(upload(client,"test",self.root),key)
        dest=Path(self.temp.name)/"download"
        download(client,"test",key,dest)
        self.assertEqual(load(self.root),load(dest))
        client.store[key.replace("manifest.json","trade_events.jsonl")]=b"bad"
        with self.assertRaises(ValueError):
            upload(client,"test",self.root)

if __name__=="__main__":unittest.main()
