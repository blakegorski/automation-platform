# KPI Definitions — Engineering Operations Digest

Business-analyst artifact: every KPI shown on the dashboard is defined here first,
so there's one unambiguous source of truth for what each number means and how
it's calculated. In a real deployment this doc would live on the governing
SharePoint site alongside the Power BI dataset.

| KPI | Definition | Calculation | Target |
|---|---|---|---|
| **Open Requests** | Intake items not yet Resolved or Cancelled | `COUNT(status IN ('New','Triaged','In Progress','Blocked'))` | Directional, tracked for trend |
| **SLA Compliance %** | Share of requests resolved within their priority-based SLA window, trailing 90 days | `resolved_date <= due_date` / total resolved (90d) | ≥ 90% |
| **Avg Cycle Time** | Average days from submission to resolution, trailing 90 days | `AVG(resolved_date - submitted_date)` | Priority-dependent; watched for drift |
| **Overdue Count** | Open requests past their `due_date` | `COUNT(status IN open AND due_date < today)` | 0 |
| **New This Week** | Requests submitted in the trailing 7 days, compared to the 7 days before that | Week-over-week delta | Directional |
| **Backlog Aging** | Open requests bucketed by age since submission (0-5d / 6-10d / 11-20d / 21d+) | `today - submitted_date`, bucketed | Minimize 21d+ bucket |
| **Team Utilization %** | Allocated hours vs. available weekly capacity, trailing 4 weeks | `SUM(allocated_hours) / SUM(weekly_capacity)` per team | 75-95% (below = slack, above = burn risk) |

## SLA windows by priority

| Priority | SLA (days) |
|---|---|
| Critical | 2 |
| High | 5 |
| Medium | 10 |
| Low | 20 |

## Ownership

- **KPI definitions & dashboard**: Business Analyst & Operations Lead (this role)
- **Underlying data source**: intake queue (SharePoint list / Smartsheet in production), synced nightly to the reporting warehouse
- **Review cadence**: definitions reviewed quarterly, or on request when a metric's interpretation is disputed
