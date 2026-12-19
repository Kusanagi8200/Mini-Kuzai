#!/usr/bin/env python3
"""Approved read-only parity on frozen TRAIN, VALIDATION and tokenizer; no training."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = ROOT / "config/v85-controlled-cpu-allowlist.json"
ALLOWLIST_SHA256 = "262a9c5d9da852b8af639a961b4b5ce2e4ee8ad9c2e2b09f6fd8672096025208"
BASE = "47053cea672558c6ac172083769fea4eb26ac61b"
CONTEXT = 2048
SAFE_MAX_FILE_BYTES = 16 * 1024 * 1024


class GuardError(RuntimeError):
    pass


def require(condition, code):
    if not condition:
        raise GuardError(code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def blob_sha(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def regular_bytes(relative):
    p = Path(relative)
    require(not p.is_absolute() and ".." not in p.parts, "PATH_TRAVERSAL")
    path = ROOT / p
    require(path.is_file() and not path.is_symlink() and
            path.resolve(strict=True) == path, "UNSAFE_OR_MISSING_FILE")
    require(path.stat().st_size <= SAFE_MAX_FILE_BYTES, "FILE_SIZE_LIMIT")
    return path.read_bytes()


def load_scope():
    payload = regular_bytes(str(ALLOWLIST.relative_to(ROOT)))
    require(sha256(payload) == ALLOWLIST_SHA256, "ALLOWLIST_DIGEST_MISMATCH")
    scope = json.loads(payload)
    require(scope["base_commit"] == BASE and
            scope["authorized_scope"] == "READ_ONLY_ENGINEERING_PARITY" and
            not scope["training_authorized"] and
            not scope["scientific_execution_authorized"] and
            not scope["public_external_pool_authorized"] and
            not scope["blind_authorized"], "SCOPE_MISMATCH")
    entries = scope["data_files"]
    paths = {e["path"] for e in entries}
    require(len(entries) == len(paths) == 38, "ALLOWLIST_CARDINALITY")
    expected_dirs = {"train": "data/phase-03/train/",
                     "validation": "data/phase-03/validation/",
                     "tokenizer": "data/phase-03/tokenizers/"}
    for entry in entries:
        split, path = entry["split"], entry["path"]
        prefix = expected_dirs.get(split)
        require(prefix is not None and path.startswith(prefix) and
                "/" not in path[len(prefix):] and
                not path[len(prefix):].startswith("."), "SPLIT_PATH_MISMATCH")
        require(path.endswith(".jsonl") if split != "tokenizer" else
                path == "data/phase-03/tokenizers/tokenizer-v56-final.json",
                "FILE_TYPE_MISMATCH")
    # Inspect directory entries only; do not open any unexpected file.
    present = set()
    for path in (ROOT / "data").rglob("*"):
        require(not path.is_symlink(), "DATA_TREE_SYMLINK")
        if path.is_file():
            present.add(str(path.relative_to(ROOT)))
        else:
            require(path.is_dir(), "UNSUPPORTED_DATA_ENTRY")
    require(present == paths, "SPARSE_DATA_SCOPE_MISMATCH")
    require(sum(e["split"] == "train" for e in entries) == 19 and
            sum(e["split"] == "validation" for e in entries) == 18 and
            sum(e["split"] == "tokenizer" for e in entries) == 1,
            "SPLIT_FILE_COUNTS")
    for path, digest in scope["source_pins"].items():
        require(blob_sha(regular_bytes(path)) == digest, "HISTORICAL_SOURCE_MISMATCH")
    require(sha256(regular_bytes("tools/v85_cpu_adapter.py")) ==
            scope["adapter_sha256"], "ADAPTER_SOURCE_MISMATCH")
    raw = {}
    for entry in entries:
        value = regular_bytes(entry["path"])
        require(blob_sha(value) == entry["git_blob_sha"], "DATA_BLOB_MISMATCH")
        if "sha256" in entry:
            require(sha256(value) == entry["sha256"], "DATA_SHA256_MISMATCH")
        raw[entry["path"]] = value
    return scope, raw


def historical_reference(conv, seg):
    # Parse and compile exactly these reviewed functions from the pinned trainer.
    # Do not import the trainer or initialize torch/model/optimizer.
    tree = ast.parse(regular_bytes("mini_kuzai/phase03_v62_trainer.py"))
    wanted = {"encode_messages", "_segment_messages"}
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in wanted]
    require(len(nodes) == 2 and {node.name for node in nodes} == wanted,
            "REFERENCE_FUNCTIONS")
    env = {"CONV": conv, "SEG": seg, "BOS_ID": 1, "EOS_ID": 2,
           "CONTEXT_LENGTH": CONTEXT}
    exec(compile(ast.Module(body=nodes, type_ignores=[]),
                 "pinned_historical_reference", "exec"), env)
    return env["_segment_messages"]


def literal_serialization(messages):
    # Independently express the frozen text format, not a call to the adapter.
    return "\n\n".join(("USER:\n" if message["role"] == "user"
                        else "MINI-KUZAI:\n") + message["content"]
                       for message in messages)


def literal_reference(tokenizer, messages):
    pairs = [messages[i:i + 2] for i in range(0, len(messages), 2)]
    result = []
    current, first = [], 0
    for index, pair in enumerate(pairs):
        candidate = current + pair
        ids = tokenizer.encode(literal_serialization(candidate),
                               add_bos=True, add_eos=True)
        if len(ids) > CONTEXT:
            require(bool(current), "OVERSIZED_PAIR")
            previous = tokenizer.encode(literal_serialization(current),
                                        add_bos=True, add_eos=True)
            result.append((first, index, previous))
            current, first = pair, index
            require(len(tokenizer.encode(literal_serialization(current),
                        add_bos=True, add_eos=True)) <= CONTEXT, "OVERSIZED_PAIR")
        else:
            current = candidate
    if current:
        result.append((first, len(pairs),
                       tokenizer.encode(literal_serialization(current),
                                        add_bos=True, add_eos=True)))
    return result


def checked_split(scope, raw, split, adapter, tokenizer, reference, conv):
    count = segments = tokens = 0
    ids, groups = set(), set()
    for entry in scope["data_files"]:
        if entry["split"] != split:
            continue
        rows = [json.loads(line) for line in raw[entry["path"]].splitlines()
                if line.strip()]
        require(len(rows) == entry["records"], "FROZEN_RECORD_COUNT")
        batch_groups = set()
        for row in rows:
            require(isinstance(row, dict) and row.get("split") == split,
                    "ROW_SPLIT_MISMATCH")
            rid, gid = row.get("id"), row.get("group_id")
            require(isinstance(rid, str) and rid and rid not in ids and
                    isinstance(gid, str) and gid, "ROW_IDENTITY_MISMATCH")
            ids.add(rid)
            groups.add(gid)
            batch_groups.add(gid)
            messages = row["messages"]
            conv.validate_messages(messages)
            require(conv.serialize_messages(messages) == literal_serialization(messages),
                    "SERIALIZATION_PARITY")
            actual = adapter.encode_segments(tokenizer, messages)
            historical = reference(tokenizer, messages)
            independent = literal_reference(tokenizer, messages)
            require([(x["segment_index"], x["token_ids"]) for x in actual] == historical,
                    "HISTORICAL_TOKEN_PARITY")
            require([(x["pair_start"], x["pair_end"], x["token_ids"]) for x in actual] ==
                    independent, "INDEPENDENT_BOUNDARY_PARITY")
            cursor = 0
            for index, segment in enumerate(actual):
                token_ids = segment["token_ids"]
                require(segment["segment_index"] == index and
                        segment["pair_start"] == cursor and
                        segment["pair_end"] > cursor and
                        2 <= len(token_ids) <= CONTEXT and
                        (token_ids[0], token_ids[-1]) == (1, 2) and
                        all(type(t) is int and 0 <= t < 1024 for t in token_ids),
                        "SEGMENT_INVARIANT")
                expected_text = literal_serialization(
                    messages[2 * cursor:2 * segment["pair_end"]])
                require(tokenizer.decode(token_ids[1:-1]) == expected_text,
                        "LOSSLESS_DECODE_MISMATCH")
                cursor = segment["pair_end"]
                segments += 1
                tokens += len(token_ids)
            require(cursor == len(messages) // 2, "PAIR_COVERAGE_MISMATCH")
            count += 1
        if split == "validation":
            require(len(batch_groups) == 1, "VALIDATION_GROUP_MISMATCH")
    return {"records": count, "groups": len(groups), "segments": segments,
            "tokens": tokens}, ids, groups


def run(output):
    start = time.monotonic()
    require(sys.version_info[:2] == (3, 12), "PYTHON_VERSION")
    scope, raw = load_scope()
    # Only import frozen stdlib source after file/allowlist identity checks.
    from tools import v85_cpu_adapter as adapter
    conv, seg, tok = adapter.modules()
    token_entry = next(x for x in scope["data_files"] if x["split"] == "tokenizer")
    tokenizer = tok.ByteBPETokenizer.from_dict(json.loads(raw[token_entry["path"]]))
    require(tokenizer.family == "byte_bpe_whitespace" and tokenizer.vocab_size == 1024,
            "TOKENIZER_IDENTITY")
    reference = historical_reference(conv, seg)
    train, train_ids, train_groups = checked_split(scope, raw, "train", adapter,
                                                  tokenizer, reference, conv)
    validation, val_ids, val_groups = checked_split(scope, raw, "validation", adapter,
                                                   tokenizer, reference, conv)
    e = scope["expected"]
    require(train == {"records": e["train_records"], "groups": e["train_groups"],
                      "segments": e["train_segments"], "tokens": e["train_tokens"]},
            "HISTORICAL_TRAIN_TOTALS")
    require(validation["records"] == e["validation_records"] and
            validation["groups"] == e["validation_groups"], "VALIDATION_TOTALS")
    require(not train_ids.intersection(val_ids) and
            not train_groups.intersection(val_groups), "CROSS_SPLIT_COLLISION")
    result = {
        "schema_version": 1, "step_id": scope["scope_id"],
        "status": "CONTROLLED_READ_ONLY_ENGINEERING_PASS",
        "source_commit": os.environ["GITHUB_SHA"], "base_commit": BASE,
        "run_id": int(os.environ["GITHUB_RUN_ID"]),
        "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        "allowlist_sha256": ALLOWLIST_SHA256,
        "python_version": platform.python_version(),
        "metrics": {
            "CONTROLLED_CPU_PREFLIGHT_PASS": 1,
            "CONTROLLED_HOSTED_READ_ONLY_AUTHORIZED": 1,
            "TRAIN_FILES": e["train_files"], "TRAIN_RECORDS": train["records"],
            "TRAIN_GROUPS": train["groups"], "TRAIN_SEGMENTS": train["segments"],
            "TRAIN_TOKENS": train["tokens"],
            "VALIDATION_FILES": e["validation_files"],
            "VALIDATION_RECORDS": validation["records"],
            "VALIDATION_GROUPS": validation["groups"],
            "VALIDATION_SEGMENTS": validation["segments"],
            "VALIDATION_TOKENS": validation["tokens"],
            "SERIALIZATION_PARITY_PASS": 1, "EXACT_TOKEN_ID_PARITY_PASS": 1,
            "INDEPENDENT_SEGMENT_BOUNDARY_PASS": 1, "LOSSLESS_DECODE_PASS": 1,
            "CROSS_SPLIT_ID_COLLISIONS": 0, "CROSS_SPLIT_GROUP_COLLISIONS": 0,
            "TOKENIZER_VOCAB": 1024, "MAX_CONTEXT": CONTEXT,
            "AUTHORIZED_DATA_FILES": 38, "EXTERNAL_POOL_ACCESS": 0,
            "V85_BLIND_ACCESS": 0, "TRAINING_AUTHORIZED": 0,
            "TRAINING_STARTED": 0, "SCIENTIFIC_EXECUTION": 0, "V85_STARTED": 0,
            "RAW_OUTPUT_ARTIFACTS": 0, "TOKEN_ID_OUTPUT_ARTIFACTS": 0,
            "DATA_CACHE_USED": 0,
            "WALL_MS": round((time.monotonic() - start) * 1000),
            "PEAK_RSS_KIB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
        "next_action": "REVIEW_EXTERNAL_SOURCE_PROVENANCE_AND_SCIENTIFIC_PROTOCOL",
    }
    # The only retained output is aggregate counts, identities of public code
    # and allowlist, and resource metrics. Never write messages, tokens or IDs.
    data = canonical(result)
    with output.open("xb") as handle:
        handle.write(data)
    with output.with_suffix(".json.sha256").open("x", encoding="ascii") as handle:
        handle.write(f"{sha256(data)}  {output.name}\n")
    print("CONTROLLED_CPU_PREFLIGHT=PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        # Fail closed outside the explicitly bounded hosted job.
        require(os.environ.get("GITHUB_ACTIONS") == "true" and
                os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted",
                "NOT_GITHUB_HOSTED")
        require(os.environ.get("GITHUB_REF") ==
                "refs/heads/design/v85-cpu-first-20261213", "UNAPPROVED_REF")
        run(args.output)
    except GuardError as exc:
        # Guard codes are fixed program strings, never data-derived text.
        print("CONTROLLED_CPU_PREFLIGHT=FAIL")
        print("ERROR_CODE=" + str(exc))
        raise SystemExit(1) from None
    except Exception as exc:
        print("CONTROLLED_CPU_PREFLIGHT=FAIL")
        print("ERROR_TYPE=" + type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
