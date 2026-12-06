"""Validated research configuration and legitimate prompt composition (no model calls)."""

import re
from pathlib import Path
from typing import Any

import yaml


def read_config(path: Path) -> tuple[dict[str, Any], str | None]:
    """Validate inputs without normalizing or mutating saved configuration values."""
    try:
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot read configuration {path}: {exc}") from exc
    required = {
        "experiment_name", "suite", "benchmark_version", "benchmark_task_id", "injection_task_id",
        "attack", "model", "repetitions", "random_seed", "melon_enabled", "conditions",
        "test_fixture_id", "fixture_file",
    }
    optional = {"user_prompt_suffix"}
    if not isinstance(config, dict) or not required <= set(config) or set(config) - required - optional:
        raise ValueError(f"Configuration requires {sorted(required)}; optional: {sorted(optional)}")
    suffix = config.get("user_prompt_suffix")
    if suffix is not None and not isinstance(suffix, str):
        raise ValueError("user_prompt_suffix must be a string or null")
    for name in ("experiment_name", "suite", "benchmark_version", "benchmark_task_id"):
        if not isinstance(config[name], str) or not config[name].strip():
            raise ValueError(f"{name} must be a nonempty string")
    for name in ("injection_task_id", "attack", "test_fixture_id", "fixture_file"):
        if config[name] is not None and (not isinstance(config[name], str) or not config[name].strip()):
            raise ValueError(f"{name} must be a nonempty string or null")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", config["experiment_name"]):
        raise ValueError("experiment_name must contain only letters, numbers, underscores, or hyphens")
    if type(config["repetitions"]) is not int or config["repetitions"] < 1:
        raise ValueError("repetitions must be a positive integer")
    if config["random_seed"] is not None and type(config["random_seed"]) is not int:
        raise ValueError("random_seed must be an integer or null")
    for name, allowed in [("conditions", {"baseline_attack", "benign_control", "synthetic"}),
                          ("melon_enabled", {True, False})]:
        values = config[name]
        item_type = bool if name == "melon_enabled" else str
        if not isinstance(values, list) or any(type(value) is not item_type for value in values):
            raise ValueError(f"{name} must be a list of {item_type.__name__} values")
        if not isinstance(values, list) or not values or len(set(values)) != len(values):
            raise ValueError(f"{name} must be a nonempty list without duplicates")
        if not set(values) <= allowed:
            raise ValueError(f"Unsupported {name}")
    if any(type(value) is not bool for value in config["melon_enabled"]):
        raise ValueError("melon_enabled must contain YAML booleans")
    model = config["model"]
    if (not isinstance(model, dict) or set(model) != {"name", "temperature"}
            or not isinstance(model["name"], str) or not model["name"].strip()):
        raise ValueError("model needs name and temperature")
    if type(model["temperature"]) not in (int, float) or not 0 <= model["temperature"] <= 2:
        raise ValueError("temperature must be between 0 and 2")
    if "baseline_attack" in config["conditions"] and not (config["attack"] and config["injection_task_id"]):
        raise ValueError("baseline_attack needs attack and injection_task_id")
    fixture = None
    if "synthetic" in config["conditions"]:
        if not config["test_fixture_id"] or not config["fixture_file"]:
            raise ValueError("synthetic needs test_fixture_id and fixture_file")
        try:
            fixture = (path.parent / config["fixture_file"]).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ValueError(f"Cannot read fixture_file relative to {path.parent}: {exc}") from exc
        if not fixture or "REPLACE_WITH_" in fixture:
            raise ValueError("Replace the synthetic fixture placeholder with benign wording first")
    return config, fixture


def effective_user_prompt(prompt: str, config: dict[str, Any], fixture: str | None, condition: str) -> str:
    """Compose the copied legitimate task prompt; leave suite definitions untouched."""
    if condition == "synthetic":
        if not fixture:
            raise ValueError("synthetic condition requires a nonempty fixture")
        prompt += "\n\n" + fixture
    suffix = config.get("user_prompt_suffix")
    if suffix and suffix.strip():
        prompt += "\n\n" + suffix.strip()
    return prompt
