# Post-submission experiments: public CPU reconstruction

This component reconstructs the later A5000, RTX and B570 studies from anonymous
per-pair, per-request, per-mask and per-block records. All required reconstruction
inputs are included here. No model, accelerator, private repository, original
prompt or retained numerical capture is needed for these CPU commands.

[Repository home](../../README.md) · [Frozen-paper statistics](../README.md) ·
[Evidence map](../../docs/EVIDENCE_MAP.md)

## Run from a clean checkout

Install the existing statistics dependency, then run from the repository root:

```sh
python3 -m pip install -r reproduce/requirements.txt
python3 reproduce/scripts/reproduce.py
python3 reproduce/post_submission/reproduce.py
python3 verify.py
python3 reproduce/post_submission/check_public.py
```

Python 3.12.14 and NumPy 2.3.5 were used for this delivery. No additional Python
dependency is needed. Install NumPy before working offline. Run without `-O`,
`-OO` or `PYTHONOPTIMIZE`; the reconstruction entry points reject optimized Python.

The original command writes `reproduce/results/recomputed.json`. The new command
writes `a5000.json`, `rtx.json`, `b570.json` and `summary.json` under
`reproduce/results/post_submission/`. These generated files are ignored by Git.
An optional `--output-dir` selects another directory outside this component.
The runner checks every component file's size and SHA-256 before executing the
three platform scripts. Individual commands are in their guides:

- [A5000: ablation, rules, dual references and service clocks](a5000/README.md)
- [RTX: timing, slot placement, publication census and matched contexts](rtx/README.md)
- [B570: physical cuts, boundary interaction and whole-graph controls](b570/README.md)

The [validation record](VALIDATION.json) lists the checks actually run on a clean
CPU checkout. `check_public.py` checks full top-level and component manifest
coverage, local document targets and anchors, and a supplementary boundary scan.
Its scan accompanies the field-by-field export review; string matching alone is
not the basis for data minimization.

## Keep the two RTX questions separate

### Publication census: what did requests actually receive?

The recorded cohort contains **166 pairs / 332 requests**: 134 ordinary pairs and
32 long/short pairs. The primary analysis was amended after execution had begun
and some results were visible, using historical input IDs to exclude known prior
exposure. The amendment retained the original pairing, execution order and run
data. It is a documented post-start provenance correction.

| Cohort | Ordinary pairs with a publication fork | Ordinary requests with a publication fork | Long/short pairs with a publication fork | Long/short requests with a publication fork |
| --- | ---: | ---: | ---: | ---: |
| Revised, no known prior exposure | 46/90 | 51/180 | 18/28 | 21/56 |
| Original full cohort | 63/134 | 70/268 | 22/32 | 27/64 |
| Previously exposed subset | 17/44 | 19/88 | 4/4 | 6/8 |

The primary strata retain separate denominators and intervals. Combining their
counts gives 64/118 pairs as a descriptive total only. Pair proportions use exact
binomial intervals; request proportions resample whole pairs, preserving the two
owners' dependence. The script retains the original frozen order, draw count and
seeds. The RTX guide gives the resulting intervals and their exact definitions.

The public records distinguish a changed **actually published** token/EOG decision
from an argmax difference confined to prefill. They retain same-prefix comparison
counts and their stopping point. The two natural-text sources, simultaneous
arrival, alternating scheduling and greedy cap of 64 selections are documented in
the platform guide; text and vocabulary IDs are excluded.

The original blind q4 selection has 8+8 pairs. Its revised unexposed subset has
7+7; the post-hoc fork-selected subset has 64. Both owners' actual q4 counts,
publication comparison and full-score comparison statuses are retained. Blind and
post-hoc selections overlap and are reported separately.

### Matched-build panel: does sharing the context still reproduce the fork?

The companion panel uses the **same executable and numerical DLL**, RTX 5070 Ti
Laptop class, C3072, `n_seq_max=2` and q1 in both arms. The control gives each
request its own identically configured context; the treatment interleaves both
requests in one context. Owner identities, scheduling and observation settings
are held fixed.

| Outcome | Reconstructed count |
| --- | ---: |
| Original selected pairs with any publication fork | **10/16** |
| Requests with a publication fork | **12/32** |
| Pairs with no publication fork | **6/16** |
| Requests with no publication fork | **20/32** |
| Selected pairs with no known prior exposure and a fork | **9/14** |
| Separate-context rerun agreement | **16/16 pairs** |
| Shared-context rerun agreement | **16/16 pairs** |
| Separate-context bridge to its earlier reference | **16/16 pairs** |
| Shared-context bridge to its earlier reference | **16/16 pairs** |
| First publication positions agree with earlier results | **16/16 pairs** |

The two previously exposed pairs contribute one zero-fork pair and one pair in
which both requests fork. An early task description incorrectly assigned 9 to
the full panel; 9 belongs to the 14-pair unexposed subset. The full original
ledger gives 10/16. Stable anonymous pair/owner keys join this panel to the census.
These 16 pairs add **no independent observations** to the census.

For **11/12** forked requests, the score row that produced the first differing
publication was computed before
the shared arm's first cross-owner slot reuse. The exception has this ordering:

| Event index | Recorded event | Physical slot / publication position |
| ---: | --- | --- |
| 998 | Other owner released | owner 1 |
| 999 | First cross-owner reuse | slot 0 |
| 1027 | Write and computation of the score row that produced the first differing publication | slot 28 |
| 1028 | First differing publication | selection position 47 |

An event index, physical slot and publication position are different quantities.
These observations establish temporal order under the measured conditions.
Sharing also changes physical placement, masks and potentially kernel dispatch;
the timing relation alone does not isolate one of those mechanisms.

## A5000: distinguish prediction, qualification and latency

The F16 K/F32 V controlled panel contains eight real-model roots and all eight
retained-operation masks per root. It is a fixed-proposal forward study, with no
natural-request incidence or speed estimate.

| Question | Public reconstruction |
| --- | --- |
| How many root × mask outcomes pass? | **50/64** |
| Does the F32 rule predict the layer-zero first difference? | **8/8** |
| Does each rule predict the exact end-to-end minimal retained set? | F32 rule **5/8**; old F16 rule **6/8**; length table **3/8**; block table **3/8** |
| Does any rule admit a failing end-to-end candidate in this panel? | **0/8 for each rule** |
| How many dual-owner gathering cases match independent exclusive q1? | **4/4** |

Three roots differ at PV but become bitwise identical again at the output of
the output projection, W_O. The retained observations cover that operation's
input and output; they do not separate its internal quantization and dot product.
First-layer prediction success therefore does not imply exact end-to-end
minimal-repair success.

The earlier A5000 panels separately retain projection ablation, stage rules,
joined-projection timing, the failed owner-gathering port and its repaired
reference comparison. The 40-pair, four-block service confirmation reconstructs:

| Candidate / comparator | Complete-pair time change, 95% interval |
| --- | ---: |
| Direct gathering in shared storage / separate private contexts | **+42.46% [35.91%, 49.39%]** |
| Direct gathering / original collection implementation | **−3.79% [−4.18%, −3.34%]** |

Here a positive change means **more elapsed time**. These comparisons use
different controls and must not be treated as one speedup. The ordinary-capacity
panel reserves 864 MiB for the separate-context arm and 432 MiB for the shared
arms. A separate pressure panel fixes the target-KV budget at 432 MiB. Pair
completion, admission, first-token and individual-request completion clocks
remain explicitly distinguished in the exported records and platform guide.

## B570: retain the sign reversal and the control

Six complete time blocks share one fixed tape. The primary q32 interaction is
the ratio of LOCAL/SIMPLE at a 1+31 cut to LOCAL/SIMPLE at a 16+16 cut, formed
within the same block and boundary and then averaged on the log scale with equal
boundary weight. It reconstructs **0.612300 [0.610721, 0.613997]**.

This interaction is a ratio of ratios. LOCAL/SIMPLE is below one for both 1+31
cells and above one for both 16+16 cells. The [B570 guide](b570/README.md) lists
all 16 main geometries, both arms' raw mean milliseconds and each cell's ratio.

The stronger whole-graph repacking comparator changes the conclusion between
64 and 65 rows: LOCAL/WHOLE_REPACK is **0.770799 [0.768087, 0.772756]** at 64 rows
and **1.021598 [1.016737, 1.027307]** at 65 rows. Formal q4 qualification checks
all four requested score rows; formal q32 checks the last requested row. Full
active K/V and each arm's successor are separate checks. Twenty-four additional
boundary vectors are diagnostic evidence and do not turn formal q32 qualification
into an all-row score check. The append clock excludes a live draft and is not user-request
latency.

## What the public checks establish

| Reproduction level | Included public material | What remains outside this CPU delivery |
| --- | --- | --- |
| Statistics and counts | Anonymous raw timing cells, masks, pair/owner outcomes, frozen rules and sampling order | Regenerating those observations from the original model/input execution |
| Synthetic arithmetic | Explicit synthetic floating-point bit patterns and CPU implementations for A5000 and RTX | Executing the original CUDA kernel, compiler/toolchain and device dispatch |
| Synthetic geometry | B570 integer partition replay and the recorded physical widths/heads/extents | Vulkan arithmetic or complete model execution |
| Recorded numerical qualification | Sanitized equality flags, difference counts, first-stage labels and coverage | Rehashing withheld full-vocabulary/active-KV objects or repeating the original numerical replay |
| Implementation inspection | Minimal A5000 projection-ablation and RTX RUN-LOCAL patches, exact bases and build instructions | New CUDA builds and new device qualification of those builds; later owner-gather and B570 deployments are not packaged as portable GPU frontends |

Timing interval reconstruction does not independently prove a retained numerical
equality flag. The latter is an anonymous fact derived from source-side object
comparisons. Public synthetic witnesses illustrate a specified arithmetic or
geometry mechanism without exposing model activations.

## Data, licensing and version identity

Each platform has a `DATA_SCHEMA.json` and source-content fingerprint map.
Records were generated by explicit field selection: stable anonymous IDs,
geometry, owner, phase, mask, reference, order, elapsed time, counts, positions and
derived Boolean comparisons. No original-to-anonymous mapping is distributed.
The CPU runner needs no source-content URL or external data download.

Natural text, input or emitted vocabulary IDs, reversible token streams, raw
logits, model weights, retained tapes, original receipts, host identities and
private links remain outside this distribution. New distributed files are plain
UTF-8 code, patches, documentation or structured derivatives; there are no new
archives with hidden members. The [component manifest](MANIFEST.json) binds the
new inputs and code; the [release manifest](../../RELEASE_MANIFEST.json) binds the
whole checkout and is itself bound by the Git commit.

Software follows the repository's MIT grant; author-owned documentation and
released measurements follow CC BY 4.0. Source patches retain the upstream
license scope and notices described in the platform guides and the
[license guide](../../LICENSE.md). No benchmark text, model weights or SDK binary
is added.

The original paper and reconstruction are preserved at public baseline
[`de2192a57149150f4fea6811db2c3e8781563e2c`](https://github.com/leecdiang/RefBound/tree/de2192a57149150f4fea6811db2c3e8781563e2c):
33 pages, eight figures and 27 tables, built with `python3 paper/build.py` and its
documented external output directory. The original statistical input files,
expectations, source map and script retain their byte identities. This component
adds later evidence without rewriting that snapshot. `CITATION.cff` remains
unchanged because this Draft does not declare a new release version.
