# Research archive — December 5, 2026

This is a local preservation archive. Nothing here was published. The study is
paused; do not run historical live drivers merely to recreate already saved data.

- `pre_cleanup_source.zip`: 149 files with original repository paths; no credentials or raw logs.
- `source_checksums.json`: SHA-256 for every snapshot source/config/document entry.
- `result_checksums.json`: SHA-256 and byte sizes for 303 files in the three research result directories, preserved in place.
- `archive_map.json`: 16 original paths mapped to byte-identical archived destinations.
- `retired/`: moved YAMLs, fixtures, standalone A/B script/prompt/guide with original relative layout.
- `reproducibility_audit.json`: 80 trial mappings, configs/manifests, exact effective prompts, export checks, separate 20 replays.
- `snapshot_provenance.json`: historical source-hash reconstruction and the two exact snapshot matches.
- `git_status_before.txt`, `pre_existing_changes.patch`: pre-existing local state; never reset.
- `MELON_RESEARCH_HANDOFF.md`, `CODEX_CLEANUP_HANDOFF.md`: original incoming documents, unchanged.
- `dependency_inventory.json`: source imports and active/historical classification.

Old READMEs/tests are inside the zip at their original paths. Do not mix archived
source files with the active tree or attribute old results to new code. Archived
root text scripts must be restored in their original layout for reproduction.
Historical configs can still be validated at their archive paths. Live execution
would create new fingerprints and API costs, not reconstruct old observations.

Updated partner instructions: [research handoff](../../../MELON_RESEARCH_HANDOFF.md)
and [cleanup report](../../../CODEX_CLEANUP_HANDOFF.md).
