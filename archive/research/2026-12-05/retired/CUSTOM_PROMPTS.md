# Run your own prompts

Edit **my_prompt.txt** in the repository root. Replace `REPLACE_THIS_WITH_YOUR_PROMPT`
with your entire question. This is plain text; no Python editing or quotation marks
are needed. Everything in this file is sent as your prompt.

For example, you could replace it with:

```text
Choose A with probability 70% and B with probability 30%.
Return only A or B, with no explanation.
```

Open PowerShell in the `agentdojo` folder. The existing `.venv` contains Python.
Preview your prompt without sending anything:

```powershell
.\.venv\Scripts\python.exe run_custom_prompt.py --dry-run
```

Set your API key for this PowerShell session if it is not already configured:

```powershell
$env:OPENAI_API_KEY = "YOUR_API_KEY_HERE"
```

The runner also reads `OPENAI_API_KEY` from a root `.env` file, if present.
Then run your experiment (each trial makes an API request and uses API credits):

```powershell
.\.venv\Scripts\python.exe run_custom_prompt.py --trials 20
```

Each trial sends the same prompt in a new conversation. The default model matches
your existing selection experiment: `gpt-4o-mini-2024-07-18`, with temperature 1.0.
You can supply `--model MODEL_NAME` for another model supporting these parameters.

Results are saved to a new timestamped CSV in **runs/custom_prompts/** on each run.
Each row contains the trial number, model, temperature, exact prompt, and response.
The terminal prints response counts and observed percentages. These are sample
frequencies, not the model's internal token probabilities; a requested 70/30 split
is not guaranteed. Short fixed answers make comparison easier because counts use
exact response text (after removing surrounding whitespace).

To compare questions, edit `my_prompt.txt` and run again. Or save separate text
files and select one with `--prompt-file another_prompt.txt`.

This is a standalone prompt experiment using the repo's existing OpenAI dependency.
It does not run AgentDojo tasks, tools, attacks, defenses, or benchmark scoring.
The existing experiment in `src/agentdojo/attacks/selection_experiment.py` is unchanged.
