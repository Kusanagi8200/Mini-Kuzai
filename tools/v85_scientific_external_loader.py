"""External selected TRAIN loader; no standalone execution or raw output."""
import json
from pyarrow import parquet
from tools import v85_controlled_cpu_preflight as pre
from tools import v85_cpu_adapter as adapter
from v85_hosted_locator_check import verify_files, parse_manifest, policy_selection, SHARDS
from v85_hosted_normalization_check import historical_messages, historical_sha

def load(directory, manifest, tokenizer, validation_texts, stream_ids):
    verify_files(directory)
    rows = parse_manifest(manifest, policy_selection())
    selected = {}
    total = 0
    for name in sorted(SHARDS):
        pf = parquet.ParquetFile(directory/name)
        pre.require(set(pf.schema_arrow.names)=={"source","messages"},"EXTERNAL_SCHEMA")
        start = 0
        for group in range(pf.num_row_groups):
            end = start+pf.metadata.row_group(group).num_rows
            targets = [r for r in rows if r["source_file"]==name and start<=r["source_row"]<end]
            if targets:
                table = pf.read_row_group(group,columns=["source","messages"],use_threads=False)
                for row in targets:
                    item = table.slice(row["source_row"]-start,1).to_pylist()[0]
                    pre.require(item["source"]==row["source_dataset"],"EXTERNAL_LABEL")
                    messages = historical_messages(item["messages"])
                    pre.require(messages is not None and historical_sha(messages)==row["sha"],"EXTERNAL_HASH")
                    pre.require(row["sha"] not in selected,"EXTERNAL_DUPLICATE")
                    selected[row["sha"]] = messages
                del table
            start = end
        pre.require(start==pf.metadata.num_rows,"EXTERNAL_ROW_COUNT")
        total += start
    pre.require(total==460341 and len(selected)==165,"EXTERNAL_TOTAL")
    conv, seg, _ = adapter.modules()
    reference = pre.historical_reference(conv,seg)
    expected = {"PERSONA_CORE":(86,142,182787),"GENERAL_SUPPORT":(68,76,63213),"LEGACY_STRUCTURED_KEEP":(11,20,24877)}
    pre.require(set(stream_ids)==set(expected),"STREAM_SET")
    flat = [ident for ids in stream_ids.values() for ident in ids]
    pre.require(len(flat)==len(set(flat))==165 and set(flat)==set(selected),"STREAM_MEMBERSHIP")
    records=[]
    for stream,(count,nsegments,ntokens) in expected.items():
        before=len(records)
        tokens=0
        pre.require(len(stream_ids[stream])==count,"STREAM_RECORD_COUNT")
        for ident in stream_ids[stream]:
            messages=selected[ident]
            conv.validate_messages(messages)
            text=pre.literal_serialization(messages)
            pre.require(text==conv.serialize_messages(messages) and text not in validation_texts,"EXTERNAL_SERIALIZATION_OR_COLLISION")
            actual=adapter.encode_segments(tokenizer,messages)
            pre.require([(s["segment_index"],s["token_ids"]) for s in actual]==reference(tokenizer,messages),"EXTERNAL_HISTORICAL_PARITY")
            pre.require([(s["pair_start"],s["pair_end"],s["token_ids"]) for s in actual]==pre.literal_reference(tokenizer,messages),"EXTERNAL_INDEPENDENT_PARITY")
            cursor=0
            for i,s in enumerate(actual):
                ids=s["token_ids"]
                part=messages[2*s["pair_start"]:2*s["pair_end"]]
                pre.require(s["segment_index"]==i and s["pair_start"]==cursor and s["pair_end"]>cursor and tokenizer.decode(ids[1:-1])==pre.literal_serialization(part),"EXTERNAL_SEGMENT_INVARIANT")
                cursor=s["pair_end"]
                records.append((stream,ident,i,part,ids))
                tokens+=len(ids)
            pre.require(cursor==len(messages)//2,"EXTERNAL_PAIR_COVERAGE")
        pre.require(len(records)-before==nsegments and tokens==ntokens,"EXTERNAL_STREAM_TOTAL")
    return records, {ident:{"messages":messages} for ident,messages in selected.items()}
