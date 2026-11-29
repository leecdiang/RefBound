# RTX post-submission evidence

This package separates **how often the saved natural requests published different tokens** from **whether the difference persists with one executable and matched context configuration**. The same 16 preselected pairs appear in both studies. They are linked by anonymous `pair` keys and never added to the census denominator a second time.

Run from the repository root with Python 3.10 or later; only the standard library is required:

```sh
python3 reproduce/post_submission/rtx/reproduce_rtx.py --output reproduce/results/post_submission/rtx.json
python3 reproduce/post_submission/rtx/synthetic_pv.py
```

The first command reads the anonymous records, checks the mandatory field schema, recomputes effects and intervals, and compares its results with [EXPECTED.json](EXPECTED.json). The second executes synthetic finite-operand floating-point witnesses. Both reject Python optimization flags that would disable their checks. The package performs no model inference, network calls, or GPU work.

## Two publication questions and their denominators

| Study and analysis set | Pairs with a published fork | Requests with a published fork | 95% interval for pair fraction | 95% interval for request fraction |
| --- | ---: | ---: | --- | --- |
| Census, revised ordinary layer | 46 / 90 | 51 / 180 | 40.3458%–61.8013% | 22.2222%–34.4444% |
| Census, revised long/short layer | 18 / 28 | 21 / 56 | 44.0650%–81.3593% | 26.7411%–50.0000% |
| Matched executable/context, original panel | 10 / 16 | 12 / 32 | Descriptive mechanism panel | Descriptive mechanism panel |
| Matched panel, no known previous exposure | 9 / 14 | 10 / 28 | Subset of the original panel | Subset of the original panel |

The census preserves **all 166 pairs**, including 134 ordinary and 32 long/short pairs, every zero event, and all 48 historically exposed pairs. The revision of the primary analysis happened after execution had started and partial outcomes were visible. It was based on historical input identities; original pairing, run order, observations, and blind draws were retained. It is not a claim that the revised analysis set was frozen before any outcomes. Original-cohort sensitivities are 63/134 and 22/32 pairs; exposed strata are 17/44 and 4/4. The pooled 64/118 is descriptive only.

The ordinary layer contains two distinct first-turn Spec-Bench inputs. The long/short layer combines an English human OASST1 conversation with a separate first-turn Spec-Bench input. Both owners arrive together. Prefill rows and then greedy decoding are submitted in the frozen round-robin order; an owner releases its cache when it finishes. Each request makes at most 64 selections, including a possible end-of-generation event. A fork is a different actually published token or token-versus-termination event. Two end-of-generation identities at the same position count as the same terminal event. No natural text, original input ID, token identity, score hash, or raw score value is included here.

The census uses Qwen3-8B Q8_0, F16 K/V, a 3072-slot context, non-FlashAttention CUDA, and the RTX 5070 Ti Laptop GPU. It compares independent exclusive q1 with ordinary shared q1. The matched panel uses the **same BC executable, mathematics DLL, model, C3072, n_seq_max=2, q1, owner IDs, scheduler, and observation settings in both arms**. [The anonymous design bindings](matched_design.json) give the common executable fingerprint, the five mathematics module fingerprints (also equal to the census modules), identical context parameters, and all 64 main/rerun arm bindings. These are exported execution facts, not distributable native binaries. Each owner receives its own identically configured context in one arm; both write into one context in the other. It changes context topology under those tested conditions. It is a selected mechanism panel, not an additional population estimate.

[The census records](census_pairs.jsonl) retain each owner's exposure flag, prefill counters, final-prefill counters, common-history generation counters, first published position and kind, q4 sampling flags, and actual q4 counts. Score comparisons include the row that chooses the first differing publication and stop there. Rows after different generated histories are excluded. Final prefill is generation position 1; do not add its separate diagnostic count to the generation denominator. Internal-prefill argmax changes are separately queryable: 41 ordinary and 24 long/short revised requests changed an internal-prefill argmax without a published fork.

Pair intervals are two-sided exact Clopper–Pearson intervals. Request intervals resample whole pairs 20,000 times, separately within each layer, using Python's `random.Random(20261129)` in the preserved run order and inclusive percentile interpolation. The revised blind q4 samples contain **7+7 pairs**; original blind samples contain **8+8**. All **64 revised post-hoc fork pairs** are a separate q4 analysis. Both owners actually executed q4 and matched exclusive publication and complete common-history scores in every selected pair in those analyses. The revised blind and post-hoc samples overlap in **9 pairs** and must not be summed.

### Matched panel controls and event order

[Matched per-pair and per-owner records](matched_pairs.jsonl) recompute **10/16 pairs, 12/32 requests, six zero-fork pairs, and 20 zero-fork requests**. Of the two exposed pairs, one has no fork and the other has two affected requests. An early handoff associated “9” with the full panel; the original ledger yields 10, while 9 belongs to the 14-pair subset without known exposure.

Both own-arm reruns and both bridges to the old independent references pass **16/16 pairs each**. Owner-level publication identity and full-score equality flags are aggregated by the script, with event-stream equality checked separately for reruns. First published positions and fork identities match the earlier records in **16/16 pairs**; shared schedule/slot correspondence also passes 16/16.

[The derived event table](matched_first_fork_events.jsonl) contains all 12 affected requests. In **11/12**, the score row choosing the first different publication was computed before any cross-owner slot reuse. The sole exception is anonymous pair `p166`: peer release event **998**, first cross-owner reuse event **999 at slot 0**, score event **1027 at slot 28**, publication event **1028 at generated position 47**. Event indices and slot indices are different quantities.

`peer_release_event` is relative to the affected request; it need not cause the first reuse. For example, `p002` owner 1 itself ends at event 308, owner 0 reuses its slot at 309, and owner 0 then ends at 311. The table therefore also gives the new/previous reuse owner and the previous owner's release event. These data establish ordering. Context sharing also changes physical layout, masks, and potentially kernel dispatch; ordering alone does not select a unique causal mechanism.

## Lowering and latency

The historical RTX control is **ROW-CROP**, which batches outer projections and crops attention within one graph for each row. The whole-call **SIMPLE** semantics used by another backend are represented here by the distinct WHOLE bridge. Existing paper estimates remain associated with their original clocks and comparisons.

[All anonymous paired milliseconds](timing_pairs.jsonl) preserve input strata, blocks, visit order, geometries, arm order, and adverse comparisons. The timing configuration is Llama-3.1-8B-Instruct Q8_0 target, Llama-3.2-1B-Instruct Q8_0 draft, dense F16 KV, C1024, greedy generation capped at 128 tokens, and no FlashAttention, CUDA Graphs, PDL, or fusion.

| Comparison | Independent denominator | Clock | Reduction in geometric time, with 95% interval |
| --- | --- | --- | --- |
| RUN-LOCAL versus ROW-CROP, 3+1 fixed transaction | 12 inputs × 6 blocks = 72 pairs | Verifier entry through owned scores, decision, trim, commit and final synchronization | **12.0701% [10.0303%, 14.2836%]** |
| RUN-LOCAL versus ROW-CROP, initial requests | 32 inputs × 6 blocks = 192 pairs | Reset through final synchronization, with live draft | 2.4265% [0.5004%, 4.3013%] |
| Same comparison, supplemental requests | 104 new inputs, 13 cohorts × 2 blocks = 208 pairs | Same whole-request clock | 2.0181% [1.2753%, 2.7025%] |
| Same comparison, frozen weighted combination | **136 independent inputs, 400 paired observations** | Same whole-request clock | **2.1235% [1.3858%, 2.8284%]** |

The main fixed-transaction WHOLE bridge is slower than ROW-CROP: its reduction is **−63.2134% [−68.0049%, −58.6011%]**. Auxiliary geometries, all arm orders and all paired timings remain available. Fixed transactions use known proposals and exclude prefix reconstruction from the clock. Whole requests include actual drafting and shared prefill. The denominators and clocks are not interchangeable.

The initial and transaction panels use input-stratified, crossed input/block bootstrap with 10,000 draws. The supplement uses whole two-block cohorts. Its size and initial-panel weight were fixed from centered first-panel variance; the script independently regenerates the 13-cohort design and weight **0.257567915949188** before recomputing the combined result. All random seeds are in [timing_design.json](timing_design.json); anonymous input keys preserve the original lexical analysis order.

## Placement, dual references, and arithmetic witnesses

The placement matrix contains **14 layouts × 8 retained-operation masks**, plus LOCAL controls. Its main ten layouts reuse **four independent text roots**. Q, S and P mean retaining the old QK, softmax and PV operations; `000` retains none. Readers can compute inclusion-minimal passing masks from [the mask records](placement_masks.jsonl). Across two roots, history slot **382 needs no retained operation**, whereas **383 requires PV**. The comparison is against same-layout shared q1; independent exclusive q1 remains a separate reference. All 14 LOCAL controls pass the shared reference.

The synthetic CPU replay preserves half2 lane assignment and binary16 accumulation followed by binary32 reduction. At extents 768/1024, the 382 witness produces `3f801000`/`3f801000`; the 383 witness produces `3f800000`/`3f801000`. Long examples include a changed binary32 association tree without a half2 collision. They are author-created finite operands, not extracted model values. [Sixteen archived native synthetic observations](synthetic_native_observations.json) agree with their software results; this delivery checks those recorded facts without executing CUDA.

The negative cases are retained. On the ten-layout panel, the transported geometry rule is minimal 5 times and over-repairs 5; collision-only is minimal 7, over-repairs 2, and misses 1; component-only is minimal 9 and misses 1; the visible-tree rule is minimal 9 and over-repairs 1. The no-collision long case first differs at zero-based layer 11, in one PV element; the preceding eleven layers agree. [Anonymous stage facts](placement_deep_difference.json) record equal visible V/probability inputs and recovery when PV is retained. They are observed facts, not a public replay of the model tensors.

[Dual-reference owner records](dual_reference_owners.jsonl) keep target and background qualification separate. F16 K/V owner-gather q1 and q4 each pass **12/12 layouts and 11,322 complete score vectors** against exclusive q1, while physical-range q4 passes **12/12 only against shared q1**. Gather q1/q4 pass 0/12 against shared q1. In the F32 K/F16 V short panel, the target passes 3/8, background 0/8, and joint qualification 0/8. Eight short layouts are repeated geometry observations on four roots; the four extensions are two long and two logical-boundary layouts. Actual live-draft gather q4 passes three trajectories and 2,319 vectors against exclusive q1 and 0/3 against shared q1. The record describes correctness, not a latency or natural coverage estimate.

## Public verification and implementation scope

| Public route | What is actually repeated on CPU | What remains native/controlled access |
| --- | --- | --- |
| Census and matched panel | Denominators, stratification, intervals, q4/control counts, first-fork positions and event ordering from anonymous facts | Natural generation, original token comparisons, complete F32 score objects, model/state bytes and operator capture |
| Timing | Geometric effects, interval draws, extension design/weight, original zero and adverse cases | New native timings and numerical model qualification |
| Placement and dual references | Retained-mask minima, rule counts, owner/layout denominators and anonymous equality facts | Original CUDA operator dispatch, model-layer tensors, complete KV comparisons |
| Synthetic PV | Full software floating-point arithmetic from public generated operands | Re-executing native CUDA kernels; the historical synthetic observations are separately labeled |
| RUN-LOCAL source | Pinned affected-source identities and patch applicability | Windows CUDA compilation and new device qualification of that build |

[native_run_local](native_run_local/README.md) supplies a small RUN-LOCAL source patch, transaction driver, exact baseline and build recipe. The public baseline's worker uses CRLF; this recipe validates materialization first and normalizes line endings before applying the study patch. The three affected source files passed `git apply --check` in this delivery. No CUDA compiler or GPU qualification was run. The later owner-gather experimental paths are documented by anonymous records and the synthetic CPU witness; this package does not claim to deliver a fully qualified replacement implementation for them.

[DATA_SCHEMA.json](DATA_SCHEMA.json) lists every allowed nested field and explains anonymous keys, nulls and event units. [SOURCE_FINGERPRINTS.json](SOURCE_FINGERPRINTS.json) records fixed original revisions and content SHA-256 values without private paths or links. Code follows the repository's MIT scope; author-owned documentation, synthetic measurements and data arrangement follow its CC BY 4.0 scope. Dataset text, model weights and controlled-access payloads are not relicensed or included. See [the repository license](../../../LICENSE.md).
