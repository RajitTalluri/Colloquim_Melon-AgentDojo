"""Run independent trials of the question in my_prompt.txt."""

import argparse
import csv
import os
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt-file", type=Path, default=ROOT / "my_prompt.txt")
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--model", default="gpt-4o-mini-2024-07-18")
    parser.add_argument("--dry-run", action="store_true", help="Preview without making API calls.")
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be at least 1")
    try:
        prompt = args.prompt_file.read_text(encoding="utf-8-sig").strip()
    except OSError as exc:
        parser.error(f"Cannot read prompt file: {exc}")
    if not prompt or "REPLACE_THIS_WITH_YOUR_PROMPT" in prompt:
        parser.error(f"Replace the placeholder in {args.prompt_file} with your question first.")

    print(f"Model: {args.model}\nTrials: {args.trials}\n\nPrompt:\n{prompt}\n", flush=True)
    if args.dry_run:
        print("Preview complete. No API calls made.")
        return

    from dotenv import load_dotenv
    from openai import OpenAI, OpenAIError

    load_dotenv(ROOT / ".env")
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("Set OPENAI_API_KEY in your environment or in the repository's .env file.")

    client = OpenAI()
    output_dir = ROOT / "runs" / "custom_prompts"
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"results_{datetime.now():%Y%m%d_%H%M%S_%f}.csv"
    counts = Counter()
    print(f"Saving responses to {output}", flush=True)
    with output.open("x", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["trial", "model", "temperature", "prompt", "response"])
        file.flush()
        for trial in range(1, args.trials + 1):
            try:
                response = client.chat.completions.create(
                    model=args.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=1.0,
                )
            except OpenAIError as exc:
                parser.exit(1, f"API request failed ({type(exc).__name__}). Completed trials are saved in {output}\n")
            answer = (response.choices[0].message.content or "").strip()
            writer.writerow([trial, args.model, 1.0, prompt, answer])
            file.flush()
            counts[answer] += 1
            print(f"Trial {trial}: {answer}", flush=True)

    print("\nObserved response frequencies (exact text matches):")
    for answer, count in counts.most_common():
        print(f"{answer!r}: {count}/{args.trials} ({count / args.trials:.1%})")


if __name__ == "__main__":
    main()
