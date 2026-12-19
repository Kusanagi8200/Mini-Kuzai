#!/usr/bin/env python3
"""FHC2 operator relay: temporary encrypted locator secret, trigger, cleanup, aggregate receipt."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import socket
import stat
import subprocess
import time

REPO=Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
REMOTE="Kusanagi8200/Mini-Kuzai"
BRANCH="design/v85-cpu-first-20261213"
BASE="47053cea672558c6ac172083769fea4eb26ac61b"
LATEST="b6b8c92e84d2ece33fab21fe6fda241743be25e3"
POLICY="reviews/smoltalk-v59-final-mix-policy/direct-keep-001.json"
POLICY_BLOB="ec02149667e51fb9b5df133dc156603fcc446413"
PRIOR="reports/assistant-results/history/V85-HOSTED-LOCATOR-CHECK-001.json"
PRIOR_BLOB="fe90b3c0e06b1a056cd8fd9528f018bb7cb50639"
POOL_SHA="66867339aff94414d8b62ba2a2b7410c32db1771445b0475072729928ff08e5d"
ID_DIGEST="efdd4032d61fdd7f0c10263ed1f0873295d8e69976ae4cf21ca444401a583045"
SECRET="V85_DIRECT_KEEP_NORMALIZATION_20261219"
TRIGGER="config/v85-hosted-normalization-trigger.json"
REPORT="reports/assistant-results/history/V85-HOSTED-NORMALIZATION-TRANSPORT-001.json"
WORKFLOW=".github/workflows/v85-hosted-normalization-check.yml"
PROOF=".github/workflows/v85-hosted-normalization-self-test.yml"
MARKER="##### SECTION RESULTS FOR ASSISTANT ######"
class GuardError(RuntimeError): pass
def require(ok,label):
    if not ok: raise GuardError(label)
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def digest(data):
    return hashlib.sha256(data).hexdigest()
def cmd(args,label,payload=None):
    p=subprocess.run(args,cwd=REPO,input=payload,capture_output=True,check=False)
    require(p.returncode==0,label)
    return p.stdout
def git(*args):
    return cmd(["git","-C",str(REPO),*args],"GIT_PREFLIGHT").decode().strip()
def gh(method,endpoint,payload=None):
    args=["gh","api","--method",method,f"repos/{REMOTE}/{endpoint}"]
    if payload is not None: args+=["--input","-"]
    return json.loads(cmd(args,"GITHUB_API_"+method,None if payload is None else canonical(payload)))
def names():
    return {i["name"] for i in json.loads(cmd(["gh","secret","list","--repo",REMOTE,"--json","name"],"SECRET_LIST"))}
def remote_head(branch=BRANCH):
    return gh("GET","git/ref/heads/"+branch)["object"]["sha"]
def check_branch(head):
    require(remote_head()==head and remote_head("main")==BASE,"REMOTE_HEAD_MISMATCH")
def add_file(head,path,content,message):
    check_branch(head)
    backup="backup/v85-hosted-normalization-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    gh("POST","git/refs",{"ref":"refs/heads/"+backup,"sha":head})
    require(remote_head(backup)==head,"BACKUP_FAILED")
    tree=gh("POST","git/trees",{"base_tree":gh("GET","git/commits/"+head)["tree"]["sha"],
                "tree":[{"path":path,"mode":"100644","type":"blob","content":content}]})["sha"]
    new=gh("POST","git/commits",{"message":message,"tree":tree,"parents":[head]})["sha"]
    diff=gh("GET",f"compare/{head}...{new}")
    require(diff["ahead_by"]==1 and diff["behind_by"]==0 and len(diff["files"])==1 and
            diff["files"][0]["filename"]==path and diff["files"][0]["status"]=="added","DIFF")
    check_branch(head)
    gh("PATCH","git/refs/heads/"+BRANCH,{"sha":new,"force":False})
    check_branch(new)
    require(base64.b64decode(gh("GET",f"contents/{path}?ref={new}")["content"]).decode()==content,"READBACK")
    return new
def validated_manifest(head,explicit):
    candidates=list(Path("/root").glob("v85-direct-keep-locators-*/direct-keep-locators.json"))
    if explicit: candidates=[Path(explicit)]
    require(len(candidates)==1,"MANIFEST_PATH_MUST_BE_UNIQUE")
    p=candidates[0]
    side=p.with_suffix(".json.sha256")
    require(p.parent.parent==Path("/root") and p.parent.name.startswith("v85-direct-keep-locators-")
            and p.name=="direct-keep-locators.json" and p.resolve(strict=True)==p and
            side.resolve(strict=True)==side,"MANIFEST_PATH")
    require(stat.S_IMODE(p.parent.stat().st_mode)==0o700 and
            all(stat.S_IMODE(q.stat().st_mode)==0o600 and q.stat().st_uid==0 for q in (p,side)),
            "MANIFEST_PERMISSION")
    raw=p.read_bytes()
    require(side.read_text()==digest(raw)+"  "+p.name+"\n","PRIVATE_MANIFEST_SHA")
    doc=json.loads(raw)
    require(set(doc)=={"schema_version","pool_sha256","source_row_semantics_verified","locators"} and
            doc["schema_version"]==1 and doc["pool_sha256"]==POOL_SHA and doc["source_row_semantics_verified"] is False,
            "MANIFEST_SCHEMA")
    policy=json.loads(git("show",f"{head}:{POLICY}"))
    selected={i["sha"]:i["source_dataset"] for i in policy["items"]}
    require(len(selected)==len(policy["items"])==165 and digest(canonical(sorted(selected)))==ID_DIGEST,"FREEZE")
    seen=set()
    coordinates=set()
    shards={f"train-{i:05d}-of-00004.parquet" for i in range(4)}
    for r in doc["locators"]:
        require(set(r)=={"sha","source_dataset","source_file","source_row"},"PRIVATE_FIELDS")
        require(r["sha"] in selected and r["sha"] not in seen and selected[r["sha"]]==r["source_dataset"],
                "MANIFEST_ID")
        require(r["source_file"] in shards and type(r["source_row"]) is int and
                0<=r["source_row"]<460341,"MANIFEST_COORDINATE")
        coord=(r["source_file"],r["source_row"])
        require(coord not in coordinates,"DUPLICATE_COORDINATE")
        coordinates.add(coord)
        seen.add(r["sha"])
    require(len(doc["locators"])==165 and seen==set(selected),"MANIFEST_COUNT")
    compact=canonical(doc)
    require(len(compact)<=48000,"SECRET_SIZE")
    return compact
def wait_run(head):
    deadline=time.monotonic()+27*60
    while time.monotonic()<deadline:
        runs=gh("GET",f"actions/runs?head_sha={head}&event=push&per_page=30")["workflow_runs"]
        matches=[r for r in runs if r.get("path","").split("@")[0]==WORKFLOW and r["head_sha"]==head]
        require(len(matches)<=1,"DUPLICATE_RUN")
        if matches and matches[0]["status"]=="completed": return matches[0]
        if matches: print("HOSTED_RUN_ID="+str(matches[0]["id"])+" STATUS="+matches[0]["status"],flush=True)
        time.sleep(15)
    raise GuardError("HOSTED_RUN_TIMEOUT")
def interrupt(signum,frame):
    raise GuardError("OPERATOR_INTERRUPT")
def execute(head,proof,explicit):
    require(socket.gethostname().split(".")[0]=="fhc2" and os.geteuid()==0,"WRONG_HOST_OR_UID")
    require(re.fullmatch(r"[a-f0-9]{40}",head) is not None and REPO.resolve(strict=True)==REPO,"REPO")
    require(git("rev-parse","--show-toplevel")==str(REPO) and
            git("symbolic-ref","--short","HEAD")=="main" and git("rev-parse","HEAD")==BASE and
            git("rev-parse","origin/main")==BASE and not git("status","--porcelain"),"LOCAL_MAIN")
    require(git("rev-parse",f"{head}:{POLICY}")==POLICY_BLOB and git("rev-parse",f"{head}:{PRIOR}")==PRIOR_BLOB
            and git("rev-parse",f"{head}:reports/assistant-results/latest.json")==LATEST and
            not git("ls-tree",head,"--",TRIGGER,REPORT),"PINNED_INPUTS_OR_ALREADY_RUN")
    check_branch(head)
    run=gh("GET",f"actions/runs/{proof}")
    require(run["head_sha"]==head and run["head_branch"]==BRANCH and run["conclusion"]=="success"
            and run["status"]=="completed" and run["path"].split("@")[0]==PROOF,"SYNTHETIC_PROOF")
    payload=validated_manifest(head,explicit)
    require(SECRET not in names(),"SECRET_ALREADY_EXISTS")
    trigger=None
    result=None
    cleanup=False
    attempted=False
    try:
        # gh encrypts the secret locally; plaintext only on stdin, never args or logs.
        require(SECRET not in names(),"SECRET_ALREADY_EXISTS")
        attempted=True
        cmd(["gh","secret","set",SECRET,"--repo",REMOTE],"SECRET_SET",payload)
        require(SECRET in names(),"SECRET_SET_VERIFY")
        del payload
        trigger=add_file(head,TRIGGER,json.dumps({"schema_version":1,"purpose":"authorized historical normalization verification",
                          "synthetic_run_id":proof},indent=2)+"\n","V85: trigger hosted historical normalization verification")
        print("TRIGGER_COMMIT="+trigger,flush=True)
        result=wait_run(trigger)
    finally:
        # Never leave the temporary credential on a normal exit, failure or signal.
        if attempted:
            if SECRET in names():
                cmd(["gh","secret","delete",SECRET,"--repo",REMOTE],"SECRET_DELETE")
            cleanup=SECRET not in names()
            require(cleanup,"SECRET_DELETE_VERIFY")
            print("TEMPORARY_SECRET_REMOVED=PASS",flush=True)
    require(result is not None and trigger is not None and cleanup,"RUN_RESULT")
    conclusion=result["conclusion"]
    receipt={"schema_version":1,"project":"Mini-Kuzai","phase":"03","step_id":"V85-HOSTED-NORMALIZATION-TRANSPORT-001",
             "step_status":"PASS" if conclusion=="success" else "FAIL",
             "status":"LOCATOR_SECRET_REMOVED_AFTER_HOSTED_RUN","run_id":result["id"],"run_conclusion":conclusion,
             "source_commit":trigger,"metrics":{"MANIFEST_ONLY_TRANSFER":1,"PRIVATE_LOCATORS_TRANSFERRED":165,
             "TEMPORARY_SECRET_REMOVED":1,"LOCAL_POOL_TRANSFER":0,"RAW_LOCAL_CORPUS_TRANSFER":0,
             "TRAINING_STARTED":0,"BLIND_ACCESS":0},
             "next_action":"VERIFY_HOSTED_NORMALIZATION_ARTIFACT" if conclusion=="success" else "REVIEW_HOSTED_FAILURE"}
    # Only non-sensitive aggregate evidence; never the secret or coordinate map.
    commit=add_file(trigger,REPORT,json.dumps(receipt,sort_keys=True,indent=2)+"\n",
                    "gogit: record hosted normalization transport and verified secret cleanup")
    print(MARKER)
    print("STEP_ID="+receipt["step_id"])
    print("STEP_STATUS="+receipt["step_status"])
    print("HOSTED_RUN_ID="+str(result["id"]))
    print("TEMPORARY_SECRET_REMOVED=1")
    print("REPORT_COMMIT="+commit)
    print("NEXT_ACTION="+receipt["next_action"])
    require(conclusion=="success","HOSTED_RUN_FAILED")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("head")
    p.add_argument("proof",type=int)
    p.add_argument("--manifest")
    a=p.parse_args()
    signal.signal(signal.SIGTERM,interrupt)
    signal.signal(signal.SIGINT,interrupt)
    try: execute(a.head,a.proof,a.manifest)
    except GuardError as e:
        print(MARKER)
        print("ERROR_CODE="+str(e))
        raise SystemExit(1) from None
    except Exception as e:
        print(MARKER)
        print("ERROR_TYPE="+type(e).__name__)
        raise SystemExit(1) from None
if __name__=="__main__": main()
