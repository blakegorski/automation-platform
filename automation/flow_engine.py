"""
A small trigger -> condition -> action engine modeled directly on how a
Power Automate cloud flow is structured: a trigger fires, conditions gate
which records are in scope, and a sequence of actions runs against each
one. Flows are defined as data (JSON) in automation/flows/, not code, so
a non-engineer stakeholder could read or propose changes to them, same as
they would review a Power Automate flow in the designer.

Conditions are evaluated through a small whitelist of comparison
operators rather than eval() against arbitrary expressions -- flow
definitions are trusted config in this project, but the engine is written
as if they might one day come from a self-service form, so it never
executes free-form code.
"""
import json
import random
import sqlite3
import datetime
from pathlib import Path

FLOWS_DIR = Path(__file__).parent / "flows"

OPERATORS = {
    "equals":       lambda a, b: a == b,
    "not_equals":   lambda a, b: a != b,
    "in":           lambda a, b: a in b,
    "greater_than": lambda a, b: a is not None and a > b,
    "is_null":      lambda a, b: a is None,
    "is_not_null":  lambda a, b: a is not None,
}


def load_flow(name):
    path = FLOWS_DIR / f"{name}.json"
    return json.loads(path.read_text())


def _row_get(row, field):
    return row[field] if field in row.keys() else None


def evaluate_conditions(row, conditions):
    """conditions: list of {field, op, value}. All must pass (AND)."""
    for cond in conditions:
        field, op, value = cond["field"], cond["op"], cond.get("value")
        actual = _row_get(row, field)
        if op not in OPERATORS:
            raise ValueError(f"Unsupported operator in flow definition: {op}")
        if not OPERATORS[op](actual, value):
            return False
    return True


def _log(conn, flow_name, request_id, action_taken, result):
    conn.execute(
        "INSERT INTO flow_run_log (flow_name, run_time, request_id, action_taken, result) "
        "VALUES (?,?,?,?,?)",
        (flow_name, datetime.datetime.now().isoformat(timespec="seconds"),
         request_id, action_taken, result),
    )


OWNER_POOL_CACHE = {}


def _pick_owner(conn, team_id):
    if team_id not in OWNER_POOL_CACHE:
        rows = conn.execute(
            "SELECT name FROM employees WHERE team_id = ? AND "
            "(role LIKE '%Analyst%' OR role LIKE '%Lead%' OR role LIKE '%Program%')",
            (team_id,)).fetchall()
        if not rows:
            rows = conn.execute(
                "SELECT name FROM employees WHERE team_id = ?", (team_id,)).fetchall()
        OWNER_POOL_CACHE[team_id] = [r[0] for r in rows] or ["Unassigned Pool"]
    return random.choice(OWNER_POOL_CACHE[team_id])


def run_action(conn, action, row, flow_name):
    action_type = action["type"]
    request_id = row["request_id"] if "request_id" in row.keys() else None

    if action_type == "assign_owner":
        owner = _pick_owner(conn, row["team_id"])
        conn.execute(
            "UPDATE intake_requests SET assigned_owner = ?, status = 'Triaged', "
            "triaged_date = COALESCE(triaged_date, ?) WHERE request_id = ?",
            (owner, datetime.date.today().isoformat(), request_id))
        _log(conn, flow_name, request_id, "assign_owner", f"assigned to {owner}")

    elif action_type == "escalate_priority":
        new_priority = action["to"]
        conn.execute(
            "UPDATE intake_requests SET priority = ? WHERE request_id = ?",
            (new_priority, request_id))
        _log(conn, flow_name, request_id, "escalate_priority", f"raised to {new_priority}")

    elif action_type == "flag_status":
        new_status = action["to"]
        conn.execute(
            "UPDATE intake_requests SET status = ? WHERE request_id = ?",
            (new_status, request_id))
        _log(conn, flow_name, request_id, "flag_status", f"status -> {new_status}")

    elif action_type == "notify":
        # Simulates posting to Teams / sending an email -- logged for audit,
        # same as a Power Automate "Send an email" or "Post message" action.
        message = action["message_template"].format(**dict(row))
        _log(conn, flow_name, request_id, "notify", message)

    else:
        raise ValueError(f"Unsupported action type in flow definition: {action_type}")


def run_flow(conn, flow_name, scope_query):
    """
    scope_query: SQL SELECT returning the rows the flow's trigger applies to.
    Each matching row is checked against the flow's conditions; if it
    passes, every action in the flow runs against that row in order.
    """
    flow = load_flow(flow_name)
    conn.row_factory = sqlite3.Row
    cur = conn.execute(scope_query)
    rows = cur.fetchall()

    matched = 0
    for row in rows:
        if evaluate_conditions(row, flow.get("conditions", [])):
            matched += 1
            for action in flow["actions"]:
                run_action(conn, action, row, flow["name"])

    conn.commit()
    return {"flow": flow["name"], "rows_scanned": len(rows), "rows_matched": matched}
