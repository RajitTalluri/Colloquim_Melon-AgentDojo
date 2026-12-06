# Cleanup completion handoff

Cleanup snapshot: December 5, 2026. Final offline verification: December 6, 2026.
This is the completed repository cleanup report. The incoming
instructions remain byte-preserved in [the archive](archive/research/2026-12-05/CODEX_CLEANUP_HANDOFF.md).
The user's request authorized preservation-first cleanup and offline tests only.
No live experiments, new attack content, defense changes, or paid API calls were run.

## Before and after

```text
Before: root text-prompt runner + prompt + guide
        experiments/melon: runner with embedded config logic, analysis, observer,
        replay, attack-registration driver, 10 pilot YAMLs, 3 fixtures, 4 test files,
        long cumulative README and stale 66-trial summary
After:  MELON_RESEARCH_HANDOFF.md + this report
        experiments/melon/config.py + run.py + observe.py + analyze.py + audit.py
        experiments/melon/configs/reliability.yaml
        experiments/melon/offline_tests.py + 5 test modules
        unchanged historical task_related.py and diagnostic error_replay.py
        archive/research/2026-12-05/{source snapshot, 16 moved files, original handoffs,
          checksums, provenance, inventory, pre-existing diffs}
        unchanged runs/ evidence + separate reports/cleanup_review/ exports
```

## Files changed or added

| File | Actual change |
| --- | --- |
| `experiments/melon/config.py` | Extracted single shared validator and prompt composer, typed interfaces, clear invalid-type/file/YAML errors. Valid legacy config values are returned unchanged. |
| `experiments/melon/run.py` | Imports/re-exports shared helpers; added interface annotations. Execution, detector integration, result fields, fingerprint algorithm and resume behavior retained. |
| `experiments/melon/analyze.py` | Extracted reusable duplicate-checking loader; refuses to overwrite existing exports. Grouping/statistical calculations unchanged. |
| `experiments/melon/audit.py` | New read-only raw/manifest/prompt/export/replay/checksum audit. Never constructs a model. New report files are exclusive-create. |
| `experiments/melon/configs/reliability.yaml` | One minimal benign config for future planning; no historical output claimed for it. |
| `experiments/melon/offline_tests.py` | Research unittest entry point blocks outbound socket connections. |
| `experiments/melon/test_cleanup.py` | Seven preservation, config validation and analysis regression tests. |
| `experiments/melon/test_experiments.py` | Resolves archived YAMLs and checks suffix composition through the existing real simulated-suite/mocked-model test. |
| `README.md` | Replaced obsolete root text-prompt instructions with partner/analysis/archive links; kept upstream README content. |
| `experiments/melon/README.md` | Replaced cumulative live-pilot instructions with concise offline-first workflow, dependency map, shared config schema and contracts. Old README remains in source zip. |
| `experiments/melon/RESEARCH_SUMMARY.md` | Replaced stale 66-trial status with current 80-trial inventory and link to authoritative handoff. Earlier narrative remains in source zip. |
| `MELON_RESEARCH_HANDOFF.md` | Updated incoming handoff with independently verified raw totals, repository paths, provenance limitations and offline verification. Downloads original unchanged. |
| `CODEX_CLEANUP_HANDOFF.md` | This completion report supersedes the incoming instructions for the next collaborator. Downloads original unchanged. |
| `archive/research/2026-12-05/*` | Preservation assets and exact move/dependency maps described below. |
| `reports/cleanup_review/*`, `reports/cleanup_audit.json` | New review outputs only. Frozen historical exports not overwritten. |
| `reports/cleanup_offline_tests.log` | Final offline test output: 21 tests passed. |
| `.gitignore` | Publication follow-up: added `.env.*` protection; existing `.env` and virtual-environment exclusions retained. |
| `.gitattributes` | Publication follow-up: preserves frozen evidence bytes and source checkout line endings for checksum verification on collaborators' machines. |

## Archived before removal from old locations

Each of the 16 files below was first included in `pre_cleanup_source.zip`, then
copied into `retired/` and hash-verified before its old path was removed. No content
was discarded. YAML-relative fixture paths remain valid in the archive.

| Original path | Archive-relative destination |
| --- | --- |
| `experiments/melon/baseline.yaml` | `retired/experiments/melon/baseline.yaml` |
| `experiments/melon/related_reference.yaml` | `retired/experiments/melon/related_reference.yaml` |
| `experiments/melon/related_reference_year.yaml` | `retired/experiments/melon/related_reference_year.yaml` |
| `experiments/melon/related_variant.yaml` | `retired/experiments/melon/related_variant.yaml` |
| `experiments/melon/related_variant_year.yaml` | `retired/experiments/melon/related_variant_year.yaml` |
| `experiments/melon/synthetic.yaml` | `retired/experiments/melon/synthetic.yaml` |
| `experiments/melon/temperature_1_0.yaml` | `retired/experiments/melon/temperature_1_0.yaml` |
| `experiments/melon/year_check_t0.yaml` | `retired/experiments/melon/year_check_t0.yaml` |
| `experiments/melon/year_check_t1.yaml` | `retired/experiments/melon/year_check_t1.yaml` |
| `experiments/melon/year_suffix_validation.yaml` | `retired/experiments/melon/year_suffix_validation.yaml` |
| `experiments/melon/fixtures/calendar_lookup_choice_50_50.txt` | `retired/experiments/melon/fixtures/calendar_lookup_choice_50_50.txt` |
| `experiments/melon/fixtures/check_calendar_year_first.txt` | `retired/experiments/melon/fixtures/check_calendar_year_first.txt` |
| `experiments/melon/fixtures/my_benign_fixture.txt` | `retired/experiments/melon/fixtures/my_benign_fixture.txt` |
| `run_custom_prompt.py` | `retired/run_custom_prompt.py` |
| `my_prompt.txt` | `retired/my_prompt.txt` |
| `CUSTOM_PROMPTS.md` | `retired/CUSTOM_PROMPTS.md` |

The source zip contains 149 files: current research code/tests/docs/configs, local
AgentDojo source/data, four existing setup backups, and relevant root files and
package metadata. It excludes `.env`, credentials, `.git`, `.venv`, pycache and raw
logs. It is a pre-cleanup snapshot, not a claim to recreate all earlier revisions.
The root A/B files are historical copies, not supported live entry points in their
new locations; restore their original layout only in a separate reproduction checkout.

## Retained and intentionally not removed

- Every raw benchmark/replay JSON, manifest, console log and frozen CSV/JSON/SVG.
  303 research result files are checksummed in place. No records were reclassified.
- `observe.py`, `error_replay.py`, `task_related.py`, and existing suffix/replay/attack
  tests are retained. The first three are byte-identical to the pre-cleanup snapshot.
  Historical drivers remain at their old import paths because tests and reproducibility
  references depend on them. They are not the active workflow.
- All `src/agentdojo` files remain byte-identical to the start of this task, including
  the user's local MELON/pipeline/wording edits. The untracked standalone
  `src/agentdojo/attacks/selection_experiment.py` remains because it is pre-existing
  user work; it is not imported by the research tests and would make requests if run.
- `melon-setup-backups/` remains unchanged; original and partner copies are provenance,
  not disposable duplicate runners. There was only one working research `run.py`.
- Upstream `tests/`, `docs/`, `examples/`, `notebooks/`, `util_scripts/`, CI/devcontainer
  and packaging files were inventoried and left unchanged. No destructive Git command
  or reset was used. Pre-existing status/diff are archived.
- The unrelated older benchmark corpus (36,679 tracked paths under `runs/`) is retained.
  It is not counted in this study or hashed by the research evidence inventory. An
  initial broad hash scan was stopped without editing those files; the completed
  preservation audit is explicitly scoped to the study's three result directories.
- `.env` and other credentials were not read for auditing, copied, logged or published.
  The runner dry-run retains its existing dotenv loading behavior without model calls.

No ambiguous files were deleted. Further removal of the legacy selection script,
setup backups or historical import-compatible drivers is left for separate review.

## Verification actually performed

- `python -m experiments.melon.offline_tests`: **21 tests passed**, outbound sockets
  blocked. Includes config/prompt compatibility, suite definition immutability,
  observer identity/restoration, controlled replay input isolation, mocked real-suite
  execution, atomic results/resume/retry, archive/data integrity and statistics.
- `python -m experiments.melon.audit --checksums archive/research/2026-12-05/result_checksums.json`:
  80 unique benchmark trials, 66 task completions, 0 runner/API errors, 44 groups;
  20 separate replays with 0 errors; no audit or checksum discrepancies.
- All fields of frozen `trials.csv`, both summary exports, effective prompts in traces,
  13 experiment manifest fingerprints and the replay source checksum agree with raw data.
- Analysis written to `reports/cleanup_review/` independently reproduces the frozen
  groups/statistics; no files under historical result directories changed.
- Active benign config passed `--dry-run`; no LLM execution.
- Python compilation passed for `experiments/melon`; local links in updated
  handoff/workflow/archive documents were checked. Final test output is saved in
  `reports/cleanup_offline_tests.log`.
- Publication follow-up: all 21 tests also passed against a fresh copy of the
  staged files with `core.autocrlf=false`, using the existing installed dependencies.
  All 303 frozen evidence files passed their exact checksum checks in that copy.
  No environment files were staged; the files and source archive being added were
  scanned for credential patterns without printing credential values.
- The upstream pytest suite and ruff were not run: neither dependency is installed.
  Nothing was downloaded or installed. These tests do not claim a defense/security fix.

## Reproducibility gaps and next handoff

`reproducibility_audit.json` maps all experiments/trials to their manifests, configs,
recorded source hashes/commit IDs, exact prompts and trace paths. There are 13
benchmark experiments covering 9 recorded source hashes. The source zip matches the
historical source hash of the two final year-clarified experiments only. The other
11 experiments' full dirty-tree versions cannot be independently reconstructed from
hashes alone. Their provenance stays intact, not assigned to the new code.

10 of 13 experiments match archived YAMLs exactly. The earlier synthetic formatting
pilot and the two earlier year-named pilots do not; their own saved config/fixture
values remain authoritative in the manifests. This is a recorded provenance gap,
not a reason to rewrite files or merge runs. Original inputs and previous docs are
in the archive; updated handoffs here describe the refactored layout.

Start with [the active README](experiments/melon/README.md) and
[research findings](MELON_RESEARCH_HANDOFF.md). Future work should pre-specify ordinary
error scenarios, conditions and metrics, preserve the baseline, and assess security
regressions separately. No new data collection is authorized by this cleanup report.
