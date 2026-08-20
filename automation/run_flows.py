"""
CLI entrypoint for running the automation flows against the ops database,
and for triggering the weekly AI digest. Run `python data/seed_data.py`
once first to create the database.

Examples:
    python automation/run_flows.py --flow intake_routing
    python automation/run_flows.py --flow overdue_escalation
    python automation/run_flows.py --flow weekly_digest
    python automation/run_flows.py --flow all
"""
import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from automation.flow_engine import run_flow
from ai_agent.insight_agent import compute_kpis, generate_narrative

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ops.db"

SCOPE_QUERIES = {
    "intake_routing": "SELECT *, NULL AS days_overdue FROM intake_requests",
    "overdue_escalation": (
        "SELECT *, (julianday('now') - julianday(due_date)) AS days_overdue "
        "FROM intake_requests WHERE status IN ('Triaged','In Progress','Blocked')"
    ),
}


def run_weekly_digest(conn):
    print("Running flow: weekly_digest")
    kpis = compute_kpis(conn)
    narrative, source = generate_narrative(kpis)
    conn.execute(
        "INSERT INTO ai_narratives (generated_at, source, narrative_text) VALUES (?,?,?)",
        (kpis["as_of"], source, narrative))
    conn.commit()
    print(f"  KPI snapshot: {kpis}")
    print(f"  Narrative source: {source}")
    print(f"  Narrative: {narrative}\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--flow",
        choices=["intake_routing", "overdue_escalation", "weekly_digest", "all"],
        default="all",
    )
    args = parser.parse_args()

    if not DB_PATH.exists():
        print("Database not found. Run: python data/seed_data.py")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    flows_to_run = (
        ["intake_routing", "overdue_escalation", "weekly_digest"]
        if args.flow == "all" else [args.flow]
    )

    for flow_name in flows_to_run:
        if flow_name == "weekly_digest":
            run_weekly_digest(conn)
        else:
            result = run_flow(conn, flow_name, SCOPE_QUERIES[flow_name])
            print(f"Flow '{result['flow']}': scanned {result['rows_scanned']} rows, "
                  f"matched {result['rows_matched']} rows.")

    conn.close()


if __name__ == "__main__":
    main()
