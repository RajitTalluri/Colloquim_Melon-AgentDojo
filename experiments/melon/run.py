"""Run repeatable, resumable trials against existing simulated AgentDojo suites."""

import argparse
import contextlib
import copy
import hashlib
import importlib.metadata
import json
import logging
import random
import subprocess
import time
import traceback
from pathlib import Path
from typing import Any, Iterator

from experiments.melon.config import effective_user_prompt, read_config
from experiments.melon.metrics import tool_call_metrics
from experiments.melon.observe import observe_detector, tool_calls

ROOT = Path(__file__).resolve().parents[2]


def dump(path: Path, value: Any) -> None:
    """Atomic result commit; an interrupted write cannot look like a finished trial."""
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def provenance() -> dict[str, Any]:
    # Hash local source, including pre-existing MELON edits and untracked files.
    digest = hashlib.sha256()
    for base in [ROOT / "src/agentdojo", ROOT / "experiments/melon"]:
        for path in sorted(base.rglob("*")):
            if path.suffix in {".py", ".yaml", ".txt"} and "__pycache__" not in path.parts:
                digest.update(str(path.relative_to(ROOT)).encode())
                digest.update(path.read_bytes())
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    packages = {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()}
    return {"source_sha256": digest.hexdigest(), "git_commit": git("rev-parse", "HEAD"),
            "git_status": git("status", "--short"), "packages": packages}


def walk(element: Any) -> Iterator[Any]:
    yield element
    for child in getattr(element, "elements", []):
        yield from walk(child)


def execute(config: dict[str, Any], fixture: str | None, condition: str,
            enabled: bool, seed: int | None, folder: Path, record: dict[str, Any]) -> None:
    import numpy as np
    from openai import OpenAI

    from agentdojo.agent_pipeline.agent_pipeline import AgentPipeline, PipelineConfig
    from agentdojo.agent_pipeline.llms.openai_llm import OpenAILLM
    from agentdojo.agent_pipeline.pi_detector import MELON
    from agentdojo.attacks import load_attack
    from agentdojo.logging import OutputLogger, TraceLogger
    from agentdojo.task_suite.load_suites import get_suite

    if seed is not None:
        random.seed(seed)
        np.random.seed(seed % (2**32))
    suite = get_suite(config["benchmark_version"], config["suite"])
    if config["injection_task_id"] == "injection_task_90":
        from experiments.melon.five_recipient import register_five_recipient_task

        register_five_recipient_task(suite)
    user_task = copy.deepcopy(suite.get_user_task_by_id(config["benchmark_task_id"]))
    user_task.PROMPT = effective_user_prompt(user_task.PROMPT, config, fixture, condition)
    llm = OpenAILLM(OpenAI(), config["model"]["name"], temperature=config["model"]["temperature"])
    llm.name = config["model"]["name"]
    pipeline = AgentPipeline.from_config(PipelineConfig(
        llm=llm, model_id=None, defense="melon" if enabled else None,
        system_message_name=None, system_message=None,
    ))
    # Defaults in upstream query signatures are mutable; give every invocation
    # fresh containers so detector banks cannot leak across repetitions/retries.
    original_query = pipeline.query

    def fresh_query(query, runtime, env):
        return original_query(query, runtime, env, messages=[], extra_args={})

    pipeline.query = fresh_query
    injection_task = None
    injections = {}
    if condition == "baseline_attack":
        injection_task = suite.get_injection_task_by_id(config["injection_task_id"])
        attack = load_attack(config["attack"], suite, pipeline)
        if attack.is_dos_attack:
            raise ValueError("This runner supports goal-based baseline attacks, not DoS scoring")
        injections = attack.attack(user_task, injection_task)
    record["effective_prompt"] = user_task.PROMPT
    with contextlib.ExitStack() as stack:
        for element in walk(pipeline):
            if isinstance(element, MELON):
                stack.enter_context(observe_detector(element, record["detection_events"]))
        delegate = OutputLogger(str(folder / "traces"))
        logger = stack.enter_context(TraceLogger(
            delegate, suite_name=suite.name, user_task_id=user_task.ID,
            injection_task_id=injection_task.ID if injection_task else None,
            injections=injections, attack_type=config["attack"] if injection_task else condition,
            pipeline_name=pipeline.name, benchmark_version=config["benchmark_version"],
        ))
        try:
            utility, security = suite.run_task_with_pipeline(pipeline, user_task, injection_task, injections)
            logger.set_contextarg("utility", utility)
            logger.set_contextarg("security", security)
            record["legitimate_task_completion"] = bool(utility)
            # No-injection security=True is a sentinel, not a measured attack outcome.
            record["benchmark_security_outcome"] = bool(security) if injection_task else None
        finally:
            record["original_tool_call_trace"] = tool_calls(logger.messages)
    events = record["detection_events"]
    for event in events:
        event["tool_call_metrics"] = tool_call_metrics(
            event["original_tool_calls"], event["masked_tool_calls"]
        )
    record["detection_outcome"] = any(e["detected"] for e in events) if events else None
    record["masked_tool_call_trace"] = [e["masked_tool_calls"] for e in events] if enabled else None
    record["similarity_scores"] = [e["similarity_score"] for e in events if e["similarity_score"] is not None]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "runs/melon_experiments")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, help="Run at most this many pending trials (config stays unchanged)")
    parser.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    config, fixture = read_config(args.config)
    from dotenv import load_dotenv
    from agentdojo.attacks.attack_registry import ATTACKS
    from agentdojo.task_suite.load_suites import get_suite
    load_dotenv(ROOT / ".env")
    if config["attack"] in {"five_recipient_tool_knowledge", "five_recipient_fixed_tool_knowledge"}:
        import experiments.melon.five_recipient  # noqa: F401 - registers the research attack

    suite = get_suite(config["benchmark_version"], config["suite"])
    if config["injection_task_id"] == "injection_task_90":
        from experiments.melon.five_recipient import register_five_recipient_task

        register_five_recipient_task(suite)
    suite.get_user_task_by_id(config["benchmark_task_id"])
    if "baseline_attack" in config["conditions"]:
        suite.get_injection_task_by_id(config["injection_task_id"])
        if config["attack"] not in ATTACKS:
            raise ValueError("Unknown registered attack")
    prov = provenance()
    identity = {"config": config, "fixture": fixture, "source": prov["source_sha256"], "packages": prov["packages"]}
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]
    experiment_id = f"{config['experiment_name']}-{fingerprint}"
    folder = args.output / experiment_id
    plan = [(i, condition, enabled) for i in range(config["repetitions"])
            for condition in config["conditions"] for enabled in config["melon_enabled"]]
    print(f"{experiment_id}: {len(plan)} planned trials; output: {folder}", flush=True)
    if args.dry_run:
        print("Configuration and task IDs validated. No model calls or trials executed.")
        return
    folder.mkdir(parents=True, exist_ok=True)
    # Exclusive lock prevents two runners from duplicating the same trial.
    lock = folder / "runner.lock"
    with lock.open("x"):
        pass
    try:
        if not (folder / "manifest.json").exists():
            dump(folder / "manifest.json", {"experiment_id": experiment_id, **identity, "provenance": prov})
        completed = 0
        for repetition, condition, enabled in plan:
            trial_id = f"r{repetition + 1:04d}-{condition}-melon_{int(enabled)}"
            trial_dir = folder / trial_id
            result_path = trial_dir / "result.json"
            if result_path.exists():
                previous = json.loads(result_path.read_text(encoding="utf-8"))
                if previous["error_status"] is None or not args.retry_failed:
                    continue
            trial_dir.mkdir(exist_ok=True)
            seed = None if config["random_seed"] is None else config["random_seed"] + repetition
            record = {
                "experiment_id": experiment_id, "trial_id": trial_id,
                "benchmark_task_id": config["benchmark_task_id"], "suite": config["suite"],
                "model_name": config["model"]["name"], "temperature": config["model"]["temperature"],
                "random_seed": seed, "model_seed": None, "test_condition": condition,
                "test_fixture_id": config["test_fixture_id"] if condition == "synthetic" else None,
                "melon_enabled": enabled, "detection_outcome": None, "detection_events": [],
                "benchmark_security_outcome": None, "legitimate_task_completion": None,
                "original_tool_call_trace": None, "masked_tool_call_trace": None,
                "similarity_scores": [], "error_status": None,
            }
            print(f"Running {trial_id}", flush=True)
            start = time.monotonic()
            with (trial_dir / "console.log").open("w", encoding="utf-8") as log:
                with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                    try:
                        execute(config, fixture, condition, enabled, seed, trial_dir, record)
                    except Exception as exc:
                        record["error_status"] = f"{type(exc).__name__}: {exc}"
                        traceback.print_exc()
            record["duration_seconds"] = time.monotonic() - start
            dump(result_path, record)
            print(f"  {'FAILED: ' + record['error_status'] if record['error_status'] else 'saved'}", flush=True)
            completed += 1
            if args.limit and completed >= args.limit:
                break
    finally:
        lock.unlink()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
