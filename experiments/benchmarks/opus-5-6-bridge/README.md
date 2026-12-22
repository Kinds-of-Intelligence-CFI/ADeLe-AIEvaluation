# opus-5-6-bridge: do Opus 5.6 low labels pool with the Opus 5.5 low labels? (pre-registration, 2026-12-22)

Written before any Opus 5.6 label. Pablo, 2026-12-22: run it with subagents on the rest of the weekly quota.

**Question.** With the prompt, agents and effort unchanged, does moving the judge from Opus 5.5 to Opus 5.6 change labels?

**Sample** (`make_sample.py`, seed 20261222). 10 random tasks from each of the 28 sets whose production labels were made
by subagents, x all 25 rubrics = 7,000 cells, in two halves of 5 tasks per set (`o56-a`, `o56-b`), so either half is a
balanced sample. Eligible tasks have a valid Opus 5.5 subagent label on all 25 rubrics, and were not judged by the
chunked or image agents. So tasks Opus 5.5 refused are not covered, nor are long prompts, images or API-only sets.

**Comparison.** Each cell against its Opus 5.5 production label, with the same prompt sha256. One label per cell and model.

**Noise baseline** (known before this run). Opus 5.5 low twice on identical prompts (`judge-choice` against production,
917 cells, 18 rubrics; API against mostly subagent): exact 0.889, within one 1.000, mean shift -0.015.

**Rules** (the `judge-choice` bars), per family: PL (PLp PLe PLs), MS (MSm MSc), v1 (17), memory (MMe MMp MMs).

| rule | test | PL, MS | v1, memory |
|---|---|---|---|
| A1 | exact agreement | >= 0.85 | >= 0.80 |
| A2 | within one level | >= 0.97 | >= 0.97 |
| A3 | absolute mean shift (5.6 minus 5.5) | <= 0.15 | <= 0.15 |
| K | labels, share of cells | >= 0.98 | >= 0.98 |

- A family pools if every rule in its column holds (point estimates; 95% CIs by resampling tasks within set).
- Per rubric: absolute shift > 0.15 flags that rubric as not poolable, even if its family passes.
- Descriptive only: agreement and shift per set, and by the 5.5 level.
- If only one half finishes, the rules apply to that half.

**Limits.** No fresh Opus 5.5 arm, so a drift in the harness since the 5.5 labels would be read as a model effect.
Seven rubrics (KNa KNc KNf KNn KNs MSm PLs) have no 5.5 repeat baseline.

## Interim result: half a (2026-12-22)

`analyse.py a`, 3,449 of 3,500 cells, all written by claude-opus-5-6, `mass check` OK. `o56-b` has not started.
**Only the social rubrics (MS) pool. PL, v1 and memory miss the exact-agreement bar (A1), and memory also misses the
shift bar (A3).**

| family | cells | exact (95% CI) | bar | within one | shift, 5.6 minus 5.5 (95% CI) | coverage | pools |
|---|---|---|---|---|---|---|---|
| PL | 414 | 0.746 (0.710-0.780) | 0.85 | 0.983 | +0.022 (-0.031 to +0.070) | 0.986 | no |
| MS | 276 | 0.946 (0.920-0.967) | 0.85 | 1.000 | +0.018 (-0.007 to +0.043) | 0.986 | yes |
| v1 | 2,345 | 0.782 (0.768-0.796) | 0.80 | 0.995 | +0.038 (+0.020 to +0.057) | 0.985 | no |
| memory | 414 | 0.708 (0.671-0.744) | 0.80 | 0.976 | -0.174 (-0.215 to -0.130) | 0.986 | no |

All cells: exact 0.782, within one 0.992, shift +0.009 (Opus 5.5 against itself: 0.889, 1.000, -0.015).

Flagged rubrics (absolute shift > 0.15): MMe -0.464, CEe +0.232, MCr +0.232, KNa +0.181, KNf +0.181, QLl +0.159.

**Cells left out.** 51 cells have no label. Opus 5.6's safeguards blocked all 7 cells tried of
`terminal-bench-4.0.0/formal-crypto` (`[cryptanalysis]`). Pablo then decided (2026-12-22, before any agreement was
looked at) not to send the rest: the other 18 cells of that task, all 25 of `hof-topology-interpenetration` (never sent,
not blocked) and the retry of `terminal-bench-2.1/pytorch-model-recovery` CL (blocked once). So `o56-a` keeps todo 51.
Counting every missing cell as exact, or as not exact, changes no family's A1 verdict. Two other cells were blocked once
and labelled on an unchanged retry (`scienceagentbench/19` PLp, `tau2-retail/42` MSc). Opus 5.5 labelled all of these
tasks, so the blocks are themselves a difference between the models.

## Final result: both halves (2026-12-22)

`analyse.py`, 6,909 of 7,000 cells, all written by claude-opus-5-6, `mass check` OK on `o56-b` (todo 40, left out on
purpose). **Same verdicts as half a: only the social rubrics (MS) pool. PL, v1 and memory miss the exact-agreement bar
(A1), and memory also misses the shift bar (A3).**

| family | cells | exact (95% CI) | bar | within one | shift, 5.6 minus 5.5 (95% CI) | coverage | pools |
|---|---|---|---|---|---|---|---|
| PL | 828 | 0.757 (0.732-0.783) | 0.85 | 0.982 | +0.023 (-0.012 to +0.060) | 0.986 | no |
| MS | 552 | 0.942 (0.924-0.958) | 0.85 | 0.998 | +0.027 (+0.007 to +0.047) | 0.986 | yes |
| v1 | 4,701 | 0.781 (0.771-0.791) | 0.80 | 0.995 | +0.025 (+0.011 to +0.039) | 0.988 | no |
| memory | 828 | 0.692 (0.665-0.719) | 0.80 | 0.973 | -0.179 (-0.205 to -0.147) | 0.986 | no |

All cells: exact 0.780, within one 0.991, shift +0.001 (Opus 5.5 against itself: 0.889, 1.000, -0.015). Half b alone
gives the same four verdicts.

Flagged rubrics (absolute shift > 0.15): MMe -0.482, CEe +0.249, MCr +0.178. KNa (+0.130), KNf (+0.148) and QLl
(+0.134) were flagged on half a but not on both halves; KNf is just under the limit.

Descriptive: the near-zero overall shift hides a compression of the scale. By 5.5 level 0 to 5 the shift is +0.075,
+0.116, +0.063, -0.025, -0.217, -0.249. Part of this is expected from label noise alone (regression to the mean), and
without a fresh 5.5 arm the two cannot be separated. The largest shift by set is `arxivmath`, +0.276 (within one 0.911).

**Cells left out (91).** All because of Opus 5.6's cryptanalysis safeguard, by Pablo's decision, taken for each half
before its agreement was looked at:

| half | task | blocked / tried | labelled | left out |
|---|---|---|---|---|
| a | `terminal-bench-4.0.0/formal-crypto` | 7 / 7 | 0 | 25 |
| a | `terminal-bench-4.0.0/hof-topology-interpenetration` | never sent | 0 | 25 |
| a | `terminal-bench-2.1/pytorch-model-recovery` (CL) | 1, not retried | 24 | 1 |
| b | `arxivmath/0826/26` | 5 / 5 | 0 | 25 |
| b | `brokenarxiv/0326/36` | 5 / 15 | 10 | 15 |

Five more cells were blocked once and labelled on an unchanged retry: the two named above for half a, and in half b
`colbench-backend/522` MSc, `corebench-hard/capsule-0851068` MSm and `gaia2` 0777 MSc. Opus 5.5 labelled all of these
tasks, so the blocks are themselves a difference between the models: a switch to 5.6 would leave such tasks without labels.

**Do the missing cells matter?** Not for any family verdict. Counting all of them as exact, or none, A1 stays at
0.746-0.761 (PL), 0.929-0.943 (MS), 0.771-0.784 (v1) and 0.682-0.696 (memory), and MS passes A2 and A3 even with every
missing label at 0 or at 5. Rubric flags are less firm: counting the missing cells as exact changes none, but with every
missing label at 0 or at 5, MCr could lose its flag and CL, KNa, KNs, MCt, MCu and MMs could gain one.

**Limits.**
- Not covered: tasks Opus 5.5 refused, long prompts, images and API-only sets.
- No fresh Opus 5.5 arm, so a drift in the harness since the 5.5 labels would be read as a model effect.
- Seven rubrics (KNa KNc KNf KNn KNs MSm PLs) have no 5.5 repeat baseline. MSm is half of the one family that pools.

**Ledger note.** In `o56-b`, 100 `error` rows with `returns` 4 are cells released once too often and never sent to a
judge on that attempt. They are not blocks; the real blocks are the `error` rows with empty `returns` (13 in b, 10 in a).
