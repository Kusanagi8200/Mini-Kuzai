# V85 — scientific design freeze 001 (CPU deterministic preparation)

Date: 2026-12-19. **DESIGN FROZEN / EXECUTION BLOCKED.** This fixes the
research objective, inputs, ordering, exact acceptance criteria and safety
boundaries before any further real-data scientific execution. It does not
freeze an unimplemented runtime, resolve licensing, authorize new data
release, START, training or BLIND. The prior [proposal](V85-SCIENTIFIC-PROTOCOL-PROPOSAL-001.md)
and all historical evidence remain immutable. The machine-readable
[design freeze](../config/v85-scientific-design-freeze-001.json) binds the
reviewed input identities and reference source code.

## Evidence and external scope review

- Controlled engineering parity, two independent runs: 107 TRAIN / 36
  VALIDATION records, 24539 / 9242 exact token IDs.
- Original public TRAIN data objects: four files, 460341 rows in metadata,
  pinned revision and exact SHA-256 vs the original local copies.
- [Normalization verification](../reports/assistant-results/history/V85-HOSTED-NORMALIZATION-CHECK-001.json):
  165/165 exact frozen content hashes; 125 unmodified ASCII JSON, 153
  unmodified UTF-8 JSON, 165 recovered recipe. This verifies selected content
  and coordinates; the original script bytes were not recovered. A public
  metadata receipt is not a permission grant.
- Temporary locator secret was removed after the completed prior engineering
  run. The pool of 8000 local records stays on FHC2; the private locator
  manifest is not a Git artifact and is not authorized for raw publication.

The pinned small-dataset card declared Apache-2.0 in the verified prior
metadata run. The publisher's [parent SmolTalk card](https://huggingface.co/datasets/HuggingFaceTB/smoltalk#license)
explicitly distinguishes newly generated data from pre-existing data and refers
users to the original sources; it also identifies Smol-SmolTalk as a subset.
The exact small variant's individual upstream row-level revisions/licences
are not independently mapped. Source label correspondence is evidence of
lineage, not a blanket legal clearance. The following is a conservative
review of declared upstream licences, not a legal opinion.

| Frozen label | Count | Upstream evidence / restriction |
| --- | ---: | --- |
| smol-magpie-ultra-short | 107 | Related Smol-Magpie-Ultra component: Apache-2.0 declared in parent card; original model/data terms and exact small-variant mapping still to review. |
| openhermes-50k | 43 | Related [OpenHermes-2.5 card](https://huggingface.co/datasets/teknium/OpenHermes-2.5) lists a mixed-source compilation. [Maintainer licence discussion](https://huggingface.co/datasets/teknium/OpenHermes-2.5/discussions/9) does not establish one uniform permissive licence. Per-record source rights or another documented lawful basis remain outstanding. |
| explore-instruct-rewrite | 6 | Related [Explore Instruct Rewriting](https://huggingface.co/datasets/Wanfq/Explore_Instruct_Rewriting_32k) declares CC BY-NC 4.0; treat as noncommercial-only pending exact lineage and terms. |
| self-oss-instruct | 9 | Related [BigCode Self OSS Instruct](https://huggingface.co/datasets/bigcode/self-oss-instruct-sc2-exec-filter-50k) declares ODC-BY; database attribution and content rights require separate consideration. |

Reference texts: [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0),
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/),
[ODC-BY](https://opendatacommons.org/licenses/by/1-0/).
No claim is made that the four labels carry identical permissions. No external
raw release, commercial use, weights distribution or broad relicensing is
authorized by this design. Before real-data scientific execution, establish
and document a lawful basis and privacy classification for the exact selected
records and confirm noncommercial research-only scope; in particular, resolve
the OpenHermes uncertainty. If it cannot be resolved, keep the full
272-record study blocked. A reduced or substituted corpus would be a
different protocol with new invariants, not a successful historical parity
result. No data downloads are performed by this metadata preflight.

## Frozen objective and acceptance criteria

Question: can the immutable V62 full data-preparation and boundary-mask path
be reproduced on two fresh independent GitHub-hosted CPU runs, without model
access? This tests deterministic integer equivalence, not model quality,
reasoning, semantics, generalization, training readiness or V84 effects.

| Stream | Conversations | Segments | Exposure token IDs |
| --- | ---: | ---: | ---: |
| CONTROLLED_TRAIN | 107 | 107 | 24539 |
| PERSONA_CORE | 86 | 142 | 182787 |
| GENERAL_SUPPORT | 68 | 76 | 63213 |
| LEGACY_STRUCTURED_KEEP | 11 | 20 | 24877 |
| TRAIN total | 272 | 345 | 295416 |
| VALIDATION | 36 | 36 | 9242 |

Use exact historical base and blob pins in the freeze JSON: 19 controlled
TRAIN JSONL files, 18 declared VALIDATION JSONL files, one frozen V56 tokenizer,
19 validation declaration/master metadata and 18 historical validation freeze
receipts; exact 165 selected public source IDs and the four TRAIN shard pins.
Verify all hashes before use. Four source shards may be downloaded from the
pinned public upstream during an authorized execution; only selected rows
may be converted to records. Row-group decoding is unavoidable; no other
rows are retained or analyzed. Validate recovered normalization SHA parity
on every run. Exact stream order: CONTROLLED_TRAIN, PERSONA_CORE,
GENERAL_SUPPORT, LEGACY_STRUCTURED_KEEP. Controlled file order follows
TRAIN_NAMES in pinned trainer and JSONL line order; external source order
follows the corresponding V62 source_shas ordered lists, then segment index.
VALIDATION is separate, in sorted declaration filename and JSONL line order;
never use it for fitting, masks or training.

- Vocabulary 1024, context 2048, PAD=0, BOS=1, EOS=2. Compare the ordered
  keyed segment lists and every token ID to the pinned historical functions
  and independent literal serialization / pair packing. Verify decode and
  complete pair coverage. No sorting of the generated sequence to hide order
  mismatch. Controlled cross-split record and group collisions must be zero;
  also check exact normalized full conversation content across all TRAIN and
  VALIDATION (zero duplicates is a new leakage guard, not a prior result).
- TRAIN lexical tokens 294726; predicted targets 295071. VALIDATION lexical
  9170; predicted 9206. Exact terminal boundaries 345 and intermediate target
  positions 159. Counts are historical references, not new measurements.
- Read only the pinned reference code. Extract reviewed AST functions instead
  of importing the trainer. Compare `_intermediate_boundary_indices`,
  `pad_batch` and `build_boundary_masks` against independent byte-offset
  and integer/bool array implementation. Build the reference boundary index
  from exactly the frozen rows in memory; never invoke its original local
  pool/authorization loader. Reproduce `build_boundary_index` traversal
  and exact key/integer invariants. At assistant end, cumulative UTF-8 byte
  length maps to input token index i (BOS at index 0); the intermediate
  mask index i refers to target token at ids[i+1], not the token at ids[i].
  Terminal mask index len(ids)-2 targets EOS. Reject non-token-aligned
  boundaries, missing/duplicate keys, overlap, padded flags and non-EOS
  terminal/EOS intermediate targets.
- Two fixed contiguous schedules of 1 and 8 segments in the frozen stream
  order, final short batch allowed. Compare full in-memory padding, targets
  and mask arrays, not just counts. Count each segment once per schedule;
  no sampler advances. Separate VALIDATION control never touches model.
- CPU-only GitHub-hosted Ubuntu 24.04 x86_64, Python 3.12; bounded 30 minutes
  per fresh scientific job, max microbatch 8, no cache or local fallback.
  PyArrow/NumPy known provenance wheel lock retained. Actual CPU tensor
  reference implementation, dependency version/hash lock, synthetic
  equivalence/collision/error tests, workflow identity and receipt schema
  must still pass and be pinned before final execution freeze. Do not silently
  substitute an emulation for actual tensor-reference evaluation.
- Only fixed aggregate integer counts, PASS/FAIL, public code/protocol identity,
  run ID, aggregate integrity SHA-256 and runtime/RSS may appear in artifacts
  or GOGIT history; no content, coordinates, individual IDs/hashes, arrays,
  masks, checkpoints, weights or hidden states. Seven-day artifact retention.
  Read-only tokens, sparse allowlist, fixed upstream TRAIN URLs, ephemeral
  locator-only encrypted secret if separately authorized for the exact run,
  verified cleanup and no data cache. No model initialization, inference,
  gradient, optimizer, training or BLIND. Failure stops before next gate.

## Execution gates

1. Provenance exact hash parity: PASS.
2. External rights and research-only scope: PENDING; raw data release remains
   prohibited. Do not convert a project owner's approval into a third-party
   licence or claim legal clearance from the aggregate dataset card.
3. Implementation and CPU tensor dependency lock: PENDING. Synthetic-only
   preflight may proceed without real records. Freeze the final code,
   workflow, dependency and report schema identities in a separate execution
   authorization document after review.
4. Explicit START-DEV-FLOW V85 receipt and separate run authorization:
   PENDING. Only after gates 2–3 are resolved. No training authorized.
5. Two fresh independently verified exact runs, aggregate GOGIT, then
   scientific review and explicit FINAL-DEV-FLOW if eligible.

NEXT_ACTION=RESOLVE_EXTERNAL_RESEARCH_RIGHTS_AND_BUILD_SYNTHETIC_MASK_REFERENCE
