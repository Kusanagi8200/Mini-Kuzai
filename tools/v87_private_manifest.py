#!/usr/bin/env python3
"""FHC2 V87-A private INPUT freeze only. No model instantiation or checkpoint load.

Hashes checkpoint bytes, verifies the stopped historical run, reconstructs the
historical VALIDATION-only prompts/lexicon on CPU, records private digests,
and observes GPU memory. No training, inference, BLIND or service change.
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = Path("/root/Mini-Kuzai/runs/v62-margin-001")
PRIVATE = RUN.parent / "v87-a-execution-qualification-001"
PINS = {
    "phases/MINI-KUZAI-PHASE-03-V87-SCIENTIFIC-PROTOCOL-FROZEN-001.md": "c1af72257f8720bd8f4985eef52efd79e7c06740",
    "tools/phase03_v63_semantic_generation_review_001.py": "ff46cfe0d81fb78a9a845b5020ebe63e3b6c7db0",
    "tools/public-audits/phase03_v63_decoding_robustness_001.py": "1689bf91e69ad81807abd4ce88ba3652a0334106",
    "tools/public-audits/phase03_v63_automatic_language_screen_001.py": "13d243c8ae626d61ae08e26ee7deb354ab755adb",
    "tools/v87_comparison_contract.py": "9b5f9ec65d1fb1b5f6499182b3b51cb6ecf95ed2",
    "mini_kuzai/phase03_v62_trainer.py": "d16da9eea359e5af50335e5b7d0745094ce9585b",
    "mini_kuzai/phase03_v60_model.py": "0b13d82e14e53d18fd25e42d75867f43c2c615ed",
    "mini_kuzai/phase03_model.py": "4c4dac2f593af69011f7aa057203b152fdc8d7ca",
    "mini_kuzai/phase03_v62_margin_loss.py": "ea93e82fcfeabff3378ff1c6ca2bf331fbc74bce",
    "mini_kuzai/tokenizer_v56.py": "e36589a107fec75d13e77c0c88e03da337fab88f",
    "mini_kuzai/phase03_conversation.py": "6da3a9b9bdf85f91be297ee839bb1ba647156bc3",
    "mini_kuzai/phase03_segmentation.py": "c8f935901bba69ee3acdd9959c28cf2b5e3e325f",
    "data/phase-03/tokenizers/tokenizer-v56-final.json": "e27dbc173a9e8e4a73657d9ef7759878c7332ca0",
    "data/phase-03/manifests/validation-master-v54.json": "6bc5059994acd3edb370a89c2219e0d01ba13481",
    "automation/dev-flow/receipts/V87-start.json": "cbea9e0669d4cfc4e1c9fe6390258a6b73e6cc39",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001.json": "bc1578008fcb1392e3e7f4ed7812890a7e21a63c",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-FINAL-001.json": "91272c824b0a0a662abaa2afc5c236e9b74f7493",
    "data/phase-03/manifests/validation-batch-b01-v0.2-freeze-declaration.json": "6fcf2d091846db3cbdad9fbda0a3c0f026f1fe95",
    "data/phase-03/manifests/validation-batch-b02-v0.3-freeze-declaration.json": "883ea5cd83b7764b26087ba49781f478ada4c6db",
    "data/phase-03/manifests/validation-batch-b03-v0.1-freeze-declaration.json": "52c8ad713ebbd4e109bc43044d226ecb82355aa0",
    "data/phase-03/manifests/validation-batch-b04-v0.1-freeze-declaration.json": "5537c19311aa988985a3e73167bb9dce0d923c7b",
    "data/phase-03/manifests/validation-batch-b05-v0.1-freeze-declaration.json": "697c64a50c1ff776d3f5a40a69b67d5517121687",
    "data/phase-03/manifests/validation-batch-b06-v0.1-freeze-declaration.json": "e7e384232bc891dd86f786d840192404d424074c",
    "data/phase-03/manifests/validation-batch-b07-v0.2-freeze-declaration.json": "d55cd39162caf516350100400172d1e99cea6349",
    "data/phase-03/manifests/validation-batch-b08-v0.1-freeze-declaration.json": "9dc8f6a64c45be1eb694fc07a48d39eb7afd8ea8",
    "data/phase-03/manifests/validation-batch-b09-v0.1-freeze-declaration.json": "cbfc145f07be96e3769e99e9f5f0bc14e7cedba1",
    "data/phase-03/manifests/validation-batch-b10-v0.1-freeze-declaration.json": "974afb658b8d4e8c77d3e7305d43b1c0177570b2",
    "data/phase-03/manifests/validation-batch-b11-v0.1-freeze-declaration.json": "9f7bb5a8638de04ecf33addb8822776e4772cc92",
    "data/phase-03/manifests/validation-batch-b12-v0.1-freeze-declaration.json": "e5a8f2987a53da94cc3cb8b40abcc1657b47094c",
    "data/phase-03/manifests/validation-batch-b13-v0.1-freeze-declaration.json": "7b7ea3523bdf2043b3daa4f0cb1dfa557512e38d",
    "data/phase-03/manifests/validation-batch-b14-v0.1-freeze-declaration.json": "2d51b01395121d55a6d3e67f6f9740fbfb90068a",
    "data/phase-03/manifests/validation-batch-b15-v0.1-freeze-declaration.json": "519c6291b870e3fcbd58f7bfb1a5cc6e814b0dad",
    "data/phase-03/manifests/validation-batch-b16-v0.1-freeze-declaration.json": "96f6583dad63c1e066360509bb602a414e4b0a79",
    "data/phase-03/manifests/validation-batch-b17-v0.1-freeze-declaration.json": "83cb6838b6bf6c664ab9052e7045bbeb4840f19b",
    "data/phase-03/manifests/validation-batch-b18-v0.1-freeze-declaration.json": "4cf5fa934be09286859e9f4ba83fa7cdaeaa2031"
}
RECIPE = {
    "seeds": [6301, 6303, 6305, 6308],
    "prompt_ids": ["p03-val-b01-000001", "p03-val-b05-000001",
        "p03-val-b09-000001", "p03-val-b13-000001",
        "p03-val-b16-000001", "p03-val-b18-000001"],
    "temperature": 0.8, "top_k": 40, "top_p": 0.9,
    "maximum_new_tokens": 96, "primary_generations": 48,
    "generations_per_checkpoint": 24, "context": 2048,
    "device": "cuda", "autocast": "bfloat16",
    "prompt_marker": "\n\nMINI-KUZAI:\n",
    "pair_order": "seed_major_prompt_slot_minor",
    "generator_reset": "independent_per_checkpoint",
}
MIN_FREE_MIB = 2048  # Conservative operational guard, not measured peak.


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":")).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


class PreflightError(RuntimeError):
    """Only fixed, non-private check labels are used."""


def require(condition, label):
    if not condition:
        raise PreflightError(label)


def command(*args):
    return subprocess.run(args, check=True, capture_output=True,
                          text=True, timeout=30).stdout.strip()


def git(*args):
    return command("git", "-C", str(ROOT), *args)


def regular(path):
    require(path.is_file() and not path.is_symlink(), "unsafe input file")
    require(path.stat().st_size > 0, "empty input file")


def sha256_file(path):
    regular(path)
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), "nonregular input")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
        after = os.fstat(stream.fileno())
    current = path.stat(follow_symlinks=False)
    ident = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(ident(before) == ident(after) == ident(current), "input changed while hashing")
    return h.hexdigest()


def read_json(path):
    regular(path)
    value = json.loads(path.read_text(encoding="utf-8"))
    require(type(value) is dict, "invalid JSON object")
    return value


def check_run():
    require(RUN.is_dir() and RUN.resolve() == RUN, "invalid historical run directory")
    for excluded in (".training.lock", "checkpoint-cycle-04.pt"):
        require(not os.path.lexists(RUN / excluded), "historical run state changed")
    summary, manifest = (read_json(RUN / name)
                         for name in ("RUN-SUMMARY.json", "RUN-MANIFEST.json"))
    for data in (summary, manifest):
        require(data.get("status") == "STOPPED"
                and data.get("stop_reason") == "MAX_EXPOSURE_TOKENS"
                and data.get("optimizer_steps") == 136
                and data.get("exposure_tokens") == 1181302,
                "V81 final run state mismatch")
    require(summary.get("training_started") is True
            and summary.get("blind_test_accessed") is False
            and manifest.get("blind_test_during_training") is False,
            "historical run authorization flags mismatch")
    # Only relevant known training entry points, not an exhaustive process audit.
    processes = command("ps", "-eo", "args=")
    require(not any("train_v62_margin.py" in line or "phase03_v62_trainer.py" in line
                    for line in processes.splitlines()), "known training process detected")
    return {"summary": sha256_file(RUN / "RUN-SUMMARY.json"),
            "manifest": sha256_file(RUN / "RUN-MANIFEST.json")}


def checkpoint_hashes():
    result = {name: sha256_file(RUN / name) for name in
              ("checkpoint-cycle-02.pt", "checkpoint-last.pt")}
    require(len(set(result.values())) == 2, "checkpoint hashes not distinct")
    return result


def gpu_snapshot():
    fields = command("nvidia-smi", "--query-gpu=index,memory.total,memory.free",
                     "--format=csv,noheader,nounits").splitlines()
    require(len(fields) == 1, "expected exactly one NVIDIA GPU")
    index, total, free = map(int, fields[0].split(","))
    require(index == 0 and 0 <= free <= total, "invalid GPU observation")
    return total, free


def verify_repo():
    require(git("branch", "--show-current") == "main", "main required")
    require(not git("status", "--porcelain", "--untracked-files=all"), "dirty checkout")
    head = git("rev-parse", "HEAD")
    require(head == git("rev-parse", "origin/main"), "unsynchronized main")
    for rel, expected in PINS.items():
        path = ROOT / rel
        regular(path)
        require(git("hash-object", "--no-filters", "--", str(path)) == expected
                and git("rev-parse", f"HEAD:{rel}") == expected,
                "frozen source pin mismatch")
    return git("rev-parse", "HEAD:tools/v87_private_manifest.py")


def input_recipe():
    # Historical trainer import defines classes/functions only; no model is
    # instantiated or checkpoint deserialized. Private CPU preparation only.
    sys.path.insert(0, str(ROOT))
    from mini_kuzai import phase03_v62_trainer as T
    from v87_comparison_contract import _screen
    screen = _screen()
    tokenizer = T.load_tokenizer()
    validation, inventory = T.build_validation_segments()
    require(inventory.get("records") == 36 and len(inventory.get("files", [])) == 18,
            "historical VALIDATION inventory mismatch")
    fixed = T._fixed_probe_segments(validation)
    require([seg.source_id for seg in fixed] == RECIPE["prompt_ids"], "prompt order mismatch")
    marker = RECIPE["prompt_marker"]
    prompts = []
    for segment in fixed:
        text = tokenizer.decode(segment.token_ids)
        at = text.find(marker)
        require(at >= 0, "historical assistant boundary missing")
        ids = tokenizer.encode(text[:at + len(marker)], add_bos=True, add_eos=False)
        require(0 < len(ids) + RECIPE["maximum_new_tokens"] < RECIPE["context"],
                "prompt context exceeded")
        prompts.append(list(ids))
    lexicon = set(screen.FUNCTION_WORDS)
    for segment in validation:
        lexicon.update(screen.word_tokens(tokenizer.decode(segment.token_ids)))
    require(len(lexicon) >= 50, "historical lexicon insufficient")
    for item in inventory["files"]:
        path = ROOT / item["path"]
        require(path.parent == T.VALIDATION_DIR and not path.is_symlink(),
                "unexpected validation target")
        require(git("rev-parse", "HEAD:" + item["path"]) == item["git_blob_sha"],
                "validation target not frozen in HEAD")
        require(sha256_file(path) == item["sha256"], "validation target changed")
    return {
        "validation_inventory": inventory,
        "prompts_sha256": digest(prompts),
        "prompt_lengths": [len(p) for p in prompts],
        "lexicon_sha256": digest(sorted(lexicon)),
        "lexicon_count": len(lexicon),
    }


def freeze(directory, payload):
    """Exclusive private creation; repeat only if byte-identical, never overwrite."""
    require(directory.parent.resolve() == directory.parent, "unsafe private parent")
    directory.mkdir(mode=0o700, exist_ok=True)
    s = directory.stat(follow_symlinks=False)
    require(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid()
            and stat.S_IMODE(s.st_mode) == 0o700, "unsafe private directory")
    path = directory / "INPUT-MANIFEST-001.json"
    data = canonical(payload) + b"\n"
    if os.path.lexists(path):
        s = path.stat(follow_symlinks=False)
        require(stat.S_ISREG(s.st_mode) and s.st_uid == os.geteuid()
                and stat.S_IMODE(s.st_mode) == 0o600 and s.st_nlink == 1,
                "unsafe existing manifest")
        require(path.read_bytes() == data, "existing private manifest differs; do not overwrite")
        return
    fd, temporary = tempfile.mkstemp(prefix=".manifest-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
    finally:
        os.unlink(temporary)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    require(path.read_bytes() == data, "private manifest readback failed")


def main():
    require(socket.gethostname().split(".")[0] == "fhc2" and os.geteuid() == 0,
            "FHC2 root required")
    script_pin = verify_repo()
    historical = check_run()
    before = checkpoint_hashes()
    require(command("systemctl", "is-active", "kuz-tensa.service") == "active",
            "Extensa not active")
    inputs = input_recipe()
    after = checkpoint_hashes()
    require(before == after and historical == check_run(), "historical files changed")
    require(script_pin == verify_repo(), "source changed during qualification")
    total, free = gpu_snapshot()
    require(command("systemctl", "is-active", "kuz-tensa.service") == "active",
            "Extensa service state changed")
    payload = {
        "schema": "v87-a-private-input-manifest-001",
        "scope": "INPUT_ONLY_NO_EXECUTION_AUTHORIZATION",
        "recipe": RECIPE, "sources_git_blobs": PINS,
        "qualification_script_git_blob": script_pin,
        "checkpoint_sha256": before, "historical_run_sha256": historical,
        "checkpoint_metadata_deserialized": False,
        "historical_checkpoint_sha256_reference_available": False,
        "inputs": inputs,
        "scientific_execution_authorized": False,
    }
    freeze(PRIVATE, payload)
    metrics = {
        "STEP_ID": "PRE-V87-A-PRIVATE-INPUT-MANIFEST-001",
        "STEP_STATUS": "PASS",
        "V87_INPUT_MANIFEST_FROZEN": 1,
        "V87_CHECKPOINT_HASHES_STABLE": 1,
        "V87_HISTORICAL_CHECKPOINT_HASH_PIN": 0,
        "V87_CHECKPOINT_METADATA_DESERIALIZED": 0,
        "V87_VALIDATION_RECORDS": 36,
        "V87_PROMPTS": 6,
        "V87_PRIMARY_GENERATIONS_PLANNED": 48,
        "V87_GPU_TOTAL_MIB": total,
        "V87_GPU_FREE_MIB": free,
        "V87_GPU_MIN_FREE_GUARD_MIB": MIN_FREE_MIB,
        "V87_GPU_HEADROOM_GUARD_PASS": int(free >= MIN_FREE_MIB),
        "V87_GPU_EXECUTION_QUALIFIED": 0,
        "V87_SCIENTIFIC_EXECUTION_AUTHORIZED": 0,
        "EXTENSA_ACTIVE": 1,
        "SERVICE_RESTARTED": 0,
        "TRAINING_STARTED": 0,
        "BLIND_ACCESS": 0,
        "NEXT_ACTION": "REVIEW_PRIVATE_INPUT_AND_GPU_HEADROOM",
    }
    print("\n\n##### SECTION RESULTS FOR ASSISTANT ######")
    for key, value in metrics.items():
        print(f"{key}={value}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Publish only fixed check labels, never underlying exception details.
        print("\n\n##### SECTION RESULTS FOR ASSISTANT ######")
        print("STEP_ID=PRE-V87-A-PRIVATE-INPUT-MANIFEST-001")
        print("STEP_STATUS=FAIL")
        label = str(exc).upper().replace(" ", "_") if isinstance(exc, PreflightError) else "UNCLASSIFIED_LOCAL_ERROR"
        print(f"FAILED_CHECK={label}")
        print("NEXT_ACTION=LOCAL_PREFLIGHT_FAILURE_REVIEW")
        sys.exit(1)
