# Engineering Ops Automation Platform

A working, standalone demo of an intake-to-insight operations pipeline: a
SharePoint/Smartsheet-style request queue, Power Automate-style workflow
automation, an AI agent that writes the weekly executive summary, and a
Power BI-style KPI dashboard — built to run end-to-end with nothing but
Python's standard library.

Built as a portfolio project targeting **Business Analyst & Operations Lead**
roles that center on Power Platform automation, Power BI reporting,
SharePoint/Smartsheet administration, and embedding AI into daily workflows.
All data is synthetic; no real company information is used.

## What it does

1. **Seeds a realistic operations dataset** — 5 engineering teams, ~55
   employees, 260 intake requests over a 26-week window, and 12 weeks of
   resource allocation data. (`data/`)
2. **Runs automation flows** defined as JSON (trigger → conditions →
   actions), the same shape as a Power Automate cloud flow: auto-route new
   requests to an owner, escalate anything past its SLA, and trigger the
   weekly digest. Every run is logged for audit. (`automation/`)
3. **Generates an AI executive narrative** from the current KPIs — calls the
   real Claude API if `ANTHROPIC_API_KEY` is set, otherwise falls back to a
   deterministic, threshold-based narrative generator, so the pipeline is
   fully reviewable without handing out credentials. (`ai_agent/`)
4. **Builds an executive KPI dashboard** as a single self-contained HTML
   file — open-backlog trend, SLA compliance, cycle time, backlog aging,
   team utilization, priority mix — plus the AI narrative. (`reporting/`)
5. **Documents the governance layer** — SharePoint site/information
   architecture, access model, and KPI definitions — as if this pipeline
   were the reporting layer behind a real Microsoft 365 workspace.
   (`governance/`)

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full pipeline
diagram and an explicit mapping from each piece of this repo to its
real-world Power Platform / SharePoint / Power BI equivalent, and
[`docs/CASE_STUDY.md`](docs/CASE_STUDY.md) for a one-page write-up of the
problem, approach, and results (cover-letter / interview ready).

## Quickstart

```bash
# 1. Seed the database (recreates data/ops.db)
python data/seed_data.py

# 2. Run all automation flows (routing, SLA escalation, AI digest)
python automation/run_flows.py --flow all

# 3. Build the dashboard
python reporting/build_dashboard.py
# -> open reporting/dashboard.html in a browser
```

Run flows individually with `--flow intake_routing`, `--flow
overdue_escalation`, or `--flow weekly_digest`.

To use the real Claude API for the weekly narrative instead of the
rule-based fallback:

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...   # PowerShell: $env:ANTHROPIC_API_KEY = "sk-..."
python automation/run_flows.py --flow weekly_digest
```

## How this maps to the role

| Job responsibility | Where it shows up here |
|---|---|
| Own end-to-end analytics/ops lifecycle, from integration to reporting to automation | `data/` → `automation/` → `reporting/` is one connected pipeline |
| Embed AI into workflows (Copilot, agents) to reduce manual effort | `ai_agent/insight_agent.py` auto-drafts the weekly exec summary |
| Advanced Power BI-style dashboards, executive-ready insights | `reporting/build_dashboard.py` → `dashboard.html` |
| KPIs owned and clearly defined | `governance/kpi_definitions.md` |
| Power Automate / Power Platform workflow automation | `automation/flow_engine.py` + `automation/flows/*.json` |
| SharePoint administration, information architecture, governance | `governance/sharepoint_information_architecture.md` |
| Translate business needs into scalable data/automation solutions | Architecture doc explicitly maps every component to its production (SharePoint/Smartsheet/Power BI) equivalent |

## Project layout

```
data/         schema + synthetic data generator (SQLite)
automation/   flow engine + JSON flow definitions + CLI runner
ai_agent/     KPI computation + AI narrative generation (Claude API or fallback)
reporting/    dashboard generator (self-contained HTML/SVG)
governance/   SharePoint IA, access model, KPI definitions
docs/         architecture diagram and production-mapping notes
```

## Tech stack

Python (standard library: `sqlite3`, `json`, `datetime`, `argparse`) for the
full pipeline; optional `anthropic` SDK for live AI narratives; no build
step, no external services required to run the demo.
