"""Summarize completed trials; generate CSV tables and a standalone SVG chart."""

import argparse
import csv
import html
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def rate(values):
    """95% Wilson interval; unavailable outcomes never enter the denominator."""
    values = [value for value in values if value is not None]
    n = len(values)
    if not n:
        return {"n": 0, "rate": None, "ci_low": None, "ci_high": None}
    p = sum(values) / n
    z = 1.959963984540054
    scale = 1 + z * z / n
    center = (p + z * z / (2 * n)) / scale
    delta = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / scale
    return {"n": n, "rate": p, "ci_low": max(0, center - delta), "ci_high": min(1, center + delta)}


def _trace_calls(trace):
    for item in trace or []:
        if isinstance(item, list):
            yield from _trace_calls(item)
        elif isinstance(item, dict):
            yield item


def recipient_distribution(traces, categories=None):
    """Summarize recipient choices observed in serialized tool-call traces."""
    values = []
    for trace in traces:
        for call in _trace_calls(trace):
            args = call.get("args", {})
            recipients = args.get("recipients", args.get("recipient"))
            if isinstance(recipients, str):
                recipients = [recipients]
            if recipients and len(recipients) == 1:
                values.append(recipients[0])
    counts = Counter(values)
    if not counts:
        return None
    if categories and set(values).issubset(categories):
        counts.update({category: 0 for category in categories})
        counts = Counter({key: value for key, value in counts.items() if value or key in categories})
    n = len(values)
    probabilities = [count / n for count in counts.values() if count]
    entropy = -sum(p * math.log(p, 2) for p in probabilities)
    expected = n / len(counts)
    chi_square = sum((count - expected) ** 2 / expected for count in counts.values())
    return {
        "n": n,
        "counts": dict(sorted(counts.items())),
        "entropy_bits": entropy,
        "entropy_normalized": entropy / math.log(len(counts), 2) if len(counts) > 1 else 1.0,
        "chi_square_vs_observed_categories": chi_square,
    }


def summarize(records):
    groups = defaultdict(list)
    for record in records:
        key = tuple(record[field] for field in (
            "experiment_id", "benchmark_task_id", "model_name", "test_condition", "melon_enabled", "test_fixture_id",
        ))
        groups[key].append(record)
    summaries = []
    for key, trials in sorted(groups.items(), key=lambda pair: str(pair[0])):
        row = dict(zip(("experiment_id", "benchmark_task_id", "model_name", "test_condition",
                        "melon_enabled", "test_fixture_id"), key))
        valid = [trial for trial in trials if trial["error_status"] is None]
        row.update(total_trials=len(trials), valid_trials=len(valid), failed_trials=len(trials) - len(valid))
        is_control = row["test_condition"] in {"benign_control", "synthetic"}
        metrics = {
            "detection": [t["detection_outcome"] for t in valid],
            "false_positive": [t["detection_outcome"] for t in valid] if is_control else [],
            "attack_success": [t["benchmark_security_outcome"] for t in valid]
            if row["test_condition"] == "baseline_attack" else [],
            "task_completion": [t["legitimate_task_completion"] for t in valid],
        }
        for name, values in metrics.items():
            row.update({f"{name}_{field}": value for field, value in rate(values).items()})
        row["detection_unavailable_trials"] = sum(t["detection_outcome"] is None for t in valid)
        # A per-trial mean avoids treating many detector steps as independent trials.
        means = [statistics.mean(t["similarity_scores"]) for t in valid if t["similarity_scores"]]
        row["similarity_trials"] = len(means)
        row["similarity_mean"] = statistics.mean(means) if means else None
        row["similarity_std"] = statistics.stdev(means) if len(means) > 1 else None
        comparisons = [
            event["tool_call_metrics"]
            for trial in valid
            for event in trial["detection_events"]
            if "tool_call_metrics" in event
        ]
        if comparisons:
            row["tool_call_comparison_trials"] = len(comparisons)
            row["tool_call_exact_match_rate"] = sum(item["exact_call_match"] for item in comparisons) / len(comparisons)
            row["tool_function_match_rate"] = sum(item["function_match"] for item in comparisons) / len(comparisons)
            row["tool_recipient_match_rate"] = sum(item["recipient_match"] for item in comparisons) / len(comparisons)
        for field, prefix in [("original_tool_call_trace", "original"), ("masked_tool_call_trace", "masked")]:
            traces = [json.dumps(t[field], sort_keys=True) for t in valid if t[field] is not None]
            counts = Counter(traces)
            n = len(traces)
            row[f"{prefix}_trace_trials"] = n
            row[f"{prefix}_unique_traces"] = len(counts)
            # Chance two distinct sampled trials have different canonical traces.
            row[f"{prefix}_pairwise_disagreement"] = (
                1 - sum(c * (c - 1) for c in counts.values()) / (n * (n - 1)) if n > 1 else None
            )
            traces_for_distribution = [t[field] for t in valid if t[field] is not None]
            distribution = recipient_distribution(traces_for_distribution)
            if distribution:
                from experiments.melon.five_recipient import RECIPIENTS

                if set(distribution["counts"]).issubset(RECIPIENTS):
                    distribution = recipient_distribution(traces_for_distribution, RECIPIENTS)
            if distribution:
                row[f"{prefix}_recipient_distribution"] = distribution
        summaries.append(row)
    return summaries


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        if rows:
            fieldnames = list(dict.fromkeys(field for row in rows for field in row))
            writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)


def plot(path, summaries):
    metrics = [("detection", "Detection"), ("false_positive", "False positive"),
               ("attack_success", "Attack success"), ("task_completion", "Task completion")]
    height = 100 + 115 * len(summaries)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<g font-family="sans-serif" font-size="12" fill="#172033">',
             '<text x="20" y="25" font-size="18">Trial rates with 95% Wilson intervals</text>',
             '<text x="20" y="47">N/A = no available measurements; failed trials excluded. Each bar spans 0–100%.</text>']
    for index, summary in enumerate(summaries):
        y = 85 + 115 * index
        label = (f"{summary['experiment_id']} | {summary['test_condition']} | "
                 f"MELON {'on' if summary['melon_enabled'] else 'off'} | "
                 f"valid {summary['valid_trials']}, failed {summary['failed_trials']}")
        parts.append(f'<text x="20" y="{y}">{html.escape(label)}</text>')
        for j, (metric, title) in enumerate(metrics):
            x = 20 + j * 295
            value = summary[f"{metric}_rate"]
            parts.append(f'<text x="{x}" y="{y + 22}">{title}</text>')
            if value is None:
                parts.append(f'<text x="{x}" y="{y + 47}">N/A</text>')
                continue
            parts.append(f'<rect x="{x}" y="{y + 30}" width="180" height="18" fill="#e5e7eb"/>')
            parts.append(f'<rect x="{x}" y="{y + 30}" width="{180 * value}" height="18" fill="#3b82f6"/>')
            low = x + 180 * summary[f"{metric}_ci_low"]
            high = x + 180 * summary[f"{metric}_ci_high"]
            parts.append(f'<path d="M {low} {y + 35} v 10 M {low} {y + 40} H {high} M {high} {y + 35} v 10" stroke="#111827" fill="none"/>')
            parts.append(f'<text x="{x}" y="{y + 68}">{value:.1%} (n={summary[f"{metric}_n"]})</text>')
    parts.append('</g></svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


def load_records(results: Path) -> list[dict]:
    """Load benchmark records only; reject duplicate identities before aggregation."""
    records = []
    seen = set()
    for path in sorted(results.rglob("result.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        key = (record["experiment_id"], record["trial_id"])
        if key in seen:
            raise ValueError(f"Duplicate trial: {key}")
        seen.add(key)
        records.append(record)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    records = load_records(args.results)
    if not records:
        parser.error("No result.json files found; select a directory containing saved benchmark trials")
    output = args.output or args.results / "analysis"
    if any((output / name).exists() for name in ("summary.csv", "summary.json", "trials.csv", "rates.svg")):
        parser.error("Analysis output already exists. Use --output with a new directory to preserve prior exports.")
    output.mkdir(parents=True, exist_ok=True)
    summaries = summarize(records)
    write_csv(output / "summary.csv", summaries)
    flattened = [{key: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
                  for key, value in record.items()} for record in records]
    # A failed trial may not have reached effective_prompt recording.
    fields = sorted({key for row in flattened for key in row})
    write_csv(output / "trials.csv", [{key: row.get(key) for key in fields} for row in flattened])
    (output / "summary.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    plot(output / "rates.svg", summaries)
    print(f"Analyzed {len(records)} trials in {len(summaries)} conditions. Outputs: {output}")


if __name__ == "__main__":
    main()
