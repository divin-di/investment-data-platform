"""Content-addressed AWS landing: publish manifest last; never overwrite a key."""
import argparse
import hashlib
import json
from pathlib import Path
from .ingest import load, FIELDS

def upload(client,bucket,root):
    root=Path(root)
    _,_,_,digest=load(root)
    prefix="landing/"+digest+"/"
    # Verify existing bytes rather than silently replacing a previously landed file.
    files=sorted(p for p in root.iterdir() if p.name in {k+".jsonl" for k in FIELDS})
    files.append(root/"manifest.json")
    for p in files:
        payload=p.read_bytes()
        try:
            client.put_object(Bucket=bucket,Key=prefix+p.name,Body=payload,IfNoneMatch="*",
                              Metadata={"sha256":hashlib.sha256(payload).hexdigest()})
        except client.exceptions.ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"]!=412:
                raise
            existing=client.get_object(Bucket=bucket,Key=prefix+p.name)["Body"].read()
            if existing!=payload:
                raise ValueError("Immutable landing object conflict") from exc
    return prefix+"manifest.json"

def download(client,bucket,key,out):
    import re
    if not re.fullmatch(r"landing/[a-f0-9]{64}/manifest\.json",key):
        raise ValueError("Invalid manifest key")
    root=Path(out);root.mkdir(parents=True,exist_ok=False)
    prefix=key.rsplit("/",1)[0]+"/"
    raw=client.get_object(Bucket=bucket,Key=key)["Body"].read()
    if hashlib.sha256(raw).hexdigest()!=key.split("/")[1]:
        raise ValueError("Manifest hash does not match object key")
    manifest=json.loads(raw)
    entries=manifest["files"]
    if len(entries)!=len(FIELDS) or {e["file"] for e in entries}!={k+".jsonl" for k in FIELDS}:
        raise ValueError("Unexpected manifest feeds")
    for e in entries:
        content=client.get_object(Bucket=bucket,Key=prefix+e["file"])["Body"].read()
        (root/e["file"]).write_bytes(content)
    (root/"manifest.json").write_bytes(raw)
    load(root)
    return root

def main():
    import boto3
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest="command",required=True)
    u=s.add_parser("upload");u.add_argument("--bucket",required=True);u.add_argument("--landing",required=True)
    d=s.add_parser("download");d.add_argument("--bucket",required=True);d.add_argument("--key",required=True);d.add_argument("--out",required=True)
    a=p.parse_args();client=boto3.client("s3")
    if a.command=="upload":
        print(upload(client,a.bucket,a.landing))
    else:
        print(download(client,a.bucket,a.key,a.out))
if __name__=="__main__":
    main()
