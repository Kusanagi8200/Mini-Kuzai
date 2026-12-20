#!/usr/bin/env python3
"""Verify the V86 public closure projection. Reads only committed aggregate reports."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = "reports/assistant-results/history/PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-FINAL-001.json"
EDITORIAL = "automation/dev-flow/editorial/V86-final.json"
REVIEW = "reports/assistant-results/history/PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-REVIEW-001.json"
REVIEW_SHA = "3d053fa0f5538ace2d848719034a09e73b9641f05343dd600a37e6699fd72b02"
MAP = {
    "V86_CONTROLLED_TRAIN_RECORDS": "TRAIN_RECORDS",
    "V86_CONTROLLED_TRAIN_TOKENS": "TRAIN_EXPOSURE_TOKENS",
    "V86_CONTROLLED_VALIDATION_RECORDS": "VALIDATION_RECORDS",
    "V86_CONTROLLED_VALIDATION_TOKENS": "VALIDATION_EXPOSURE_TOKENS",
    "V86_HOSTED_REPLICAS": "V86_HOSTED_REPLICAS_PASS",
    "V86_ARRAY_MISMATCHES": "V86_ARRAY_MISMATCHES",
    "V86_INPUT_GIT_BLOB_MATCHES": "V86_INPUT_GIT_BLOB_MATCHES",
    "V86_FROZEN_INPUT_SHA256_MATCHES": "V86_FROZEN_INPUT_SHA256_MATCHES",
    "V86_INPUT_SHA256_CALCULATED": "V86_INPUT_SHA256_CALCULATED",
    "V86_REVIEW_CHECKS": "V86_REVIEW_CHECKS_PASS",
    "V86_HISTORICAL_COMPARISONS": "V86_HISTORICAL_COMPARISONS_PASS",
    "V86_TRAIN_TERMINAL_BOUNDARIES": "V86_TRAIN_TERMINAL_BOUNDARIES",
    "V86_TRAIN_INTERMEDIATE_BOUNDARIES": "V86_TRAIN_INTERMEDIATE_BOUNDARIES",
    "V86_TRAIN_PREDICTED_TOKENS": "V86_TRAIN_PREDICTED_TOKENS",
    "V86_VALIDATION_LEXICAL_TOKENS": "V86_VALIDATION_LEXICAL_TOKENS",
    "V86_VALIDATION_PREDICTED_TOKENS": "V86_VALIDATION_PREDICTED_TOKENS",
    "V86_SCIENTIFIC_EXECUTION": "SCIENTIFIC_EXECUTION",
    "V86_PASS": "V86_PASS",
    "V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS": "V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS",
    "V86_PEAK_MEMORY_OBSERVATION_AVAILABLE": "V86_PEAK_MEMORY_OBSERVATION_AVAILABLE",
    "V86_BLIND_ACCESS": "BLIND_ACCESS",
    "V86_CHECKPOINT_ACCESS": "CHECKPOINT_ACCESS",
    "V86_EXTERNAL_POOL_ACCESS": "EXTERNAL_POOL_ACCESS",
    "V86_RAW_DATA_PUBLISHED": "RAW_DATA_PUBLISHED",
    "TRAINING_AUTHORIZED": "TRAINING_AUTHORIZED",
    "TRAINING_STARTED": "TRAINING_STARTED",
    "SEMANTIC_VALIDATION_COMPLETE": "SEMANTIC_VALIDATION_COMPLETE"
}
METADATA = json.loads("{\"schema_version\":1,\"project\":\"Mini-Kuzai\",\"phase\":\"03\",\"step_id\":\"PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-FINAL-001\",\"status\":\"PUBLIC_AGGREGATE_REVIEW_ONLY\",\"step_status\":\"PASS\",\"source\":\"V86 controlled scientific validation, operator-approved telemetry disposition; public aggregate projection only\",\"closure_scope\":\"CONTROLLED_SCIENTIFIC_ONLY\",\"scientific_execution_completed\":true,\"scientific_validation_complete\":true,\"semantic_validation_complete\":false,\"training_authorized\":false,\"private_conversation_data_included\":false,\"review_path\":\"reports/assistant-results/history/PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-REVIEW-001.json\",\"review_sha256\":\"3d053fa0f5538ace2d848719034a09e73b9641f05343dd600a37e6699fd72b02\",\"review_git_blob\":\"8c94fcf9588035b165286c06e13fec2b175d6513\",\"run_id\":50637158584,\"aggregate_sha256\":\"4fbb5f3bc8c43c1071111a773d96b591e91c2d92acfa2edb51c8bb4b2d15a848\",\"telemetry_disposition\":\"OPERATOR_ACCEPTED_UNMEASURED_PEAK_MEMORY_NO_REEXECUTION\",\"final_publication_authorized\":true,\"limitations\":[\"Controlled TRAIN and VALIDATION preparation reproducibility only; no full corpus or model capability claim.\",\"Peak memory unavailable and explicitly accepted by the operator on 2026-12-20; no scientific rerun.\",\"No training, checkpoint, BLIND or external corpus access.\"]}")

def require(ok, label):
    if not ok:
        raise SystemExit(label)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    raw = (ROOT / REVIEW).read_bytes()
    require(sha(raw) == REVIEW_SHA, "REVIEW_SHA256")
    review = json.loads(raw)
    require(review["status"] == "CONTROLLED_SCIENTIFIC_VALIDATION_PASS" and
            review["controlled_scientific_validation_complete"] is True and
            all(review["checks"].values()), "SCIENTIFIC_REVIEW")
    require(review["metrics"]["V86_PEAK_MEMORY_OBSERVATION_AVAILABLE"] == 0, "TELEMETRY")
    metrics = {k: review["metrics"][v] for k, v in MAP.items()}
    metrics.update(V86_TELEMETRY_RESERVE_ACCEPTED=1, V86_NEW_SCIENTIFIC_RUNS_FOR_FINAL=0)
    require(all(type(v) is int and v >= 0 for v in metrics.values()), "METRICS")
    require(all(metrics[k] == 0 for k in ("TRAINING_AUTHORIZED", "TRAINING_STARTED",
            "V86_BLIND_ACCESS", "V86_CHECKPOINT_ACCESS", "V86_EXTERNAL_POOL_ACCESS",
            "V86_RAW_DATA_PUBLISHED", "SEMANTIC_VALIDATION_COMPLETE")), "SAFETY")
    require(metrics["V86_PASS"] == 1 and metrics["V86_SCIENTIFIC_EXECUTION"] == 1, "PASS")
    producer = Path(__file__).relative_to(ROOT).as_posix()
    wanted = {**METADATA, "producer": producer, "producer_sha256": sha(Path(__file__).read_bytes()), "metrics": metrics}
    report_raw = (ROOT / REPORT).read_bytes()
    require(json.loads(report_raw) == wanted, "FINAL_PROJECTION")
    editorial = json.loads((ROOT / EDITORIAL).read_bytes())
    require(editorial["step"] == "V86" and editorial["report"] == REPORT and
            editorial["report_sha256"] == sha(report_raw), "EDITORIAL_BINDING")
    require(all(metrics[k] == v and not k.endswith(("_PASS", "_BLIND_ACCESS"))
                for k, v in editorial["evidence"].items()), "EDITORIAL_METRICS")
    require(editorial["timeline"]["duration_seconds"] == 60 and
            len(editorial["timeline"]["segments"]) == 5 and
            all(s["duration_seconds"] == 12 and len(s["badge"]) <= 24 and
                0 < len(s["headline"]) <= 64 and 0 < len(s["body"]) <= 96
                for s in editorial["timeline"]["segments"]), "TIMELINE")
    require(80 <= len(editorial["narration"]) <= 900 and
            len(editorial["youtube"]["title"]) <= 100 and
            not any(x in editorial["youtube"]["description"] for x in ("http", "www", ":", "<", ">")) and
            editorial["youtube"]["publication_mode"] == "public" and
            len(editorial["linkedin"]["text"]) + len("MINI-KUZAI // LLM FROM SCRATCH\nFLOW V86 OK\n\n") <= 2800,
            "EDITORIAL_POLICY")
    print("V86_FINAL_PROJECTION=PASS")
    print("V86_EDITORIAL_STATIC=PASS")
    print("V86_TELEMETRY_RESERVE_ACCEPTED=1")
    print("TRAINING_STARTED=0")
    print("BLIND_ACCESS=0")
    print("NEW_SCIENTIFIC_RUNS=0")
    print("PIPER_PREFLIGHT=DEFERRED_TO_PUBLICATION_HOST")

if __name__ == "__main__":
    main()
