#!/usr/bin/env python3
"""FHC2 authorized metadata-only locator inventory; no corpus export or training."""
import argparse
import base64
import collections
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import tempfile
import unittest

REPO = Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
POOL = Path("/root/Mini-Kuzai/data/external/smol-smoltalk/candidates/external-candidate-pool-v0.4.jsonl")
POOL_SHA = "66867339aff94414d8b62ba2a2b7410c32db1771445b0475072729928ff08e5d"
REMOTE = "Kusanagi8200/Mini-Kuzai"
BRANCH = "design/v85-cpu-first-20261213"
BASE = "47053cea672558c6ac172083769fea4eb26ac61b"
LATEST = "b6b8c92e84d2ece33fab21fe6fda241743be25e3"
POLICY = "reviews/smoltalk-v59-final-mix-policy/direct-keep-001.json"
POLICY_BLOB = "ec02149667e51fb9b5df133dc156603fcc446413"
ID_DIGEST = "efdd4032d61fdd7f0c10263ed1f0873295d8e69976ae4cf21ca444401a583045"
PRIOR = "reports/assistant-results/history/V85-EXTERNAL-DIRECT-KEEP-METADATA-001.json"
PRIOR_BLOB = "9f20cd05d99463ffac87377c96b5439c9165ffa6"
TOOL = "tools/v85_direct_keep_locator_gogit.py"
REPORT = "reports/assistant-results/history/V85-DIRECT-KEEP-LOCATOR-INVENTORY-001.json"
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"
SHARDS = {f"train-{i:05d}-of-00004.parquet" for i in range(4)}
COUNTS = {"smol-magpie-ultra-short": 107, "openhermes-50k": 43,
          "explore-instruct-rewrite": 6, "self-oss-instruct": 9}

class GuardError(RuntimeError):
    pass

def require(condition, label):
    if not condition:
        raise GuardError(label)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

def select_locators(pool, expected_hash, expected_rows, selected):
    """Scan JSONL transiently. Never retain or inspect message values."""
    require(pool.is_file() and not pool.is_symlink(), "POOL_FILE_INVALID")
    digest = hashlib.sha256()
    rows = 0
    found = {}
    locations = set()
    with pool.open("rb") as stream:
        before = os.fstat(stream.fileno())
        for line in stream:
            digest.update(line)
            rows += 1
            r = json.loads(line)
            require(isinstance(r, dict), "POOL_RECORD_INVALID")
            ident = r.get("content_sha256")
            require(isinstance(ident, str) and re.fullmatch(r"[a-f0-9]{64}", ident), "POOL_ID_INVALID")
            if ident in selected:
                require(ident not in found, "DUPLICATE_SELECTED_ID")
                require(r.get("source") == selected[ident], "SOURCE_LABEL_MISMATCH")
                source_file = r.get("source_file")
                source_row = r.get("source_row")
                require(isinstance(source_file, str) and bool(source_file), "SOURCE_FILE_INVALID")
                shard = Path(source_file).name
                require(shard in SHARDS, "NON_TRAIN_SOURCE_FILE")
                require(type(source_row) is int and source_row >= 0, "SOURCE_ROW_INVALID")
                loc = (shard, source_row)
                require(loc not in locations, "DUPLICATE_LOCATOR")
                locations.add(loc)
                found[ident] = {"sha": ident, "source_dataset": selected[ident],
                                "source_file": shard, "source_row": source_row}
            del r
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "POOL_CHANGED_DURING_SCAN")
    require(rows == expected_rows and digest.hexdigest() == expected_hash, "POOL_INTEGRITY_MISMATCH")
    require(set(found) == set(selected), "SELECTED_IDS_MISSING")
    return [found[i] for i in sorted(found)]

def private_manifest(directory, locators, pool_sha):
    require(stat.S_IMODE(directory.stat().st_mode) == 0o700, "PRIVATE_DIRECTORY_MODE")
    data = {"schema_version": 1, "pool_sha256": pool_sha,
            "source_row_semantics_verified": False, "locators": locators}
    payload = (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()
    file = directory / "direct-keep-locators.json"
    side = directory / "direct-keep-locators.json.sha256"
    for path, content in ((file, payload), (side, (sha256(payload) + "  " + file.name + "\n").encode())):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        require(stat.S_IMODE(path.stat().st_mode) == 0o600, "PRIVATE_FILE_MODE")
    require(sha256(file.read_bytes()) == side.read_text().split()[0], "PRIVATE_MANIFEST_HASH")
    return file

def command(args, label, payload=None):
    p = subprocess.run(args, cwd=REPO, input=payload, capture_output=True, check=False)
    require(p.returncode == 0, label)
    return p.stdout

def git(*args):
    return command(["git", "-C", str(REPO), *args], "GIT_PREFLIGHT_FAILED").decode().strip()

def gh(method, endpoint, payload=None):
    args = ["gh", "api", "--method", method, f"repos/{REMOTE}/{endpoint}"]
    if payload is not None:
        args += ["--input", "-"]
    return json.loads(command(args, "GITHUB_API_" + method + "_FAILED",
                              None if payload is None else canonical(payload)))

def publish(head, run_id):
    require(socket.gethostname().split(".")[0] == "fhc2" and os.geteuid() == 0, "WRONG_HOST_OR_UID")
    require(re.fullmatch(r"[a-f0-9]{40}", head) is not None, "HEAD_INVALID")
    require(REPO.resolve(strict=True) == REPO and git("rev-parse", "--show-toplevel") == str(REPO),
            "WRONG_REPO")
    require(git("symbolic-ref", "--short", "HEAD") == "main" and git("rev-parse", "HEAD") == BASE and
            git("rev-parse", "origin/main") == BASE and not git("status", "--porcelain"), "MAIN_PREFLIGHT")
    require(git("rev-parse", f"{head}:{POLICY}") == POLICY_BLOB and
            git("rev-parse", f"{head}:{PRIOR}") == PRIOR_BLOB and
            git("rev-parse", f"{head}:reports/assistant-results/latest.json") == LATEST and
            not git("ls-tree", head, "--", REPORT), "PINNED_INPUTS_OR_REPORT_EXISTS")
    require(gh("GET", "git/ref/heads/" + BRANCH)["object"]["sha"] == head and
            gh("GET", "git/ref/heads/main")["object"]["sha"] == BASE, "REMOTE_HEAD_MISMATCH")
    run = gh("GET", f"actions/runs/{run_id}")
    require(run["head_sha"] == head and run["head_branch"] == BRANCH and
            run["conclusion"] == "success" and run["status"] == "completed" and
            run["path"].split("@")[0] == ".github/workflows/v85-direct-keep-locator-self-test.yml",
            "HOSTED_SELF_TEST_UNVERIFIED")
    policy = json.loads(git("show", f"{head}:{POLICY}"))
    items = policy["items"]
    selected = {i["sha"]: i["source_dataset"] for i in items}
    require(policy["bucket"] == "DIRECT_KEEP" and len(items) == len(selected) == 165 and
            sha256(canonical(sorted(selected))) == ID_DIGEST and
            collections.Counter(selected.values()) == COUNTS, "FROZEN_POLICY_MISMATCH")
    prior = json.loads(git("show", f"{head}:{PRIOR}"))
    require(prior["step_status"] == "PASS" and prior["metrics"]["FROZEN_ID_MATCH"] == 165,
            "PRIOR_RECEIPT_MISMATCH")
    locators = select_locators(POOL, POOL_SHA, 8000, selected)
    os.umask(0o077)
    directory = Path(tempfile.mkdtemp(prefix="v85-direct-keep-locators-", dir="/root"))
    manifest = private_manifest(directory, locators, POOL_SHA)
    metrics = {
        "POOL_HASH_MATCH": 1, "POOL_RECORDS_SCANNED": 8000, "FROZEN_IDS_MATCH": 165,
        "PRIVATE_LOCATORS_EXTRACTED": 165, "UNIQUE_TRAIN_LOCATORS": 165,
        "SHARD_FILENAME_ALLOWLIST_MATCH": 165, "PRIVATE_MANIFEST_SHA256_CHECK": 1,
        "PRIVATE_MANIFEST_MODE_0600": 1, "SOURCE_ROW_SEMANTICS_VERIFIED": 0,
        "DIRECT_KEEP_TRANSFORM_VERIFIED": 0, "EXTERNAL_DATA_RELEASE_AUTHORIZED": 0,
        "PRIVATE_LOCATORS_TRANSFERRED": 0, "DATA_TRANSFER": 0, "PARQUET_PARSED": 0,
        "UPSTREAM_TEST_ACCESS": 0, "TRAINING_STARTED": 0, "BLIND_ACCESS": 0,
        "SCIENTIFIC_EXECUTION": 0,
    }
    receipt = {"schema_version": 1, "project": "Mini-Kuzai", "phase": "03",
               "step_id": "V85-DIRECT-KEEP-LOCATOR-INVENTORY-001", "step_status": "PASS",
               "status": "FHC2_PRIVATE_METADATA_EXTRACTION_ONLY",
               "producer": TOOL, "producer_source_commit": head, "hosted_self_test_run_id": run_id,
               "metrics": metrics, "private_manifest_included": False,
               "private_conversation_data_included": False,
               "limitations": ["Coordinates are copied from the frozen local JSONL; their original row indexing and transformation are not independently verified.",
                               "No manifest, raw corpus, message contents or per-record coordinates transferred."],
               "next_action": "REVIEW_PRIVATE_LOCATOR_RELEASE_AND_TRANSFORMATION"}
    content = json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    backup = "backup/v85-private-locator-receipt-" + stamp
    require(gh("GET", "git/ref/heads/" + BRANCH)["object"]["sha"] == head, "REMOTE_HEAD_CHANGED")
    gh("POST", "git/refs", {"ref": "refs/heads/" + backup, "sha": head})
    require(gh("GET", "git/ref/heads/" + backup)["object"]["sha"] == head, "BACKUP_VERIFICATION_FAILED")
    tree = gh("POST", "git/trees", {"base_tree": gh("GET", "git/commits/" + head)["tree"]["sha"],
                "tree": [{"path": REPORT, "mode": "100644", "type": "blob", "content": content}]})["sha"]
    new = gh("POST", "git/commits", {"message": "gogit: record private locator metadata inventory",
                  "tree": tree, "parents": [head]})["sha"]
    diff = gh("GET", f"compare/{head}...{new}")
    require(diff["ahead_by"] == 1 and diff["behind_by"] == 0 and len(diff["files"]) == 1 and
            diff["files"][0]["filename"] == REPORT and diff["files"][0]["status"] == "added",
            "COMMIT_DIFF_MISMATCH")
    require(gh("GET", "git/ref/heads/" + BRANCH)["object"]["sha"] == head, "REMOTE_HEAD_CHANGED")
    gh("PATCH", "git/refs/heads/" + BRANCH, {"sha": new, "force": False})
    require(gh("GET", "git/ref/heads/" + BRANCH)["object"]["sha"] == new and
            gh("GET", "git/ref/heads/main")["object"]["sha"] == BASE and
            base64.b64decode(gh("GET", f"contents/{REPORT}?ref={new}")["content"]).decode() == content,
            "REMOTE_VERIFICATION_FAILED")
    print(MARKER)
    print("STEP_ID=" + receipt["step_id"])
    print("STEP_STATUS=PASS")
    for key, value in metrics.items():
        print(f"{key}={value}")
    print("PRIVATE_MANIFEST_PATH=" + str(manifest))
    print("GOGIT_BACKUP=PASS")
    print("GOGIT_REMOTE_VERIFIED=PASS")
    print("REPORT_COMMIT=" + new)
    print("NEXT_ACTION=" + receipt["next_action"])

class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.pool = self.directory / "synthetic.jsonl"
        self.ids = ["a"*64, "b"*64]
        self.selected = {self.ids[0]: "synthetic-A", self.ids[1]: "synthetic-B"}
        self.rows = [{"content_sha256": ident, "source": self.selected[ident],
                      "source_file": f"data/train-{i:05d}-of-00004.parquet",
                      "source_row": i, "messages": [{"content": "SYNTHETIC_DO_NOT_EXPORT"}]}
                     for i, ident in enumerate(self.ids)]
    def scan(self, rows=None, digest=None, count=2):
        payload = b"".join(canonical(r)+b"\n" for r in (self.rows if rows is None else rows))
        self.pool.write_bytes(payload)
        return select_locators(self.pool, digest or sha256(payload), count, self.selected)
    def test_exact_private_inventory(self):
        result = self.scan()
        self.assertEqual(len(result), 2)
        d = self.directory / "private"
        d.mkdir(mode=0o700)
        p = private_manifest(d, result, "synthetic")
        self.assertNotIn("SYNTHETIC_DO_NOT_EXPORT", p.read_text())
        self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)
        self.assertEqual(set(result[0]), {"sha", "source_dataset", "source_file", "source_row"})
    def test_bad_digest(self):
        with self.assertRaises(GuardError): self.scan(digest="0"*64)
    def test_duplicate_selected(self):
        with self.assertRaises(GuardError): self.scan([self.rows[0], self.rows[0]])
    def test_duplicate_location(self):
        self.rows[1].update(source_file=self.rows[0]["source_file"], source_row=0)
        with self.assertRaises(GuardError): self.scan()
    def test_missing_selected(self):
        with self.assertRaises(GuardError): self.scan([self.rows[0]], count=1)
    def test_wrong_source(self):
        self.rows[0]["source"] = "unexpected"
        with self.assertRaises(GuardError): self.scan()
    def test_non_train(self):
        self.rows[0]["source_file"] = "test-00000-of-00001.parquet"
        with self.assertRaises(GuardError): self.scan()
    def test_invalid_row(self):
        self.rows[0]["source_row"] = -1
        with self.assertRaises(GuardError): self.scan()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--publish", nargs=2, metavar=("HEAD", "RUN_ID"))
    args = parser.parse_args()
    try:
        if args.self_test:
            require(os.environ.get("GITHUB_ACTIONS") == "true" and
                    os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted", "HOSTED_ONLY")
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(SyntheticTests)
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            require(result.wasSuccessful() and result.testsRun == 8, "SYNTHETIC_TESTS_FAILED")
            print(MARKER)
            print("SYNTHETIC_LOCATOR_TESTS=8/8")
            print("REAL_POOL_ACCESS=0")
            print("TRAINING_STARTED=0")
        else:
            publish(args.publish[0], int(args.publish[1]))
    except GuardError as exc:
        print(MARKER)
        print("STEP_STATUS=NOT_CONFIRMED")
        print("ERROR_CODE=" + str(exc))
        raise SystemExit(1) from None
    except Exception as exc:
        print(MARKER)
        print("STEP_STATUS=NOT_CONFIRMED")
        print("ERROR_TYPE=" + type(exc).__name__)
        raise SystemExit(1) from None

if __name__ == "__main__":
    main()
