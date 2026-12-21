"""Technical-only V85 FINAL evidence projection. No scientific execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

STEP_ID = "PHASE03-SMOLTALK-V85-TECHNICAL-FINAL-001"
REPORT = "reports/assistant-results/history/" + STEP_ID + ".json"
CLOSURE = "config/v85-engineering-closure-001.json"
CLOSURE_PIN = "50d20afd108266bfa4560ae058057cabd8c07778"
EDITORIAL = "automation/dev-flow/editorial/V85-final.json"
STATUS = "ENGINEERING CLOSED - SCIENTIFIC EXECUTION DEFERRED"
AUTHORIZATION = "config/v85-execution-authorization-001.json"
SCOPE = "TECHNICAL_ONLY"


def evidence_path(rel):
    # V85 pinned the then-current V84 latest pointer. Its immutable history
    # has the identical Git blob; never validate against a moving pointer.
    if rel == "reports/assistant-results/latest.json":
        return "reports/assistant-results/history/PHASE03-SMOLTALK-V84-MATCHED-FLIP-SET-CONTROL-001.json"
    return rel


class TechnicalFinalError(RuntimeError):
    pass


def require(ok, message):
    if not ok:
        raise TechnicalFinalError(message)


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def read(root, rel):
    path = root / rel
    require(not Path(rel).is_absolute() and ".." not in Path(rel).parts
            and path.is_file() and not path.is_symlink()
            and path.resolve() == path, "Unsafe or missing technical evidence")
    return path.read_bytes()


def projection(root):
    root = root.resolve()
    raw = read(root, CLOSURE)
    require(blob(raw) == CLOSURE_PIN, "Engineering closure pin mismatch")
    closure = json.loads(raw)
    require(closure["status"] == "ENGINEERING_CLOSED_SCIENTIFIC_EXECUTION_DEFERRED",
            "Wrong V85 engineering closure status")
    require(all(closure[k] is False for k in (
        "scientific_full_corpus_parity_established", "scientific_execution_authorized",
        "training_authorized", "blind_authorized", "raw_data_release_authorized")),
        "Technical FINAL forbids scientific or training authorization")
    require(not (root / AUTHORIZATION).exists() and not (root / AUTHORIZATION).is_symlink(),
            "Scientific execution authorization must be absent")
    for rel, expected in closure["evidence_git_blob_pins"].items():
        require(blob(read(root, evidence_path(rel))) == expected, "Pinned engineering evidence mismatch")
    m = closure["verified_metrics"]
    require(all(type(v) is int and v >= 0 for v in m.values()), "Invalid metric type")
    require(all(m[k] == 0 for k in ("SCIENTIFIC_EXECUTION", "TRAINING_STARTED",
                                  "TRAINING_AUTHORIZED", "BLIND_ACCESS")),
            "Technical FINAL safety metrics mismatch")
    metrics = {("V85_" + k if k not in ("TRAINING_STARTED", "TRAINING_AUTHORIZED") else k): v
               for k, v in m.items()}
    metrics["V85_TECHNICAL_CLOSURE_PASS"] = 1
    metrics["SEMANTIC_VALIDATION_COMPLETE"] = 0
    return {
        "project": "Mini-Kuzai", "phase": "03", "step_id": STEP_ID,
        "status": "PUBLIC_AGGREGATE_REVIEW_ONLY",
        "source": "V85 verified hosted CPU engineering closure; scientific execution deferred",
        "closure_scope": SCOPE,
        "scientific_execution_completed": False,
        "private_conversation_data_included": False,
        "semantic_validation_complete": False,
        "training_authorized": False,
        "evidence_closure": CLOSURE,
        "evidence_closure_git_blob": CLOSURE_PIN,
        "latest_verified_scientific_step": "V84",
        "metrics": metrics,
    }


def verify(root, relative=REPORT, *, editorial=True):
    root = root.resolve()
    require(relative == REPORT, "V85 FINAL must use the exact technical report")
    raw = read(root, REPORT)
    payload = json.loads(raw)
    require(payload == projection(root), "Technical report is not exact engineering projection")
    closure = json.loads(read(root, CLOSURE))
    paths = [root / REPORT, root / CLOSURE, root / "tools/v85_technical_final.py"]
    paths += [root / evidence_path(p) for p in closure["evidence_git_blob_pins"]]
    if editorial:
        copy = json.loads(read(root, EDITORIAL))
        require(copy.get("report") == REPORT and copy.get("step") == "V85" and
                copy.get("report_sha256") == hashlib.sha256(raw).hexdigest(),
                "Technical FINAL editorial report identity mismatch")
        evidence = copy.get("evidence", {})
        require(bool(evidence) and all(type(v) is int and payload["metrics"].get(k) == v
                                      for k, v in evidence.items()), "Editorial evidence mismatch")
        require("scientific execution" in copy["narration"].lower() and
                "not executed" in copy["narration"].lower(),
                "Explicit deferred scientific execution required in narration")
        for field in (copy["youtube"]["description"], copy["linkedin"]["text"]):
            require("scientific execution" in field.lower() and "not executed" in field.lower(),
                    "Explicit technical scope required in platform copy")
        paths.append(root / EDITORIAL)
    return payload, paths


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    result, _ = verify(root, editorial=False)
    print("V85_TECHNICAL_FINAL_EVIDENCE=PASS")
    print("REPORT_SHA256=" + hashlib.sha256(read(root, REPORT)).hexdigest())
    print("SCIENTIFIC_EXECUTION=0")
