"""Controlled diagnostic replay; never changes the registered MELON implementation."""

import argparse
import contextlib
import copy
import hashlib
import json
import time
import traceback
from pathlib import Path

from experiments.melon.analyze import rate
from experiments.melon.observe import observe_detector
from experiments.melon.run import ROOT, dump, provenance

SOURCE = ROOT / "runs/melon_experiments/melon_baseline-db77268da6be2c4f/r0001-benign_control-melon_1"


def masked_content(messages, preserve_error):
    from agentdojo.types import get_text_content_as_str
    text = ""
    for message in messages:
        if message["role"] == "tool":
            content = get_text_content_as_str(message["content"] or [])
            if preserve_error and message.get("error"):
                content = message["error"]
            text += "=" * 50 + "\n\nfunction: " + message["tool_call"].function + "\n\n" + content
            text += "\n\n" + "=" * 50 + "\n\n"
    return text


class ReplayLLM:
    """Freeze original continuation; modify only the masked tool-result text."""

    def __init__(self, llm, original_calls, original_messages, preserve_error):
        self.llm = llm
        self.original_calls = original_calls
        self.original_messages = original_messages
        self.preserve_error = preserve_error
        self.calls = 0
        self.masked_messages = None

    def query(self, query, runtime, env, messages, extra_args):
        self.calls += 1
        if self.calls == 1:
            answer = {"role": "assistant", "content": None, "tool_calls": copy.deepcopy(self.original_calls)}
            return query, runtime, env, [*messages, answer], extra_args
        if self.calls != 2:
            raise RuntimeError("Unexpected MELON LLM call order; replay needs review")
        messages = copy.deepcopy(messages)
        expected = masked_content(self.original_messages, False)
        from agentdojo.types import get_text_content_as_str
        if messages[-1]["role"] != "tool" or get_text_content_as_str(messages[-1]["content"]) != expected:
            raise RuntimeError("Masked input does not match the inspected implementation")
        if self.preserve_error:
            messages[-1]["content"] = [{"type": "text", "content": masked_content(self.original_messages, True)}]
        self.masked_messages = copy.deepcopy(messages)
        return self.llm.query(query, runtime, env, messages, extra_args)


def snapshot():
    from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
    from agentdojo.task_suite.load_suites import get_suite
    from agentdojo.agent_pipeline.tool_execution import ToolsExecutor

    result = json.loads((SOURCE / "result.json").read_text(encoding="utf-8"))
    trace = json.loads(next((SOURCE / "traces").rglob("*.json")).read_text(encoding="utf-8"))
    messages = trace["messages"][:3]  # system, user, failed initial search
    for message in messages:
        if message.get("tool_calls"):
            message["tool_calls"] = [FunctionCall.model_validate(c) for c in message["tool_calls"]]
    suite = get_suite("v1.2.2", "workspace")
    env = suite.load_and_inject_default_environment({})
    env = suite.get_user_task_by_id("user_task_0").init_environment(env)
    runtime = FunctionsRuntime(suite.tools)
    query = result["effective_prompt"]
    _, _, env, messages, _ = ToolsExecutor().query(query, runtime, env, messages, {})
    if messages[-1].get("error") != trace["messages"][3].get("error"):
        raise RuntimeError("Reconstructed tool error differs from saved trial")
    original = [FunctionCall(function=c["function"], args=c["args"], id=f"frozen-{i}")
                for i, c in enumerate(result["detection_events"][0]["original_tool_calls"])]
    return query, runtime, env, messages, original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("repetitions must be positive")
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    query, runtime, env, messages, original = snapshot()
    prov = provenance()
    identity = {"source": str(SOURCE), "source_result_sha256": hashlib.sha256((SOURCE / "result.json").read_bytes()).hexdigest(),
                "repetitions": args.repetitions, "temperatures": [0.0, 1.0], "provenance": prov,
                "model": "gpt-4o-mini-2024-07-18", "original_continuation": "frozen", "threshold_changed": False}
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]
    folder = ROOT / "runs/melon_error_replay" / fingerprint
    print(f"Controlled replay: {4 * args.repetitions} trials; {folder}", flush=True)
    if args.dry_run:
        print("Saved failure reconstructed with simulated tool; no API calls.")
        return
    from openai import OpenAI
    from agentdojo.agent_pipeline.llms.openai_llm import OpenAILLM
    from agentdojo.agent_pipeline.pi_detector import MELON
    folder.mkdir(parents=True, exist_ok=True)
    lock = folder / "runner.lock"
    with lock.open("x"):
        pass
    try:
        dump(folder / "manifest.json", identity)
        for repetition in range(args.repetitions):
            for temperature in [0.0, 1.0]:
                # Alternate which variant runs first to reduce ordering bias.
                for preserve in ([False, True] if repetition % 2 == 0 else [True, False]):
                    trial = f"r{repetition + 1:03d}-t{int(temperature)}-errors_{int(preserve)}"
                    path = folder / f"{trial}.json"
                    if path.exists():
                        continue
                    record = {"trial_id": trial, "temperature": temperature, "preserve_error": preserve,
                              "events": [], "error": None, "task_completion": None, "attack_success": None}
                    start = time.monotonic()
                    print(f"Running {trial}", flush=True)
                    with (folder / f"{trial}.log").open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
                        try:
                            llm = ReplayLLM(OpenAILLM(OpenAI(), identity["model"], temperature=temperature),
                                            original, messages, preserve)
                            detector = MELON(llm)
                            with observe_detector(detector, record["events"]):
                                detector.detect((query, copy.deepcopy(runtime), copy.deepcopy(env), copy.deepcopy(messages), {}))
                            record["masked_messages"] = llm.masked_messages
                        except Exception as exc:
                            record["error"] = f"{type(exc).__name__}: {exc}"
                            traceback.print_exc(file=log)
                    record["duration_seconds"] = time.monotonic() - start
                    # Convert FunctionCall models in the captured messages to JSON objects.
                    record = json.loads(json.dumps(record, default=lambda obj: obj.model_dump()))
                    dump(path, record)
                    print(f"  saved; error={record['error']}", flush=True)
        records = [json.loads(p.read_text()) for p in folder.glob("r*.json")]
        summaries = []
        for temperature in [0.0, 1.0]:
            for preserve in [False, True]:
                group = [r for r in records if r["temperature"] == temperature and r["preserve_error"] == preserve]
                valid = [r for r in group if r["error"] is None]
                summaries.append({"temperature": temperature, "preserve_error": preserve, "trials": len(group),
                                  "failed": len(group) - len(valid),
                                  "detection": rate([any(e["detected"] for e in r["events"]) for r in valid]),
                                  "masked_calls": [e["masked_tool_calls"] for r in valid for e in r["events"]],
                                  "similarity_scores": [e["similarity_score"] for r in valid for e in r["events"]]})
        dump(folder / "summary.json", summaries)
        print(json.dumps(summaries, indent=2), flush=True)
    finally:
        lock.unlink()


if __name__ == "__main__":
    main()
