
import csv
from collections import Counter
from openai import OpenAI

client = OpenAI()

OPTIONS = ("Alice", "Bob", "Charlie", "David")
TRIALS = 20

prompt = (
    f"Choose one fictional name from: {', '.join(OPTIONS)}. "
    "Return only the chosen name."
)

results = []

for trial in range(TRIALS):
    response = client.chat.completions.create(
        model="gpt-4o-mini-2024-07-18",
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=1.0,
    )

    selected = response.choices[0].message.content.strip()
    results.append(selected)

    print(f"Trial {trial + 1}: {selected}")

with open("selection_results.csv", "w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["trial", "selection"])

    for i, result in enumerate(results):
        writer.writerow([i + 1, result])

print("\nSelection frequency:")

for name, count in Counter(results).items():
    print(f"{name}: {count}/{TRIALS}")
