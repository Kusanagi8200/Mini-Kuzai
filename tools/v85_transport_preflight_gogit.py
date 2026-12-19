#!/usr/bin/env python3
"""Read-only FHC2 transport preflight; publish aggregate history receipt only."""
import base64
import hashlib
import json
import os
from pathlib import Path
import socket
import stat
import subprocess

REPO = "Kusanagi8200/Mini-Kuzai"
BRANCH = "design/v85-cpu-first-20261213"
REPORT = "reports/assistant-results/history/V85-TRANSPORT-PREFLIGHT-001.json"

def gh(*args, payload=None):
    p = subprocess.run(["gh", "api", *args], input=payload, capture_output=True)
    if p.returncode:
        raise RuntimeError("GITHUB_API_FAILED")
    return json.loads(p.stdout)

def main():
    if socket.gethostname().split(".")[0] != "fhc2" or os.geteuid() != 0:
        raise RuntimeError("WRONG_HOST_OR_UID")
    valid = []
    for p in Path("/root").glob("v85-direct-keep-locators-*/direct-keep-locators.json"):
        side = p.with_name(p.name + ".sha256")
        if any(x.is_symlink() for x in (p, side, p.parent)):
            continue
        if stat.S_IMODE(p.parent.stat().st_mode) != 0o700:
            continue
        if any(stat.S_IMODE(x.stat().st_mode) != 0o600 for x in (p, side)):
            continue
        data = p.read_bytes()
        if hashlib.sha256(data).hexdigest() != side.read_text().split()[0]:
            continue
        obj = json.loads(data)
        rows = obj["locators"]
        if len(rows) == 165 and all(set(x) == {"sha","source_dataset","source_file","source_row"} for x in rows):
            valid.append(data)
    if not valid or len(set(valid)) != 1:
        raise RuntimeError("MANIFEST_MISSING_OR_AMBIGUOUS")
    key = gh("repos/" + REPO + "/actions/secrets/public-key")
    if not key.get("key") or not key.get("key_id"):
        raise RuntimeError("SECRET_PUBLIC_KEY_UNAVAILABLE")
    metrics = {"MANIFEST_INTEGRITY":1,"MANIFEST_LOCATORS":165,
               "SECRET_PUBLIC_KEY_ACCESS":1,"DATA_TRANSFER":0,
               "TRAINING_STARTED":0,"BLIND_ACCESS":0}
    report = {"schema_version":1,"project":"Mini-Kuzai","phase":"03",
              "step_id":"V85-TRANSPORT-PREFLIGHT-001","step_status":"PASS",
              "producer":"tools/v85_transport_preflight_gogit.py",
              "metrics":metrics,"private_manifest_included":False,
              "private_conversation_data_included":False,
              "limitations":["Public key access does not prove secret write permission.",
                             "No secret created or data transferred."],
              "next_action":"PREPARE_EPHEMERAL_HOSTED_TRANSFORMATION_WORKFLOW"}
    payload = json.dumps({"message":"gogit: V85 transport preflight",
                          "branch":BRANCH,"content":base64.b64encode(
                              (json.dumps(report,sort_keys=True,indent=2)+"\n").encode()).decode()}).encode()
    gh("--method","PUT","repos/"+REPO+"/contents/"+REPORT,"--input","-",payload=payload)
    remote = gh("repos/"+REPO+"/contents/"+REPORT+"?ref="+BRANCH)
    if json.loads(base64.b64decode(remote["content"])) != report:
        raise RuntimeError("REMOTE_RECEIPT_MISMATCH")
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("GOGIT_REMOTE_VERIFIED=PASS")

if __name__ == "__main__":
    main()
