"""V85 frozen direct-keep public metadata cross-check; never read corpus data."""
import collections
import hashlib
import json
import os
import pathlib
import re
import sys

INPUTS = {
    "reviews/smoltalk-v59-final-mix-freeze-authorization/FINAL-MIX-FREEZE-001.json": "8c49b6e3d9daec8b614854924afdbd1eb63def08",
    "reviews/smoltalk-v62-training-authorization/TRAINING-FREEZE-001.json": "de55e6f71c48202d908423833c0ef5f4471ca00e",
    "reviews/smoltalk-v59-final-mix-policy/direct-keep-001.json": "ec02149667e51fb9b5df133dc156603fcc446413",
    "reports/assistant-results/history/V85-EXTERNAL-RAW-TRAIN-INTEGRITY-001.json": "a754c80239140eab4bf931ece64dc851f9144105"
}
EXPECTED = {
    "GENERAL_SUPPORT": (68, 76, 63213),
    "LEGACY_STRUCTURED_KEEP": (11, 20, 24877),
    "PERSONA_CORE": (86, 142, 182787),
}
SOURCES = {
    "smol-magpie-ultra-short": 107,
    "openhermes-50k": 43,
    "explore-instruct-rewrite": 6,
    "self-oss-instruct": 9,
}

def require(condition, label):
    if not condition:
        raise SystemExit("FAIL: " + label)

def main():
    require(os.environ.get("GITHUB_ACTIONS") == "true", "GitHub Actions only")
    require(os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted", "hosted only")
    require(os.environ.get("GITHUB_REF") == "refs/heads/design/v85-cpu-first-20261213", "branch")
    require(not pathlib.Path("data").exists(), "no data checkout")
    documents = []
    for path, digest in INPUTS.items():
        raw = pathlib.Path(path).read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        require(blob == digest, "pinned Git blob: " + path)
        documents.append(json.loads(raw))
    v59, v62, policy, receipt = documents
    frozen = v59["public_direct_keep"]
    require(frozen == v62["public_direct_keep"], "V59/V62 identical external freeze")
    require(policy["bucket"] == "DIRECT_KEEP" and policy["count"] == 165, "policy count")
    require(policy["training_authorized"] is False, "policy non-authorization")
    items = policy["items"]
    keys = {"category", "persona_tier", "priority", "segments", "sha", "source_dataset", "tokens"}
    require(len(items) == 165 and all(set(i) == keys for i in items), "public metadata schema only")
    ids = [i["sha"] for i in items]
    require(len(set(ids)) == 165 and all(re.fullmatch(r"[a-f0-9]{64}", s) for s in ids), "unique IDs")
    canonical = json.dumps(sorted(ids), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    require(hashlib.sha256(canonical.encode()).hexdigest() == frozen["source_shas_sha256"] ==
            "efdd4032d61fdd7f0c10263ed1f0873295d8e69976ae4cf21ca444401a583045", "frozen ID digest")
    require(set(frozen["streams"]) == set(EXPECTED), "stream names")
    require({i["persona_tier"] for i in items} == set(EXPECTED), "policy stream names")
    for stream, expected in EXPECTED.items():
        rows = [i for i in items if i["persona_tier"] == stream]
        record = frozen["streams"][stream]
        require(set(i["sha"] for i in rows) == set(record["source_shas"]) and
                len(record["source_shas"]) == expected[0], "stream membership " + stream)
        actual = (len(rows), sum(i["segments"] for i in rows), sum(i["tokens"] for i in rows))
        require(actual == expected == tuple(record[k] for k in ("conversations", "segments", "tokens")),
                "stream totals " + stream)
    require((len(items), sum(i["segments"] for i in items), sum(i["tokens"] for i in items)) ==
            (165, 238, 270877) == tuple(frozen[k] for k in ("conversations", "segments", "tokens")), "aggregate")
    require(collections.Counter(i["source_dataset"] for i in items) == SOURCES, "source label totals")
    require(receipt["step_status"] == "PASS" and receipt["step_id"] == "V85-EXTERNAL-RAW-TRAIN-INTEGRITY-001",
            "previous GOGIT receipt")
    m = receipt["metrics"]
    require(m["RAW_TRAIN_SHARDS_HASH_MATCH"] == m["RAW_TRAIN_SHARDS_EXPECTED"] == 4, "four verified shards")
    for key in ("PARQUET_PARSED", "LOCAL_POOL_ACCESS", "EXTERNAL_DATA_RELEASE_AUTHORIZED",
                "DATA_TRANSFER", "UPSTREAM_TEST_ACCESS", "SCIENTIFIC_EXECUTION", "TRAINING_STARTED", "BLIND_ACCESS"):
        require(m[key] == 0, "previous guard " + key)
    result = {
        "schema_version": 1,
        "project": "Mini-Kuzai",
        "phase": "03",
        "step_id": "V85-EXTERNAL-DIRECT-KEEP-METADATA-001",
        "step_status": "PASS",
        "status": "HOSTED_PUBLIC_METADATA_ONLY",
        "source_commit": os.environ["GITHUB_SHA"],
        "run_id": int(os.environ["GITHUB_RUN_ID"]),
        "metrics": {
            "FROZEN_ID_MATCH": 165,
            "PUBLIC_DIRECT_KEEP_CONVERSATIONS": 165,
            "HISTORICAL_SEGMENTS_METADATA": 238,
            "HISTORICAL_TOKENS_METADATA": 270877,
            "FROZEN_STREAMS_MATCH": 3,
            "SOURCE_LABELS_MATCH": 4,
            "RAW_TRAIN_SHARDS_HASH_MATCH_PRIOR_RECEIPT": 4,
            "LOCATORS_AVAILABLE_IN_POLICY": 0,
            "DIRECT_KEEP_LOCATORS_VERIFIED": 0,
            "DIRECT_KEEP_TRANSFORM_VERIFIED": 0,
            "EXTERNAL_DATA_RELEASE_AUTHORIZED": 0,
            "TRAINING_STARTED": 0,
            "BLIND_ACCESS": 0,
            "SCIENTIFIC_EXECUTION": 0,
            "DATA_TRANSFER": 0,
            "LOCAL_POOL_ACCESS": 0,
            "UPSTREAM_TEST_ACCESS": 0,
        },
        "source_label_counts": SOURCES,
        "limitations": [
            "Counts are historical metadata, not reconstructed corpus contents.",
            "Public policy contains no source_file or source_row; exact coordinates and normalization remain unverified.",
            "Source labels do not establish individual upstream source revision or license."
        ],
        "next_action": "REVIEW_LOCATOR_EXTRACTION_PERMISSION_AND_NORMALIZATION",
    }
    out = pathlib.Path(sys.argv[1])
    payload = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    out.write_bytes(payload)
    out.with_suffix(out.suffix + ".sha256").write_text(hashlib.sha256(payload).hexdigest() + "  " + out.name + "\n")
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("STEP_ID=" + result["step_id"])
    print("STEP_STATUS=PASS")
    for key, value in result["metrics"].items():
        print(f"{key}={value}")
    print("NEXT_ACTION=" + result["next_action"])

if __name__ == "__main__":
    main()
