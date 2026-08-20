"""
Builds a fresh SQLite database and populates it with ~6 months of
synthetic-but-plausible engineering operations data: teams, employees,
an intake request queue, weekly resource allocations, and (empty) log
tables for the automation flows and AI narratives to write into.

Run:
    python data/seed_data.py
"""
import math
import random
import sqlite3
import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "ops.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"

random.seed(42)  # reproducible demo data

TEAMS = [
    ("Platform Engineering", 320),
    ("Data & Analytics", 200),
    ("DevOps & Tooling", 160),
    ("Program Management", 120),
    ("QA & Release", 180),
]

FIRST_NAMES = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Sam",
               "Jamie", "Priya", "Wei", "Fatima", "Diego", "Noah", "Sofia",
               "Liam", "Ava", "Ethan", "Maya", "Owen", "Zoe"]
LAST_NAMES = ["Chen", "Patel", "Garcia", "Kim", "Nguyen", "Smith", "Johnson",
              "Okafor", "Rossi", "Muller", "Singh", "Brown", "Davis", "Lopez"]

ROLES = ["Engineer II", "Senior Engineer", "Staff Engineer", "Program Manager",
         "Business Analyst", "QA Engineer", "Team Lead"]

CATEGORIES = ["Tooling", "Resourcing", "Process Change", "Data/Reporting"]
PRIORITIES = ["Low", "Medium", "High", "Critical"]
PRIORITY_SLA_DAYS = {"Critical": 2, "High": 5, "Medium": 10, "Low": 20}
PRIORITY_WEIGHTS = [0.30, 0.40, 0.22, 0.08]  # Low..Critical distribution

REQUEST_TEMPLATES = [
    "Access request: {tool} for {team}",
    "New dashboard: {topic} KPI tracking",
    "Automate manual {topic} reporting process",
    "SharePoint site restructure for {team}",
    "Power Automate flow: {topic} approval routing",
    "Resource request: {team} needs additional headcount",
    "Data integration: connect {tool} to reporting warehouse",
    "Process review: {topic} intake workflow",
    "Smartsheet migration for {team} tracking sheet",
    "AI/Copilot pilot: automate {topic} summary generation",
]
TOOLS = ["Power BI", "Smartsheet", "JIRA", "SFDC", "SharePoint", "SQL warehouse", "Power Automate"]
TOPICS = ["headcount", "budget", "release", "sprint capacity", "vendor spend",
          "customer escalation", "SLA compliance", "backlog aging"]

REQUESTORS = [f"{f} {l}" for f, l in zip(
    random.sample(FIRST_NAMES, 12), random.sample(LAST_NAMES, 12))]

STATUS_FLOW = ["New", "Triaged", "In Progress", "Blocked", "Resolved", "Cancelled"]


def daterange_days(start, end):
    return (end - start).days


def build_database():
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_PATH.read_text())

    # Teams
    for i, (name, cap) in enumerate(TEAMS, start=1):
        conn.execute("INSERT INTO teams VALUES (?,?,?)", (i, name, cap))

    # Employees (6-9 per team)
    employee_rows = []
    emp_id = 1
    for team_id, _ in enumerate(TEAMS, start=1):
        for _ in range(random.randint(6, 9)):
            name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
            role = random.choice(ROLES)
            weekly_cap = random.choice([32, 36, 40])
            employee_rows.append((emp_id, name, team_id, role, weekly_cap))
            emp_id += 1
    conn.executemany("INSERT INTO employees VALUES (?,?,?,?,?)", employee_rows)

    # Intake requests over the trailing 26 weeks
    today = datetime.date(2026, 8, 20)
    start_window = today - datetime.timedelta(weeks=26)

    owners_pool = [row[1] for row in employee_rows if "Analyst" in row[3]
                   or "Lead" in row[3] or "Program" in row[3]] or [row[1] for row in employee_rows]

    requests = []
    req_id = 1
    n_requests = 260
    for _ in range(n_requests):
        submitted = start_window + datetime.timedelta(
            days=random.randint(0, daterange_days(start_window, today)))
        team_id = random.randint(1, len(TEAMS))
        priority = random.choices(PRIORITIES, weights=PRIORITY_WEIGHTS, k=1)[0]
        sla = PRIORITY_SLA_DAYS[priority]
        category = random.choice(CATEGORIES)
        tmpl = random.choice(REQUEST_TEMPLATES)
        title = tmpl.format(tool=random.choice(TOOLS),
                             team=TEAMS[team_id - 1][0],
                             topic=random.choice(TOPICS))
        requestor = random.choice(REQUESTORS)
        due = submitted + datetime.timedelta(days=sla)

        age_days = daterange_days(submitted, today)

        # Resolution probability grows with age relative to SLA, so old
        # tickets are overwhelmingly likely to have been closed out by now
        # (a healthy operation doesn't accumulate a 6-month backlog) while
        # still leaving a believable minority genuinely overdue.
        p_resolved = 1 - math.exp(-age_days / (sla * 1.3))

        if age_days >= 1 and random.random() < p_resolved:
            if random.random() < 0.85:
                cycle_time = max(1, round(random.uniform(0.3, 1.0) * sla))
            else:
                cycle_time = max(1, round(sla * random.uniform(1.05, 1.8)))
            cycle_time = min(cycle_time, age_days)
            resolved = submitted + datetime.timedelta(days=cycle_time)
            status = "Resolved" if random.random() > 0.05 else "Cancelled"
            triaged = submitted + datetime.timedelta(days=random.randint(0, min(2, max(1, sla))))
        elif age_days > 1:
            status = random.choices(
                ["In Progress", "Blocked", "Triaged"], weights=[0.55, 0.15, 0.30], k=1)[0]
            resolved = None
            triaged = submitted + datetime.timedelta(days=random.randint(0, min(3, max(1, sla))))
        else:
            status = "New"
            resolved = None
            triaged = None

        owner = random.choice(owners_pool) if status != "New" else None

        requests.append((
            req_id, title, category, requestor, team_id, priority, status, owner,
            submitted.isoformat(),
            triaged.isoformat() if triaged else None,
            due.isoformat(),
            resolved.isoformat() if resolved else None,
            sla,
        ))
        req_id += 1

    conn.executemany(
        """INSERT INTO intake_requests
           (request_id, title, category, requestor, team_id, priority, status,
            assigned_owner, submitted_date, triaged_date, due_date, resolved_date, sla_days)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        requests)

    # Weekly resource allocations for the trailing 12 weeks
    alloc_id = 1
    allocations = []
    for week_i in range(12):
        week_start = today - datetime.timedelta(weeks=(11 - week_i))
        week_start = week_start - datetime.timedelta(days=week_start.weekday())  # Monday
        for emp in employee_rows:
            emp_id_, _, _, _, weekly_cap = emp
            utilization = min(1.15, max(0.35, random.gauss(0.83, 0.16)))
            allocated = round(weekly_cap * utilization, 1)
            allocations.append((alloc_id, emp_id_, week_start.isoformat(), allocated))
            alloc_id += 1
    conn.executemany("INSERT INTO resource_allocations VALUES (?,?,?,?)", allocations)

    conn.commit()
    conn.close()
    print(f"Seeded database at {DB_PATH}")
    print(f"  teams={len(TEAMS)} employees={len(employee_rows)} "
          f"requests={len(requests)} allocation_rows={len(allocations)}")


if __name__ == "__main__":
    build_database()
