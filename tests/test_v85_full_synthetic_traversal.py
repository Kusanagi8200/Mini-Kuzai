"""Synthetic-only complete historical traversal: no frozen data or tokenizer."""
import unittest
from pathlib import Path
from tools import v85_cpu_adapter as adapter
from v85_scientific_mask_core import compare, historical_boundary_index

SHAPE=(("CONTROLLED_TRAIN",107,0),("PERSONA_CORE",86,56),
       ("GENERAL_SUPPORT",68,8),("LEGACY_STRUCTURED_KEEP",11,9))
NAMES=["train-pilot-v0.2.jsonl"]+[
    "train-batch-b%02d-%s.jsonl"%(n,{8:"v0.5",12:"v0.3"}.get(n,"v0.2"))
    for n in range(1,19)]

def pair(u,a):
    return [{"role":"user","content":u},{"role":"assistant","content":a}]

class FullSyntheticTraversal(unittest.TestCase):
    def test_exact_structural_shape(self):
        self.assertFalse(Path("data").exists())
        tokenizer=adapter.synthetic_tokenizer()
        controlled={k:[] for k in NAMES}
        external={}
        freeze={"public_direct_keep":{"streams":{}}}
        records=[]
        remaining_intermediate=159
        for stream,n,doubled in SHAPE:
            ids=[]
            for i in range(n):
                identity=f"synthetic-{stream}-{i:03d}"
                # Two long pairs must split; short pairs deliberately pack.
                if i<doubled:
                    groups=[pair("x"*1600,"y"),pair("z"*1600,"w")]
                elif remaining_intermediate:
                    groups=[pair("été","漢")+pair("suite","fin")]
                    remaining_intermediate-=1
                else:
                    groups=[pair("sample","response")]
                row={"id":identity,"split":"train","messages":[m for group in groups for m in group]}
                if stream=="CONTROLLED_TRAIN":
                    # Preserve file order and populate all 19 virtual files.
                    controlled[NAMES[min(i//6,18)]].append(row)
                else:
                    external[identity]=row
                    ids.append(identity)
                for j,group in enumerate(groups):
                    text="\n\n".join(("USER:\n" if m["role"]=="user" else "MINI-KUZAI:\n")+m["content"] for m in group)
                    tokens=tokenizer.encode(text,add_bos=True,add_eos=True)
                    self.assertLessEqual(len(tokens),2048)
                    records.append((stream,identity,j,group,tokens))
            if stream!="CONTROLLED_TRAIN":
                freeze["public_direct_keep"]["streams"][stream]={"source_shas":ids}
        # 107 rows occupy 18 files at six per file; move final row to 19th,
        # preserving traversal order, to exercise all virtual input files.
        occupied=[name for name in NAMES if controlled[name]]
        if not controlled[NAMES[-1]]:
            controlled[NAMES[-1]].append(controlled[occupied[-1]].pop())
        self.assertTrue(all(controlled.values()))
        self.assertEqual(remaining_intermediate,0)
        self.assertEqual(len(records),345)
        self.assertEqual(len({(r[0],r[1]) for r in records}),272)
        for stream,n,doubled in SHAPE:
            self.assertEqual(sum(r[0]==stream for r in records),n+doubled)
        index=historical_boundary_index(tokenizer,controlled,external,freeze)
        self.assertEqual(list(index),[(r[0],r[1],r[2]) for r in records])
        self.assertEqual(sum(map(len,index.values())),159)
        exposure=sum(len(r[4]) for r in records)
        self.assertEqual(compare(tokenizer,records,index),(exposure,exposure-345,345,159))
        self.assertFalse(Path("data").exists())
        print("SYNTHETIC_HISTORICAL_TRAVERSAL=PASS")
        print("SYNTHETIC_CONVERSATIONS=272")
        print("SYNTHETIC_SEGMENTS=345")
        print("SYNTHETIC_TERMINAL_BOUNDARIES=345")
        print("SYNTHETIC_INTERMEDIATE_BOUNDARIES=159")
        print("SCIENTIFIC_EXECUTION=0")
        print("TRAINING_STARTED=0")
        print("BLIND_ACCESS=0")

if __name__=="__main__":
    unittest.main()
