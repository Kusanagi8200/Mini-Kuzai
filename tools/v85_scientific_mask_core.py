"""V85 in-memory comparison core. No corpus loader or scientific entrypoint."""
from types import SimpleNamespace
import unittest
import ast
from pathlib import Path
import torch
from v85_synthetic_mask_reference import reference, independent

def require(ok, code):
    if not ok:
        raise RuntimeError(code)

def independent_offsets(tokenizer, messages, ids):
    sections = [("USER:\n" if m["role"] == "user" else "MINI-KUZAI:\n") + m["content"] for m in messages]
    offsets = {len("\n\n".join(sections[:i+1]).encode("utf-8"))
               for i in range(1,len(sections)-1,2)}
    raw = "\n\n".join(sections).encode("utf-8")
    chunks = [tokenizer._token_bytes[t] for t in ids[1:-1]]
    require(b"".join(chunks)==raw,"BYTE_PARITY")
    cursor = 0
    positions = []
    for i,chunk in enumerate(chunks,1):
        cursor += len(chunk)
        if cursor in offsets:
            positions.append(i)
    require(len(positions)==len(offsets),"BOUNDARY_ALIGNMENT")
    return tuple(positions)

def compare(tokenizer, records, historical_index=None):
    ref = reference()
    segments, index = [], {}
    for stream,source_id,segment_index,messages,ids in records:
        key = (stream,source_id,segment_index)
        require(key not in index,"DUPLICATE_KEY")
        require(2 <= len(ids) <= 2048 and ids[0]==1 and ids[-1]==2 and all(3<=t<1024 for t in ids[1:-1]),"TOKEN_INVARIANT")
        offsets = independent_offsets(tokenizer,messages,ids)
        require(offsets==ref["_intermediate_boundary_indices"](tokenizer,messages,ids),"OFFSET_PARITY")
        index[key] = offsets
        segments.append(SimpleNamespace(stream=stream,source_id=source_id,segment_index=segment_index,token_ids=ids,exposure_tokens=len(ids)))
    require(bool(segments),"EMPTY_STREAM")
    if historical_index is not None:
        require(list(index.items())==list(historical_index.items()),"HISTORICAL_INDEX_PARITY")
    results = []
    for size in (1,8):
        exposure=predicted=terminal=intermediate=0
        for start in range(0,len(segments),size):
            batch=segments[start:start+size]
            rows,t,m=independent(batch,index)
            rb,e,p=ref["pad_batch"](batch,torch.device("cpu"))
            rt,rm=ref["build_boundary_masks"](batch,rb,index)
            require(rb.tolist()==rows and rt.tolist()==t and rm.tolist()==m,"TENSOR_PARITY")
            require(e==sum(len(s.token_ids) for s in batch) and p==e-len(batch),"COUNT_PARITY")
            exposure+=e
            predicted+=p
            terminal+=int(rt.sum().item())
            intermediate+=int(rm.sum().item())
        results.append((exposure,predicted,terminal,intermediate))
    require(results[0]==results[1],"SCHEDULE_PARITY")
    return results[0]

class Tests(unittest.TestCase):
    def test_integration(self):
        class Tokenizer:
            _token_bytes={i+3:bytes([i]) for i in range(256)}
            def encode(self,text,add_bos=True,add_eos=True):
                return [1]+[i+3 for i in text.encode("utf-8")]+[2]
        tok=Tokenizer()
        messages=[{"role":"user","content":"été"},{"role":"assistant","content":"漢"},
                  {"role":"user","content":"suite"},{"role":"assistant","content":"fin"}]
        text="USER:\nété\n\nMINI-KUZAI:\n漢\n\nUSER:\nsuite\n\nMINI-KUZAI:\nfin"
        ids=tok.encode(text)
        rows=[("S",str(i),0,messages,ids) for i in range(9)]
        self.assertEqual(compare(tok,rows),(9*len(ids),9*(len(ids)-1),9,9))
        with self.assertRaisesRegex(RuntimeError,"DUPLICATE_KEY"):
            compare(tok,rows+[rows[0]])

if __name__=="__main__":
    unittest.main()

def historical_boundary_index(tokenizer, controlled_rows, external_rows, freeze):
    """Run pinned historical traversal with strictly in-memory data providers."""
    from tools import v85_controlled_cpu_preflight as pre
    from tools import v85_cpu_adapter as adapter
    raw=pre.regular_bytes("mini_kuzai/phase03_v62_trainer.py")
    require(pre.blob_sha(raw)=="d16da9eea359e5af50335e5b7d0745094ce9585b","TRAINER_PIN")
    conv,seg,_=adapter.modules()
    names={"encode_messages","_intermediate_boundary_indices","build_boundary_index"}
    nodes=[n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name in names]
    require(len(nodes)==3 and {n.name for n in nodes}==names,"AST_FUNCTIONS")
    env=dict(CONV=conv,SEG=seg,CONTEXT_LENGTH=2048,BOS_ID=1,EOS_ID=2,
             TRAIN_NAMES=["train-pilot-v0.2.jsonl"]+["train-batch-b%02d-%s.jsonl"%(n,{8:"v0.5",12:"v0.3"}.get(n,"v0.2")) for n in range(1,19)],TRAIN_DIR=Path("/virtual-train"),
             read_jsonl=lambda p:controlled_rows[p.name],
             load_tokenizer=lambda:tokenizer,_load_public_pool=lambda:external_rows)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),"<pinned-boundary-index>","exec"),env)
    index,metrics=env["build_boundary_index"](freeze)
    require(metrics=={"segments":345,"terminal_boundaries":345,"intermediate_boundaries":159},"HISTORICAL_INDEX_TOTALS")
    return index
