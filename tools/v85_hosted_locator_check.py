#!/usr/bin/env python3
"""Read-only, hosted TRAIN locator check; no training, BLIND or raw output."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
import urllib.parse
import urllib.request

from pyarrow import parquet
import pyarrow as pa

REV = "f80219b491a28e79600fa320e075752f1ea0303e"
ROOT_URL = "https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk/resolve/" + REV + "/data/"
SHARDS = {
    "train-00000-of-00004.parquet": (229710350, "498cd4580014f42c40cfde066573564ed28e3e1548a5566715b615f5ea932856"),
    "train-00001-of-00004.parquet": (230298184, "5412c03df579fc7dd7d06c7f5249627d99d0621882fb8f2cd5c13582eb2a80f6"),
    "train-00002-of-00004.parquet": (230587255, "aefcac6571abf275b4e1629baa01f326c0fe279d35cd0349b7439319923815a7"),
    "train-00003-of-00004.parquet": (231879938, "c15edfca888c9924a626dad7b7f4e9f08d8f406f997ac13be46bc9be0a6192db"),
}
POOL_SHA = "66867339aff94414d8b62ba2a2b7410c32db1771445b0475072729928ff08e5d"
POLICY = Path("reviews/smoltalk-v59-final-mix-policy/direct-keep-001.json")
POLICY_BLOB = "ec02149667e51fb9b5df133dc156603fcc446413"
ID_DIGEST = "efdd4032d61fdd7f0c10263ed1f0873295d8e69976ae4cf21ca444401a583045"
SECRET = "V85_LOCATOR_MANIFEST"
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"
class GuardError(RuntimeError): pass
def require(ok, label):
    if not ok: raise GuardError(label)
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
def digest(value):
    return hashlib.sha256(value).hexdigest()
def hosted():
    require(os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
            os.environ.get("GITHUB_REF") == "refs/heads/design/v85-cpu-first-20261213", "HOSTED_ONLY")
    require(not Path("data").exists(), "NO_REPO_DATA")
def policy_selection():
    raw = POLICY.read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == POLICY_BLOB, "POLICY_BLOB")
    policy = json.loads(raw)
    items = policy["items"]
    selected = {i["sha"]: i["source_dataset"] for i in items}
    require(len(items) == len(selected) == 165 and digest(canonical(sorted(selected))) == ID_DIGEST,
            "FROZEN_IDS")
    return selected
def parse_manifest(raw, selection):
    require(len(raw) <= 48000, "MANIFEST_SIZE")
    doc = json.loads(raw)
    require(set(doc) == {"schema_version", "pool_sha256", "source_row_semantics_verified", "locators"}
            and doc["schema_version"] == 1 and doc["pool_sha256"] == POOL_SHA and
            doc["source_row_semantics_verified"] is False, "MANIFEST_SCHEMA")
    rows = doc["locators"]
    require(isinstance(rows, list) and len(rows) == len(selection), "MANIFEST_COUNT")
    seen, offsets = set(), set()
    for r in rows:
        require(set(r) == {"sha","source_dataset","source_file","source_row"}, "LOCATOR_SCHEMA")
        ident = r["sha"]
        require(ident in selection and ident not in seen and r["source_dataset"] == selection[ident],
                "LOCATOR_ID_OR_LABEL")
        require(r["source_file"] in SHARDS and type(r["source_row"]) is int and
                0 <= r["source_row"] < 460341, "TRAIN_LOCATOR_FORMAT")
        offset = (r["source_file"], r["source_row"])
        require(offset not in offsets, "LOCATOR_DUPLICATE")
        seen.add(ident)
        offsets.add(offset)
    require(seen == set(selection), "LOCATOR_SET")
    return rows
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlsplit(newurl)
        host = p.hostname or ""
        require(p.scheme == "https" and (host == "huggingface.co" or host.endswith(".huggingface.co")
                or host.endswith(".hf.co")), "UNAPPROVED_DOWNLOAD_REDIRECT")
        return super().redirect_request(req, fp, code, msg, headers, newurl)
def download(directory):
    hosted()
    require(SECRET not in os.environ, "SECRET_IN_DOWNLOAD_STAGE")
    directory.mkdir(mode=0o700, exist_ok=False)
    opener = urllib.request.build_opener(Redirect())
    for name, (size, sha) in SHARDS.items():
        dest = directory/name
        h = hashlib.sha256()
        total = 0
        with opener.open(urllib.request.Request(ROOT_URL+name, headers={"User-Agent":"Mini-Kuzai-V85"}), timeout=120) as src, dest.open("xb") as dst:
            require(src.status == 200, "SHARD_HTTP")
            while chunk := src.read(4*1024*1024):
                total += len(chunk)
                require(total <= size, "SHARD_SIZE_EXCEEDED")
                h.update(chunk)
                dst.write(chunk)
        require(total == size and h.hexdigest() == sha, "SHARD_BYTE_INTEGRITY")
    print("PINNED_TRAIN_SHARDS_DOWNLOADED=4")
def verify_files(directory):
    require(set(p.name for p in directory.iterdir()) == set(SHARDS), "SHARD_ALLOWLIST")
    for name, (size, sha) in SHARDS.items():
        p = directory/name
        require(p.is_file() and not p.is_symlink() and p.stat().st_size == size, "SHARD_SIZE")
        h = hashlib.sha256()
        with p.open("rb") as f:
            while chunk := f.read(4*1024*1024): h.update(chunk)
        require(h.hexdigest() == sha, "SHARD_HASH")
def inspect_shard(path, rows):
    """Decode only row groups containing selected file-local zero-based offsets."""
    pf = parquet.ParquetFile(path)
    require(set(pf.schema_arrow.names) == {"source","messages"}, "SOURCE_SCHEMA_MISMATCH")
    n = pf.metadata.num_rows
    groups = []
    start = 0
    for i in range(pf.num_row_groups):
        end = start + pf.metadata.row_group(i).num_rows
        targets = [row for row in rows if start <= row["source_row"] < end]
        if targets: groups.append((i,start,targets))
        start = end
    require(start == n, "ROW_GROUP_INTEGRITY")
    bounds = sum(len(t) for _,_,t in groups)
    labels = structures = exact = 0
    for group, start, targets in groups:
        table = pf.read_row_group(group, columns=["source","messages"], use_threads=False)
        for row in targets:
            item = table.slice(row["source_row"]-start,1).to_pylist()[0]
            if item["source"] != row["source_dataset"]: continue
            labels += 1
            messages = item["messages"]
            if not isinstance(messages,list) or not messages or not all(isinstance(m,dict) and
                    set(m) == {"role","content"} and isinstance(m["role"],str) and
                    isinstance(m["content"],str) for m in messages): continue
            structures += 1
            # Deliberately only unmodified source messages, using the existing canonical
            # JSON convention; this is a diagnostic, NOT the historical transform recipe.
            exact += digest(canonical(messages)) == row["sha"]
        del table
    return n,bounds,labels,structures,exact,len(groups)
def check(directory, output):
    hosted()
    require(os.environ.get("GITHUB_EVENT_NAME") == "push", "EVENT")
    verify_files(directory)
    raw = os.environ.pop(SECRET, "")
    require(bool(raw), "MANIFEST_NOT_PROVIDED")
    rows = parse_manifest(raw.encode(), policy_selection())
    del raw
    sums = [0]*6
    for name in sorted(SHARDS):
        vals = inspect_shard(directory/name,[r for r in rows if r["source_file"]==name])
        sums = [a+b for a,b in zip(sums,vals)]
    total,bounds,labels,structures,exact,groups = sums
    require(total == 460341, "TRAIN_TOTAL_MISMATCH")
    ok = bounds == labels == structures == 165
    result = {"schema_version":1,"project":"Mini-Kuzai","phase":"03",
              "step_id":"V85-HOSTED-LOCATOR-CHECK-001","step_status":"PASS" if ok else "FAIL",
              "status":"HOSTED_LOCATOR_STRUCTURE_ONLY" if ok else "HOSTED_LOCATOR_STRUCTURE_MISMATCH",
              "source_commit":os.environ["GITHUB_SHA"],"run_id":int(os.environ["GITHUB_RUN_ID"]),
              "metrics":{"PUBLIC_TRAIN_SHARDS_HASH_MATCH":4,"TRAIN_ROWS_METADATA":total,
                         "PRIVATE_LOCATORS_VALIDATED":165,"ROW_BOUNDS_MATCH":bounds,
                         "SOURCE_LABEL_MATCH":labels,"MESSAGE_SCHEMA_MATCH":structures,
                         "RAW_CANONICAL_ASCII_SHA_MATCH_DIAGNOSTIC":exact,"ROW_GROUPS_DECODED":groups,
                         "DIRECT_KEEP_TRANSFORM_VERIFIED":0,"SOURCE_ROW_SEMANTICS_VERIFIED":int(exact==165 and ok),
                         "PRIVATE_MANIFEST_PUBLISHED":0,"RAW_DATA_ARTIFACTS":0,
                         "LOCAL_POOL_TRANSFER":0,"UPSTREAM_TEST_ACCESS":0,
                         "TRAINING_STARTED":0,"BLIND_ACCESS":0,"SCIENTIFIC_EXECUTION":0},
              "limitations":["Public source byte hashes, file-local zero-based candidate offsets and source labels checked.",
                             "Canonical raw-message SHA is only a single unmodified identity diagnostic, not a reconstruction of historical normalization.",
                             "Source label/bounds match alone does not establish exact record identity or historical transformation."],
              "next_action":"RECOVER_HISTORICAL_NORMALIZATION_RECIPE" if ok else "REVIEW_LOCATOR_INDEX_SEMANTICS"}
    payload=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    output.write_bytes(payload)
    output.with_suffix(output.suffix+".sha256").write_text(digest(payload)+"  "+output.name+"\n")
    print(MARKER)
    print("STEP_STATUS="+result["step_status"])
    for k,v in result["metrics"].items(): print(f"{k}={v}")
    require(ok,"LOCATOR_STRUCTURE_MISMATCH")
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/next(iter(SHARDS))
        self.msg=[{"role":"user","content":"SYNTHETIC_ABC"}]
        self.sha=digest(canonical(self.msg))
        self.row={"sha":self.sha,"source_dataset":"synthetic","source_file":self.path.name,"source_row":1}
        self.manifest={"schema_version":1,"pool_sha256":POOL_SHA,"source_row_semantics_verified":False,"locators":[self.row]}
        self.sel={self.sha:"synthetic"}
        table=pa.Table.from_pylist([{"source":"other","messages":[{"role":"assistant","content":"ignore"}]},
                                   {"source":"synthetic","messages":self.msg},
                                   {"source":"other","messages":self.msg}])
        parquet.write_table(table,self.path,row_group_size=1)
    def test_selected_identity(self):
        self.assertEqual(inspect_shard(self.path,[self.row]),(3,1,1,1,1,1))
    def test_bounds(self):
        self.row["source_row"]=10
        self.assertEqual(inspect_shard(self.path,[self.row]),(3,0,0,0,0,0))
    def test_label_mismatch(self):
        self.row["source_dataset"]="wrong"
        self.assertEqual(inspect_shard(self.path,[self.row]),(3,1,0,0,0,1))
    def test_manifest(self):
        self.assertEqual(parse_manifest(canonical(self.manifest),self.sel),[self.row])
    def test_manifest_extra(self):
        self.row["messages"]=[]
        with self.assertRaises(GuardError): parse_manifest(canonical(self.manifest),self.sel)
    def test_test_shard(self):
        self.row["source_file"]="test-00000-of-00001.parquet"
        with self.assertRaises(GuardError): parse_manifest(canonical(self.manifest),self.sel)
    def test_wrong_hash(self):
        self.row["sha"]="a"*64
        self.assertEqual(inspect_shard(self.path,[self.row]),(3,1,1,1,0,1))
def main():
    p=argparse.ArgumentParser()
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test",action="store_true")
    mode.add_argument("--download",type=Path)
    mode.add_argument("--check",nargs=2,type=Path)
    a=p.parse_args()
    try:
        if a.self_test:
            hosted()
            require(SECRET not in os.environ,"SECRET_IN_SYNTHETIC_TEST")
            r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
            require(r.wasSuccessful() and r.testsRun==7,"SYNTHETIC_TESTS_FAILED")
            print("SYNTHETIC_LOCATOR_CHECK_TESTS=7/7")
        elif a.download: download(a.download)
        else: check(*a.check)
    except GuardError as e:
        print(MARKER)
        print("ERROR_CODE="+str(e))
        raise SystemExit(1) from None
    except Exception as e:
        # Never serialize traceback or exception text; may contain private content.
        print(MARKER)
        print("ERROR_TYPE="+type(e).__name__)
        raise SystemExit(1) from None
if __name__=="__main__": main()
