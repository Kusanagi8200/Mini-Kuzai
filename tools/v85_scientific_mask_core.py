"""V85 in-memory comparison core. No corpus loader or scientific entrypoint."""
from types import SimpleNamespace
import unittest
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

def compare(tokenizer, records):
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
