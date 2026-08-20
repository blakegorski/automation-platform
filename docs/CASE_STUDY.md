# Case Study: Engineering Ops Automation Platform

*A working demonstration of the Business Analyst & Operations Lead skill set:
Power Platform-style automation, Power BI-style reporting, SharePoint
governance, and AI embedded directly into the operational workflow.*

## The problem

Engineering organizations run on a constant stream of intake requests —
tooling access, headcount asks, process changes, reporting needs — spread
across multiple teams. Without automated routing, SLA tracking, and one
agreed-upon KPI definition, three things happen predictably: requests sit
untriaged, backlogs age past their SLA unnoticed, and the weekly status
update becomes 20-30 minutes of manual spreadsheet work for whoever owns
operations. That gap — between "we have data" and "we have a system that
acts on it" — is exactly what this role is scoped to close.

## What I built

An end-to-end pipeline that runs standalone (no tenant, no licenses, no
credentials required) but is structured to map directly onto a real
Microsoft 365 / Power Platform deployment:

1. **Data model** — an intake queue, team rosters, and weekly resource
   allocations modeled relationally, standing in for what would be
   SharePoint lists and a Smartsheet in production.
2. **Automation layer** — a trigger/condition/action engine, with flows
   defined as JSON, structured exactly like a Power Automate cloud flow.
   One flow auto-routes new requests to an owner; another scans daily for
   SLA breaches and escalates them; every action writes to an audit log.
3. **AI layer** — a KPI engine plus a narrative generator that drafts the
   weekly executive summary. It calls the real Claude API when a key is
   present and falls back to a deterministic, threshold-based narrative
   generator when it isn't, so the whole pipeline is reviewable without
   handing out credentials.
4. **Reporting layer** — a self-contained, executive-ready KPI dashboard
   (open backlog, SLA compliance, cycle time, backlog aging, team
   utilization, priority mix) generated straight from the data, in the
   same visual language as a Power BI report.
5. **Governance layer** — a written SharePoint information architecture,
   access model, and a KPI-definitions document that names each metric's
   calculation and target *before* it ever gets charted.

## Decisions worth explaining in an interview

- **The automation engine's conditions are a whitelisted mini-DSL, not
  `eval()`.** The flow definitions are trusted JSON today, but the engine
  is written as if a self-service form might one day generate them — so
  it never executes arbitrary code. Small decision, but it's the kind of
  defensive habit that matters once a system like this is user-facing.
- **The AI narrative generator degrades gracefully.** No hard dependency
  on an external API — the same instinct you want for anything
  Copilot-adjacent that has to keep functioning when the AI service is
  rate-limited, down, or simply not configured yet.
- **KPI definitions were written down before the dashboard was built, not
  after.** The dashboard has exactly one source of truth for what each
  number means, which is what actually prevents the "your dashboard and my
  dashboard disagree" conversation.

## Results, from the demo run

- 260 intake requests generated and processed across 5 teams over a
  26-week window, entirely by the automation flows — no manual triage.
- SLA compliance, backlog aging, and team utilization all visible at a
  glance, with 10 SLA breaches auto-escalated by the overdue-escalation
  flow without anyone touching a spreadsheet.
- Full pipeline — seed data, run automation, generate AI summary, build
  dashboard — completes in a few seconds and runs on nothing but Python's
  standard library.

## Why this maps to the role

| Responsibility in the job description | Where it's demonstrated |
|---|---|
| Own the end-to-end analytics/automation lifecycle | One connected pipeline: data → automation → AI → reporting |
| Embed AI (Copilot/agents) to reduce manual effort | Weekly narrative generation replaces a manual write-up |
| Advanced, executive-ready Power BI-style dashboards | Generated KPI dashboard with defined metrics |
| Power Automate / Power Platform workflow automation | JSON flow engine with routing + SLA escalation |
| SharePoint administration & information architecture | Governance doc: site structure, access model, standards |
| Translate business needs into scalable solutions | Every component maps explicitly to its production equivalent |

Full technical detail lives in the project [README](../README.md) and
[architecture doc](ARCHITECTURE.md).
