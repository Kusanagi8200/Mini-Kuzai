"""V85 scientific runner. Execution disabled until explicit frozen START gate."""
import hashlib
import json
import os
from pathlib import Path
import sys
import platform
from tools import v85_controlled_cpu_preflight as pre

def run(directory, output):
    pre.require(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","HOSTED_ONLY")
    pre.require(os.environ.get("GITHUB_REF")=="refs/heads/research/v85-hosted-transform-20261219","REF")
    from v85_execution_gate import verify_start, verify_validation_evidence
    verify_start()
    # Final authorization must pin the reviewed workflow and implementation.
    authorization=json.loads(pre.regular_bytes("config/v85-execution-authorization-001.json"))
    pre.require(authorization.get("status")=="AUTHORIZED_HOSTED_SCIENTIFIC_ONLY","EXECUTION_AUTHORIZATION")
    pins=authorization.get("git_blob_pins",{})
    required={"tools/v85_scientific_runner.py","tools/v85_scientific_mask_core.py","tools/v85_scientific_controlled_loader.py","tools/v85_scientific_external_loader.py","tools/v85_execution_gate.py",".github/workflows/v85-scientific-execution.yml","config/v85-cpu-tensor-requirements.txt","config/v85-hosted-locator-requirements.txt"}
    pre.require(required.issubset(pins),"EXECUTION_PIN_SET")
    for path,expected in pins.items():
        pre.require(pre.blob_sha(pre.regular_bytes(path))==expected,"EXECUTION_PIN")
    evidence=verify_validation_evidence()
    manifest=os.environ.pop("V85_LOCATOR_MANIFEST","").encode()
    pre.require(bool(manifest),"LOCATOR_SECRET_MISSING")
    metrics=compute(directory,manifest)
    metrics.update(evidence)
    result={"schema_version":1,"step_id":"V85-HOSTED-SCIENTIFIC-001","step_status":"PASS","source_commit":os.environ["GITHUB_SHA"],"run_id":int(os.environ["GITHUB_RUN_ID"]),"replica":int(os.environ["V85_REPLICA"]),"metrics":metrics}
    payload=pre.canonical(result)
    with output.open("xb") as handle:
        handle.write(payload)
    with output.with_suffix(".json.sha256").open("x") as handle:
        handle.write(pre.sha256(payload)+"  "+output.name+"\\n")
    print("V85_SCIENTIFIC=PASS")

def compute(directory, manifest):
    from v85_scientific_controlled_loader import load as controlled
    from v85_scientific_external_loader import load as external
    from v85_scientific_mask_core import compare, historical_boundary_index
    raw=pre.regular_bytes("reviews/smoltalk-v62-training-authorization/TRAINING-FREEZE-001.json")
    pre.require(pre.blob_sha(raw)=="de55e6f71c48202d908423833c0ef5f4471ca00e","V62_FREEZE_PIN")
    freeze=json.loads(raw)
    streams=freeze["public_direct_keep"]["streams"]
    order=("PERSONA_CORE","GENERAL_SUPPORT","LEGACY_STRUCTURED_KEEP")
    ids={s:streams[s]["source_shas"] for s in order}
    tokenizer,records,validation_texts,controlled_rows=controlled()
    external_records,external_rows=external(directory,manifest,tokenizer,validation_texts,ids)
    train=records["train"]+external_records
    historical_index=historical_boundary_index(tokenizer,controlled_rows,external_rows,freeze)
    pre.require(len(train)==345 and len({(r[0],r[1]) for r in train})==272,"TRAIN_CARDINALITY")
    exposure,predicted,terminal,intermediate=compare(tokenizer,train,historical_index)
    pre.require((exposure,predicted,terminal,intermediate)==(295416,295071,345,159),"HISTORICAL_TOTALS")
    validation=records["validation"]
    val_tokens=sum(len(r[4]) for r in validation)
    pre.require(len(validation)==36 and val_tokens==9242,"VALIDATION_TOTALS")
    return {"TRAIN_CONVERSATIONS":272,"TRAIN_SEGMENTS":345,"TRAIN_TOKENS":exposure,
            "TRAIN_LEXICAL":exposure-2*len(train),"TRAIN_PREDICTED":predicted,
            "TRAIN_TERMINAL":terminal,"TRAIN_INTERMEDIATE":intermediate,
            "VALIDATION_SEGMENTS":len(validation),"VALIDATION_TOKENS":val_tokens,
            "VALIDATION_LEXICAL":val_tokens-2*len(validation),"VALIDATION_PREDICTED":val_tokens-len(validation),
            "EXACT_TENSOR_PARITY":1,"BATCH_SCHEDULE_PARITY":1,
            "TRAINING_STARTED":0,"BLIND_ACCESS":0}

if __name__=="__main__":
    try:
        if len(sys.argv)!=3:
            raise RuntimeError("ARGUMENTS")
        run(Path(sys.argv[1]),Path(sys.argv[2]))
    except Exception as exc:
        print("V85_RUNNER=FAIL")
        print("ERROR_TYPE="+type(exc).__name__)
        raise SystemExit(1) from None
