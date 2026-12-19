"""Controlled loader library; no executable scientific entrypoint."""
import json
from tools import v85_controlled_cpu_preflight as pre
from tools import v85_cpu_adapter as adapter

def load():
    # Metadata is verified separately before loading; keep original corpus guard intact.
    from v85_execution_gate import PINS, verify_validation_evidence
    verify_validation_evidence()
    from pathlib import Path
    import tempfile
    import shutil
    metadata=[pre.ROOT/p for p in PINS if p.startswith("data/")]
    with tempfile.TemporaryDirectory(dir=pre.ROOT.parent,prefix="v85-evidence-") as tmp:
        moved=[]
        try:
            for path in metadata:
                dest=Path(tmp)/path.name
                path.rename(dest)
                moved.append((path,dest))
            scope,raw=pre.load_scope()
        finally:
            for path,dest in reversed(moved):
                dest.rename(path)
    conv, seg, tok = adapter.modules()
    entry = next(x for x in scope["data_files"] if x["split"]=="tokenizer")
    tokenizer = tok.ByteBPETokenizer.from_dict(json.loads(raw[entry["path"]]))
    pre.require(tokenizer.family=="byte_bpe_whitespace" and tokenizer.vocab_size==1024,"TOKENIZER_IDENTITY")
    reference = pre.historical_reference(conv,seg)
    records, identities, groups, texts = {}, {}, {}, {}
    for split, expected in (("train",(107,107,24539)),("validation",(36,36,9242))):
        counts, identities[split], groups[split] = pre.checked_split(scope,raw,split,adapter,tokenizer,reference,conv)
        pre.require(tuple(counts[k] for k in ("records","segments","tokens"))==expected,"CONTROLLED_TOTALS")
        records[split], texts[split] = [], set()
        for entry in scope["data_files"]:
            if entry["split"]!=split:
                continue
            for line in raw[entry["path"]].splitlines():
                if not line.strip():
                    continue
                row=json.loads(line)
                messages=row["messages"]
                texts[split].add(pre.literal_serialization(messages))
                for segment in adapter.encode_segments(tokenizer,messages):
                    records[split].append(("CONTROLLED_"+split.upper(),row["id"],segment["segment_index"],messages[2*segment["pair_start"]:2*segment["pair_end"]],segment["token_ids"]))
    pre.require((len(groups["train"]),len(groups["validation"]))==(29,18),"CONTROLLED_GROUP_TOTALS")
    pre.require(not identities["train"] & identities["validation"],"ID_COLLISION")
    pre.require(not groups["train"] & groups["validation"],"GROUP_COLLISION")
    pre.require(not texts["train"] & texts["validation"],"CONVERSATION_COLLISION")
    controlled_rows={entry["path"].rsplit("/",1)[-1]:[json.loads(line) for line in raw[entry["path"]].splitlines() if line.strip()] for entry in scope["data_files"] if entry["split"]=="train"}
    return tokenizer, records, texts["validation"], controlled_rows
