"""Synthetic-only V85 CPU tensor reference; never imports trainer."""
import ast
import hashlib
from pathlib import Path
from types import SimpleNamespace
import unittest
import torch

PIN = "d16da9eea359e5af50335e5b7d0745094ce9585b"
def reference():
    raw = Path("mini_kuzai/phase03_v62_trainer.py").read_bytes()
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != PIN:
        raise RuntimeError("TRAINER_PIN")
    tree = ast.parse(raw)
    names = {"pad_batch", "build_boundary_masks"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != names:
        raise RuntimeError("AST_PIN")
    ns = dict(torch=torch, FrozenSegment=SimpleNamespace, CONTEXT_LENGTH=2048, PAD_ID=0, EOS_ID=2)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned-reference>", "exec"), ns)
    return ns

def independent(segments, index):
    if not 1 <= len(segments) <= 8:
        raise ValueError("BATCH_SIZE")
    width = max(len(s.token_ids) for s in segments)
    if width > 2048:
        raise ValueError("CONTEXT")
    rows, terminals, intermediates = [], [], []
    seen = set()
    for s in segments:
        ids = list(s.token_ids)
        key = (s.stream, s.source_id, s.segment_index)
        if key in seen or key not in index or len(ids) < 2 or ids[-1] != 2:
            raise ValueError("SEGMENT")
        seen.add(key)
        positions = index[key]
        if len(set(positions)) != len(positions) or any(i < 0 or i >= len(ids)-2 or ids[i+1] == 2 for i in positions):
            raise ValueError("BOUNDARY")
        rows.append(ids + [0]*(width-len(ids)))
        terminals.append([i == len(ids)-2 for i in range(width-1)])
        intermediates.append([i in positions for i in range(width-1)])
    return rows, terminals, intermediates

class Tests(unittest.TestCase):
    def test_parity(self):
        ref = reference()
        for size in (1, 8):
            segments = [SimpleNamespace(stream="S", source_id=str(i), segment_index=0,
                token_ids=[1]+[3+i]*(i+2)+[2], exposure_tokens=i+4) for i in range(size)]
            index = {("S",str(i),0):(0,) for i in range(size)}
            rows,t,m = independent(segments,index)
            batch,e,p = ref["pad_batch"](segments,torch.device("cpu"))
            rt,rm = ref["build_boundary_masks"](segments,batch,index)
            self.assertEqual(batch.tolist(),rows)
            self.assertEqual(rt.tolist(),t)
            self.assertEqual(rm.tolist(),m)
            self.assertEqual(e,sum(len(s.token_ids) for s in segments))
            self.assertEqual(p,e-size)
    def test_invalid(self):
        s = SimpleNamespace(stream="S",source_id="0",segment_index=0,token_ids=[1,3,2],exposure_tokens=3)
        for segments,index in [([s],{}),([s,s],{("S","0",0):()}),([s],{("S","0",0):(1,)}),([s],{("S","0",0):(-1,)})]:
            with self.assertRaises(ValueError):
                independent(segments,index)

if __name__ == "__main__":
    unittest.main()
