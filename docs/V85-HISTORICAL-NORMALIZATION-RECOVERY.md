# V85 historical normalization recovery — verification candidate

Date: 2026-12-19. Engineering provenance check only; no scientific START.

The earlier hosted locator control reproduced source labels and offsets for all
165 selected records, with 125 matching frozen IDs under unmodified compact
ASCII-escaped JSON. Neither that count nor source label agreement proves the
historical transform. See the immutable aggregate
[receipt](../reports/assistant-results/history/V85-HOSTED-LOCATOR-CHECK-001.json).

Recovered from historical conversation excerpts on 2026-09-05 (14:49, 15:07,
and 16:04 UTC) describing v0.1/v0.2 and `PHASE03-EXTERNAL-POOL-V04-BUILD-001`:
`str(text).translate(DASH_MAP)` for U+2010 through U+2015 and U+2212 to ASCII
hyphen, compact sorted JSON with `ensure_ascii=False`, UTF-8 bytes and SHA-256.
Messages retain role and content, strict user/assistant alternation and no
content trimming. No arbitrary search across transformations or manual
replacement of mismatched records. Historical original script bytes were not
archived in the reviewed Git commits; this is a reconstruction from retrieved
historical implementation excerpts, to be verified against all frozen hashes.

Re-use the previously approved 165 private locator coordinates and four
public TRAIN shard pins only. A second temporary encrypted secret is removed
after the run; no coordinate, text, individual ID/hash or token array is
published. No TEST/BLIND, local corpus transfer, training, or model execution.
Verify reproduction of the previous aggregate (125 raw ASCII matches, 140
decoded row groups, 165 labels/bounds); compare unmodified UTF-8 and the exact
recovered recipe as separate aggregate metrics. Require 165/165 exact SHA
matches for the selected-record provenance gate. Any mismatch stops the
procedure; no adaptive normalization.

The full frozen TRAIN/VALIDATION data preparation and boundary-mask study
still requires scientific protocol review and START-DEV-FLOW authorization.
