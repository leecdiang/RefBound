# B570: boundary partition and whole-graph regrouping

This CPU package reconstructs the fixed-append timing study from field-allowlisted, anonymous records. It retains every measured slot and warmup, including neutral and adverse results. It also replays physical partition geometry with synthetic integer inputs. The original GPU numerical payloads are outside this package.

## Run

From the repository root:

```sh
python3 reproduce/post_submission/b570/recompute.py --output /tmp/refbound-b570.json
python3 reproduce/post_submission/b570/geometry_witness.py
```

Both commands use Python 3.10 or later and its standard library. The first recomputes all per-cell mean milliseconds, geometric paired arm ratios, the primary interaction and percentile intervals. Without `--output`, it prints the full JSON result and writes no files.

## Design, comparator and clock

The device class is Intel Arc B570, using Vulkan and SmolLM2-1.7B-Instruct Q8_0 with F16 K/V and context capacity 4096. Candidate physical micrographs have at most 32 query rows. Each geometry starts from its corresponding scalar-reference prefix. Two independent scalar q1 reference executions qualify each geometry before timing.

SIMPLE cuts an entire graph at each padded reference-extent boundary. LOCAL preserves the per-row attention extents inside a larger graph. WHOLE_REPACK is the strong control: after the first boundary cut, it repacks the remaining whole-graph work up to 32 rows per micrograph. These are different comparison arms.

The clock is `append_ms`, from phase binding through the final synchronization and ownership copy of the requested score vectors. Reset, prefill, state import and preparation are excluded. Heavy diagnostic captures are separate from clean timing. No draft-model forward runs in this known-append study; these measurements are neither real speculative-decoding latency nor user request latency.

The main panel has **16 geometries × 6 time blocks × 2 arms = 192 measured slots**, with 192 matched warmups. The strong panel has **2 geometries × 6 blocks × 3 arms = 36 measured slots**, with 36 matched warmups. All six blocks use **one fixed known tape**. The six blocks are repeated time observations, not six independently sampled requests.

## Primary q32 interaction

For each block and boundary, first form LOCAL/SIMPLE for the 1+31 split and for the 16+16 split. Divide the former ratio by the latter. Average these log interactions with equal weight for the two boundaries and then across the six paired blocks. The resulting geometric interaction is **0.6123 [0.6107, 0.6140]**.

The interval resamples the six complete paired blocks 20,000 times with Python `random.Random(324).choices`. Each draw is shared by both arms, both boundaries and both geometries. Percentiles use linear interpolation. This is a ratio of ratios; it is not the LOCAL/SIMPLE ratio of a single cell.

| Boundary | Planned split | SIMPLE mean ms | LOCAL mean ms | LOCAL/SIMPLE [95% CI] |
| ---: | --- | ---: | ---: | --- |
| 2048 | 1+31 | 159.121 | 98.632 | 0.6198 [0.6186, 0.6211] |
| 2048 | 16+16 | 90.996 | 96.219 | 1.0574 [1.0501, 1.0633] |
| 3072 | 1+31 | 185.396 | 123.096 | 0.6640 [0.6626, 0.6655] |
| 3072 | 16+16 | 113.510 | 117.839 | 1.0381 [1.0342, 1.0424] |

LOCAL is faster in both 1+31 cells and slower in both 16+16 cells under this fixed clock. The comparison therefore retains the reversal instead of reporting only the favorable geometry.

## All 16 main geometries

| Case | Boundary | q | Rows to boundary | SIMPLE mean ms | LOCAL mean ms | LOCAL/SIMPLE [95% CI] |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| G01 | 2048 | 32 | 1 | 159.121 | 98.632 | 0.6198 [0.6186, 0.6211] |
| G02 | 2048 | 32 | 16 | 90.996 | 96.219 | 1.0574 [1.0501, 1.0633] |
| G03 | 2048 | 32 | 31 | 151.560 | 96.677 | 0.6379 [0.6366, 0.6395] |
| G04 | 2048 | 32 | 32 | 90.925 | 90.154 | 0.9916 [0.9791, 1.0000] |
| G05 | 2048 | 4 | 1 | 26.827 | 20.329 | 0.7578 [0.7506, 0.7648] |
| G06 | 2048 | 4 | 2 | 28.205 | 20.069 | 0.7116 [0.7012, 0.7229] |
| G07 | 2048 | 4 | 3 | 26.396 | 19.736 | 0.7475 [0.7298, 0.7626] |
| G08 | 2048 | 4 | 4 | 17.143 | 17.058 | 0.9952 [0.9798, 1.0084] |
| G09 | 3072 | 32 | 1 | 185.396 | 123.096 | 0.6640 [0.6626, 0.6655] |
| G10 | 3072 | 32 | 16 | 113.510 | 117.839 | 1.0381 [1.0342, 1.0424] |
| G11 | 3072 | 32 | 31 | 175.849 | 117.950 | 0.6707 [0.6658, 0.6740] |
| G12 | 3072 | 32 | 32 | 111.585 | 111.248 | 0.9970 [0.9948, 0.9988] |
| G13 | 3072 | 4 | 1 | 29.601 | 23.428 | 0.7913 [0.7782, 0.8085] |
| G14 | 3072 | 4 | 2 | 31.204 | 22.640 | 0.7253 [0.7122, 0.7386] |
| G15 | 3072 | 4 | 3 | 29.382 | 22.785 | 0.7754 [0.7553, 0.7935] |
| G16 | 3072 | 4 | 4 | 19.626 | 19.715 | 1.0045 [0.9989, 1.0103] |

Rows to boundary equal to q denotes the noncrossing case. Actual physical widths, heads and extents are separately retained in [qualifications.json](qualifications.json).

## Strong 64/65-row control

| Query rows | SIMPLE physical widths | WHOLE_REPACK physical widths | LOCAL physical widths | LOCAL/WHOLE_REPACK [95% CI] |
| ---: | --- | --- | --- | --- |
| 64 | 1+31+32 | 1+32+31 | 32+32 | 0.7708 [0.7681, 0.7728] |
| 65 | 1+31+32+1 | 1+32+32 | 32+32+1 | 1.0216 [1.0167, 1.0273] |

For 64 rows, LOCAL is about 22.92% shorter than WHOLE_REPACK. For 65 rows, LOCAL is about 2.16% longer. The repacking control removes the trailing singleton graph at 65 rows; its benefit cannot be inferred from the 64-row case. Per-arm milliseconds and all three contrasts remain available from the script.

## Qualification and diagnostic scope

[qualifications.json](qualifications.json) contains 38 candidate-arm × geometry records across the 18 geometries. Formal q4 qualification observes all four requested full-vocabulary score rows. Formal q32, q64 and q65 qualification observes the final requested score row. Each case separately checks full active K/V at the initial state, final state and own successor, plus the successor score vector, against the scalar reference. The public Boolean fields are derived from the retained object-identity comparisons; the raw numerical objects are not distributed here.

[boundary_diagnostics.json](boundary_diagnostics.json) separately records 24 candidate score-vector comparisons: six q32 crossing cells × two arms × two rows selected around the boundary. These are extra diagnostic launches. They do not extend every formal q32 run to an all-row score comparison.

[api_diagnostics.json](api_diagnostics.json) records 14 diagnostic arm-geometries. At both boundaries, SIMPLE has 862 dispatch calls and 228 queue submissions for 1+31, versus 908 dispatch calls and 116 submissions for 16+16. The opposite changes in dispatch count and submission count do not identify a per-call contribution to elapsed milliseconds. Mask transfer bytes and per-operator GPU time are not measured by this public table.

## What can be reproduced

| Level | Public inputs and executable check | Limit |
| --- | --- | --- |
| Statistical recomputation | [main_timings.csv](main_timings.csv), [strong_timings.csv](strong_timings.csv), [recompute.py](recompute.py) | Repeated blocks from one fixed tape; no natural-request population estimate. |
| Synthetic geometry replay | [geometry_witness.py](geometry_witness.py), [design.json](design.json), recorded physical widths | Checks 38/38 partition geometries; does not execute model floating-point arithmetic or a Vulkan kernel. |
| Coverage and assertion audit | Qualification, boundary and API derivative records | Checks schema, counts, comparator identity and internally consistent retained assertions. |
| Original numerical replay | Requires the original executable/backend, model, allowed tape and retained active-state/score objects | Not runnable from this public package. The original CPU object verification is a source-side result, not a new public rehash. |

The exact source snapshot and each extraction input are bound by [SOURCE_FINGERPRINTS.json](SOURCE_FINGERPRINTS.json). Those opaque fingerprints do not grant access to or reconstruct excluded material. The original B570 backend deployment is not packaged as a ready-to-run GPU build here; the executable CPU witness is the minimum portable geometry implementation, and its narrower scope is explicit.

[DATA_SCHEMA.json](DATA_SCHEMA.json) records the field allowlist, anonymous-key construction, ordering, null policy and excluded fields. The original-to-public identifier map is not published. No natural text, vocabulary IDs, logits, model weights, tape contents, host identifiers, addresses, absolute paths or private links are included.

## Licensing

Original software follows the repository MIT grant. Author-owned documentation and the released measurement arrangement follow CC BY 4.0 under the repository licensing terms. No model, benchmark text, SDK library or third-party source is added by this component.
