# V85 CPU adapter — synthetic engineering only

Status: initial hosted CI PASS; separate cross-run cache check pending.

The adapter uses the pinned historical conversation, segmentation and byte-BPE
modules without editing them. Its CLI accepts no external corpus or tokenizer
path. It generates six synthetic conversations and fixed invented merge rules.
The reference test parses only two reviewed functions of the pinned trainer
(never imports or runs the trainer). Exact ordered token IDs, pair boundaries,
BOS/EOS, Unicode, the 2048-token limit, invalid inputs and cache integrity are
tested. A literal byte/merge expectation provides an additional independent check.

GitHub Actions uses sparse checkout, a read-only token, Node 24 action versions
pinned to commit SHAs, Python 3.12 with the exact interpreter version bound in
the cache identity, and a single bounded hosted CPU job. The cache key binds
source SHA-256, fixture SHA-256, invented tokenizer SHA-256, schema, Python
version/implementation, OS, architecture and context. Every hit must match
canonical bytes recomputed from scratch; a miss is built and verified before
saving. An unchanged-source second push changing only this documentation will
test reuse across distinct runs. An exact cross-run hit is required before
claiming cross-run validation. No fallback to FHC2 compute.

The artifact is a synthetic numerical report and SHA-256 sidecar; no actual
dataset, model, weights, checkpoint, BLIND information, or release approval.
No scientific START, training, or media generation. The scientific latest
report remains untouched. Full stream construction, actual frozen tokenizer,
masks and scientific data-release approval are explicitly deferred.

## First hosted run — PASS

- Run: [50481912042](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50481912042)
- Source commit: `3daa719855a9d92930f1664f21d84de18a700e39`
- Eight tests passed; six fixtures, eight segments and 5370 synthetic tokens.
- Cache miss, deterministic build, exact byte verification and save passed.
- Evidence ZIP SHA-256: `2daa1858f5808ebea3b5110c8bbcf3629aa92da7d26b745e2065f4c1581e6c39`
- Evidence JSON SHA-256: `e13dfcb3d2d69a0f445a5f051b889bcb30a5fc7f2427fe4226d897e40c609cf9`

This documentation-only change intentionally triggers a second hosted run with unchanged code and fixture identity. It must observe an exact cache hit and matching bytes before cross-run reuse is accepted.
