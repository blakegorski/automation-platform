"""
KPI computation + AI-generated executive narrative.

This is the "embed AI into day-to-day workflows" piece: compute_kpis()
does the deterministic analytics work (the part a Power BI dataset would
normally do), and generate_narrative() turns those numbers into a short,
Copilot-style written summary a Business Analyst would otherwise spend
20-30 minutes drafting by hand every week.

generate_narrative() calls the real Claude API when ANTHROPIC_API_KEY is
set and the `anthropic` package is installed. Without either, it falls
back to a deterministic, threshold-based narrative generator so the whole
pipeline still runs end-to-end with zero external dependencies -- useful
for a portfolio project that a reviewer will clone and run without
handing out API keys.
"""
import os
import sqlite3
import datetime


def compute_kpis(conn):
    conn.row_factory = sqlite3.Row
    today = datetime.date.today()

    open_statuses = ("New", "Triaged", "In Progress", "Blocked")

    total_open = conn.execute(
        "SELECT COUNT(*) FROM intake_requests WHERE status IN (?,?,?,?)",
        open_statuses).fetchone()[0]

    new_last_7 = conn.execute(
        "SELECT COUNT(*) FROM intake_requests WHERE julianday(?) - julianday(submitted_date) <= 7",
        (today.isoformat(),)).fetchone()[0]
    new_prior_7 = conn.execute(
        "SELECT COUNT(*) FROM intake_requests WHERE julianday(?) - julianday(submitted_date) > 7 "
        "AND julianday(?) - julianday(submitted_date) <= 14",
        (today.isoformat(), today.isoformat())).fetchone()[0]

    resolved_90 = conn.execute(
        "SELECT resolved_date, submitted_date, due_date FROM intake_requests "
        "WHERE status = 'Resolved' AND julianday(?) - julianday(resolved_date) <= 90",
        (today.isoformat(),)).fetchall()

    cycle_times = [
        (datetime.date.fromisoformat(r["resolved_date"]) -
         datetime.date.fromisoformat(r["submitted_date"])).days
        for r in resolved_90
    ]
    avg_cycle_time = round(sum(cycle_times) / len(cycle_times), 1) if cycle_times else 0.0

    on_time = sum(
        1 for r in resolved_90
        if r["resolved_date"] <= r["due_date"]
    )
    sla_compliance = round(100 * on_time / len(resolved_90), 1) if resolved_90 else 0.0

    overdue = conn.execute(
        "SELECT COUNT(*) FROM intake_requests WHERE status IN (?,?,?,?) "
        "AND due_date < ?", (*open_statuses, today.isoformat())).fetchone()[0]

    aging_buckets = {"0-5d": 0, "6-10d": 0, "11-20d": 0, "21d+": 0}
    open_rows = conn.execute(
        "SELECT submitted_date FROM intake_requests WHERE status IN (?,?,?,?)",
        open_statuses).fetchall()
    for r in open_rows:
        age = (today - datetime.date.fromisoformat(r["submitted_date"])).days
        if age <= 5:
            aging_buckets["0-5d"] += 1
        elif age <= 10:
            aging_buckets["6-10d"] += 1
        elif age <= 20:
            aging_buckets["11-20d"] += 1
        else:
            aging_buckets["21d+"] += 1

    team_util = conn.execute(
        """
        SELECT t.team_name,
               ROUND(100.0 * SUM(ra.allocated_hours) / SUM(e.weekly_capacity), 1) AS utilization_pct
        FROM resource_allocations ra
        JOIN employees e ON e.employee_id = ra.employee_id
        JOIN teams t ON t.team_id = e.team_id
        WHERE julianday(?) - julianday(ra.week_start) <= 28
        GROUP BY t.team_name
        ORDER BY utilization_pct DESC
        """, (today.isoformat(),)).fetchall()

    priority_mix = conn.execute(
        "SELECT priority, COUNT(*) c FROM intake_requests WHERE status IN (?,?,?,?) "
        "GROUP BY priority", open_statuses).fetchall()

    return {
        "as_of": today.isoformat(),
        "total_open": total_open,
        "new_last_7": new_last_7,
        "new_prior_7": new_prior_7,
        "avg_cycle_time_days": avg_cycle_time,
        "sla_compliance_pct": sla_compliance,
        "overdue_count": overdue,
        "aging_buckets": aging_buckets,
        "team_utilization": [dict(r) for r in team_util],
        "priority_mix": {r["priority"]: r["c"] for r in priority_mix},
    }


def _fallback_narrative(kpis):
    lines = []
    trend = kpis["new_last_7"] - kpis["new_prior_7"]
    trend_word = "up" if trend > 0 else ("down" if trend < 0 else "flat")
    lines.append(
        f"Weekly Ops Digest ({kpis['as_of']}): {kpis['total_open']} open requests, "
        f"intake volume {trend_word} {abs(trend)} week-over-week "
        f"({kpis['new_last_7']} new vs {kpis['new_prior_7']} prior week)."
    )

    if kpis["sla_compliance_pct"] >= 90:
        lines.append(f"SLA compliance is healthy at {kpis['sla_compliance_pct']}% (trailing 90 days).")
    elif kpis["sla_compliance_pct"] >= 75:
        lines.append(
            f"SLA compliance is {kpis['sla_compliance_pct']}%, trending soft -- "
            f"worth a look before it slips further.")
    else:
        lines.append(
            f"SLA compliance has dropped to {kpis['sla_compliance_pct']}%, below the 75% "
            f"target -- recommend triaging the backlog this week.")

    if kpis["overdue_count"] > 0:
        lines.append(
            f"{kpis['overdue_count']} requests are currently past their due date; "
            f"the overdue-escalation flow has auto-raised these to Critical.")
    else:
        lines.append("No requests are currently past due.")

    aging = kpis["aging_buckets"]
    if aging["21d+"] > 0:
        lines.append(f"{aging['21d+']} open requests have been in the queue 21+ days; oldest-first review recommended.")

    if kpis["team_utilization"]:
        top = kpis["team_utilization"][0]
        bottom = kpis["team_utilization"][-1]
        lines.append(
            f"Utilization ranges from {bottom['utilization_pct']}% ({bottom['team_name']}) "
            f"to {top['utilization_pct']}% ({top['team_name']}) over the trailing 4 weeks."
        )
        if top["utilization_pct"] and top["utilization_pct"] >= 100:
            lines.append(f"{top['team_name']} is running at or above capacity -- a resourcing risk if intake keeps rising.")

    return " ".join(lines)


def _claude_narrative(kpis, api_key):
    import anthropic  # local import: optional dependency
    client = anthropic.Anthropic(api_key=api_key)
    prompt = (
        "You are an operations analyst writing a concise weekly executive digest "
        "for engineering leadership. Using only the JSON KPI snapshot below, write "
        "a tight 4-6 sentence summary: overall health, one risk worth flagging, and "
        "one recommended action. No preamble, no markdown headers, plain prose.\n\n"
        f"KPI snapshot:\n{kpis}"
    )
    message = client.messages.create(
        model="claude-sonnet-5",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text.strip()


def generate_narrative(kpis):
    """Returns (narrative_text, source) where source is 'claude-api' or 'rule-based-fallback'."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        try:
            return _claude_narrative(kpis, api_key), "claude-api"
        except ImportError:
            pass
        except Exception:
            pass  # fall through to deterministic narrative on any API/runtime issue
    return _fallback_narrative(kpis), "rule-based-fallback"
