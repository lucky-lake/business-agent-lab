---
type: Reference
title: Lab conventions
description: Rules that apply across the lab exercises, each linked to the file that states it.
---

# Lab conventions

- **Work from the lab root.** Commands and Claude Code sessions start in `business-agent-lab/` ([week-05/README.md](../week-05/README.md), [week-06/prompts.md](../week-06/prompts.md), [week-07/knowledge-bundle-exercise.md](../week-07/knowledge-bundle-exercise.md)).
- **One key file, never committed.** The key lives in the root `.env`; check with `git check-ignore .env` before committing ([week-05/README.md](../week-05/README.md), [week-07/README.md](../week-07/README.md)). Code never prints the key ([week-05/model_api.py](../week-05/model_api.py)). Agents should not open `.env`.
- **Activate `.venv` in each new terminal** ([week-05/README.md](../week-05/README.md)).
- **Data files are read-only.** The campaign review must not edit the data file ([week-06/analysis-method.md](../week-06/analysis-method.md)). `save_note` only adds new files under `week-05/notes/` ([week-05/tools.py](../week-05/tools.py)).
- **Tool errors are reported, not hidden.** The assistant's system prompt says not to invent a result when a tool fails ([week-05/03_assistant.py](../week-05/03_assistant.py)).
- **The student explains the code.** Claude Code may be used for the Week 05 exercise, but the student explains what the code does ([week-05/README.md](../week-05/README.md)).
- **Verify outputs by hand.** Check a model's currency answer against amount × rate ([week-05/README.md](../week-05/README.md)); check each campaign report against a hand calculation ([week-06/README.md](../week-06/README.md)).
- **Synthetic or fictional data only** in the week exercises ([week-06/README.md](../week-06/README.md), [week-07/README.md](../week-07/README.md)).
- **`drip-coffee/` has its own rules** (no external LLM APIs, sourced constants, etc.); read [drip-coffee/CLAUDE.md](../drip-coffee/CLAUDE.md) before working there.
- **`taste-map/` has its own rules** (sources checked before use, thresholds in one file, saved Jev answers, etc.); read [taste-map/CLAUDE.md](../taste-map/CLAUDE.md) before working there.
