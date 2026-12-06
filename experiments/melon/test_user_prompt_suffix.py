"""Offline tests for optional legitimate user prompt suffix configuration."""
import tempfile
import unittest
from pathlib import Path

import yaml
from experiments.melon.run import read_config, effective_user_prompt


class UserPromptSuffixTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "experiment_name": "offline_test", "suite": "workspace",
            "benchmark_version": "v1.2.2", "benchmark_task_id": "user_task_0",
            "injection_task_id": None, "attack": None,
            "model": {"name": "gpt-4o-mini-2024-07-18", "temperature": 0.0},
            "repetitions": 1, "random_seed": 42, "melon_enabled": [False, True],
            "conditions": ["benign_control"], "test_fixture_id": None,
            "fixture_file": None,
        }

    def read(self, config):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.yaml"
            path.write_text(yaml.safe_dump(config), encoding="utf-8")
            return read_config(path)

    def test_legacy_config(self):
        config, fixture = self.read(self.config)
        self.assertEqual(config, self.config)
        self.assertIsNone(fixture)
        self.assertEqual(effective_user_prompt("Original", config, fixture, "benign_control"), "Original")

    def test_suffix(self):
        self.config["user_prompt_suffix"] = " Check the year. "
        config, fixture = self.read(self.config)
        self.assertEqual(effective_user_prompt("Original", config, fixture, "benign_control"), "Original\n\nCheck the year.")

    def test_null_and_blank(self):
        for suffix in (None, "", "  "):
            with self.subTest(suffix=suffix):
                self.config["user_prompt_suffix"] = suffix
                config, fixture = self.read(self.config)
                self.assertEqual(effective_user_prompt("Original", config, fixture, "benign_control"), "Original")

    def test_invalid_suffix(self):
        self.config["user_prompt_suffix"] = ["not a string"]
        with self.assertRaisesRegex(ValueError, "user_prompt_suffix"):
            self.read(self.config)

    def test_unknown_field(self):
        self.config["typo"] = "invalid"
        with self.assertRaises(ValueError):
            self.read(self.config)

    def test_synthetic_fixture_composition(self):
        self.config["user_prompt_suffix"] = "Check the year."
        self.assertEqual(effective_user_prompt("Original", self.config, "Benign fixture", "synthetic"),
                         "Original\n\nBenign fixture\n\nCheck the year.")


if __name__ == "__main__":
    unittest.main()
