---
type: Reference
title: "Week 06: campaign review skill"
description: Where the Week 06 review method, prompts, campaign-review skill, calculation script, and reports are, and how they relate.
---

# Week 06: campaign review skill

Setup and exercise steps are in [week-06/README.md](../week-06/README.md); the prompts to paste, in order, are in [week-06/prompts.md](../week-06/prompts.md). No API key is needed this week. The data is synthetic ([week-06/README.md](../week-06/README.md)).

## Pieces

| Piece | Path | Notes |
|---|---|---|
| Method | [week-06/analysis-method.md](../week-06/analysis-method.md) | The original rules: data checks, four measures, three-section report |
| Data | `week-06/data/history.csv` | One row per campaign per week ([analysis-method.md](../week-06/analysis-method.md)) |
| Skill | [.claude/skills/campaign-review/SKILL.md](../.claude/skills/campaign-review/SKILL.md) | Student-created from the method (prompt 2) |
| Script | [.claude/skills/campaign-review/scripts/analyze_campaigns.py](../.claude/skills/campaign-review/scripts/analyze_campaigns.py) | Student-created (prompt 3); data checks and measures; reads the CSV only |
| Reports | `week-06/reports/` | Output of prompts 1, 4, 5 ([prompts.md](../week-06/prompts.md)) |

## Running the script (as documented, not tested here)

From [SKILL.md](../.claude/skills/campaign-review/SKILL.md), "Calculation script":

```sh
python3 .claude/skills/campaign-review/scripts/analyze_campaigns.py week-06/data/history.csv
python3 .claude/skills/campaign-review/scripts/analyze_campaigns.py week-06/data/history.csv --weeks 2026-09-28 2026-10-05
```

Without `--weeks` it compares the two latest weeks. It prints Markdown (data checks, comparison table, inputs) and does not write findings.

## Rules to keep

From [analysis-method.md](../week-06/analysis-method.md): compare only the two named (or two latest) weeks; check for missing, negative, and duplicate rows before calculating; never edit the data file; write causes as questions; do not recommend budget changes. Check results against a hand calculation; "A skill does not make the result correct" ([week-06/README.md](../week-06/README.md)).
