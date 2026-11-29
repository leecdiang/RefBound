# A5000: post-submission evidence and CPU reconstruction

This package reconstructs four A5000 studies from anonymized observations. It
contains every released timing visit, passing and failing qualification cells,
the sealed rule predictions, and synthetic arithmetic witnesses. It needs no
model, benchmark text, private repository, or GPU.

From the repository root:

```sh
python3 reproduce/post_submission/a5000/recompute.py --output /tmp/refbound-a5000.json
python3 reproduce/post_submission/a5000/synthetic_replay.py
```

Use Python 3.10+ and NumPy; the reconstruction was checked with Python 3.12 and
NumPy 2.3.5. Run without `-O` or `-OO`: the assertions are evidence checks and
must remain enabled. The first command writes only the requested result file;
without `--output` it prints JSON. Relative input paths are resolved beside the
script. [DATA_SCHEMA.json](DATA_SCHEMA.json) specifies each table's exact fields,
record count, ID ordering, units, and missing-value convention.

## What the CPU run verifies

| Study | Independent unit and observations | Comparison and clock | Public verification level |
| --- | --- | --- | --- |
| Projection ablation | 12 independent inputs; 576 measured transactions and 576 explicit warmups | SIMPLE, LOCAL, projection-only split control F, and qualified maximum-extent U_full; verifier entry through commit, trim, and final synchronization | Recompute paired timings and intervals from integer nanoseconds |
| Earlier stage matrices | Two input roots per configuration, each at six positions; eight masks and two controls per window | Each configuration's own independent q1; complete score/state/own-successor qualification | Recompute denominators, passing masks, and minimal masks from anonymized comparison facts |
| Shared and independent KV | 15 fixed layouts; separate live-draft, six-pair formal, 40-pair confirmation, and equal-budget pressure panels | Two requests arrive together and alternate; reset through final target/draft synchronization for the whole pair | Recompute numerical comparison denominators, whole-pair timing contrasts, and crossed intervals |
| F32 V arithmetic holdout | Eight controlled roots, eight masks each; four dual-owner roots | Independent q1 within the same physical layout, with exclusive q1 separately checked for dual-owner roots | Recompute all mask/rule counts; replay synthetic operator arithmetic |

The qualification CSVs contain facts derived from full numerical comparisons.
Their public CPU reconstruction does **not** repeat comparisons of the original
model vectors or KV bytes. The synthetic replay actually executes arithmetic
on the included synthetic bit patterns. Those two verification levels are
reported separately by the script.

## F16 K / F32 V: local prediction and end-to-end minimal repair

The held-out configuration is Qwen3-8B Q8_0 on A5000/sm86, C3072, F16 K, F32 V,
non-FlashAttention, with four-row fixed proposals. These are controlled
real-model forwards; they do not estimate a natural failure rate or a speedup.
The eight cases retain frozen order as `fv-r001` through `fv-r008`.

The mask bits retain QK (`1`), softmax (`2`), and PV (`4`). The run computes
minimal passing masks from all eight measured masks, rather than trusting an
exported minimum label. All eight same-layout LOCAL controls pass.

| Rule | End-to-end exact minimum | Over-repaired roots | Missed keep / false-release arms |
| --- | ---: | ---: | ---: |
| Typed F32 fused-expression rule | 5/8 | 3 | 0 / 0 |
| Earlier F16 slot rule | 6/8 | 2 | 0 / 0 |
| Length table | 3/8 | 5 | 0 / 0 |
| Block-size table | 3/8 | 5 | 0 / 0 |

Across the complete matrix, **50/64 masks pass**. The typed F32 rule predicts
the first differing stage in layer zero in **8/8 roots**. This local-stage
result has a different target from the **5/8** end-to-end minimal-mask result.
The `predicted_first_stage` column is populated only for the F32 rule. The
observed label follows the saved adjudication: first query row with a difference,
then QK, softmax, and PV within that row.

For three dual-owner roots, PV differs in the first query row in all 36 layers,
but the output of the output projection, W_O, is already identical. The
released table retains counts for every root × layer × row: respectively
35,403, 36,316, and 37,450 differing PV components, with zero differing W_O or
layer-output components. Capture covers the input and output of W_O; its
internal quantization and dot product were not measured separately. The result
does not establish that a local difference always survives downstream.

The four dual-owner roots also have a separate exclusive-reference comparison:
ordinary shared q1 matches exclusive q1 in **0/4**, while direct owner gathering
matches in **4/4**. Same-layout mask qualification cannot be used as evidence
of equality to a different physical-layout reference.

### Synthetic arithmetic, with actual CPU execution

`synthetic_witnesses.json` contains only purpose-built floating-point operands,
encoded as IEEE-754 F32 words. Slot numbers are physical KV locations, **not**
vocabulary token IDs. The replay models the tested float2 lane assignment,
per-thread accumulator, 32-lane XOR reduction, and second warp reduction. The
F32 FMA path aligns exact integer significands before a single ties-to-even
rounding; the alternative path rounds the product first.

| Witness | F16, extents 768 / 1024 | F32 fused, extents 768 / 1024 |
| --- | --- | --- |
| Two terms in slots 382, 767 | `3f801000 / 3f801000` | `3f801000 / 3f801000` |
| Same values in slots 383, 767 | `3f800000 / 3f801000` | `3f801000 / 3f801000` |
| FMA rounding witness, slots 382, 767 | `00000000 / 00000000` | `33400000 / 33800000` |
| Four-term association witness | `00000000 / 33800000` | `00000000 / 33800000` |

The product-first F32 alternative gives `33800000 / 33800000` on the FMA
witness. Moving one term in the four-term witness from slot 384 to slot 130
changes the result even while extent 768 and block size 192 stay fixed.
Both masked values +1 and -7 are checked. The replay matches **30 expected CPU
words and 62 saved native synthetic observations**, including the one-sample
and four-sample probes. These finite normal/zero witnesses do not claim a
general CUDA emulator for NaNs, subnormals, or unobserved dispatch paths.

## Earlier stage matrices and joined QK/softmax

The earlier configurations use each model's own independent q1:

| Configuration | Low boundary 512 → 768 | High boundary 768 → 1024 | Equal extent | Passing masks |
| --- | --- | --- | --- | ---: |
| Qwen3-32B Q4_K_M, F16 K / F16 V | QK + PV | PV | Empty set | 56/96 |
| Qwen3-8B Q8_0, F32 K / F16 V | PV | PV | Empty set | 64/96 |

Each row covers two independent roots × six positions. Adding LOCAL and
U_extent controls gives 120 cells per configuration; the F32 K configuration
passes 80/120. Its frozen stage rule identifies the minimal mask in 12/12
windows, while the earlier length table does so in 8/12. These are window
counts nested in two roots, not 12 independent input draws.

The joined-stage panel merges QK and softmax while retaining grouped PV.
There are eight qualified root/position combinations, six balanced order
blocks, and 144 measured transactions. Relative to LOCAL, P_join saves
**0.471% [0.155%, 0.831%]**; the low-boundary interval is
**[−0.083%, 1.008%]** and the high-boundary interval is
**[−0.019%, 0.941%]**. The source protocol stratifies its two roots into one
root per input family; the script retains that draw order and RNG consumption.
This fixed-transaction result does not estimate a natural whole-request gain.

## Projection ablation and natural opportunity

The ablation uses Qwen3-32B Q4_K_M with F16 KV and C1024. The fixed proposals
and independent q1 checkpoints are restored outside the clock. Weights are
resident; measured transactions disable GGML graph reuse and CUDA graphs.
F keeps the same attention grouping and commit path but splits the quantized
projection dispatch. U_full has separately passed numerical qualification.

| Candidate / baseline | Transaction time reduction | 95% crossed interval |
| --- | ---: | ---: |
| LOCAL / SIMPLE, 3+1 | 23.64% | [23.24%, 24.04%] |
| LOCAL / F, 3+1 | 21.04% | [20.66%, 21.39%] |
| LOCAL / SIMPLE, 2+2 | 17.26% | [16.26%, 18.12%] |
| LOCAL / SIMPLE, 1+3 | 22.07% | [21.64%, 22.49%] |
| LOCAL / SIMPLE, noncrossing | −0.12% | [−0.60%, 0.42%] |
| U_full / LOCAL, 3+1 | −4.47% | [−4.91%, −4.04%] |

The primary same-pair millisecond decomposition is SIMPLE−LOCAL = 22.528 ms,
SIMPLE−F = 3.146 ms, and F−LOCAL = 19.381 ms. Twelve independent inputs (six
code and six mathematics, with the strata retained) and whole timing blocks
are crossed in 10,000 bootstrap draws, seed 32220261124.
The auxiliary geometries use blocks 1, 3, and 5; the primary and U_full panels
use all six. Warmup records remain available and are excluded from estimates.

The separate natural census comprises 11 requests, 445 verifier cycles, and
four physically fragmented projection cycles. The affected verifier time is
**0.315656% [0.076759%, 0.610685%]** of 118.077700288 seconds of observed SIMPLE
resident request time; including commit gives **0.327343%**. This is an
optimistic opportunity bound that assumes affected verifier cost could be
eliminated. It is not a measured full-request speedup. All eleven requests,
including zero-opportunity requests, are retained.

## Owner gathering: two references, failures, and full-request cost

The owner-gather configuration uses Qwen3-8B Q8_0, F16 K/V, C3072,
non-FlashAttention, CUDA graphs off, and reusable GGML host graphs. Independent
q1 contexts each own one request; shared q1 interleaves the owners into one
physical pool. The 15 layouts are not a natural incidence sample.

| Implementation | Compared layouts | Matches exclusive q1 | Matches shared q1 |
| --- | ---: | ---: | ---: |
| Ordinary shared q1 | 15 | 0/15 | 15/15 |
| Fixed physical-view q4 | 15 | 0/15 | 15/15 |
| Private q1 / q4 | 15 each | 15/15 each | 0/15 each |
| Original uncorrected gather q1 / q4 port | 4 each, of 15 frozen | 0/4 each | 0/4 each |
| Corrected gather q1 / q4 | 15 each | 15/15 each | 0/15 each |
| Direct native-V gathering q4 | 15 | 15/15 | 0/15 |

Each complete passing layout arm covers **13,641 full score rows** in total,
plus state, decisions, and own successors. The failed initial port used an
inappropriate dense transpose for the native V destination stride. Correcting
that destination path restored qualification; missing runs in the failed port
remain missing. The three live-draft roots separately check accepted/rejected
proposals and reuse after trimming against exclusive q1. They are retained as
a separate qualification table.

The natural timing panels use real Qwen3-0.6B Q8_0 draft generation and common
qualified q4. The clock starts at request reset and ends after both requests'
final target/draft synchronization. Prefill, real verification, tail steps,
and completion are inside that clock. Profiling and numerical exports are off.
The private arm reserves two C3072 target contexts (**864 MiB**); the two
shared arms reserve **432 MiB**. Each arm has **672 MiB** of draft KV.

| Confirmation comparison | Whole-pair time change | 95% crossed interval |
| --- | ---: | ---: |
| Corrected original gather / private | +47.95% | [+41.43%, +54.88%] |
| Direct gather / private | **+42.46%** | **[+35.91%, +49.39%]** |
| Direct gather / corrected original gather | **−3.79%** | **[−4.18%, −3.34%]** |

Positive values mean longer time. The confirmation has **40 independent pairs
(80 requests) × four blocks**, 160 pair/block cells per contrast, and 2,560
timing observations across four comparisons, including A/A. Each cell first
combines two adjacent, reverse-order pairings from ABBA or BAAB. The crossed
bootstrap draws pairs and complete blocks independently with replacement,
10,000 times, Python RNG seed 341; the sorted 249th and 9749th zero-based draws
form the interval. The original six-pair panel is reported separately, as are
the two-pair pilot and three equal-budget pressure cases. The confirmation
sample was added after the original six-pair panel exceeded the frozen
precision half-width; it is not silently pooled with that panel.

### Equal target-KV budget

The three pressure cases share a **432 MiB target-KV budget**, equivalent to
3,072 slots. Shared implementations retain one zero sentinel, giving 3,071
usable slots. All three implementations finish both requests in every case.
The [case geometry table](service_case_geometry.csv) links anonymous pair IDs
to balanced, asymmetric, or fragmented geometry, prompt lengths, and the
fixed-private allocation bounds. Its fixed-private columns do not describe
the elastic allocator's initial partition. Missing confirmation allocation
fields are not inferred; actual reservations are in the timing table.
The balanced and asymmetric cases admit both requests immediately. In the
fragmented case, fixed private allocation queues the second request; its
observed peak is 252 MiB under the same budget cap. Shared allocation admits
both immediately. Across the three fixed pressure cases, direct gathering is
**7.11% slower** than fixed private and **8.83% faster** than original gathering.
These cases do not establish a population capacity or throughput improvement.

The separate one-pair elastic-private control also admits both requests
immediately within 432 MiB and completes both. Direct shared gathering is
**6.8985% slower** than elastic private, with four block estimates from
6.4530% to 7.3959%. Its single independent pressure pair does not support a
cross-pair confidence interval. Per-request relative admission, first-output,
completion, and waiting times are released, so queueing and migration remain
visible instead of being reduced to a final completed count.

## Source patch and exact boundary

[projection_ablation.patch](projection_ablation.patch) is the saved mechanism
worker change against public commit
[`de2192a57149150f4fea6811db2c3e8781563e2c`](https://github.com/leecdiang/RefBound/tree/de2192a57149150f4fea6811db2c3e8781563e2c).
Its SHA-256 is
`b575fe4a8bf8fa2f5876e12c3fbc5a3897fdb72a2595016c88b87566d86f0618`.
It adds the projection split intervention, maximum-extent intervention, and
transaction frontend. The original runtime files and paper are unchanged.

To inspect applicability from a clean checkout at that public baseline:

```sh
git apply --check /path/to/projection_ablation.patch
```

The check passes on that baseline. Apply it in an isolated checkout for source
work, then follow the existing [LOCAL build instructions](../../../runtime/local/README.md).
No new CUDA build or model run of this patched public checkout is claimed here.
The saved historical mechanism worker's fingerprint is
`3dbf3b24ab89cc4e20a1af25c1b8e5e2f8480c0db85198fa0ce573cb3870d85d`;
a new build has a distinct identity and must be qualified again. The later
owner-gather and F32 V host integrations remain original-machine replay
paths, while their released comparisons and synthetic witnesses are CPU
reconstructible here.

## Provenance, privacy, and licenses

[source_fingerprints.json](source_fingerprints.json) binds each source ID to
its fixed source commit, exact bytes, SHA-256, and Git blob identity. These are
provenance fingerprints, not download dependencies. Exported CSV rows identify
their source. The per-request timing table joins the source-bearing visit
table by panel, pair, block, contrast, visit, and arm. Anonymous IDs preserve
source-key sort order needed by the frozen bootstrap, without exposing the
mapping.

No original prompts, source input IDs, token sequences, model logits, model
weights, host identity, device UUID, absolute original paths, private links,
or original receipts are distributed. Full numerical model replay, real kernel
dispatch confirmation, and new performance measurements require the original
authorized inputs/builds and hardware. Content fingerprints alone do not
provide those operands or make that numerical replay public.

Original scripts and author-owned implementation changes are MIT licensed;
author-owned released measurements and documentation are CC BY 4.0, with
attribution to Chengzhan Li and RefBound. The patch's llama.cpp/ggml context
retains the upstream MIT license and existing notices. See the
[repository license](../../../LICENSE.md),
[runtime license scope](../../../runtime/LICENSE_SCOPE.md),
[third-party notices](../../../runtime/THIRD_PARTY.md), and
[upstream backend license](../../../runtime/backend/LICENSE).
This package grants no rights over separately acquired models or benchmark
inputs.
