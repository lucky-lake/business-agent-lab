---
type: Reference
title: Source notes
description: Mismatches between instructions and current files, and claims in this bundle that were not verified by running anything.
---

# Source notes

Recorded on 2026-11-05 when the bundle was created. Nothing was run; commands in this bundle are as documented.

## Instructions vs. current files

- **Week 05 exercise already done.** [week-05/README.md](../week-05/README.md) asks the student to add `convert_currency` and `CONVERT_CURRENCY`. Both already exist in [tools.py](../week-05/tools.py) and are registered in [03_assistant.py](../week-05/03_assistant.py). The "Add two things here" comment in `tools.py` is still there. Treat the code as current.
- **Week 06 automatic-selection report missing.** [prompts.md](../week-06/prompts.md) prompt 5 saves `week-06/reports/2026-10-19-auto.md`; only `2026-10-05.md` and `2026-10-19.md` exist. Why is not recorded.
- **`python` vs `python3`.** Week 05 docs use `python` inside `.venv` ([week-05/README.md](../week-05/README.md)); the skill and Week 07 use `python3` ([SKILL.md](../.claude/skills/campaign-review/SKILL.md), [week-07/README.md](../week-07/README.md)). Neither form was run for this bundle.
- **Python versions.** The dev container uses Python 3.11 ([devcontainer.json](../.devcontainer/devcontainer.json)); `drip-coffee` says Python 3.12 ([drip-coffee/CLAUDE.md](../drip-coffee/CLAUDE.md)). The week exercises name no version beyond "Python 3".

## Not inspected

`.env`, `.venv/`, caches, `week-07/rag-documents/`, the CSV and schedule data, and `drip-coffee/` beyond its `CLAUDE.md` header.
