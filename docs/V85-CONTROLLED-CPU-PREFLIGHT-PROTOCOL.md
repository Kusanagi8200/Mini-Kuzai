# V85 controlled CPU engineering preflight — frozen scope

Status: OPERATOR APPROVED, READ-ONLY ENGINEERING PARITY ONLY, 2026-12-19.

The operator explicitly confirmed use of controlled TRAIN, VALIDATION and the
frozen tokenizer on GitHub Actions without additional raw data publication
and without any training. This approval supersedes the pending state for
these three categories only in [candidate release scope](V85-DATA-RELEASE-SCOPE.md).
It does not authorize full external pool access, DIRECT_KEEP export,
scientific START, checkpoint access, model inference, training, or BLIND.

## Frozen engineering protocol

- Base Git commit: `47053cea672558c6ac172083769fea4eb26ac61b`.
- [Exact allowlist](../config/v85-controlled-cpu-allowlist.json) SHA-256: `262a9c5d9da852b8af639a961b4b5ce2e4ee8ad9c2e2b09f6fd8672096025208`.
- The source tree was checked by public Git tree metadata at this base, including
  all 19 controlled TRAIN blobs, 18 declared frozen VALIDATION target blobs
  and the single frozen tokenizer blob. No new corpus bytes are published.
- The allowlist binds file identities to the historical frozen base; TRAIN and
  tokenizer SHA-256 come from committed freeze metadata, VALIDATION Git blobs
  from committed declarations. The private FHC2 candidate manifest is not used
  or published. Any mismatch or extra checked-out data file fails closed.
- The new job checks Python 3.12, read-only sparse checkout, exact frozen-source
  Git blobs and the previously verified synthetic adapter SHA-256. It loads
  only the frozen tokenizer and approved data into ephemeral runner memory.
- Compare exact ordered segment/token IDs with the two reviewed historical
  trainer functions parsed from pinned source, never import the trainer.
  Compare literal serialization and independently packed complete pair
  boundaries; verify BOS/EOS, 2048-token context, lossless decode, exact
  CONTROLLED_TRAIN totals and disjoint TRAIN/VALIDATION record/group IDs.
- The two splits are processed separately without fitting or model execution.
  No cache, no checkpoint/weights, public external pool, BLIND, raw content,
  reversible token arrays or individual identifiers in logs or artifacts.
  Only aggregate metrics, code/allowlist identity and SHA-256 sidecar are
  archived. GitHub-hosted Ubuntu runner only, ten-minute timeout, read-only
  token, no local CPU fallback on CI error.
- This is engineering data-preparation equivalence on the explicitly approved
  subset; not a scientific V85 START, clinical/semantic claim, complete
  272-conversation stream/mask validation or training authorization.
  External source revision and DIRECT_KEEP provenance remain pending, and
  full masks and downstream scientific protocol must be reviewed separately.

Expected CONTROLLED_TRAIN: 107 records, 29 semantic groups, 107 segments and
24539 token IDs. Expected VALIDATION: 36 records, 18 semantic groups. Actual
VALIDATION segmentation/token totals are measured and compared in-memory;
they are not assumed in advance. No performance claim until measured.

NEXT_ACTION=VERIFY_CONTROLLED_CPU_PREFLIGHT_AND_REVIEW_EXTERNAL_PROVENANCE

## First run evidence and repeatability check

- [Run 50483605909](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50483605909), commit `1678955358040dbbd78c5ce886be32e40d736d2a`: PASS, 107/36 records, 107/36 segments, 24539/9242 token IDs, zero recorded cross-split ID/group collisions. No model or cache.
- ZIP SHA-256 `0c34292a437554f9a7253cf6eca8810f24394dd82b62afbab003ee4ecdc5b568`; JSON SHA-256 `17265d73fb4a29436c2568b6cb4a017b494b072adebde14f2db42503c4c476ca`. Both independently verified after download.
- Documentation-only change intentionally triggers one independent repeated run with unchanged code, allowlist and historic data. Require exact equality of deterministic aggregate metrics and all parity checks; wall time and peak RSS may differ. No additional permissions or real-data output.
