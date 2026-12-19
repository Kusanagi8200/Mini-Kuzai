# Mini-Kuzai Phase 03 — V85 CPU deterministic preparation protocol proposal 001

Status: DRAFT FOR REVIEW / NOT FROZEN / SCIENTIFIC START NOT AUTHORIZED.
Date: 2026-12-19.

## Proposed research question

Can the full existing immutable V62 data preparation and boundary-mask path
be reproduced exactly on GitHub-hosted CPU, without checkpoint access,
inference, learning, data release or BLIND access? This is a reproducibility
and infrastructure study, not a new inference about V84 flip sets, semantic
competence, generalization, training readiness or model quality.

V84 is closed. V81/V62 checkpoint lineage remains unchanged at 136 optimizer
steps and 1181302 exposure tokens. No checkpoint is necessary for V85's
proposed preparation study. No model, optimizer, scheduler or generation.

## Prespecified reference and scope

Historical base: `47053cea672558c6ac172083769fea4eb26ac61b`.
Freeze identities: V59 final-mix Git blob `8c49b6e3d9daec8b614854924afdbd1eb63def08`,
V62 training freeze Git blob `de55e6f71c48202d908423833c0ef5f4471ca00e`.
Historical source trainer Git blob `d16da9eea359e5af50335e5b7d0745094ce9585b`.
Tokenizer source, conversation source and segmentation source retain the
existing pinned identities in the controlled CPU allowlist and adapter.

| Split or stream | Conversations | Segments | Exposure token IDs |
| --- | ---: | ---: | ---: |
| CONTROLLED_TRAIN | 107 | 107 | 24539 |
| PERSONA_CORE | 86 | 142 | 182787 |
| GENERAL_SUPPORT | 68 | 76 | 63213 |
| LEGACY_STRUCTURED_KEEP | 11 | 20 | 24877 |
| TRAIN total | 272 | 345 | 295416 |
| VALIDATION | 36 | 36 | 9242 |

TRAIN and VALIDATION remain disjoint. Frozen V56 vocabulary 1024, context
2048, PAD=0, BOS=1, EOS=2. TRAIN lexical count 294726; VALIDATION lexical
count 9170, excluding BOS/EOS. TRAIN predicted-token count (excluding BOS
per segment) 295071; VALIDATION predicted-token count 9206. The prior
controlled-only runs already measured the physical VALIDATION token totals
and compared ordered IDs; these are not results of full V85 execution.

Historical V62 boundary inventory: exactly 345 terminal and 159
intermediate target positions across TRAIN. The mask definition must match
the frozen `_intermediate_boundary_indices`, `build_boundary_index`,
`pad_batch` and `build_boundary_masks` functions. Intermediate target
indices come from exact UTF-8 assistant-end boundaries before the final
assistant, not heuristic punctuation. Preserve historical target indexing,
EOS terminal flag, intermediate non-EOS flag, no overlap, no padding flags,
and exposure/predicted counts. Microbatch at most 8, no training sampler
advancement. For mask comparison choose fixed deterministic contiguous
stream-ordered batches of sizes 1 and 8 (last batch may be shorter), as
a proposed engineering test schedule, not the historical optimizer schedule.
No fitting on VALIDATION; its token parity remains a separate control.

## Gates

- G0 — Verify controlled hosted engineering evidence and the exact local
  source byte provenance; [external provenance](V85-EXTERNAL-SOURCE-PROVENANCE.md).
  Pin exact source locators, normalization/hash implementation, input
  identities and approved rights for every external record. No substitution.
  Operator must separately approve external scope, public upstream reads and
  any required local-only metadata extraction. Current controlled approval
  does not extend to external data, full pool, TEST, checkpoint or BLIND.
- G1 — Review and freeze protocol and implementation identities, Python and
  dependency versions (including CPU tensor reference if required), exact
  integer invariants, artifact schema, and hosted resource/time bounds.
  Separate explicit START-DEV-FLOW V85 receipt before scientific execution.
  This proposal is not that receipt or a release authorization.
- G2 — On authorized GitHub-hosted CPU, reconstruct only the approved 165
  external records with exact identity and order, using reviewed source
  revision and transformation. Verify all 272 TRAIN conversations and 36
  VALIDATION records. Explicitly forbid raw TEST/BLIND or candidate pool
  transfer and model access. Two independent fresh runner executions with
  exact ordered segment/token ID equality against the pinned historical
  reference. Independently validate byte serialization, pair boundaries,
  lengths, IDs and cross-split invariants. No data caches.
- G3 — On TRAIN only, compare exact padding, target positions, terminal and
  intermediate masks to the frozen reference and an independently reviewed
  implementation. Compare full in-memory arrays, not just totals; require
  all counts above and no pad/mask overlap or out-of-range flags. No model,
  optimizer, checkpoint, validation fitting or sampler-driven training.
  If a CPU tensor dependency is needed, pin a reviewed CPU build and verify
  installation/runtime on GitHub; do not install a GPU runtime or use FHC2
  to perform scientific reference calculations.
- G4 — Two independent successful runs with identical deterministic aggregate
  metrics. Public evidence only: numeric counts, reviewed source/protocol
  identity and integrity SHA-256, runtime and peak memory as resource
  observations. No individual row identifiers, positions, conversation text,
  reversible tokens, arrays, masks, checkpoints, hidden states or caches in
  logs/artifacts. Read-only token, sparse checkout, bounded execution, short
  retention and fail closed. GOGIT reviewed aggregate evidence in history;
  scientific latest and FINAL only via approved lifecycle.

Any missing provenance, unreviewed permission, mismatch, duplicate,
unexpected path, failed dependency, non-approved runner or unavailable input
blocks completion. No automatic local CPU fallback. A successful engineering
preflight does not authorize training or new model inference.

## Exit criteria before START review

External metadata and local byte identity established; 165 record locator
and transformation evidence reviewed; narrow external release approved;
scope, tests, exact masks and source/runtime identities reviewed; protocol
frozen in a separate versioned document; separate START-DEV-FLOW V85 approval
recorded before scientific execution.

NEXT_ACTION=FHC2_RAW_TRAIN_BYTE_INTEGRITY_AND_LOCATOR_REVIEW

V85_STARTED=0

TRAINING_AUTHORIZED=0

TRAINING_STARTED=0

BLIND_ACCESS=0
