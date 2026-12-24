# hub-sets: five benchmarks with public per-task results

Prepared 2026-12-22. All 25 approved rubrics (SNk and SNp are not approved), Opus 5.5 low first, Opus 5.6 low after.

| set | tasks | per-task results | source version |
|---|---|---|---|
| coworker-bench | 100 | 26 configurations, up to 3 runs | mercor/coworker-bench@53d88d526f1fb35e160383435c4442c9ef1132e7 |
| lhtb-2.0 | 77 | 17 configurations | IntelligenceLab/Long-Horizon-Terminal-Bench@21458ac18bd0b903772c096ba69b9c9fd3957c93, `data/tasks-2.0.jsonl` |
| enterprise-bench-2.0 | 42 | 6 configurations, 5 trials | devrev/enterprise-bench@caaa5e633c8c2d9dfd346a339fe7f62a949754b8 |
| swe-marathon-v1.0 | 20 | 16 configurations | kyle-compute/swe-marathon-site@34c0f966969b4b37561676dbdfe3d57e546df1ba |
| backofficebench | 20 | 25 models, passes per day | llamaindex/BackOfficeBench@f26f21d8770f8cfaf1846917a6421844fecfa3bf |

## Files

- `build.py` writes the judge input to `data/instances-hub/` (gitignored). Its docstring says what each set shows.
- `route.py` sends tasks with a prompt over 50,000 chars or 1,500 lines to the chunked judge.
- Runs: `hub-np` (225 tasks, 5,625 labels) and `hub-np-long` (34 CoworkerBench tasks, 850 labels).

## Things to know when reading the labels

- **CoworkerBench.** Every task has the same instruction, so the judge sees the office itself: handbook, mail, chats,
  calendar and files. The goal lists each check's "must" sentence. These are prose success criteria, which
  docs/judge-input.md lets in, but some state the right answer (for example, which cheques to stop). The judge is told
  that the agent does not see them. Files and scheduled events are cut at 3,000 characters.
- **Enterprise-Bench.** The judge sees the question and a description of the company's systems, not the data. The
  grader's criteria hold the answers, so they are not shown. Many published trials have no reward (129 of 210 for GLM
  5.3), and the trials ran 2 or 3 versions of each task.
- **BackOfficeBench.** The judge sees the first day's task and the topics graded on every day, not the documents. The
  licence allows evaluation and per-task scores; it forbids training models on the data and republishing it in bulk.
- **SWE-Marathon.** The texts are the v1.0 ones that the published trials ran. The newer v1.1 texts differ.
- **LHTB.** The texts are the 2.0 ones; five differ from the repo's `tasks/` folder.

## Opus 5.6 low through the Batch API (2026-12-22)

`hub-o56-api` labels every set but CoworkerBench with the subagent harness. Its gate, `o56-api-gate`, sent 250 cells
that 5.6 subagents had already labelled in `o56p-code`. Bar set beforehand: exact >= 0.85, |mean shift| <= 0.10.
Result: exact 0.884, all within one level, shift -0.004: pass. Each rubric has only 10 cells in this gate, so it says
nothing reliable about single rubrics.
