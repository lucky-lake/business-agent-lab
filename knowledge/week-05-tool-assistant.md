---
type: Reference
title: "Week 05: tool-calling assistant"
description: Where the Week 05 programs and tools are defined, how they are run, and how a new tool is added.
---

# Week 05: tool-calling assistant

Setup, run commands, exercise, and troubleshooting are in [week-05/README.md](../week-05/README.md). This page maps the code.

## Files

| File | Role |
|---|---|
| [01_model_request.py](../week-05/01_model_request.py) | One request to the model, written out in full (endpoint, messages, response) |
| [02_calculator_call.py](../week-05/02_calculator_call.py) | One calculator tool call; pauses for Enter before running the function |
| [03_assistant.py](../week-05/03_assistant.py) | Interactive assistant with all tools; type `exit` to quit |
| [tools.py](../week-05/tools.py) | Tool definitions (dicts sent to the model) and the Python functions that do the work |
| [model_api.py](../week-05/model_api.py) | `request_model()`: sends requests to OpenRouter, retries on HTTP 429, reads the key from the root `.env` |
| [requirements.txt](../week-05/requirements.txt) | `requests`, `python-dotenv` |

## Running (as documented, not tested here)

From the lab root, with `.venv` active ([week-05/README.md](../week-05/README.md), "Run"):

```sh
python week-05/03_assistant.py
```

The same pattern runs `01_model_request.py` and `02_calculator_call.py`. Each script's docstring also says "Run from the project root".

## Tools and registration

- Defined in [tools.py](../week-05/tools.py): `calculator`, `read_schedule` (reads `week-05/data/schedule.json`), `search_wikipedia`, `save_note` (writes to `week-05/notes/`, never overwrites), `convert_currency` (Frankfurter rate service).
- Registered in [03_assistant.py](../week-05/03_assistant.py): definitions in `TOOLS`, functions in `FUNCTIONS`. `MAX_ROUNDS = 5` limits tool rounds per user message.
- A new tool needs three parts: the function, its definition with a matching `"name"`, and entries in `TOOLS` and `FUNCTIONS` ([week-05/README.md](../week-05/README.md), "If you finish early").

## Model

Default model is set in [model_api.py](../week-05/model_api.py) (`DEFAULT_MODEL`); `OPENROUTER_MODEL` in `.env` overrides it without a code change. `01_model_request.py` repeats the same default.
