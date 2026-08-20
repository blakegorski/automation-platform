# Architecture

## Pipeline

```mermaid
flowchart LR
    subgraph Sources["Data sources (production equivalents)"]
        SP["SharePoint list\n(Intake & Requests)"]
        SM["Smartsheet\n(Resourcing)"]
    end

    subgraph Repo["This project"]
        DB[("SQLite\ndata/ops.db")]
        SEED["seed_data.py\n(synthetic data)"]
        FE["flow_engine.py\ntrigger / condition / action"]
        F1["intake_routing.json"]
        F2["overdue_escalation.json"]
        F3["weekly_digest.json"]
        AI["insight_agent.py\nKPI calc + AI narrative"]
        DASH["build_dashboard.py"]
        HTML["dashboard.html"]
    end

    SP -.->|"real deployment: nightly sync"| DB
    SM -.->|"real deployment: nightly sync"| DB
    SEED -->|"portfolio demo"| DB
    DB --> FE
    F1 --> FE
    F2 --> FE
    F3 --> AI
    FE -->|"updates status/owner/priority,\nwrites flow_run_log"| DB
    DB --> AI
    AI -->|"writes ai_narratives"| DB
    DB --> DASH
    AI --> DASH
    DASH --> HTML
```

## Production mapping

| In this repo | In a real HPE deployment |
|---|---|
| `data/schema.sql` + `seed_data.py` | SharePoint lists + Smartsheet sheets, synced nightly into a SQL reporting warehouse |
| `automation/flow_engine.py` + `automation/flows/*.json` | Power Automate cloud flows (trigger/condition/action, same shape) |
| `ai_agent/insight_agent.py` | Copilot Studio agent or a scheduled Power Automate flow calling an LLM, posting to Teams |
| `reporting/build_dashboard.py` | Power BI report connected live to the warehouse, published to a workspace and embedded on the SharePoint KPI page |
| `governance/*.md` | SharePoint governance page + site information architecture |
| `data/flow_run_log` table | Power Automate run history / audit trail |

## Why SQL + Python instead of the real Microsoft stack

This is a portfolio project meant to run standalone for a reviewer with zero
setup (no tenant, no licenses, no credentials) while proving the same
engineering judgment the role requires: a normalized data model, an
auditable trigger/condition/action automation engine, KPI logic documented
before it's charted, and an AI layer that degrades gracefully instead of
hard-depending on a paid API. The `docs`/`governance` folder shows the
translation to the actual target stack (SharePoint/Smartsheet/Power
Automate/Power BI) explicitly, rather than leaving it implied.

## Design choices worth calling out in an interview

- **Conditions are a whitelisted mini-DSL, not `eval()`.** Flow definitions
  are trusted JSON in this repo, but the engine is written as if a
  self-service form might one day generate them — so it never executes
  arbitrary code.
- **The AI narrative generator has a real code path and a fallback.** With
  `ANTHROPIC_API_KEY` set it calls Claude directly; without it, a
  deterministic threshold-based narrative generator produces a comparable
  summary, so the pipeline is fully runnable and reviewable without handing
  out API credentials.
- **Every automated action is logged** (`flow_run_log`), matching how you'd
  want to audit Power Automate run history in a real intake process.
