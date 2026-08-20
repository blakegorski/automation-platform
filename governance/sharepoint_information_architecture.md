# SharePoint / Smartsheet Information Architecture & Governance

This document specifies how the engineering operations workspace would be
structured, governed, and administered in production. The project's SQL
tables (`data/schema.sql`) are a working stand-in for the SharePoint lists /
Smartsheet sheets described below, so the automation and reporting logic in
this repo maps directly onto a real Microsoft 365 deployment.

## Site structure

```
Engineering Operations Hub  (SharePoint communication site)
├── Intake & Requests                (list — source for intake_requests table)
│   ├── views: My Requests, Triage Queue, Overdue, By Team, Resolved (90d)
│   └── forms: Power Apps intake form embedded on the homepage
├── Resourcing                       (Smartsheet — source for resource_allocations)
│   └── weekly capacity sheet, one row per employee per week, synced via
│       Power Automate to the reporting warehouse each Monday
├── Team Rosters & Capacity          (list — source for employees / teams)
├── Automation & Flow Runs           (list — audit log, mirrors flow_run_log)
├── KPI & Reporting                  (page — embedded Power BI dashboard +
│   linked kpi_definitions.md as the single source of truth for metric logic)
└── Governance                       (page — this document, naming standards,
    retention policy, access model)
```

## Naming & content standards

- **Lists/libraries**: `PascalCase`, singular nouns scoped to the hub (`IntakeRequest`, not `Requests2024`)
- **Views**: named for the audience/question they answer, not the filter logic (`Overdue`, not `DueDate<Today`)
- **Metadata over folders**: intake items are organized by managed metadata (Team, Category, Priority, Status) rather than nested folders, so the same item surfaces correctly in every relevant view
- **Every list carries an owner column and a last-reviewed date**; lists without an assigned owner are flagged in the quarterly governance review

## Access model

| Group | Permission | Scope |
|---|---|---|
| All engineering org | Read + Contribute (submit only) | Intake & Requests |
| Business Analyst / Ops Lead | Full Control | All lists, dashboard, flows |
| Team Leads | Edit | Their team's rows only (row-level security via a filtered view + Power Automate-enforced field lock) |
| Leadership | Read | KPI & Reporting page only |

## Governance standards

1. **One list, one purpose.** No general-purpose "misc" lists — new tracking needs get scoped through the intake process itself (`Category = Process Change`).
2. **Automation over manual list edits.** Status/owner changes on `Intake & Requests` happen through the flows in `automation/flows/`, not ad hoc manual edits, so the audit log in `Automation & Flow Runs` stays trustworthy.
3. **Retention.** Resolved/Cancelled items roll off the active views after 90 days but are retained (not deleted) for trend reporting; deletion requires Ops Lead approval.
4. **Change control.** Structural changes to a list (new column, changed choice values) go through the same intake queue as any other request, tagged `Category = Data/Reporting`, so downstream Power BI measures and this KPI doc get updated in the same change.
5. **Quarterly review.** Ops Lead reviews site usage, orphaned lists, and stale permissions every quarter and logs findings on the Governance page.
