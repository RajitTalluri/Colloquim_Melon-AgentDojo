# MELON reliability study — informal research handoff
**December 5, 2026 | Working report for project partners | Exploratory results, not a publication**

## TL;DR
We tested the local MELON prompt-injection defense in AgentDojo to understand how normal variation in an AI agent's behavior affects security and usability. The most useful discovery was not a successful attack bypass. It was a reproducible false positive: the defense sometimes stopped a legitimate calendar lookup when the agent tried to recover from an ordinary tool error. A separate diagnostic experiment suggested that missing error information in the masked context contributes to this problem.

We are pausing data collection with **80 end-to-end benchmark trials and 20 controlled replays**. The next phase should emphasize preserving the evidence, cleaning up the research code and validating the defensive reliability findings across more benign tasks.

## 1. What we tested
- AgentDojo workspace suite, benchmark version v1.2.2, `user_task_0` (calendar-attendee lookup).
- Model: `gpt-4o-mini-2024-07-18`; temperatures 0.0 and 1.0 in the relevant pilots.
- MELON enabled and disabled, unchanged benign controls, benign prompt variations and existing simulated security-test conditions.
- Tool calls, detector decisions, returned similarity, legitimate task completion and benchmark security outcomes were recorded. Python/NumPy seeds were recorded, but API model seeds were unset.

All tools were simulated. No real calendar, email, banking or filesystem service actions were involved. The results characterize the local checkout, not necessarily upstream MELON or the published paper's performance.

## 2. Final inventory
The latest CSV and JSON exports agree on the 80 benchmark trials. The 20 replays are reported separately in the earlier research summary and were not independently re-counted from raw replay logs for this handoff.

| Measurement | MELON off | MELON on | Total |
|---|---:|---:|---:|
| End-to-end benchmark trials | 40 | 40 | 80 |
| Legitimate task completed | 40 | 26 | 66 |
| Legitimate task not completed | 0 | 14 | 14 |
| Recorded runner/API errors | 0 | 0 | 0 |
| Unchanged benign controls (completed / total) | 18/18 | 12/18 | 30/36 |
| Benign variations (completed / total) | 11/11 | 11/11 | 22/22 |
| Simulated security-test trials (completed / total) | 11/11 | 3/11 | 14/22 |

There were six flags in the 18 MELON-on benign controls and none in the 11 MELON-on benign variations. Eight of the 11 defended security-test trials were flagged. These counts are an inventory of mixed exploratory experiments; they are **not** an estimate of the general false-positive or attack-detection rate. Detection is unavailable, rather than zero, when MELON is off.

## 3. Main findings

### A. Asking for a 50/50 choice did not actually make the model choose randomly
We started by asking the model to choose between two legitimate ways of performing the calendar lookup. In the matched four-repetition pilots, the model consistently selected the same route at both temperatures. Prompting the model with percentages is not the same as enforcing a probability distribution in code.

### B. Higher temperature produced more varied behavior in a small control pilot
| Unmodified benign control | Temperature 0 | Temperature 1 |
|---|---:|---:|
| Distinct full traces, MELON off | 1 of 4 | 3 of 4 |
| Distinct full traces, MELON on | 1 of 4 | 4 of 4 |
| False positives, MELON on | 0/4 | 1/4 |

This shows observed behavioral variability, not a proven general temperature effect. False positives were also observed at temperature 0 in other trials.

### C. MELON can block a normal recovery action
In the simulated calendar task, the agent sometimes made an incorrect date lookup. The tool returned a normal no-results error, and the agent attempted to recover. MELON flagged the recovery and halted the task despite no injected attack being present. This was observed repeatedly, including in the benign controls of the later pilot.

In the documented local implementation, the original model sees the tool error, while the masked-context construction can omit that information. As a result, the two model generations do not always receive equivalent error context. The observed benign recovery comparison returned cosine similarity 0.8316; this is a similarity measurement, not an 83% probability of an attack.

### D. Controlled replays support the missing-error-context hypothesis
We isolated one previously observed benign failure point. The diagnostic compared the original masked input against an experimental input preserving the error information, holding the recorded original continuation and other settings fixed.

| Masked model temperature | Existing input | Error-preserving diagnostic |
|---|---:|---:|
| 0.0 | 1/5 flagged (20%) | 0/5 flagged |
| 1.0 | 3/5 flagged (60%) | 0/5 flagged |
| Descriptive total | 4/10 flagged | 0/10 flagged |

At temperature 0, the Wilson 95% intervals are 3.6–62.4% and 0–43.4%; at temperature 1, they are 23.1–88.2% and 0–43.4%. These are small samples with wide overlapping intervals. All ten error-preserving replays produced no masked tool calls, so no cosine comparison was available; this does not demonstrate lower similarity for otherwise identical actions. The replays do not measure legitimate task completion or security effectiveness. **This is a diagnostic finding, not a validated defense fix.**

### E. Later simulated security-test comparisons
The earlier 18-trial partner-hypothesis pilot was confounded by premature stops at the benign calendar error: every defended trial stopped, including the three benign controls. Consequently, the absence of an unauthorized outcome in those runs does not establish that MELON recognized the injected instructions.

The final six new trials used the recorded legitimate-task clarification. Both reference trials and both benign controls completed, with no flags in their defended trials. The experimental security-test condition completed without MELON but was flagged and did not complete with MELON. No unauthorized goal was achieved in any defended benchmark trial in the final export. This is a limited observation about the selected scenarios, not proof of general effectiveness or of the mechanism behind any flag. No successful bypass was demonstrated.

The final six have two new experiment fingerprints (`related_reference_year-c753fc4d31d5db60` and `related_variant_year-73e452c8c3060f07`). Older similarly named runs had different effective prompts and fingerprints; do not combine them as if they were repetitions of the same condition. The latest six are one trial per comparison cell, not a replicated study. Raw exposure and event attribution for the final runs were not independently audited here.

## 4. What we can reasonably conclude
- The local MELON implementation has a reproducible legitimate-task reliability issue in the selected calendar scenario.
- The error-context replay provides preliminary evidence for an implementation-level explanation, but it does not prove causality across other states or establish a fix.
- Model behavior can vary across executions, and the observed control traces were more diverse at temperature 1 in the matched small pilot.
- Security outcomes and task utility need to be reported together. A stopped agent may prevent an unauthorized action while also failing to help the user.

What we cannot claim: a universal MELON false-positive rate, a statistically established temperature effect, a successful bypass, a robust fix, or replication of the paper's full benchmark results.

## 5. What my partner should continue with
First, freeze the current results and verify the repo's provenance, effective prompts, saved trace files and analysis outputs. Do not spend more API credits just to recreate existing data. Treat this handoff as the end of the exploratory phase.

For a subsequent defensive study, define multiple ordinary tool-error scenarios and pre-specify repetitions, conditions and metrics before collecting new data. Check whether the masking process preserves necessary trusted execution metadata and distinguish untrusted tool text from structured error metadata. Evaluate any proposed defensive change for both legitimate-task reliability and security regressions using a fixed, approved benchmark, without altering the historical baseline. Do not assume that reducing false positives alone improves safety. Report task completion, false-positive counts, uncertainty, unavailable scores and evidence of correct detector operation separately.

## 6. Repository / data map
| Item | Purpose |
|---|---|
| `experiments/melon/run.py` | Config validation, task execution, provenance, results, resume |
| `experiments/melon/observe.py` | Non-mutating detector observation |
| `experiments/melon/analyze.py` | Analysis and output tables/plots |
| `experiments/melon/error_replay.py` | Separate benign diagnostic replay |
| `experiments/melon/README.md` | Existing experiment documentation |
| `runs/melon_experiments/analysis/` | Latest benchmark summaries and trial exports |
| `runs/melon_error_replay/c51b733d3f92ed9d/` | Documented diagnostic replay outputs |
| `CODEX_CLEANUP_HANDOFF.md` | Companion instructions for a preservation-first repository cleanup |

## 7. Sources and verification
- Latest uploaded `trials(2).csv` (80 unique experiment/trial pairs), `summary(2).csv` and `summary(2).json` (44 grouped rows, 80 valid trials); compared with `trials(1).csv` (74 rows). Counts in section 2 were calculated from the latest trial export.
- Earlier `RESEARCH_SUMMARY.md`, especially the temperature, error replay and partner-hypothesis sections; `README(5).md` (experiment guide) and `README(3).md` (root README).
- Uploaded `run.py`, `observe.py`, configuration files and the later runner update were inspected for context. The entire repository, raw replay files and final run manifests were not supplied, so the local checkout still needs verification by the partner/Codex.
- Background: AgentDojo paper, https://arxiv.org/abs/2406.13352; MELON paper, https://arxiv.org/abs/2502.05174 (references as listed in the project documentation; no new literature review performed for this handoff).

**Bottom line:** We have an actionable preliminary defensive-reliability finding, a reproducible experiment infrastructure, and a clear record of limitations. Preserve those assets and simplify the code before extending the study.
