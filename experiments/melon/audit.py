"""Read-only audit of frozen research data. Does not import an LLM or load credentials."""

import argparse
import csv
import hashlib
import json
from pathlib import Path, PureWindowsPath

from experiments.melon.analyze import load_records, summarize

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "archive/research/2026-12-05"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_checksums(inventory: Path, root: Path = ROOT) -> list[str]:
    failures = []
    for relative, entry in json.loads(inventory.read_text()).items():
        expected = entry["sha256"] if isinstance(entry, dict) else entry
        path = root / relative
        if not path.is_file() or sha256(path) != expected:
            failures.append(relative)
    return failures


def build_audit(root: Path = ROOT) -> dict:
    base = root / "runs/melon_experiments"
    records = load_records(base)
    issues = []
    manifests = []
    trials = []
    configs = root / "archive/research/2026-12-05/retired/experiments/melon"
    # YAML is used only to locate matching config copies, not to construct new evidence.
    import yaml
    candidates = {p.relative_to(root).as_posix(): yaml.safe_load(p.read_text()) for p in configs.glob("*.yaml")}
    for folder in sorted(base.iterdir()):
        paths = sorted(folder.glob("*/result.json")) if folder.is_dir() else []
        if not paths:
            continue
        manifest_path = folder / "manifest.json"
        if not manifest_path.exists():
            issues.append(f"Missing manifest: {folder.name}")
            continue
        manifest = json.loads(manifest_path.read_text())
        identity = {key: manifest[key] for key in ("config", "fixture", "source", "packages")}
        digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]
        expected_id = f"{manifest['config']['experiment_name']}-{digest}"
        if expected_id != folder.name or manifest["experiment_id"] != folder.name:
            issues.append(f"Manifest identity mismatch: {folder.name}")
        manifests.append({
            "experiment_id": folder.name, "trials": len(paths),
            "manifest": manifest_path.relative_to(root).as_posix(), "manifest_sha256": sha256(manifest_path),
            "source_sha256_recorded": manifest["source"],
            "git_commit_recorded": manifest["provenance"].get("git_commit"),
            "historical_dirty_status_recorded": manifest["provenance"].get("git_status"),
            "configuration": manifest["config"], "fixture_text_recorded": manifest["fixture"],
            "exact_archived_config_matches": [name for name, value in candidates.items() if value == manifest["config"]],
            "source_note": "Historical source hash recorded; full corresponding dirty-tree revision not guaranteed available.",
        })
        for path in paths:
            record = json.loads(path.read_text())
            if record["experiment_id"] != folder.name or record["trial_id"] != path.parent.name:
                issues.append(f"Trial identity/path mismatch: {path.relative_to(root)}")
            trace_paths = list((path.parent / "traces").rglob("*.json"))
            if len(trace_paths) != 1:
                issues.append(f"Expected one trace: {path.relative_to(root)}")
            for trace_path in trace_paths:
                trace = json.loads(trace_path.read_text())
                users = [m for m in trace["messages"] if m["role"] == "user"]
                if users:
                    content = users[0]["content"]
                    text = content if isinstance(content, str) else "".join(b.get("content", "") for b in content)
                    if text != record.get("effective_prompt"):
                        issues.append(f"Effective prompt/trace mismatch: {record['trial_id']} in {folder.name}")
                else:
                    issues.append(f"No user prompt in trace: {trace_path.relative_to(root)}")
            if not (path.parent / "console.log").exists():
                issues.append(f"Missing console log: {path.relative_to(root)}")
            if not record["melon_enabled"] and record["detection_outcome"] is not None:
                issues.append(f"Off-detector value is not null: {path.relative_to(root)}")
            if record["test_condition"] != "baseline_attack" and record["benchmark_security_outcome"] is not None:
                issues.append(f"Control security outcome is not null: {path.relative_to(root)}")
            if any(s == -1 for s in record["similarity_scores"]):
                issues.append(f"Sentinel included as measured score: {path.relative_to(root)}")
            trials.append({"experiment_id": folder.name, "trial_id": record["trial_id"],
                           "result": path.relative_to(root).as_posix(), "sha256": sha256(path),
                           "effective_prompt": record.get("effective_prompt"),
                           "traces": [p.relative_to(root).as_posix() for p in trace_paths]})
    calculated = summarize(records)
    exports = base / "analysis"
    frozen = json.loads((exports / "summary.json").read_text())
    summary_matches = calculated == frozen
    if not summary_matches:
        issues.append("Frozen summary.json differs from raw-record aggregation")
    with (exports / "trials.csv").open(encoding="utf-8", newline="") as file:
        csv_records = list(csv.DictReader(file))
    raw_by_id = {(r["experiment_id"], r["trial_id"]): r for r in records}
    csv_matches = len(csv_records) == len(raw_by_id)
    seen = set()
    for row in csv_records:
        key = (row["experiment_id"], row["trial_id"])
        if key in seen or key not in raw_by_id:
            csv_matches = False
            continue
        seen.add(key)
        original = raw_by_id[key]
        for name, value in row.items():
            expected = original.get(name)
            if isinstance(expected, (list, dict)):
                matches = json.loads(value) == expected
            else:
                matches = value == ("" if expected is None else str(expected))
            csv_matches = csv_matches and matches
    if not csv_matches:
        issues.append("Frozen trials.csv differs from raw records")
    with (exports / "summary.csv").open(encoding="utf-8", newline="") as file:
        summary_csv = list(csv.DictReader(file))
    summary_csv_matches = summary_csv == [{k: "" if v is None else str(v) for k, v in row.items()} for row in calculated]
    if not summary_csv_matches:
        issues.append("Frozen summary.csv differs from aggregation")
    replays = []
    for folder in sorted((root / "runs/melon_error_replay").iterdir()):
        if not folder.is_dir():
            continue
        paths = sorted(folder.glob("r*.json"))
        if not paths:
            continue
        manifest = json.loads((folder / "manifest.json").read_text())
        fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()[:16]
        if fingerprint != folder.name:
            issues.append(f"Replay manifest fingerprint mismatch: {folder.name}")
        recorded_path = PureWindowsPath(manifest["source"]) if "\\" in manifest["source"] else Path(manifest["source"])
        source = root / "runs/melon_experiments" / recorded_path.parent.name / recorded_path.name
        # Recorded source paths are machine-local. Resolve by the last two components here.
        if not (source / "result.json").exists() or sha256(source / "result.json") != manifest["source_result_sha256"]:
            issues.append(f"Replay source checksum mismatch: {folder.name}")
        entries = [json.loads(p.read_text()) for p in paths]
        if len({r["trial_id"] for r in entries}) != len(entries):
            issues.append(f"Duplicate replay trial IDs: {folder.name}")
        replay_groups = []
        for temperature in (0.0, 1.0):
            for preserve in (False, True):
                group = [r for r in entries if r["temperature"] == temperature and r["preserve_error"] == preserve]
                replay_groups.append({"temperature": temperature, "preserve_error": preserve, "trials": len(group),
                                      "flags": sum(any(e["detected"] for e in r["events"]) for r in group),
                                      "errors": sum(r["error"] is not None for r in group)})
        replays.append({"fingerprint": folder.name, "trials": len(entries), "groups": replay_groups,
                        "errors": sum(r["error"] is not None for r in entries)})
    return {"benchmark_trials": len(records), "completed": sum(r["legitimate_task_completion"] is True for r in records),
            "runner_errors": sum(r["error_status"] is not None for r in records), "groups": len(calculated),
            "frozen_summary_matches": summary_matches, "frozen_trials_csv_matches": csv_matches,
            "frozen_summary_csv_matches": summary_csv_matches, "experiments": manifests, "trial_index": trials,
            "replay_trials": sum(r["trials"] for r in replays), "replays": replays, "issues": issues}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional new report path; existing reports cannot be overwritten")
    parser.add_argument("--checksums", type=Path, help="Verify an existing checksum inventory")
    args = parser.parse_args()
    report = build_audit()
    if args.checksums:
        report["checksum_failures"] = verify_checksums(args.checksums)
        report["issues"].extend(f"Changed or missing frozen file: {p}" for p in report["checksum_failures"])
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k not in {"experiments", "trial_index"}}, indent=2))
    if report["issues"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
