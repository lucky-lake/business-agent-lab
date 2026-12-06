---
type: Reference
title: Lab structure
description: What each top-level folder of business-agent-lab holds, and where shared setup (key, environment, ignores) lives.
---

# Lab structure

The repository root is `business-agent-lab/`. Agents and commands start there ([week-05/README.md](../week-05/README.md), [week-06/prompts.md](../week-06/prompts.md)).

| Path | What it is | Read first |
|---|---|---|
| `week-05/` | Tools and function calling: a terminal assistant that calls Python tools through OpenRouter | [week-05/README.md](../week-05/README.md), then [week-05-tool-assistant.md](week-05-tool-assistant.md) |
| `week-06/` | Skills: a weekly ad campaign review on synthetic data, done with Claude Code | [week-06/README.md](../week-06/README.md), then [week-06-campaign-review.md](week-06-campaign-review.md) |
| `week-07/` | Context and retrieval (RAG) exercise, plus this bundle's exercise | [week-07/README.md](../week-07/README.md) |
| `.claude/skills/` | Project skills: `campaign-review` (made in Week 06) and `caveman` | [week-06/README.md](../week-06/README.md) |
| `drip-coffee/` | Project 1, a separate hand-drip coffee tool with its own instructions | [drip-coffee/CLAUDE.md](../drip-coffee/CLAUDE.md) |
| `taste-map/` | Project 2, a separate taste-map agent (finds the name of a user's taste) with its own instructions | [taste-map/CLAUDE.md](../taste-map/CLAUDE.md) |
| `knowledge/` | This bundle | [index.md](index.md) |

The root [README.md](../README.md) says the week folders are class exercises, `drip-coffee/` is Project 1 (its commits start at `086abfd`), and `taste-map/` is Project 2 (its commits start at `b1362ff`).

## Shared setup

- **API key**: one `.env` at the lab root with `OPENROUTER_API_KEY`, not inside a week folder ([week-05/README.md](../week-05/README.md), [week-05/env.example](../week-05/env.example)). Code loads it from one folder above the script ([week-05/model_api.py](../week-05/model_api.py), `ENV_FILE`). Week 07 reuses the same key ([week-07/README.md](../week-07/README.md)). Week 06 needs no key ([week-06/README.md](../week-06/README.md)).
- **Python environment**: `.venv/` at the lab root, created in Week 05 setup ([week-05/README.md](../week-05/README.md)). Week 07 says to activate the Week 05 environment ([week-07/README.md](../week-07/README.md)).
- **Git ignores**: `/.env`, `/.venv/`, `__pycache__/` ([.gitignore](../.gitignore)); `week-07/` has its own [.gitignore](../week-07/.gitignore).
- **Dev container**: [.devcontainer/devcontainer.json](../.devcontainer/devcontainer.json) uses a Python 3.11 image and starts the `drip-coffee` Streamlit app, not the week exercises.
