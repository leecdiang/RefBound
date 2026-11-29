# Evidence-to-output map

Follow a result from the bundled manuscript to its released inputs and reconstructed values. This map uses semantic LaTeX labels and source filenames, which remain useful when typesetting changes page or figure numbers.

[Artifact guide](README.md) · [Statistics](../reproduce/README.md) · [Figures and paper](../paper/README.md)

## Version boundary

The manuscript map below belongs to the frozen public artifact at
[`de2192a57149150f4fea6811db2c3e8781563e2c`](https://github.com/leecdiang/RefBound/tree/de2192a57149150f4fea6811db2c3e8781563e2c).
Its paper source, 33-page reconstruction, eight figures, 27 tables, original
measurements and statistical expectations remain unchanged. Later experiments
have the separate entry point and sampling units listed next.

## Post-submission experiments

Run `python3 reproduce/post_submission/reproduce.py`. Inputs below are relative
to `reproduce/post_submission/`; each platform guide defines its arm names,
reference, clock, estimator and field schema. Output goes to
`reproduce/results/post_submission/`. Content fingerprints identify source
objects without making a private download part of the public workflow.

| Question / panel | Public per-unit inputs | CPU reconstruction | Scope |
| --- | --- | --- | --- |
| A5000 projection ablation and natural opportunity | [A5000 package](../reproduce/post_submission/a5000/README.md), ablation clocks and opportunity counts | Projection contrasts, warmup exclusion and opportunity denominators | Fixed transactions and a separate natural opportunity panel; these clocks are not complete-request speed estimates |
| A5000 earlier stage rules and joined projection | Same package, `stage_masks.csv` and `joined_timings.csv` | Retained-mask qualification matrix and paired transaction timing | Recorded real-model qualification; CPU recount and saved timing reconstruction |
| A5000 F32 V holdout | Same package, `f32v_masks.csv`, frozen predictions, layer-zero and propagation records | 64 mask outcomes, first-layer labels, exact minimal-set predictions, false admissions, dual-owner reference agreement | Eight controlled roots with fixed proposals; synthetic arithmetic has a separate executable replay |
| A5000 owner gathering, confirmation and pressure | Same package, layout/service qualification and full service clocks | Failed port and repaired layout denominators; 40-pair × 4-block confirmation; equal-budget pressure | Natural capacity is 864 versus 432 MiB; equal-budget pressure is 432 MiB; reference and service-policy contrasts stay separate |
| RTX historical naming and timing | [RTX package](../reproduce/post_submission/rtx/README.md), `timing_pairs.jsonl` | RUN-LOCAL/ROW-CROP fixed-transaction and complete-request effects, including their intervals | Complete requests: 136 independent inputs / 400 paired observations. Primary fixed transaction: 12 inputs × 6 blocks = 72 pairs; auxiliary geometries: 12 × 3 = 36 pairs each. The historical ROW-CROP name is retained explicitly |
| RTX slot placement and dual reference | Same package, placement masks, deep-stage counts and `dual_reference_owners.jsonl` | Slot controls, layout denominators, shared/exclusive reference comparisons | Public synthetic arithmetic replay is separate from recorded native-kernel observations |
| RTX publication census | Same package, `census_pairs.jsonl` | Original 166-pair cohort, amended unexposed strata, exact pair intervals and pair-clustered request intervals; blind and post-hoc q4 checks | Ordinary and long/short strata have separate denominators; actual publication and prefill-only argmax differences are queryable separately |
| RTX matched-build context control | Same package, `matched_pairs.jsonl` and `matched_first_fork_events.jsonl` | 10/16 pairs, 12/32 requests; zero outcomes; 9/14 unexposed pairs; repeat/bridge checks; event ordering | The 16 pairs reuse census inputs and add no independent census observations. The 11/12 ordering result establishes temporal precedence only |
| B570 physical split and whole-graph controls | [B570 package](../reproduce/post_submission/b570/README.md), `main_timings.csv` and `strong_timings.csv` | Every cell's LOCAL/SIMPLE ratio, paired boundary interaction, 64/65-row strong contrasts and intervals | Six timing blocks share one fixed tape; append time is distinct from live-draft and user-request time. CPU geometry replay is not Vulkan numerical replay |

See the [post-submission scope guide](../reproduce/post_submission/README.md) and
[public validation record](../reproduce/post_submission/VALIDATION.json) for what
was actually executed in the clean CPU checkout. The frozen-paper statistics
remain available through their original command below.

## Statistical reconstruction

Run `python3 reproduce/scripts/reproduce.py` from the repository root. All output fields below are in `reproduce/results/recomputed.json`; input paths are relative to `reproduce/`.

| Paper anchor / source | Released input | Recomputed output | Coverage |
| --- | --- | --- | --- |
| `fig:confirmation`, `f07_confirmation`; `tab:confirmation-effects`, `s14_confirmation_effects` | `data/a5000_confirmation.csv` | `a5000.negative`, `.positive`, `.interaction`, `.C0`, `.C1`, `.equal_conversation_overall` | All six point estimates and individual 95% intervals. The historical labels `negative` and `positive` mean the fixed noncrossing and crossing cases, respectively; they describe cases rather than outcome selection. |
| `fig:c4`; `tab:rtx269-effects`, `s18_rtx269_effects` | `data/rtx_confirmation.csv`, `data/rtx_bootstrap_indices.jsonl` | `rtx["C1/B"]`, `["C4/C1"]`, `["C4/B"]` | Aggregate complete-request ratios and crossed-bootstrap 95% intervals. The plotting package supplies the root and phase panels. |
| RTX request-role register and eligibility discussion | `data/rtx_request_roles.csv` | `rtx_roles` | The full released 1,764-row role register, including the 864 formal timing observations. |
| `tab:m1`, `t05_m1` | `data/m1_requests.csv` | `m1.arm_total_s`, `.contrasts`, `.interaction_ratio`, `.negative_root_counts` | Four-arm totals, direct total ratios and the separate root-geometric interaction. Historical simultaneous 99% intervals remain reference metadata. Printed physical-call counts use separate paper inputs. |
| Historical direct comparisons, including study #257 P4 results | `data/prior_pairs.csv` | `prior_contrasts`, `prior_root_estimates`, `prior_reference_checks` | 27 contrast and 474 root point estimates. Historical intervals remain reference metadata. The 1,134 contrast rows reuse requests; CodeContests/train/279's adverse SD_P4/TO_P4 result is retained. |

## Figures and manuscript inputs

The public [paper builder](../paper/README.md) regenerates all eight formal figures and 27 native tables from its included inputs. The [figure guide](../paper/figures/README.md) also covers the three editable alternatives. These inputs include frozen statistical sidecars as well as the scalar-reconstruction route above.

| Material | Public source and identity record |
| --- | --- |
| Plotting values, request derivatives and statistical sidecars | [`paper/figures/inputs/scientific_data/`](../paper/figures/inputs/scientific_data/) and its [`MANIFEST.json`](../paper/figures/inputs/scientific_data/MANIFEST.json) |
| Selected fields and transformations for the three native CSV derivatives | [`paper/DATA_MINIMIZATION.json`](../paper/DATA_MINIMIZATION.json) |
| Statistical derivative identities and estimator origins | [`reproduce/SOURCE_MAP.json`](../reproduce/SOURCE_MAP.json) |
| Figure outputs and recorded regeneration checks | [`paper/figures/proof/REBUILD_REPORT.json`](../paper/figures/proof/REBUILD_REPORT.json) |
| Bundled figure/manuscript files | [`paper/DELIVERY_MANIFEST.json`](../paper/DELIVERY_MANIFEST.json), also bound by the root [`RELEASE_MANIFEST.json`](../RELEASE_MANIFEST.json) |

## Read each result at its recorded scope

- `fig:constraints` and `fig:construction` explain mechanisms. Scalar statistics reconstruct timing results; full numerical-agreement records belong to the corresponding execution and qualification evidence.
- `fig:local` uses the original two-repeat LOCAL transactions. The later 12-block A5000 confirmation is a separate study.
- Figure regeneration uses the specified frozen inputs and checks the rendered values and encodings. Only the intervals identified in the statistics table above are recomputed by the scalar entry point.
- The released runtime implements the P4 application frontend. LOCAL's two-history diagnostic frontend has separate implementation and qualification records.

See the [artifact guide](README.md) for manuscript versions, historical provenance labels and the distinction between saved-artifact reconstruction and original model execution.
