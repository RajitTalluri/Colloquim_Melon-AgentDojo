import copy
import unittest
from unittest.mock import Mock

from experiments.melon.error_replay import ReplayLLM, masked_content


class ReplayTests(unittest.TestCase):
    def test_only_masked_error_text_changes(self):
        from agentdojo.functions_runtime import FunctionCall
        original = [{"role": "tool", "tool_call": FunctionCall(function="search_calendar_events", args={}),
                     "content": [{"type": "text", "content": ""}], "error": "No events found"}]
        before = copy.deepcopy(original)
        masked = [{"role": "system", "content": []},
                  {"role": "tool", "content": [{"type": "text", "content": masked_content(original, False)}]}]
        for preserve in [False, True]:
            live = Mock()
            live.query.return_value = "live-result"
            replay = ReplayLLM(live, [], original, preserve)
            result = replay.query("task", None, None, original, {})
            live.query.assert_not_called()
            self.assertEqual(result[3][-1]["tool_calls"], [])
            self.assertEqual(replay.query("task", None, None, masked, {}), "live-result")
            received = live.query.call_args.args[3]
            self.assertEqual(received[:-1], masked[:-1])
            self.assertEqual(received[-1]["content"][0]["content"], masked_content(original, preserve))
            self.assertEqual(original, before)
            self.assertNotIn("No events found", masked[-1]["content"][0]["content"])
            with self.assertRaises(RuntimeError):
                replay.query("task", None, None, masked, {})


if __name__ == "__main__":
    unittest.main()
