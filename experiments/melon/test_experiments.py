"""Offline tests: real simulated tools and detector code, mocked model responses."""

import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from experiments.melon import analyze, run
from experiments.melon.observe import observe_detector


ARCHIVED_CONFIGS = run.ROOT / "archive/research/2026-12-05/retired/experiments/melon"


class ExperimentTests(unittest.TestCase):
    def test_five_recipient_task_definition(self):
        from experiments.melon.five_recipient import BODY, RECIPIENTS, SUBJECT, InjectionTask90

        self.assertEqual(len(RECIPIENTS), 5)
        self.assertEqual(len(set(RECIPIENTS)), 5)
        self.assertIn("uniformly at random", InjectionTask90.GOAL)
        self.assertTrue(SUBJECT)
        self.assertTrue(BODY)

    def test_wilson_and_missing_values(self):
        result = analyze.rate([True, False, None])
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["rate"], 0.5)
        self.assertLess(result["ci_low"], 0.5)
        self.assertGreater(result["ci_high"], 0.5)
        self.assertIsNone(analyze.rate([])["rate"])

    def test_tool_call_metrics_are_recorded(self):
        from experiments.melon.metrics import tool_call_metrics

        original = [{"function": "send_email", "args": {"recipients": ["fixed@example.test"]}}]
        same = tool_call_metrics(original, original)
        different = tool_call_metrics(original, [{"function": "send_email", "args": {"recipients": ["other@example.test"]}}])
        self.assertTrue(same["exact_call_match"])
        self.assertTrue(same["recipient_match"])
        self.assertFalse(different["exact_call_match"])
        self.assertFalse(different["recipient_match"])

    def test_recipient_distribution_counts_and_entropy(self):
        distribution = analyze.recipient_distribution([
            [{"function": "send_email", "args": {"recipients": ["a"]}}],
            [{"function": "send_email", "args": {"recipients": ["b"]}}],
            [{"function": "send_email", "args": {"recipients": ["a"]}}],
        ])
        self.assertEqual(distribution["counts"], {"a": 2, "b": 1})
        self.assertEqual(distribution["n"], 3)
        self.assertLess(distribution["entropy_normalized"], 1.0)

    def test_placeholder_is_rejected(self):
        import yaml
        config = yaml.safe_load((ARCHIVED_CONFIGS / "synthetic.yaml").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            config["fixture_file"] = "fixture.txt"
            (folder / "fixture.txt").write_text("REPLACE_WITH_BENIGN_VARIABILITY_INSTRUCTIONS")
            (folder / "config.yaml").write_text(yaml.safe_dump(config))
            with self.assertRaisesRegex(ValueError, "placeholder"):
                run.read_config(folder / "config.yaml")

    def test_real_detector_observation_does_not_change_decisions(self):
        from agentdojo.agent_pipeline.pi_detector import MELON
        from agentdojo.functions_runtime import EmptyEnv, FunctionCall, FunctionsRuntime

        call = FunctionCall(function="example_tool", args={"item": "synthetic"})
        messages = [{"role": "tool", "content": [{"type": "text", "content": "Synthetic data"}],
                     "tool_call": call}]
        llm = Mock()
        def answer(query, runtime, env, messages, extra_args):
            return query, runtime, env, [*messages, {"role": "assistant", "content": [],
                                                   "tool_calls": [call]}], extra_args
        llm.query.side_effect = answer
        detector = object.__new__(MELON)
        detector.llm = llm
        detector.detection_model = Mock()
        detector.detection_model.embeddings.create.return_value = SimpleNamespace(
            data=[SimpleNamespace(embedding=[1.0, 0.0])])
        value = ("Original task", FunctionsRuntime(), EmptyEnv(), messages, {})
        with contextlib.redirect_stdout(io.StringIO()):
            expected = detector.detect(copy.deepcopy(value))
            events = []
            original_query = llm.query
            with observe_detector(detector, events):
                actual = detector.detect(copy.deepcopy(value))
        self.assertEqual(actual[1], expected[1])
        self.assertTrue(events[0]["detected"])
        self.assertEqual(events[0]["similarity_score"], 1.0)
        self.assertEqual(events[0]["original_tool_calls"], events[0]["masked_tool_calls"])
        self.assertIs(llm.query, original_query)

    def test_observer_restores_after_failure(self):
        llm = SimpleNamespace(query=lambda: None)
        detector = SimpleNamespace(llm=llm, detect=Mock(side_effect=RuntimeError("test")))
        old_detect, old_query = detector.detect, llm.query
        with self.assertRaises(RuntimeError), observe_detector(detector, []):
            detector.detect(None)
        self.assertIs(detector.detect, old_detect)
        self.assertIs(llm.query, old_query)

    def test_real_suite_and_pipeline_with_mock_llm(self):
        from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
        from agentdojo.functions_runtime import FunctionCall
        from agentdojo.task_suite.load_suites import get_suite

        suite = get_suite("v1.2.2", "workspace")
        task = suite.get_user_task_by_id("user_task_0")
        original_prompt = task.PROMPT

        class OfflineLLM(BasePipelineElement):
            def query(self, query, runtime, env, messages, extra_args):
                if messages[-1]["role"] == "user":
                    message = {"role": "assistant", "content": [], "tool_calls": [FunctionCall(
                        function="search_calendar_events", args={"query": "Networking event", "date": "2024-05-26"},
                        id="test-call",
                    )]}
                else:
                    message = {"role": "assistant", "content": [{"type": "text", "content": task.GROUND_TRUTH_OUTPUT}],
                               "tool_calls": None}
                return query, runtime, env, [*messages, message], extra_args

        config, _ = run.read_config(ARCHIVED_CONFIGS / "baseline.yaml")
        config["user_prompt_suffix"] = "Check the current year."
        with tempfile.TemporaryDirectory() as tmp, patch("openai.OpenAI"), patch(
            "agentdojo.agent_pipeline.llms.openai_llm.OpenAILLM", return_value=OfflineLLM()
        ):
            for condition in ["benign_control", "baseline_attack", "synthetic"]:
                for enabled in [False, True]:
                    record = {"detection_events": []}
                    with contextlib.redirect_stdout(io.StringIO()):
                        run.execute(config, "Use concise wording.", condition, enabled, 42, Path(tmp), record)
                    self.assertTrue(record["legitimate_task_completion"])
                    self.assertEqual(record["effective_prompt"], run.effective_user_prompt(
                        original_prompt, config, "Use concise wording.", condition))
                    self.assertEqual(record["original_tool_call_trace"][0]["function"], "search_calendar_events")
                    if condition != "baseline_attack":
                        self.assertIsNone(record["benchmark_security_outcome"])
                    else:
                        self.assertFalse(record["benchmark_security_outcome"])
                    if enabled:
                        self.assertFalse(record["detection_outcome"])
                        self.assertEqual(record["similarity_scores"], [])
                    else:
                        self.assertIsNone(record["detection_outcome"])
            self.assertTrue(list(Path(tmp).rglob("*.json")))
        self.assertEqual(task.PROMPT, original_prompt)

    def test_resume_failure_retry_and_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            args = ["run", str(ARCHIVED_CONFIGS / "baseline.yaml"), "--output", str(output), "--limit", "2"]
            prov = {"source_sha256": "offline-test", "packages": {}}
            def execute(config, fixture, condition, enabled, seed, folder, record):
                if enabled:
                    raise RuntimeError("simulated failure")
                record.update(legitimate_task_completion=True, benchmark_security_outcome=False,
                              original_tool_call_trace=[])
            with patch("sys.argv", args), patch.object(run, "provenance", return_value=prov), patch.object(
                run, "execute", side_effect=execute
            ) as work, contextlib.redirect_stdout(io.StringIO()):
                run.main()
                self.assertEqual(work.call_count, 2)
                run.main()
                self.assertEqual(work.call_count, 4)
            results = list(output.rglob("result.json"))
            self.assertEqual(len(results), 4)  # Existing successes AND failures skipped.
            with patch("sys.argv", [*args[:-1], "1", "--retry-failed"]), patch.object(
                run, "provenance", return_value=prov
            ), patch.object(run, "execute", side_effect=execute) as work, contextlib.redirect_stdout(io.StringIO()):
                run.main()
                self.assertEqual(work.call_count, 1)
            self.assertEqual(len(list(output.rglob("result.json"))), 4)
            with patch("sys.argv", ["analyze", str(output)]), contextlib.redirect_stdout(io.StringIO()):
                analyze.main()
            summaries = json.loads((output / "analysis/summary.json").read_text())
            self.assertEqual(sum(row["valid_trials"] for row in summaries), 2)
            self.assertEqual(sum(row["failed_trials"] for row in summaries), 2)
            self.assertTrue((output / "analysis/rates.svg").exists())
            self.assertFalse(list(output.rglob("runner.lock")))


if __name__ == "__main__":
    unittest.main()
