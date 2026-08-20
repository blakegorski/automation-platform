-- Engineering Operations Intake & Resourcing data model
-- Mirrors the kind of structure you'd normally host as SharePoint lists /
-- Smartsheet sheets and query from Power BI. Modeled here in SQL so the
-- whole pipeline (intake -> automation -> KPIs -> AI narrative) runs
-- standalone with sqlite3 (Python's standard library).

PRAGMA foreign_keys = ON;

CREATE TABLE teams (
    team_id             INTEGER PRIMARY KEY,
    team_name           TEXT NOT NULL,
    capacity_hours_week REAL NOT NULL   -- total weekly engineering capacity
);

CREATE TABLE employees (
    employee_id     INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    team_id         INTEGER NOT NULL REFERENCES teams(team_id),
    role            TEXT NOT NULL,
    weekly_capacity REAL NOT NULL
);

-- The intake queue: this is the "SharePoint list / Smartsheet form" surface
-- where engineers, PMs, and stakeholders request work, tooling, or resources.
CREATE TABLE intake_requests (
    request_id      INTEGER PRIMARY KEY,
    title           TEXT NOT NULL,
    category        TEXT NOT NULL,      -- Tooling, Resourcing, Process Change, Data/Reporting
    requestor       TEXT NOT NULL,
    team_id         INTEGER NOT NULL REFERENCES teams(team_id),
    priority        TEXT NOT NULL,      -- Low, Medium, High, Critical
    status          TEXT NOT NULL,      -- New, Triaged, In Progress, Blocked, Resolved, Cancelled
    assigned_owner  TEXT,
    submitted_date  TEXT NOT NULL,
    triaged_date    TEXT,
    due_date        TEXT NOT NULL,
    resolved_date   TEXT,
    sla_days        INTEGER NOT NULL
);

-- Weekly resource allocation snapshots, used for utilization KPIs.
CREATE TABLE resource_allocations (
    allocation_id   INTEGER PRIMARY KEY,
    employee_id     INTEGER NOT NULL REFERENCES employees(employee_id),
    week_start      TEXT NOT NULL,
    allocated_hours REAL NOT NULL
);

-- Every automation flow run gets logged here, the same way you'd audit
-- Power Automate run history.
CREATE TABLE flow_run_log (
    run_id          INTEGER PRIMARY KEY,
    flow_name       TEXT NOT NULL,
    run_time        TEXT NOT NULL,
    request_id      INTEGER REFERENCES intake_requests(request_id),
    action_taken    TEXT NOT NULL,
    result          TEXT NOT NULL
);

-- Generated AI/executive narratives, one per digest run.
CREATE TABLE ai_narratives (
    narrative_id    INTEGER PRIMARY KEY,
    generated_at    TEXT NOT NULL,
    source          TEXT NOT NULL,      -- 'claude-api' or 'rule-based-fallback'
    narrative_text  TEXT NOT NULL
);
