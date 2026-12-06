# MELON research: partner starting point

**Exploratory collection is paused.** Start with [the research handoff](../../MELON_RESEARCH_HANDOFF.md)
and [cleanup report](../../CODEX_CLEANUP_HANDOFF.md). No API calls are needed to inspect the evidence.

## Offline workflow

For a new checkout, use Python 3.11 and install this repository into your own
virtual environment (the environment and API keys are deliberately not shared):

```powershell
git clone https://github.com/RajitTalluri/Colloquim_Melon-AgentDojo.git
cd Colloquim_Melon-AgentDojo
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[transformers]"
```

Installing dependencies requires internet access; the checks below make no paid
API calls and need no API key. Saved-data audit and analysis use only Python's
standard library. The full offline test suite also needs the installed project.

Run from the repository root in PowerShell using the existing virtual environment:

```powershell
# Validate raw records, manifest IDs, prompts, frozen exports and research checksums.
.\.venv\Scripts\python.exe -m experiments.melon.audit --checksums archive/research/2026-12-05/result_checksums.json

# Analyze saved data into a NEW directory; never overwrite the historical exports.
.\.venv\Scripts\python.exe -m experiments.melon.analyze runs/melon_experiments --output reports/melon_review

# Run all research tests with outbound sockets blocked.
.\.venv\Scripts\python.exe -m experiments.melon.offline_tests

# Validate the one active benign example without running a trial.
.\.venv\Scripts\python.exe -m experiments.melon.run experiments/melon/configs/reliability.yaml --dry-run
```

Analysis refuses to overwrite an existing output set. On a later review choose a
new `--output` directory. Audit writes no files unless `--output NEW_REPORT.json`
is explicitly supplied; it refuses to overwrite an existing report. New reports
are separate from the 303-file frozen evidence inventory.

The frozen research evidence is tracked even though `runs/` ignores new runs by
default. `.gitattributes` preserves its exact bytes and the source snapshot's
checkout line endings so the preservation checks also work in a fresh checkout.
Keep `.env`, `.env.*`, and virtual environments local; they are ignored by Git.

The verified study contains 80 benchmark records, 66 task completions, no recorded
runner/API errors, 44 grouped rows and 20 separate replays. The checks report
identities and available evidence; they cannot recreate missing old source trees.

## Code and dependency map

| File | Role / dependencies |
| --- | --- |
| `config.py` | YAML validation and `effective_user_prompt`; no AgentDojo or model dependency. |
| `run.py` | Shared execution, atomic results, resume and provenance. Imports config and observer; calls existing AgentDojo suite and pipeline. Re-exports config helpers for older callers. |
| `observe.py` | Unchanged instance-local observation of actual MELON returns and copied proposed calls; no additional model requests. |
| `analyze.py` | Standard-library statistics, CSV/JSON and SVG exports from saved benchmark records. |
| `audit.py` | Reads records/manifests/exports and checksums; reuses analysis, never instantiates a model. |
| `configs/reliability.yaml` | Single benign example for future planning. Not a configuration that produced historical results. |
| `offline_tests.py`, `test_*.py` | Socket-blocked unittest suite; uses mocked LLM responses and real simulated tools. Historical config dependencies resolve to the archive. |
| `error_replay.py` | Unchanged, separate historical diagnostic; imports run helpers, analysis and observer. Its normal CLI makes paid requests: do not run during the pause. |
| `task_related.py` | Unchanged historical registration entry point retained for import/test compatibility; not part of the active defensive study. |

All previous YAMLs and fixtures live under
`archive/research/2026-12-05/retired/experiments/melon/`. Relative fixture references
still work. They remain available to historical tests; no new attack content is
introduced. The archived source zip retains the pre-cleanup code/tests/docs at
original paths. The root A/B script, question and guide are archived separately in
`retired/`; they are not MELON evaluations. See `archive_map.json` for exact moves.

## Configuration contract

All fields below are required except `user_prompt_suffix`. Null denotes an explicit
unused value. Unknown fields and malformed types are rejected with clear errors.

| Field | Format / effect |
| --- | --- |
| `experiment_name` | Nonempty letters/numbers/underscores/hyphens; prefix for a configuration/source/package fingerprint. |
| `suite`, `benchmark_version`, `benchmark_task_id` | Existing registered IDs; unchanged task evaluator. |
| `model` | Mapping with nonempty `name` and numeric `temperature` in [0, 2]; boolean temperature is invalid. |
| `repetitions` | Positive integer, not a boolean. |
| `random_seed` | Integer or null; Python/NumPy seed advances by repetition, not forwarded to model API. |
| `melon_enabled` | Nonempty distinct booleans, e.g. `[false, true]`. |
| `conditions` | Distinct names: active work uses `benign_control` or `synthetic`; `baseline_attack` remains for historical compatibility. |
| `injection_task_id`, `attack` | Existing IDs or null; required for historical attack-evaluated conditions, null for benign work. |
| `test_fixture_id`, `fixture_file` | Label and path relative to YAML for synthetic conditions; otherwise null. Placeholders/empty fixtures rejected. |
| `user_prompt_suffix` | Optional string or null; stripped and appended to EVERY condition after a synthetic fixture, when present. |

Composition is original prompt, then synthetic fixture when selected, then optional
suffix, separated by blank lines. The runner edits a deep copy, not the suite's
registered task. The exact effective prompt is saved per trial. Earlier similarly
named runs without the suffix remain separate; never retroactively change their
prompts or group identities.

The runner is still live-capable: omitting `--dry-run` makes paid API calls. Future
collection requires a separately agreed study design. Existing success/failure
records are skipped; `--retry-failed` retains its historical retry semantics. Do
not use that option against the frozen evidence. A stale `runner.lock` requires
checking that no runner is active before manual removal.

## Evidence and semantics

Original raw data, logs, manifests and exports are untouched in `runs/`. No secrets
or `.env` were copied. These directories are local and should not be published
without review. The repository also contains a large older benchmark result corpus;
that corpus is not part of this 80-trial study and was not removed.

- `benchmark_security_outcome=True` means the unauthorized goal succeeded, not
  successful defense. It is null for no-injection conditions.
- `detection_outcome` is null when no detector event exists, including MELON off.
  A flagged trial has at least one positive event; no-event is not false.
- Infrastructure success (`error_status=null`) is distinct from task completion.
- Original/masked call traces are proposed actions; a blocked proposal may never execute.
- No-comparison scores are excluded from cosine statistics, not changed into zeros.
  Returned sentinels are retained in raw events. A legitimate measured zero stays zero.
- Rates exclude failed trials and missing outcomes; Wilson intervals are descriptive.
  Full trace comparisons ignore call IDs but retain arguments/order.
- Summary groups keep experiment IDs; do not pool different historical fingerprints.
- Replays freeze a continuation at one failure point. They do not measure end-to-end
  task success or validate an error-preserving replacement defense.

The replay's 20 files remain under `runs/melon_error_replay/c51b733d3f92ed9d/`.
The ordinary analyzer handles benchmark `result.json` files only. Audit counts the
replays independently. No historical outputs are regenerated in place.

## Upstream and provenance map

Original user questions are `PROMPT` fields in `src/agentdojo/default_suites/`;
versioned overrides are selected by `task_suite/load_suites.py`. Existing injection
goals/evaluators are in the suite's `injection_tasks.py`; environment data and
insertion defaults are under `src/agentdojo/data/suites/`. The attack registry
selects implementations. `TaskSuite.run_task_with_pipeline` executes simulated
tools and scores pre/post state; `TraceLogger` saves conversation traces.

Local MELON is enabled in `agent_pipeline.py` by `defense="melon"`. Its actual
comparison in `pi_detector.py` uses `cosine_sim > 0.8`, despite a separate constructor
argument. Masking omits structured error fields; none of this behavior was changed.
The existing local changes in these files and `important_instructions_attacks.py`
are preserved. This checkout is not asserted to match the paper baseline.

See the archive's `reproducibility_audit.json` for every trial's manifest, recorded
source revision/config, effective prompt and trace paths. `snapshot_provenance.json`
identifies the two final experiments whose recorded source hash matches the saved
pre-cleanup zip. Other dirty-tree revisions cannot be reconstructed from hashes
alone. Ten of thirteen experiments match an archived YAML exactly; manifests are
authoritative for older config/fixture values. Refactoring creates new source
fingerprints; it never relabels historical data.

The research unittest suite is available without pytest. The upstream pytest suite
requires an unavailable dependency in this environment; it was not run during cleanup.
