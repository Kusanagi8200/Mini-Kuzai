#!/usr/bin/env python3
"""FHC2 local, read-only V85 candidate inventory; no dataset parsing or transfer."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import tempfile
from datetime import datetime, timezone

BASE = "47053cea672558c6ac172083769fea4eb26ac61b"
REPO = Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
POOL = Path("/root/Mini-Kuzai/data/external/smol-smoltalk/candidates/external-candidate-pool-v0.4.jsonl")
POOL_SHA = "66867339aff94414d8b62ba2a2b7410c32db1771445b0475072729928ff08e5d"
FREEZE = "reviews/smoltalk-v62-training-authorization/TRAINING-FREEZE-001.json"
FREEZE_BLOB = "de55e6f71c48202d908423833c0ef5f4471ca00e"
MASTER = "data/phase-03/manifests/validation-master-v54.json"
MASTER_SHA = "48f36fdcb6ae7e106ef23abd8e3c34a93aeba89e8d1b8f9c7e3422807c1623e0"
TOKENIZER = "data/phase-03/tokenizers/tokenizer-v56-final.json"
TOKENIZER_SHA = "cd511d08430c40069139546c4539d5edb7f3236656ba80ff430a8f3b13d4a97a"
TRAIN_PREFIX = "data/phase-03/train/"
VAL_PREFIX = "data/phase-03/validation/"
DECL_PREFIX = "data/phase-03/manifests/"
TRAIN_PATHS = [TRAIN_PREFIX + "train-pilot-v0.2.jsonl"] + [
    TRAIN_PREFIX + f"train-batch-b{i:02d}-{ {8:'v0.5',12:'v0.3'}.get(i,'v0.2')}.jsonl"
    for i in range(1, 19)
]
BEHAVIORS = {f"B{i:02d}" for i in range(1, 19)}
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"


def require(condition, code):
    if not condition:
        raise RuntimeError(code)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args],
                                   stderr=subprocess.DEVNULL, text=True).strip()


def safe_path(root, relative):
    p = Path(relative)
    require(not p.is_absolute() and ".." not in p.parts, "UNSAFE_RELATIVE_PATH")
    path = root / p
    require(path.resolve(strict=True) == path, "SYMLINK_OR_NONCANONICAL_PATH")
    return path


def fingerprint(path, expected_sha=None, expected_blob=None, capture=False):
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "SYMLINK_OR_NONCANONICAL_PATH")
    sha = hashlib.sha256()
    blob = hashlib.sha1()
    chunks = [] if capture else None
    with path.open("rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode), "NOT_REGULAR_FILE")
        if capture:
            require(before.st_size <= 2 * 1024 * 1024, "METADATA_TOO_LARGE")
        blob.update(f"blob {before.st_size}\0".encode("ascii"))
        size = 0
        while chunk := handle.read(1024 * 1024):
            size += len(chunk)
            sha.update(chunk)
            blob.update(chunk)
            if chunks is not None:
                chunks.append(chunk)
        after = os.fstat(handle.fileno())
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                 before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                 after.st_ctime_ns) and size == before.st_size, "FILE_CHANGED_DURING_HASH")
    sha_hex, blob_hex = sha.hexdigest(), blob.hexdigest()
    require(expected_sha is None or sha_hex == expected_sha, "FROZEN_SHA256_MISMATCH")
    require(expected_blob is None or blob_hex == expected_blob, "FROZEN_GIT_BLOB_MISMATCH")
    return {"bytes": size, "sha256": sha_hex, "git_blob_sha": blob_hex}, (
        b"".join(chunks) if chunks is not None else None
    )


def checked_metadata(relative, expected_sha=None, expected_blob=None):
    path = safe_path(REPO, relative)
    pinned_blob = git(REPO, "rev-parse", f"{BASE}:{relative}")
    require(expected_blob is None or pinned_blob == expected_blob, "METADATA_PIN_MISMATCH")
    _, payload = fingerprint(path, expected_sha, pinned_blob, capture=True)
    return json.loads(payload)


def candidate(relative, split, provenance, records, expected_sha=None, expected_blob=None):
    info, _ = fingerprint(safe_path(REPO, relative), expected_sha, expected_blob)
    return {"path": relative, "split": split, "provenance": provenance,
            "expected_records": records, "classification": "REVIEW_REQUIRED",
            "release_status": "PENDING", "transfer_authorized": False, **info}


def inventory():
    require(socket.gethostname().split(".")[0] == "fhc2" and os.geteuid() == 0,
            "WRONG_HOST_OR_UID")
    require(REPO.resolve(strict=True) == REPO, "REPO_PATH_MISMATCH")
    require(git(REPO, "rev-parse", "--show-toplevel") == str(REPO), "WRONG_REPO")
    require(git(REPO, "symbolic-ref", "--short", "HEAD") == "main", "WRONG_BRANCH")
    require(git(REPO, "rev-parse", "HEAD") == BASE and
            git(REPO, "rev-parse", "origin/main") == BASE, "BASE_MISMATCH")
    require(not git(REPO, "status", "--porcelain"), "WORKTREE_DIRTY")
    frozen = checked_metadata(FREEZE, expected_blob=FREEZE_BLOB)
    master = checked_metadata(MASTER, expected_sha=MASTER_SHA)
    require(master.get("status") == "CLOSED" and master.get("target_records") == 36
            and master.get("total_behaviors") == 18, "VALIDATION_MASTER_MISMATCH")
    train = frozen["controlled_train"]["files"]
    require(len(train) == 19 and {x["path"] for x in train} == set(TRAIN_PATHS)
            and sum(x["records"] for x in train) == 107, "TRAIN_FREEZE_MISMATCH")
    entries = [candidate(x["path"], "TRAIN", "V62_CONTROLLED_TRAIN",
                         x["records"], expected_sha=x["sha256"]) for x in train]
    declarations = git(REPO, "ls-files", "--",
                       DECL_PREFIX + "validation-batch-*-freeze-declaration.json").splitlines()
    require(len(declarations) == 18 and len(set(declarations)) == 18,
            "VALIDATION_DECLARATION_COUNT_MISMATCH")
    seen_behaviors, seen_targets = set(), set()
    for relative in declarations:
        require(re.fullmatch(r"data/phase-03/manifests/validation-batch-[^/]+-freeze-declaration\.json",
                             relative) is not None, "UNEXPECTED_DECLARATION_PATH")
        decl = checked_metadata(relative)
        behavior, target = decl["behavior"], decl["target_batch"]
        require(behavior in BEHAVIORS and behavior not in seen_behaviors
                and decl["records"] == 2, "VALIDATION_BEHAVIOR_MISMATCH")
        require(re.fullmatch(r"data/phase-03/validation/[^/]+\.jsonl", target) is not None
                and target not in seen_targets, "UNEXPECTED_VALIDATION_TARGET")
        entries.append(candidate(target, "VALIDATION", "V54_FROZEN_VALIDATION",
                                 2, expected_blob=decl["target_batch_blob_sha"]))
        seen_behaviors.add(behavior)
        seen_targets.add(target)
    require(seen_behaviors == BEHAVIORS, "VALIDATION_COVERAGE_MISMATCH")
    tokenizer = candidate(TOKENIZER, "TOKENIZER", "V56_FROZEN_TOKENIZER",
                          None, expected_sha=TOKENIZER_SHA)
    entries.append(tokenizer)
    keep = frozen["public_direct_keep"]["streams"]
    require(set(keep) == {"PERSONA_CORE", "GENERAL_SUPPORT", "LEGACY_STRUCTURED_KEEP"}
            and sum(v["conversations"] for v in keep.values()) == 165,
            "PUBLIC_DIRECT_KEEP_MISMATCH")
    pool_info, _ = fingerprint(POOL, expected_sha=POOL_SHA)
    entries.append({"path": str(POOL), "split": "EXTERNAL_POOL_LOCAL_ONLY",
                    "provenance": "SMOL_SMOLTALK_V0.4",
                    "expected_records": 8000, "classification": "REVIEW_REQUIRED",
                    "release_status": "DENIED_FULL_POOL_TRANSFER",
                    "transfer_authorized": False, **pool_info})
    require(not git(REPO, "status", "--porcelain") and
            git(REPO, "rev-parse", "HEAD") == BASE, "REPO_CHANGED_DURING_INVENTORY")
    return entries


def write_private(entries):
    os.umask(0o077)
    directory = Path(tempfile.mkdtemp(prefix="v85-release-inventory-", dir="/root"))
    path = directory / "candidate-inventory.json"
    payload = {"schema_version": 1, "step_id": "V85-DATA-RELEASE-INVENTORY-001",
               "created_at_utc": datetime.now(timezone.utc).isoformat(),
               "base_commit": BASE, "status": "REVIEW_REQUIRED",
               "training_authorized": False, "scientific_execution": False,
               "release_authorized": False, "entries": entries}
    raw = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
    digest = hashlib.sha256(raw).hexdigest()
    sidecar = directory / "candidate-inventory.json.sha256"
    with sidecar.open("x", encoding="ascii") as handle:
        handle.write(f"{digest}  {path.name}\n")
    require(hashlib.sha256(path.read_bytes()).hexdigest() == digest and
            sidecar.read_text(encoding="ascii") == f"{digest}  {path.name}\n"
            and stat.S_IMODE(directory.stat().st_mode) == 0o700
            and stat.S_IMODE(path.stat().st_mode) == 0o600
            and stat.S_IMODE(sidecar.stat().st_mode) == 0o600, "PRIVATE_RECEIPT_CHECK_FAILED")
    return directory


def self_test():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        file = root / "synthetic.bin"
        value = b"synthetic fixture only"
        file.write_bytes(value)
        correct_sha = hashlib.sha256(value).hexdigest()
        correct_blob = hashlib.sha1(f"blob {len(value)}\0".encode() + value).hexdigest()
        entry, payload = fingerprint(safe_path(root, "synthetic.bin"),
                                     correct_sha, correct_blob, capture=True)
        require(payload == value and entry["bytes"] == len(value), "SELF_TEST_HASH")
        for bad in ("../synthetic.bin", "/synthetic.bin"):
            try:
                safe_path(root, bad)
            except RuntimeError:
                pass
            else:
                raise RuntimeError("SELF_TEST_TRAVERSAL")
        symlink = root / "link"
        symlink.symlink_to(file)
        for action in (lambda: safe_path(root, "link"),
                       lambda: fingerprint(file, expected_sha="0" * 64),
                       lambda: fingerprint(file, expected_blob="0" * 40)):
            try:
                action()
            except RuntimeError:
                pass
            else:
                raise RuntimeError("SELF_TEST_REJECTION")
        require(len(TRAIN_PATHS) == len(set(TRAIN_PATHS)) == 19, "SELF_TEST_TRAIN")
    print("SYNTHETIC_INVENTORY_SELF_TEST=PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    try:
        entries = inventory()
        directory = write_private(entries)
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(MARKER)
        print("INVENTORY_STATUS=FAIL")
        print("ERROR_CODE=" + (str(exc) if isinstance(exc, RuntimeError)
                               and re.fullmatch(r"[A-Z0-9_]+", str(exc)) else type(exc).__name__))
        raise SystemExit(1)
    print(MARKER)
    print("STEP_ID=V85-DATA-RELEASE-INVENTORY-001")
    print("INVENTORY_STATUS=PASS")
    print("TRAIN_FILES_CANONICAL=19")
    print("TRAIN_RECORDS_FROZEN=107")
    print("VALIDATION_FILES_CANONICAL=18")
    print("VALIDATION_RECORDS_FROZEN=36")
    print("TOKENIZER_HASH_MATCH=1")
    print("EXTERNAL_POOL_HASH_MATCH=1")
    print("PUBLIC_DIRECT_KEEP_FROZEN=165")
    print("FULL_POOL_TRANSFER_AUTHORIZED=0")
    print("CANDIDATE_ENTRIES=39")
    print("PRIVATE_MANIFEST_SHA256_CHECK=PASS")
    print("PRIVATE_MANIFEST_MODE=0600")
    print("PRIVATE_MANIFEST_DIRECTORY=" + str(directory))
    print("DATA_RELEASE_AUTHORIZED=0")
    print("TRAINING_STARTED=0")
    print("BLIND_ACCESS=0")
    print("SCIENTIFIC_EXECUTION=0")
    print("NEXT_ACTION=REVIEW_CANDIDATE_RELEASE_SCOPE")


if __name__ == "__main__":
    main()
