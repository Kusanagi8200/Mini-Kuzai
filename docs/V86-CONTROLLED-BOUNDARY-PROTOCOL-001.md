# Mini-Kuzai Phase 03 — V86 controlled-corpus boundary reproducibility protocol 001

Date: 2026-12-20 (Europe/Paris).

Status: SCOPE APPROVED FOR START PUBLICATION ONLY / SCIENTIFIC EXECUTION NOT AUTHORIZED.

## Research question

Can the frozen V62 preparation and boundary-mask logic be reproduced exactly on the already controlled TRAIN subset using independent implementations and fresh GitHub-hosted CPU runs, with VALIDATION as a separate tokenization control? This tests data-pipeline reproducibility, not model quality, competence, generalization, training readiness or full historical corpus parity.

V84 remains the latest validated scientific step. V85 engineering closure is verified, including controlled token parity and synthetic traversal; its real full-corpus comparison was deferred. Preserve all historical evidence and latest scientific pointer. No model or checkpoint is required.

## Prespecified scope and identities

- Historical base: `47053cea672558c6ac172083769fea4eb26ac61b`.
- Controlled source allowlist: [V85 controlled CPU allowlist](../config/v85-controlled-cpu-allowlist.json), SHA-256 `262a9c5d9da852b8af639a961b4b5ce2e4ee8ad9c2e2b09f6fd8672096025208`; Git blob `54143629d960331e30e298384d6295a6b6dc6d83`. This is an identity reference, not authorization for new execution.
- Frozen historical trainer blob: `d16da9eea359e5af50335e5b7d0745094ce9585b`. Use the reviewed extraction of the historical functions, not trainer import or execution.
- Frozen V56 tokenizer: vocabulary 1024, context 2048, PAD=0, BOS=1, EOS=2. Source/tokenizer/runtime identities must be verified before an execution gate.
- No external corpus, DIRECT_KEEP pool, unapproved private data, TEST or BLIND. No source download or private locator transport. No substitute input.

| Split | Files | Records | Groups | Segments | Exposure token IDs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Controlled TRAIN | 19 | 107 | 29 | 107 | 24539 |
| Controlled VALIDATION | 18 | 36 | 18 | 36 | 9242 |

Counts are the already measured V85 controlled reference, not V86 results. TRAIN and VALIDATION must have zero shared record/group IDs. VALIDATION expected lexical count 9170 and predicted-token count 9206. TRAIN mask counts are to be derived by the pinned historical reference and independently verified on the controlled subset; never reuse counts of the 272-conversation full historical TRAIN stream.

## Gates

1. START publication: commit this scope and the reviewed START text; verify the matching GitHub discussion/receipt and LinkedIn delivery. No YouTube START and no execution authorization.
2. Implementation review: prepare a new V86 CPU-only workflow and independent implementation. Pin all source, dependency and runtime identities, workflow dispatch controls, ordered source/segmentation and exact historical reference. Review artifact schema, SHA-256 verification, resource bounds, and absence of data disclosure. Test only synthetic fixtures until a separate execution authorization is committed. A protocol/implementation freeze must name the exact commit and authorized files.
3. Execution gate: requires an explicit subsequent operator authorization naming the frozen protocol and workflow commit, plus verified START receipt. No automatic dispatch, manual fallback or inherited V85 scientific gate.
4. Two independent fresh GitHub-hosted ubuntu-24.04 CPU runs. Sparse checkout, read-only token, no caching, no external fetch, bounded timeout, short artifact retention, no local fallback. Compare literal serialization, full ordered segments and token IDs, lossless decode, source integrity, split counts and separation. On TRAIN only compare exact padding, target positions, terminal/intermediate masks and no padding flags or overlap, using deterministic contiguous batches of sizes 1 and 8 (last batch may be shorter). Compare all arrays in memory against the frozen historical functions and a separately reviewed implementation; no fitting on VALIDATION. Use reference-independent invariants as additional controls.
5. Validation: both runs PASS and deterministic aggregates identical; all ordered arrays match elementwise, integrity checks match, no deviations, no unexpected paths, no leakage. Publish only aggregate counts, mismatch totals, boolean checks, reviewed source identity and report SHA-256; no row identifiers, raw text, reversible arrays, token/mask positions, model or checkpoint data. Report runtime/peak memory separately as nondeterministic observations. Missing evidence or mismatch blocks scientific closure.

If completed, the claim is strictly reproducibility of the controlled data preparation and boundary implementation, not equivalence for excluded data or model performance. V86 FINAL only after reviewed authorized scientific evidence and separate closure approval.

```text
V86_EXECUTION_AUTHORIZED=0
V86_EXECUTION_STARTED=0
TRAINING_AUTHORIZED=0
TRAINING_STARTED=0
BLIND_ACCESS=0
EXTERNAL_POOL_AUTHORIZED=0
CHECKPOINT_ACCESS=0
NEXT_ACTION=VERIFY_START_RECEIPT_THEN_REVIEW_V86_WORKFLOW_AND_FREEZE
```
