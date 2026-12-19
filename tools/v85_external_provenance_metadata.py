#!/usr/bin/env python3
"""Public metadata only, or an explicit FHC2 TRAIN-shard byte-integrity check."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import urllib.error
import urllib.request

SOURCE = {
  "dataset": "HuggingFaceTB/smol-smoltalk",
  "data_revision": "f80219b491a28e79600fa320e075752f1ea0303e",
  "card_revision": "f73fe857d519ff6ac5af2ea67c4d3834da7b8bcc",
  "declared_license": "apache-2.0",
  "train_rows": 460341,
  "shards": [
    {
      "path": "data/train-00000-of-00004.parquet",
      "bytes": 229710350,
      "sha256": "498cd4580014f42c40cfde066573564ed28e3e1548a5566715b615f5ea932856"
    },
    {
      "path": "data/train-00001-of-00004.parquet",
      "bytes": 230298184,
      "sha256": "5412c03df579fc7dd7d06c7f5249627d99d0621882fb8f2cd5c13582eb2a80f6"
    },
    {
      "path": "data/train-00002-of-00004.parquet",
      "bytes": 230587255,
      "sha256": "aefcac6571abf275b4e1629baa01f326c0fe279d35cd0349b7439319923815a7"
    },
    {
      "path": "data/train-00003-of-00004.parquet",
      "bytes": 231879938,
      "sha256": "c15edfca888c9924a626dad7b7f4e9f08d8f406f997ac13be46bc9be0a6192db"
    }
  ]
}
FREEZE_PINS = {
    "reviews/smoltalk-v59-final-mix-freeze-authorization/FINAL-MIX-FREEZE-001.json":
        "8c49b6e3d9daec8b614854924afdbd1eb63def08",
    "reviews/smoltalk-v62-training-authorization/TRAINING-FREEZE-001.json":
        "de55e6f71c48202d908423833c0ef5f4471ca00e",
}
FROZEN_SET_SHA256 = "efdd4032d61fdd7f0c10263ed1f0873295d8e69976ae4cf21ca444401a583045"
BASE = "47053cea672558c6ac172083769fea4eb26ac61b"
LOCAL_RAW = Path("/root/Mini-Kuzai/data/external/smol-smoltalk/raw")
API = "https://huggingface.co/api/datasets/" + SOURCE["dataset"]
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"


class GuardError(RuntimeError):
    pass


def require(condition, code):
    if not condition:
        raise GuardError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise GuardError("METADATA_REDIRECT_BLOCKED")


def api_json(suffix):
    # All callers use fixed metadata endpoints, never resolve/raw data URLs.
    url = API + suffix
    request = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "Mini-Kuzai-V85-provenance-metadata",
    })
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=30) as reply:
        require(reply.status == 200 and reply.geturl() == url,
                "METADATA_HTTP_IDENTITY")
        require(reply.headers.get_content_type() == "application/json",
                "METADATA_CONTENT_TYPE")
        limit = 512 * 1024
        value = reply.read(limit + 1)
        require(len(value) <= limit, "METADATA_SIZE_LIMIT")
        return json.loads(value)


def checked_freeze():
    values = []
    root = Path.cwd().resolve()
    for relative, expected in FREEZE_PINS.items():
        path = root / relative
        require(path.is_file() and path.resolve(strict=True) == path,
                "FREEZE_METADATA_PATH")
        data = path.read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        require(blob == expected, "FREEZE_METADATA_BLOB_MISMATCH")
        values.append(json.loads(data)["public_direct_keep"])
    first, second = values
    require(first == second, "V59_V62_DIRECT_KEEP_MISMATCH")
    expected = {"PERSONA_CORE": (86, 142, 182787),
                "GENERAL_SUPPORT": (68, 76, 63213),
                "LEGACY_STRUCTURED_KEEP": (11, 20, 24877)}
    require(set(first["streams"]) == set(expected), "STREAM_NAMES_CHANGED")
    ids = []
    for name, (records, segments, tokens) in expected.items():
        stream = first["streams"][name]
        sha_list = stream["source_shas"]
        require((stream["conversations"], stream["segments"], stream["tokens"]) ==
                (records, segments, tokens) and len(sha_list) == records and
                all(re.fullmatch(r"[a-f0-9]{64}", s) for s in sha_list),
                "STREAM_METADATA_MISMATCH")
        ids.extend(sha_list)
    require(len(ids) == len(set(ids)) == 165, "DIRECT_KEEP_DUPLICATES")
    require(hashlib.sha256(canonical(sorted(ids))).hexdigest() ==
            first["source_shas_sha256"] == FROZEN_SET_SHA256, "DIRECT_KEEP_SET_DIGEST")
    require((first["conversations"], first["segments"], first["tokens"]) ==
            (165, 238, 270877), "DIRECT_KEEP_TOTALS")


def verify_tree(revision):
    tree = api_json("/tree/" + revision + "/data")
    require(isinstance(tree, list), "TREE_METADATA_TYPE")
    # Only the four exact TRAIN metadata entries are selected. No TEST
    # or other corpus content is requested, opened, parsed or retained.
    for expected in SOURCE["shards"]:
        matches = [item for item in tree if item.get("path") == expected["path"]]
        require(len(matches) == 1, "TRAIN_SHARD_METADATA_MISSING")
        item = matches[0]
        lfs = item.get("lfs") or {}
        require(item.get("type") == "file" and item.get("size") == expected["bytes"]
                and lfs.get("size") == expected["bytes"]
                and lfs.get("oid") == expected["sha256"],
                "TRAIN_SHARD_METADATA_MISMATCH")


def hosted(output):
    require(os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
            os.environ.get("GITHUB_REF") ==
            "refs/heads/design/v85-cpu-first-20261213", "UNAPPROVED_RUNNER_OR_REF")
    checked_freeze()
    verify_tree(SOURCE["data_revision"])
    verify_tree(SOURCE["card_revision"])
    card = api_json("/revision/" + SOURCE["card_revision"])
    require(card.get("sha") == SOURCE["card_revision"], "CARD_REVISION_MISMATCH")
    require((card.get("cardData") or {}).get("license") == SOURCE["declared_license"],
            "CARD_LICENSE_MISMATCH")
    result = {
        "schema_version": 1, "step_id": "V85-EXTERNAL-PROVENANCE-METADATA-001",
        "status": "PUBLIC_METADATA_ONLY", "source_commit": os.environ["GITHUB_SHA"],
        "run_id": int(os.environ["GITHUB_RUN_ID"]),
        "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        "base_commit": BASE, "dataset": SOURCE["dataset"],
        "data_revision": SOURCE["data_revision"], "card_revision": SOURCE["card_revision"],
        "declared_license": SOURCE["declared_license"],
        "metrics": {
            "UPSTREAM_METADATA_PASS": 1, "TRAIN_SHARD_PINS": 4,
            "TRAIN_SHARD_REVISIONS_MATCH": 2, "DECLARED_LICENSE_MATCH": 1,
            "DIRECT_KEEP_V59_V62_METADATA_MATCH": 1, "DIRECT_KEEP_DISTINCT_IDS": 165,
            "DIRECT_KEEP_STREAMS": 3, "DIRECT_KEEP_HISTORICAL_SEGMENTS": 238,
            "DIRECT_KEEP_HISTORICAL_TOKENS": 270877,
            "FHC2_RAW_SHARD_HASH_MATCH_CONFIRMED": 0,
            "DIRECT_KEEP_ROW_LOCATORS_VERIFIED": 0,
            "DIRECT_KEEP_SOURCE_TRANSFORMATION_VERIFIED": 0,
            "EXTERNAL_DATA_RELEASE_AUTHORIZED": 0, "UPSTREAM_CORPUS_DOWNLOAD": 0,
            "LOCAL_POOL_ACCESS": 0, "UPSTREAM_TEST_ACCESS": 0,
            "TRAINING_STARTED": 0, "TRAINING_AUTHORIZED": 0,
            "V85_BLIND_ACCESS": 0, "SCIENTIFIC_EXECUTION": 0, "V85_STARTED": 0,
        },
        "next_action": "FHC2_RAW_TRAIN_BYTE_INTEGRITY_AND_LOCATOR_REVIEW",
    }
    raw = canonical(result) + b"\n"
    with output.open("xb") as handle:
        handle.write(raw)
    with output.with_suffix(".json.sha256").open("x", encoding="ascii") as handle:
        handle.write(f"{hashlib.sha256(raw).hexdigest()}  {output.name}\n")
    print("UPSTREAM_METADATA_PASS=1")


def local_hash_only():
    # Operational hash verification only. No scientific calculation,
    # Parquet parsing, external pool access, transfer, or file writes.
    require(socket.gethostname().split(".")[0] == "fhc2" and os.geteuid() == 0,
            "WRONG_HOST_OR_UID")
    require(LOCAL_RAW.resolve(strict=True) == LOCAL_RAW,
            "RAW_DIRECTORY_NOT_CANONICAL")
    for item in SOURCE["shards"]:
        path = LOCAL_RAW / Path(item["path"]).name
        require(path.resolve(strict=True) == path and path.is_file()
                and not path.is_symlink(), "RAW_TRAIN_PATH_MISMATCH")
        sha = hashlib.sha256()
        with path.open("rb") as handle:
            before = os.fstat(handle.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_size == item["bytes"],
                    "RAW_TRAIN_SIZE_MISMATCH")
            while chunk := handle.read(4 * 1024 * 1024):
                sha.update(chunk)
            after = os.fstat(handle.fileno())
            require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                     before.st_ctime_ns) ==
                    (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                     after.st_ctime_ns), "RAW_TRAIN_FILE_CHANGED")
        require(sha.hexdigest() == item["sha256"], "RAW_TRAIN_SHA256_MISMATCH")
    print(MARKER)
    print("STEP_ID=V85-EXTERNAL-RAW-TRAIN-INTEGRITY-001")
    print("RAW_TRAIN_SHARDS_HASH_MATCH=4")
    print("RAW_TRAIN_SHARDS_EXPECTED=4")
    print("LOCAL_RAW_TRAIN_SOURCE_BYTES_MATCH=1")
    print("PARQUET_PARSED=0")
    print("UPSTREAM_TEST_ACCESS=0")
    print("LOCAL_POOL_ACCESS=0")
    print("DATA_TRANSFER=0")
    print("EXTERNAL_DATA_RELEASE_AUTHORIZED=0")
    print("TRAINING_STARTED=0")
    print("BLIND_ACCESS=0")
    print("SCIENTIFIC_EXECUTION=0")
    print("NEXT_ACTION=VERIFY_DIRECT_KEEP_LOCATORS_AND_TRANSFORMATION")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--hosted", type=Path, metavar="AGGREGATE_JSON")
    mode.add_argument("--local-train-hash-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.local_train_hash_only:
            local_hash_only()
        else:
            hosted(args.hosted)
    except GuardError as exc:
        print(MARKER)
        print("PROVENANCE_STATUS=FAIL")
        print("ERROR_CODE=" + str(exc))
        raise SystemExit(1) from None
    except Exception as exc:
        print(MARKER)
        print("PROVENANCE_STATUS=FAIL")
        print("ERROR_TYPE=" + type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
