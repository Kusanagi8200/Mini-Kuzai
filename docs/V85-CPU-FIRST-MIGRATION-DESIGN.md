# V85 - CPU FIRST migration design

Date --> 2026-12-13

Status --> DRAFT / ENGINEERING DESIGN ONLY / V85 NOT STARTED

This document is not a frozen scientific protocol, a START receipt, an execution permit or a data release authorization.

## Verified baseline

- Scientific base commit --> `47053cea672558c6ac172083769fea4eb26ac61b`
- V84 scientific aggregate --> `reports/assistant-results/history/PHASE03-SMOLTALK-V84-MATCHED-FLIP-SET-CONTROL-001.json`
- V84 maintenance --> [closed GOGIT](https://github.com/Kusanagi8200/Mini-Kuzai_YOUTUBE/blob/main/reports/assistant-results/history/V84-MAJ-MAINTENANCE-CLOSURE-001.json)
- V81 checkpoint lineage remains unchanged. No optimizer step, checkpoint mutation or BLIND access is authorized.
- V85 editorial implementation --> [merged PR #2](https://github.com/Kusanagi8200/Mini-Kuzai_YOUTUBE/pull/2). GitHub-hosted preflight passed. No V85 publication yet.

## Hosting and cost boundary

Use standard GitHub-hosted Ubuntu 24.04 x64 runners for public repository development and approved scientific workloads. GitHub documents four vCPUs, 16 GB RAM, 14 GB SSD, a six-hour hosted job limit, and at most 256 matrix jobs. Standard runner compute for public repositories is free, subject to service limits and terms. Free and Pro standard concurrency limits are respectively 20 and 40 jobs. Actual account plan, storage budgets, availability and repository settings remain to be checked.

References --> [runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [Actions limits](https://docs.github.com/en/actions/reference/limits), [billing](https://docs.github.com/en/actions/concepts/billing-and-usage).

Proposed initial max-parallel --> 4 jobs, not an observed concurrency guarantee. Use nproc, available memory, disk, wall time and peak RSS measurements in each new workload. Set explicit timeouts and bound shard sizes from measurements; do not generate jobs to consume unused capacity. No larger paid runner, public self-hosted runner, or secret-bearing job.

## Static inventory at the pinned base

| Code reviewed | CPU work / candidate | Boundary |
| --- | --- | --- |
| mini_kuzai/tokenizer_v56.py | Deterministic byte-BPE encode/decode, stdlib-only implementation | Frozen tokenizer identity preserved |
| mini_kuzai/phase03_v62_trainer.py, load_tokenizer, encode_messages, _segment_messages | Serialization, segmentation and tokenization | Extract new adapter, do not edit historical trainer |
| Same trainer, build_training_streams, build_validation_segments | Stream construction, inventories, hashes, token counts | TRAIN/VALIDATION explicit allowlist; external pool dependency |
| tools/v84_matched_flip_set_control.py, matched_pass | Repeated stream preparation and frequency calculation | CUDA BF16 replay unchanged; separate CPU preparation |
| tools/v75_train_fitted_geometry_transfer.py, update_stats, finalize_geometry | CPU float64 moments, covariance and eigendecomposition | GPU hidden-state collection remains local until transfer approved |
| tools/v76_frequency_residualized_pc1_control.py, centered_ols, decompose_output_profile | CPU float64 regression and residual profile | Model-derived inputs require release review |
| tools/v80_decision_boundary_proximity_control.py, update_boundary_stats | CPU boundary statistics | No position-level data export without approval |
| tools/v84_matched_flip_aggregate.py | Pure CPU aggregation and partitions | Public synthetic tests now; approved aggregate inputs later |
| tools/public-audits/phase03_v84_cpu_readiness_001.py | Protocol and checkpoint fingerprint checks | GitHub for public evidence; hashes of local-only bytes must remain local pending approval |
| tools/ci_public_cpu_matrix.py | Existing schema/evidence/safety lanes | Already hosted; extend with new reviewed lanes |
| tools/public-audits/phase03_ci_cpu_matrix_dynamic_001.py | Provenance, jobs, artifacts, aggregate verification | Existing importer is specific to its three lanes and public CPU tests; extend separately for V85 |
| tools/gogit_public.py | Allowlisted numerical report publication | Preserve historical schemas and unique step IDs |

The V62 trainer expects the external candidate pool at a fixed local path, with a pinned digest. Its training builder also calls historical authorization verification. Therefore do not invoke the historical trainer as a generic hosted preparation tool. Build a V85 read-only adapter for explicitly approved sources, with independent protocol and no optimizer construction.

Historical TRAIN builder invariants --> 345 segments and 295416 unique training exposure tokens, controlled four-stream order. Historical VALIDATION master --> 36 records and 18 behaviors. These are provenance anchors, not permission to process private inputs. Full local filesystem dependency and runtime inventory remains pending; this is a targeted source audit, not a complete FHC2 inventory.

## Proposed architecture and rollout

1. Infrastructure preflight --> measure runner resources, toolchain, storage and account settings. No model or dataset processing.
2. Source release gate --> inventory candidate TRAIN and VALIDATION files, tokenizer and dependency hashes separately. Confirm license, consent/privacy, provenance and explicit redistribution permission. BLIND remains excluded at every stage, including logs, caches and artifacts. No local-only input upload without separate review. Preserve all frozen historical restrictions.
3. CPU adapter --> pure deterministic serialization, segmentation and encoding. First use synthetic fixtures only. Compare exact ordered segment/token IDs, boundaries, stream counts, masks, canonical manifests and SHA-256 against a reference implementation, with independent repeated runs and cache hit/miss equivalence. Pin Python, dependencies, tokenizer, source commits, source digests and schema.
4. CPU scientific preparation after START and explicit scope approval --> process only allowlisted inputs; shard independently by immutable manifest, merge in deterministic order, reject missing, duplicated or inconsistent shards. Cache key binds code, environment, split, source digests and parameters. Caches are acceleration, not authoritative evidence.
5. GPU boundary --> FHC2 handles only required CUDA inference/approved training. Use checked prepared artifacts, validate integrity before loading. Do not silently substitute CPU inference for the frozen CUDA BF16 path. Before any local-only checkpoint use, verify its digest locally; require explicit exception approval for unavoidable local CPU work. No transfer or access to weights/hidden states without a new permit. Prefer non-executable formats over pickle for newly approved interchange data.
6. CPU postprocessing --> migrate covariance/PCA, residualization, reductions and other derived metrics only after release approval and numerical equivalence testing. Fix ordering, dtype, BLAS/thread settings and sign convention; define floating-point tolerances before results. Exact integer invariants and repeatability mandatory. Do not assume CPU/GPU equivalence from numerical similarity.
7. GOGIT --> runner permissions contents:read; no write secrets or direct publication. Each artifact binds step, source SHA, run ID and attempt, split/manifest identity, dependency digests, execution environment, result schema, wall time and resource usage. Archive aggregate JSON and SHA-256, validate job success, artifact ownership, expected schema and digest before importing. Keep immutable history and latest pointer under reviewed publication procedure. Reject missing/expired/duplicate artifacts and unknown fields. Retain interim artifacts briefly (proposed 14 days), persist only approved evidence.
8. Scientific protocol proposal --> review objective, scope, equivalence criteria and actual capacity. Separate explicit START-DEV-FLOW V85 authorization before any scientific execution. Subsequent training requires its own separate permission.

## Hosted CPU engineering preflight - PASS (2026-12-13)

- [GitHub Actions run 49130368583](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/49130368583) --> five successful jobs, four independent CPU shards and one aggregate job
- tested commit --> `962a70ef0f4820008ffa855965fc1e92340717d1`
- four runner execution intervals overlap in job logs, each runner reports four available vCPUs and Python 3.12.3 on x86_64
- measured RAM per runner --> 16078392 to 16367496 KiB total
- measured free storage per runner --> 90986110976 to 94430760960 bytes at preflight time, not a guaranteed disk allocation
- 16384 synthetic records, 4096 per shard, four exact cache save/delete/restore checks, four independent reference comparisons and four repeated calculations
- merged integer reductions and histogram match the serial reference
- five downloaded ZIP SHA-256 digests verified against GitHub metadata; the summary's four lane SHA-256 values match the downloaded lane JSON bytes
- [archived original aggregate report](../reports/assistant-results/history/V85-HOSTED-CPU-PREFLIGHT-001.json)
- aggregate JSON SHA-256 --> `bdd680bc5791519b4f23d837bc6d9095821a1d09018309c6e70c33751e1278de`
- summary artifact ID --> 16682249061
- summary ZIP SHA-256 --> `7e1355f94220d650364afeb57ba5748fa8423ebc75ee97e92e1c9faae0c2baad`
- lane artifact IDs in order --> 16683051022, 16683220976, 16682418568, 16682982049
- artifact retention --> 14 days; permanent aggregate evidence committed on the preparation branch, no change to the authoritative scientific latest report

Scope --> synthetic integer workload only. No scientific corpus processing, no checkpoint access, no training or BLIND. These timings do not benchmark scientific throughput. The cache keys deliberately isolate each run and attempt: this proves a hosted cache round trip, not cross-run production cache reuse. A production adapter requires independently validated content-addressed keys and cross-run tests. The runner emitted non-fatal Node.js 20 deprecation warnings for v4 actions; migrate and retest those action dependencies before freezing the production workflow.

The FHC2 metadata inventory and account/Actions settings were reviewed locally. Actual budgets and capacity beyond the four tested concurrent runners remain unverified. Local account details are not reproduced here.

## Hosted CPU adapter synthetic validation — PASS (2026-12-19)

- [Adapter specification](V85-CPU-ADAPTER.md) and [GOGIT evidence](../reports/assistant-results/history/V85-CPU-ADAPTER-SYNTHETIC-001.json).
- [First run 50481912042](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50481912042) and [second run 50482008178](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50482008178) both successful; eight tests in each run, six synthetic fixtures, eight segments and 5370 tokens per run.
- First run: verified cache miss, generated bytes, save. Second run: exact cache hit, skipped build/save, identical recomputation.
- Same content-addressed key, source/fixture/tokenizer identity and cache SHA-256 across distinct commits and runs; both ZIP and internal report SHA-256 digests verified.
- New adapter workflow uses Node 24 actions pinned by commit. Previous infrastructure preflight workflow is unchanged; do not claim all repository actions migrated.
- No training, corpus transfer, checkpoint, BLIND, scientific execution or media. Actual frozen tokenizer, full stream/mask preparation, scientific throughput and scientific release remain unvalidated.

## Data release gate — BLOCKED pending explicit approval

The synthetic engineering PASS is not a scientific START and does not authorize an upload. Before any real input is transferred or processed on hosted infrastructure:

1. Inventory TRAIN and VALIDATION separately using metadata on FHC2; produce a candidate manifest with relative paths, provenance, split, data classification and digest. Keep the candidate inventory local until approved. Do not include BLIND paths, bytes, samples or derived data.
2. Review upstream license and redistribution terms at the exact source revision; review consent/privacy and authorization for each internal or derived source separately. Historical dataset license annotations are not current release approval.
3. Explicitly approve a narrow allowlist, including tokenizer if required, and permitted recipients, processing, cache, artifact retention and public aggregate output. Deny by default; no checkpoint/weights or hidden states.
4. Freeze the scientific objective, protocol, numerical invariants, artifact schema, and scope. No scientific processing until a separate reviewed START-DEV-FLOW V85 receipt exists.
5. On approval only, extend the adapter with manifest validation, immutable split boundaries, complete stream preparation/masks, and exact reference checks on approved inputs. Verify hosted execution and GOGIT before any downstream GPU workload or claim.

NEXT_ACTION=REVIEW_DATA_RELEASE_AND_V85_PROTOCOL

## Controlled real-data CPU engineering parity — PASS (2026-12-19)

- [Frozen approved engineering protocol](V85-CONTROLLED-CPU-PREFLIGHT-PROTOCOL.md) and [GOGIT aggregate](../reports/assistant-results/history/V85-CONTROLLED-CPU-PREFLIGHT-001.json).
- Operator explicitly authorized only the 19 controlled TRAIN files, 18 VALIDATION files and one frozen V56 tokenizer for read-only hosted engineering use. Existing exact Git blob identities were bound in the immutable allowlist; no new raw data published.
- [Run 50483605909](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50483605909) and [independent repeat 50483786372](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50483786372): both PASS with identical deterministic aggregate metrics, exact ordered token IDs versus historical reference, independent segment boundaries, lossless decode and zero cross-split record/group ID collisions.
- Controlled TRAIN: 107 conversations, 29 groups, 107 segments, 24539 token IDs. VALIDATION: 36 conversations, 18 groups, 36 segments, 9242 token IDs. Frozen tokenizer vocabulary 1024, context 2048.
- Wall times 41940 and 23523 ms; peak RSS 26844 and 26712 KiB, respectively, measured inside the preflight process. No scientific performance extrapolation.
- Both artifact ZIP and JSON SHA-256 digests verified. Only aggregate outputs retained; no raw messages or reversible token arrays, cache, external pool, BLIND, checkpoint, model inference, training or scientific START.
- Pending: exact source revision and DIRECT_KEEP provenance, separate external scope approval, full stream/mask parity and reviewed V85 scientific protocol.

## External provenance metadata and V85 proposal — 2026-12-19

- [Public source provenance review](V85-EXTERNAL-SOURCE-PROVENANCE.md) and [scientific protocol proposal](V85-SCIENTIFIC-PROTOCOL-PROPOSAL-001.md); the proposal is not frozen or START-authorized.
- [Hosted public metadata run 50486527401](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50486527401) PASS. Four upstream TRAIN LFS object pins match at original data upload and exact card revision; card declares Apache-2.0. Two frozen DIRECT_KEEP metadata lists match; 165 distinct IDs, historical 238 segments and 270877 token IDs. [GOGIT aggregate](../reports/assistant-results/history/V85-EXTERNAL-PROVENANCE-METADATA-001.json); ZIP and internal JSON SHA-256 verified.
- No upstream corpus downloaded, no local pool accessed, no TEST/BLIND, scientific execution or training. Published remote object identity is not yet a match to local FHC2 bytes; source row locators and exact transformation for 165 approved IDs remain pending.
- Next: operational FHC2 hash-only check of the four original TRAIN Parquet files. No parquet decoding, pool access, transfer or file writes. Then review locator/normalization and limited external hosted release. Full stream/target-mask parity and scientific START remain separately gated.

## Acceptance and unresolved decisions

- CPU-only code/tests must not import or open BLIND, checkpoint, or unapproved data.
- No local CPU fallback on CI failure unless explicitly approved; stop and diagnose.
- No migration completion claim until measured runtime, exact output checks and reviewed GOGIT evidence pass.
- Existing code, checkpoints and historical reports remain immutable.
- Pending --> external source revision and DIRECT_KEEP release scope, actual account limits beyond tested runners, full stream/mask parity, define V85 scientific objective and freeze protocol. FHC2 local inventory and limited controlled hosted parity are complete.
- No semantic capability claim follows from cache or numerical equivalence.

V85_STATUS=NOT_STARTED

TRAINING_STARTED=0

BLIND_ACCESS=0

---

**THE KUZ NETWORK - KUSANAGI8200 - @2026**
