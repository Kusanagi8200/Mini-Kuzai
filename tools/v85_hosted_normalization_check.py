#!/usr/bin/env python3
"""Verify the historically recovered v0.4 normalization recipe on hosted CPU."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
from pyarrow import parquet
from v85_hosted_locator_check import (GuardError, require, hosted, download, verify_files,
    parse_manifest, policy_selection, canonical, digest, SHARDS, SECRET, MARKER)

# Recovered from the 2026-09-05 historical build conversation, not guessed
# from mismatched examples. Do not adjust this mapping based on the results.
DASH_MAP = str.maketrans({
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
    "\u2014": "-", "\u2015": "-", "\u2212": "-",
})
def historical_messages(messages):
    if not isinstance(messages, list) or not messages: return None
    if not all(isinstance(m, dict) and set(m)=={"role","content"} and
               isinstance(m["role"],str) and isinstance(m["content"],str) for m in messages): return None
    normalized=[{"role":str(m["role"] or ""), "content":str(m["content"]).translate(DASH_MAP)}
                for m in messages]
    # Historical structure gate: no system, every pair alternates user/assistant.
    if len(normalized)%2 or any(m["role"] != ("user" if i%2==0 else "assistant")
                              for i,m in enumerate(normalized)): return None
    if any(not m["content"] for m in normalized): return None
    # Validation does not trim content; preserve exact whitespace.
    return normalized

def historical_sha(messages):
    v=historical_messages(messages)
    if v is None: return None
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,
                      separators=(",",":")).encode("utf-8")).hexdigest()

def inspect(path, rows):
    pf=parquet.ParquetFile(path)
    require(set(pf.schema_arrow.names)=={"source","messages"},"SOURCE_SCHEMA")
    total=pf.metadata.num_rows
    start=0
    bounds=labels=structures=raw_ascii=raw_utf8=exact=groups=0
    for i in range(pf.num_row_groups):
        end=start+pf.metadata.row_group(i).num_rows
        targets=[r for r in rows if start<=r["source_row"]<end]
        if targets:
            groups+=1
            bounds+=len(targets)
            table=pf.read_row_group(i,columns=["source","messages"],use_threads=False)
            for row in targets:
                item=table.slice(row["source_row"]-start,1).to_pylist()[0]
                if item["source"]!=row["source_dataset"]: continue
                labels+=1
                messages=item["messages"]
                if not isinstance(messages,list) or not messages or not all(isinstance(m,dict)
                    and set(m)=={"role","content"} and isinstance(m["role"],str)
                    and isinstance(m["content"],str) for m in messages): continue
                structures+=1
                raw_ascii+=digest(canonical(messages))==row["sha"]
                raw_utf8+=digest(json.dumps(messages,ensure_ascii=False,sort_keys=True,
                    separators=(",",":")).encode("utf-8"))==row["sha"]
                exact+=historical_sha(messages)==row["sha"]
            del table
        start=end
    require(start==total,"ROW_GROUP_INTEGRITY")
    return total,bounds,labels,structures,raw_ascii,raw_utf8,exact,groups

def check(directory,output):
    hosted()
    require(os.environ.get("GITHUB_EVENT_NAME")=="push","EVENT")
    verify_files(directory)
    raw=os.environ.pop(SECRET,"")
    require(bool(raw),"MANIFEST_NOT_PROVIDED")
    rows=parse_manifest(raw.encode(),policy_selection())
    del raw
    sums=[0]*8
    for name in sorted(SHARDS):
        vals=inspect(directory/name,[r for r in rows if r["source_file"]==name])
        sums=[a+b for a,b in zip(sums,vals)]
    total,bounds,labels,structures,raw_ascii,raw_utf8,exact,groups=sums
    baseline=(total,bounds,labels,structures,raw_ascii,groups)==(460341,165,165,165,125,140)
    ok=baseline and exact==165
    result={"schema_version":1,"project":"Mini-Kuzai","phase":"03",
            "step_id":"V85-HOSTED-NORMALIZATION-CHECK-001","step_status":"PASS" if ok else "FAIL",
            "status":"RECOVERED_RECIPE_EXACT_HASH_PARITY" if ok else "NORMALIZATION_HASH_MISMATCH",
            "source_commit":os.environ["GITHUB_SHA"],"run_id":int(os.environ["GITHUB_RUN_ID"]),
            "metrics":{"PUBLIC_TRAIN_SHARDS_HASH_MATCH":4,"TRAIN_ROWS_METADATA":total,
                 "PRIVATE_LOCATORS_VALIDATED":165,"ROW_BOUNDS_MATCH":bounds,"SOURCE_LABEL_MATCH":labels,
                 "MESSAGE_SCHEMA_MATCH":structures,"PRIOR_RAW_ASCII_MATCH_REPRODUCED":int(baseline),
                 "RAW_CANONICAL_ASCII_SHA_MATCH":raw_ascii,"RAW_CANONICAL_UTF8_SHA_MATCH":raw_utf8,
                 "RECOVERED_RECIPE_SHA_MATCH":exact,"RECOVERED_RECIPE_SHA_MISMATCH":165-exact,
                 "ROW_GROUPS_DECODED":groups,"DIRECT_KEEP_TRANSFORM_VERIFIED":int(ok),
                 "SOURCE_ROW_SEMANTICS_VERIFIED":int(ok),"PRIVATE_MANIFEST_PUBLISHED":0,
                 "RAW_DATA_ARTIFACTS":0,"LOCAL_POOL_TRANSFER":0,"UPSTREAM_TEST_ACCESS":0,
                 "TRAINING_STARTED":0,"BLIND_ACCESS":0,"SCIENTIFIC_EXECUTION":0},
            "limitations":["Recipe reconstructed from historical conversation excerpts, not a byte-identical archived original script.",
                           "Exact frozen SHA parity validates the selected records only; no training or full-stream/mask study.",
                           "No individual coordinate, text, reversible token or per-record hash emitted."],
            "next_action":"REVIEW_EXTERNAL_SCOPE_AND_FREEZE_V85_PROTOCOL" if ok else "REVIEW_HISTORICAL_RECIPE_MISMATCH"}
    payload=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    output.write_bytes(payload)
    output.with_suffix(output.suffix+".sha256").write_text(digest(payload)+"  "+output.name+"\n")
    print(MARKER)
    print("STEP_STATUS="+result["step_status"])
    for k,v in result["metrics"].items(): print(f"{k}={v}")
    require(ok,"HISTORICAL_NORMALIZATION_PARITY_MISMATCH")

class Tests(unittest.TestCase):
    def pair(self, user="hello", assistant="world"):
        return [{"role":"user","content":user},{"role":"assistant","content":assistant}]
    def test_unicode_serialization(self):
        m=self.pair("caf\u00e9","ok")
        self.assertNotEqual(digest(canonical(m)),historical_sha(m))
        self.assertEqual(historical_sha(m),digest(json.dumps(m,ensure_ascii=False,sort_keys=True,
                         separators=(",",":")).encode()))
    def test_exact_dash_map(self):
        m=self.pair("\u2010\u2011\u2012\u2013\u2014\u2015\u2212","\u00adunchanged")
        self.assertEqual(historical_messages(m),self.pair("-------","\u00adunchanged"))
    def test_preserve_whitespace(self):
        m=self.pair("  hello\n"," world ")
        self.assertEqual(historical_messages(m),m)
    def test_wrong_role(self):
        self.assertIsNone(historical_messages([{"role":"system","content":"synthetic"}]+self.pair()))
    def test_non_alternating(self):
        self.assertIsNone(historical_messages([self.pair()[0]]*2))
    def test_empty(self):
        self.assertIsNone(historical_messages(self.pair("","ok")))
    def test_selected_parquet_row(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"synthetic.parquet"
            m=self.pair("caf\u00e9 \u2014","ok")
            parquet.write_table(pa.Table.from_pylist([{"source":"synthetic","messages":m}]),p,row_group_size=1)
            rec={"source_row":0,"source_dataset":"synthetic","sha":historical_sha(m)}
            self.assertEqual(inspect(p,[rec]),(1,1,1,1,0,0,1,1))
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
            print("RECOVERED_RECIPE_SYNTHETIC_TESTS=7/7")
        elif a.download: download(a.download)
        else: check(*a.check)
    except GuardError as e:
        print(MARKER)
        print("ERROR_CODE="+str(e))
        raise SystemExit(1) from None
    except Exception as e:
        print(MARKER)
        print("ERROR_TYPE="+type(e).__name__)
        raise SystemExit(1) from None
if __name__=="__main__": main()
