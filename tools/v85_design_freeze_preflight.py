#!/usr/bin/env python3
"""Verify frozen V85 design metadata. No dataset checkout, model or scientific run."""
import ast
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import argparse

CONFIG=Path("config/v85-scientific-design-freeze-001.json")
BASE="47053cea672558c6ac172083769fea4eb26ac61b"
MARKER="##### SECTION RESULTS FOR ASSISTANT ######"
class GuardError(RuntimeError): pass
def require(ok, label):
    if not ok: raise GuardError(label)
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def digest(value): return hashlib.sha256(value).hexdigest()
def blob(raw): return hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
def get(path,pins):
    require(path in pins and Path(path).is_file() and not Path(path).is_symlink(),"METADATA_PATH")
    raw=Path(path).read_bytes()
    require(blob(raw)==pins[path],"METADATA_BLOB")
    return json.loads(raw)
def receipt(name,pins):
    r=get("reports/assistant-results/history/"+name+".json",pins)
    require(r["step_status"]=="PASS","RECEIPT_STATUS")
    for guard in ("TRAINING_STARTED","BLIND_ACCESS","V85_BLIND_ACCESS","SCIENTIFIC_EXECUTION","V85_STARTED"):
        if guard in r["metrics"]: require(r["metrics"][guard]==0,"RECEIPT_SAFETY")
    return r["metrics"]
def check(output):
    require(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
            and os.environ.get("GITHUB_REF")=="refs/heads/design/v85-cpu-first-20261213","HOSTED_SCOPE")
    require(sys.version_info[:2]==(3,12) and not Path("data").exists(),"PYTHON_OR_DATA_SCOPE")
    raw=CONFIG.read_bytes()
    cfg=json.loads(raw)
    require(cfg["historical_base"]==BASE and cfg["status"]=="DESIGN_FROZEN_EXECUTION_BLOCKED","BASE_OR_STATUS")
    gates=cfg["gates"]
    require(gates=={"provenance_exact_hash_parity":True,"external_rights_cleared":False,
                    "runtime_implementation_frozen":False,"scientific_start_authorized":False,
                    "training_authorized":False,"blind_authorized":False,"raw_data_release_authorized":False},
            "GATE_SCOPE")
    require(cfg["external"]["release_authorized"] is False and
            cfg["external"]["scientific_reuse_authorized"] is False,"EXTERNAL_AUTHORIZATION")
    pins=cfg["git_blob_pins"]
    require(len(pins)==95 and all(re.fullmatch(r"[a-f0-9]{40}",v) for v in pins.values()),"PIN_COUNT")
    # Only exact tree entry names and object IDs, not corpus Git objects/bytes.
    tree=subprocess.check_output(["git","ls-tree","-z","HEAD","--",*sorted(pins)])
    actual={}
    for entry in tree.split(b"\0"):
        if not entry: continue
        header,path=entry.decode().split("\t",1)
        mode,kind,sha=header.split()
        require(kind=="blob" and mode=="100644" and path in pins,"TREE_ENTRY")
        actual[path]=sha
    require(actual==pins,"TREE_PIN_MISMATCH")
    allow=get("config/v85-controlled-cpu-allowlist.json",pins)
    entries=allow["data_files"]
    require(collections.Counter(e["split"] for e in entries)=={"train":19,"validation":18,"tokenizer":1}
            and len({e["path"] for e in entries})==38,"ALLOWLIST_COUNTS")
    require(all(pins[e["path"]]==e["git_blob_sha"] for e in entries),"ALLOWLIST_PINS")
    require(len([k for k in pins if k.startswith("data/phase-03/manifests/")])==19 and
            len([k for k in pins if re.search(r"V54-B\d\d-VALIDATION-FREEZE-001\.json$",k)])==18,"VALIDATION_META_PINS")
    v59=get("reviews/smoltalk-v59-final-mix-freeze-authorization/FINAL-MIX-FREEZE-001.json",pins)
    v62=get("reviews/smoltalk-v62-training-authorization/TRAINING-FREEZE-001.json",pins)
    policy=get("reviews/smoltalk-v59-final-mix-policy/direct-keep-001.json",pins)
    require(v59["public_direct_keep"]==v62["public_direct_keep"],"EXTERNAL_FREEZE_EQUALITY")
    public=v62["public_direct_keep"]
    selection=[i["sha"] for i in policy["items"]]
    require(len(selection)==len(set(selection))==165 and digest(canonical(sorted(selection)))==
            cfg["external"]["selected_ids_sha256"]==public["source_shas_sha256"],"FROZEN_SET")
    require(collections.Counter(i["source_dataset"] for i in policy["items"])==cfg["external"]["source_labels"],"SOURCE_COUNTS")
    ids=[]
    for stream in cfg["stream_order"]:
        hist=v62["training_streams"][stream]
        expected=cfg["expected_streams"][stream]
        require([hist[k] for k in ("conversations","segments","tokens")]==expected,"STREAM_TOTALS")
        if stream!="CONTROLLED_TRAIN":
            record=public["streams"][stream]
            require(record["source_shas"]==hist["source_shas"],"STREAM_ORDER_PINS")
            ids.extend(record["source_shas"])
    require(set(ids)==set(selection) and len(ids)==165,"STREAM_ID_MEMBERSHIP")
    e=cfg["expected"]
    require([sum(v[i] for v in cfg["expected_streams"].values()) for i in range(3)]==
            [e["train_conversations"],e["train_segments"],e["train_tokens"]]==[272,345,295416],
            "TRAIN_TOTALS")
    require(e["train_tokens"]-2*e["train_segments"]==e["train_lexical"]==294726 and
            e["train_tokens"]-e["train_segments"]==e["train_predicted"]==295071 and
            e["train_terminal"]==e["train_segments"]==345 and e["train_intermediate"]==159,
            "TRAIN_BOUNDARY_REFERENCE")
    require(e["validation_tokens"]-2*e["validation_segments"]==e["validation_lexical"]==9170 and
            e["validation_tokens"]-e["validation_segments"]==e["validation_predicted"]==9206,
            "VALIDATION_REFERENCE")
    control=receipt("V85-CONTROLLED-CPU-PREFLIGHT-001",pins)
    require(control["CONTROLLED_CPU_HOSTED_RUNS"]==2 and control["CONTROLLED_CPU_REPEAT_PASS"]==1 and
            [control["TRAIN_RECORDS"],control["TRAIN_TOKENS"],control["VALIDATION_RECORDS"],
             control["VALIDATION_TOKENS"]]==[107,24539,36,9242],"CONTROLLED_PROOF")
    prior=receipt("V85-EXTERNAL-PROVENANCE-METADATA-001",pins)
    require(prior["DECLARED_LICENSE_MATCH"]==1 and prior["TRAIN_SHARD_PINS"]==4,"UPSTREAM_CARD_OR_SHARDS")
    require(receipt("V85-EXTERNAL-RAW-TRAIN-INTEGRITY-001",pins)["RAW_TRAIN_SHARDS_HASH_MATCH"]==4,"RAW_BYTE_PROOF")
    m=receipt("V85-HOSTED-NORMALIZATION-CHECK-001",pins)
    require(m["RECOVERED_RECIPE_SHA_MATCH"]==165 and m["RECOVERED_RECIPE_SHA_MISMATCH"]==0 and
            m["DIRECT_KEEP_TRANSFORM_VERIFIED"]==1 and m["SOURCE_ROW_SEMANTICS_VERIFIED"]==1 and
            m["LOCAL_POOL_TRANSFER"]==0 and m["RAW_DATA_ARTIFACTS"]==0,"NORMALIZATION_PROOF")
    require(receipt("V85-HOSTED-NORMALIZATION-TRANSPORT-001",pins)["TEMPORARY_SECRET_REMOVED"]==1,"SECRET_CLEANUP")
    source="mini_kuzai/phase03_v62_trainer.py"
    trainer=Path(source).read_bytes()
    require(blob(trainer)==pins[source],"TRAINER_BLOB")
    tree=ast.parse(trainer)
    funcs={n.name for n in tree.body if isinstance(n,ast.FunctionDef)}
    require(set(cfg["method"]["historical_ast_functions"])<=funcs,"REFERENCE_FUNCTIONS")
    require(cfg["method"]["fresh_runs"]==2 and cfg["method"]["batch_sizes"]==[1,8] and
            cfg["method"]["runtime_dependency_status"]=="CPU_TENSOR_REFERENCE_VERSION_AND_HASH_LOCK_PENDING",
            "RUNTIME_GATE")
    result={"schema_version":1,"project":"Mini-Kuzai","phase":"03","step_id":"V85-SCIENTIFIC-DESIGN-FREEZE-001",
            "step_status":"PASS","status":"DESIGN_METADATA_VERIFIED_EXECUTION_BLOCKED",
            "protocol_sha256":digest(raw),"source_commit":os.environ["GITHUB_SHA"],"run_id":int(os.environ["GITHUB_RUN_ID"]),
            "metrics":{"GIT_BLOB_PINS_MATCH":len(pins),"CONTROLLED_DATA_FILE_PINS":38,"VALIDATION_METADATA_PINS":19,
                "VALIDATION_HISTORICAL_RECEIPT_PINS":18,"FROZEN_EXTERNAL_IDS":165,"EXTERNAL_HASH_PARITY_PRIOR":165,
                "HISTORICAL_STREAMS":4,"REFERENCE_FUNCTIONS_PRESENT":6,"DESIGN_FREEZE_VERIFIED":1,
                "EXTERNAL_RIGHTS_CLEARED":0,"RUNTIME_IMPLEMENTATION_FROZEN":0,"SCIENTIFIC_START_AUTHORIZED":0,
                "EXTERNAL_DATA_RELEASE_AUTHORIZED":0,"TRAINING_AUTHORIZED":0,"TRAINING_STARTED":0,
                "BLIND_ACCESS":0,"SCIENTIFIC_EXECUTION":0,"CORPUS_BYTES_READ":0},
            "next_action":cfg["next_action"]}
    payload=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    output.write_bytes(payload)
    output.with_suffix(output.suffix+".sha256").write_text(digest(payload)+"  "+output.name+"\n")
    print(MARKER)
    print("STEP_ID="+result["step_id"])
    print("STEP_STATUS=PASS")
    for k,v in result["metrics"].items(): print(f"{k}={v}")
    print("NEXT_ACTION="+result["next_action"])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try: check(a.output)
    except GuardError as ex:
        print(MARKER)
        print("ERROR_CODE="+str(ex))
        raise SystemExit(1) from None
    except Exception as ex:
        print(MARKER)
        print("ERROR_TYPE="+type(ex).__name__)
        raise SystemExit(1) from None
