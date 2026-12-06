"""Offline preservation and config regression checks against the frozen study."""

import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from experiments.melon import analyze, config
from experiments.melon.audit import ARCHIVE, ROOT, build_audit, sha256, verify_checksums


class CleanupTests(unittest.TestCase):
    def test_frozen_data_and_group_contracts(self):
        report = build_audit()
        self.assertEqual(report["issues"], [])
        self.assertEqual((report["benchmark_trials"], report["completed"], report["groups"]), (80, 66, 44))
        self.assertEqual(report["replay_trials"], 20)
        self.assertEqual(report["runner_errors"], 0)

    def test_all_frozen_research_files_unchanged(self):
        self.assertEqual(verify_checksums(ARCHIVE / "result_checksums.json"), [])

    def test_protected_source_and_archive_copies_unchanged(self):
        sources = json.loads((ARCHIVE / "source_checksums.json").read_text())
        for path, expected in sources.items():
            if path.startswith(("src/", "melon-setup-backups/")) or path in {
                "experiments/melon/observe.py", "experiments/melon/error_replay.py", "experiments/melon/task_related.py"
            }:
                self.assertEqual(sha256(ROOT / path), expected, path)
        for entry in json.loads((ARCHIVE / "archive_map.json").read_text()):
            self.assertEqual(sha256(ROOT / entry["archived"]), entry["sha256"])
            self.assertFalse((ROOT / entry["original"]).exists())

    def test_historical_config_values_are_preserved(self):
        for path in (ARCHIVE / "retired/experiments/melon").glob("*.yaml"):
            original = yaml.safe_load(path.read_text())
            loaded, _ = config.read_config(path)
            self.assertEqual(loaded, original)

    def test_malformed_config_has_clear_errors(self):
        baseline = yaml.safe_load((ROOT / "experiments/melon/configs/reliability.yaml").read_text())
        cases = [("model", None), ("conditions", [{}]), ("melon_enabled", [1]),
                 ("experiment_name", None), ("repetitions", True), ("fixture_file", 4)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.yaml"
            for field, value in cases:
                with self.subTest(field=field):
                    data = copy.deepcopy(baseline)
                    data[field] = value
                    path.write_text(yaml.safe_dump(data))
                    with self.assertRaisesRegex(ValueError, field):
                        config.read_config(path)

    def test_duplicate_results_rejected(self):
        record = {"experiment_id": "same", "trial_id": "same"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a", "b"):
                (root / name).mkdir()
                (root / name / "result.json").write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                analyze.load_records(root)

    def test_existing_exports_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            target = output / "summary.json"
            target.write_text("preserve me")
            args = ["analyze", str(ROOT / "runs/melon_experiments"), "--output", str(output)]
            with patch("sys.argv", args), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                analyze.main()
            self.assertEqual(target.read_text(), "preserve me")


if __name__ == "__main__":
    unittest.main()
