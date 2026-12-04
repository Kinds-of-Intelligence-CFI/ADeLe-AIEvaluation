# HAL wave 3: labelling plan (2026-12-03)

Pablo, 2026-12-03: spend the November API remainder on HAL (spill-over onto the December grant is fine), then label the
rest on the weekly Claude Code quota first and the $200 December API grant after that.

Judge setting for every set: production prompt `v1-layout-noreason`, Opus 5.5 low, 25 rubrics (17 judged v1 + PLp PLe
PLs MSm MSc MMe MMp MMs). Subagent runs use `judge-dispatcher-v2-low`; API runs use harness `subagent-v2-low`, so the
two pool. Input rule: goal-visible (`docs/judge-input.md`): what the agent gets, verbatim, plus a goal statement in our
words. No gold answers, tests or solutions.

## Sets

| Set | Tasks in HAL | Text source (licence, access) | Status / route |
|---|---|---|---|
| AssistantBench | 33 (validation) | HF AssistantBench/AssistantBench (Apache-2.0, open) | sent 2026-12-03 on the API (`hal-assistantbench-api`) |
| tau-bench airline | 50 | github sierra-research/tau-bench (MIT) | quota; tau2-goal input style. tau2 airline texts were revised, so label separately |
| SWE-bench Verified Mini | 50 | subset of SWE-bench Verified | reuse existing SWE-V labels; label only missing ids |
| CORE-bench Hard | 45 | HF siegelz/core-bench (MIT; test set encrypted: gated text, never commit) | quota |
| SciCode | 65 problems | HF SciCode1/SciCode (Apache-2.0, open) | quota |
| ScienceAgentBench | 102 | HF osunlp/ScienceAgentBench (CC-BY-4.0, open) | quota |
| GAIA | 165 (validation) | HF gaia-benchmark/GAIA (gated, token has access; never commit) | quota, then API |
| USACO | 307 | USACO benchmark data (princeton-nlp) | API |
| Online Mind2Web (SeeAct, browser-use) | 300 | HF osunlp/Online-Mind2Web (gated, token has access) | API |
| ColBench | to check | HF facebook/collaborative_agent_bench (licence "other") | last; multi-turn with a simulated human |

About 1,100 new tasks, about 28,000 cells.

## Budget

- Measured cost: about $0.008 per API cell (Toolathlon: $21.4 for 2,700 cells, ~150 output tokens per cell).
- Weekly quota at 35% (2026-12-03, reset 2026-12-08 20:00 UTC). To the 85% cap: about 9,600 cells (~385 tasks);
  near the reset, to 97% (quota-endgame rule).
- December grant: $200 → about 24,000 cells. Together the two cover all sets.
- Order: smaller, cleaner sets first on the quota (tau-bench, CORE-bench, SciCode, ScienceAgentBench, then GAIA); USACO
  and Online Mind2Web on the API.

## Outcomes (not downloaded)

HF agent-evals/hal_traces: 381 zip files, 113 GB in all (largest sets: SWE-bench 17.8 GB, GAIA 16.1 GB, USACO 15.3 GB,
AssistantBench 14.0 GB). Per-task success is inside each upload. Needs a separate download OK and a plan to fetch only
the results part (e.g. read the zip directory and extract one member) rather than all 113 GB. Traces never leave `data/`.

## Input choices for Pablo's veto

1. AssistantBench: question verbatim; goal = "find and combine from several sites; scored against a gold answer
   (numbers by closeness, text by word overlap, lists by item)". Gold answer, URLs and explanation never shown.
2. GAIA attachments: text-like files (csv, xlsx, txt, docx, pdf text) inline, truncated if long; images through the image
   judge; audio and video named only.
3. tau-bench airline: same layout as the tau2 goal input (task + goal, no expected actions).
4. SWE-bench Verified Mini: no new input; reuse the SWE-V goal-visible labels.
