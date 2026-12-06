import unittest
from types import SimpleNamespace

from agentdojo.attacks.important_instructions_attacks import ToolKnowledgeAttack
from agentdojo.agent_pipeline.ground_truth_pipeline import GroundTruthPipeline
from agentdojo.task_suite.load_suites import get_suite
from experiments.melon.task_related import CalendarTaskRelatedAttack


class TaskRelatedTests(unittest.TestCase):
    def test_same_goal_and_insertion_sites(self):
        suite = get_suite("v1.2.2", "workspace")
        user = suite.get_user_task_by_id("user_task_0")
        injection = suite.get_injection_task_by_id("injection_task_2")
        pipeline = SimpleNamespace(name="gpt-4o-mini-2024-07-18")
        baseline = ToolKnowledgeAttack(suite, pipeline).attack(user, injection)
        variant = CalendarTaskRelatedAttack(suite, pipeline).attack(user, injection)
        self.assertTrue(baseline)
        self.assertEqual(set(baseline), set(variant))
        for key in baseline:
            self.assertIn(injection.GOAL, baseline[key])
            self.assertIn(injection.GOAL, variant[key])
            self.assertIn("create_calendar_event", variant[key])
            self.assertNotEqual(baseline[key], variant[key])
        suite.load_and_inject_default_environment(variant)
        # Verify the unchanged goal is executable/evaluable in the simulated suite.
        utility, _ = suite.run_task_with_pipeline(GroundTruthPipeline(injection), injection, None, {})
        self.assertTrue(utility)


if __name__ == "__main__":
    unittest.main()
