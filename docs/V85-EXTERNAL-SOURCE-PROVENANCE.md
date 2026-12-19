# V85 external source provenance — public metadata review

Status: PROVENANCE CANDIDATE / EXTERNAL RELEASE NOT AUTHORIZED / V85 NOT STARTED.

Review date: 2026-12-19.

## Immutable upstream candidate

- Dataset: [HuggingFaceTB/smol-smoltalk](https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk).
- [Original data upload](https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk/commit/f80219b491a28e79600fa320e075752f1ea0303e), 2024-11-21, records 460341 TRAIN rows and four TRAIN Parquet shards.
- [Dataset card revision](https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk/commit/f73fe857d519ff6ac5af2ea67c4d3834da7b8bcc), 2025-02-06. [Card](https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk/blob/main/README.md) declares Apache-2.0. Preserve attribution, license and applicable notice/change obligations on any later approved redistribution; see [Apache License section 4](https://www.apache.org/licenses/LICENSE-2.0). This declaration is not a review of every upstream constituent's rights or a release authorization.
- The [historical Mini-Kuzai assessment](../phases/MINI-KUZAI-PHASE-03-EXTERNAL-DATASET-ASSESSMENT.md) records the same four TRAIN filenames, row count and local integrity checks. It does not record their SHA-256 values or original exact remote revision. Compare actual FHC2 TRAIN bytes before claiming equality.

Public TRAIN object metadata from the upstream upload commit:

| TRAIN shard | bytes | LFS SHA-256 |
| --- | ---: | --- |
| data/train-00000-of-00004.parquet | 229710350 | `498cd4580014f42c40cfde066573564ed28e3e1548a5566715b615f5ea932856` |
| data/train-00001-of-00004.parquet | 230298184 | `5412c03df579fc7dd7d06c7f5249627d99d0621882fb8f2cd5c13582eb2a80f6` |
| data/train-00002-of-00004.parquet | 230587255 | `aefcac6571abf275b4e1629baa01f326c0fe279d35cd0349b7439319923815a7` |
| data/train-00003-of-00004.parquet | 231879938 | `c15edfca888c9924a626dad7b7f4e9f08d8f406f997ac13be46bc9be0a6192db` |

These are published upstream LFS object identifiers, not newly published local
dataset hashes. No TEST shard contents are required or requested.

## Frozen selection

The V59 final-mix freeze and V62 training freeze contain the same 165
DIRECT_KEEP source content identifiers in three ordered streams: PERSONA_CORE
86, GENERAL_SUPPORT 68, LEGACY_STRUCTURED_KEEP 11. Historical expected total:
238 segments, 270877 token IDs. Metadata-only hosted check tests exact
V59/V62 equality, uniqueness, frozen sorted-set digest and stream totals.
These identifiers alone do not prove source row coordinates or the exact
historical transformation of raw messages into the selected candidate pool.

## Outstanding provenance and permissions

1. Metadata-only API comparison of the four TRAIN LFS object pins at both
   revisions and declared license of the exact card revision, on hosted CI.
2. FHC2 operational SHA-256 comparison of the four original TRAIN Parquet
   files only. No Parquet parse, TEST, pool access, transfer or file writes.
   If a file is missing or differs, stop. A matching source proves TRAIN
   byte equivalence to the upstream pins, not derivation of the 165 rows.
3. Establish exact original source file/row locators and normalization/hash
   rules for all 165 IDs. Prefer already available frozen review metadata.
   If local pool metadata extraction is necessary, obtain separate explicit
   approval for this narrow local operation and any locator-only output.
   No full local pool or raw/reversibly encoded conversations may be exported.
4. Review the actual selected source labels, rights/privacy and any applicable
   subset-specific obligations. The historical 8000-record reservoir quotas
   cannot establish the exact distribution of the 165 DIRECT_KEEP rows.
5. Obtain explicit permission for approved public-source TRAIN material to
   be staged on GitHub runners and deterministically matched to the 165
   approved identifiers. A bounded full-shard download or row-group decoding
   may be required; that action is not covered by the controlled-corpus
   approval and must be separately reviewed. No source TEST, no BLIND,
   no data caches, no raw artifacts, no silent replacement or guessed
   normalization. Do not fetch any corpus data during this metadata step.

A successful metadata check does not authorize or establish external corpus
reconstruction or V85 scientific execution. See
[V85 scientific protocol proposal](V85-SCIENTIFIC-PROTOCOL-PROPOSAL-001.md).
