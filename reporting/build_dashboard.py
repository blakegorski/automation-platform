"""
Generates a self-contained, executive-ready HTML dashboard from the ops
database -- the same KPI set and visual language you'd build natively in
Power BI, hand-rolled here as inline SVG so the whole project runs with
zero external dependencies (no plotting library, no CDN, opens offline).

Run:
    python reporting/build_dashboard.py
Output:
    reporting/dashboard.html
"""
import sqlite3
import sys
import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ai_agent.insight_agent import compute_kpis

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ops.db"
OUT_PATH = Path(__file__).resolve().parent / "dashboard.html"

INK = "#1b2430"
MUTED = "#6b7686"
GRID = "#e3e7ed"
ACCENT = "#0072c6"      # HPE-adjacent blue, not the trademarked green
ACCENT_2 = "#7a5cff"
WARN = "#d97706"
BAD = "#dc2626"
GOOD = "#15803d"
BG_CARD = "#ffffff"


def weekly_intake_trend(conn):
    today = datetime.date.today()
    rows = []
    for i in range(11, -1, -1):
        week_start = today - datetime.timedelta(weeks=i)
        week_start = week_start - datetime.timedelta(days=week_start.weekday())
        week_end = week_start + datetime.timedelta(days=6)
        count = conn.execute(
            "SELECT COUNT(*) FROM intake_requests WHERE submitted_date >= ? AND submitted_date <= ?",
            (week_start.isoformat(), week_end.isoformat())).fetchone()[0]
        rows.append((week_start, count))
    return rows


def line_chart_svg(points, width=620, height=180, pad=32, color=ACCENT):
    values = [v for _, v in points]
    vmax = max(values) if values and max(values) > 0 else 1
    n = len(points)
    step = (width - 2 * pad) / max(1, n - 1)

    def xy(i, v):
        x = pad + i * step
        y = height - pad - (v / vmax) * (height - 2 * pad)
        return x, y

    coords = [xy(i, v) for i, (_, v) in enumerate(points)]
    path_d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    area_d = path_d + f" L {coords[-1][0]:.1f},{height-pad} L {coords[0][0]:.1f},{height-pad} Z"

    gridlines = "".join(
        f'<line x1="{pad}" y1="{height-pad-frac*(height-2*pad):.1f}" '
        f'x2="{width-pad}" y2="{height-pad-frac*(height-2*pad):.1f}" '
        f'stroke="{GRID}" stroke-width="1"/>'
        for frac in (0, 0.5, 1)
    )
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}"/>' for x, y in coords
    )
    labels = "".join(
        f'<text x="{coords[i][0]:.1f}" y="{height-8}" font-size="9" fill="{MUTED}" '
        f'text-anchor="middle">{points[i][0].strftime("%m/%d")}</text>'
        for i in range(0, n, 2)
    )
    return f'''
    <svg viewBox="0 0 {width} {height}" width="100%" height="{height}">
      {gridlines}
      <path d="{area_d}" fill="{color}" opacity="0.08"/>
      <path d="{path_d}" fill="none" stroke="{color}" stroke-width="2.5"/>
      {dots}{labels}
    </svg>'''


def bar_chart_svg(labels_values, width=620, height=200, pad_l=140, pad_r=40, pad_t=10, pad_b=10,
                   color=ACCENT, value_suffix="", threshold=None):
    height = max(height, pad_t + pad_b + 30 * len(labels_values))
    vmax = max((v for _, v in labels_values), default=1)
    vmax = max(vmax, threshold or 0, 1)
    bar_area = width - pad_l - pad_r
    row_h = (height - pad_t - pad_b) / len(labels_values)

    bars = []
    for i, (label, value) in enumerate(labels_values):
        y = pad_t + i * row_h + row_h * 0.2
        bh = row_h * 0.6
        bw = (value / vmax) * bar_area if vmax else 0
        bar_color = color
        if threshold is not None and value >= threshold:
            bar_color = BAD if value > threshold else WARN
        bars.append(
            f'<text x="{pad_l-10}" y="{y+bh/2+4:.1f}" font-size="11" fill="{INK}" '
            f'text-anchor="end">{label}</text>'
            f'<rect x="{pad_l}" y="{y:.1f}" width="{max(bw,2):.1f}" height="{bh:.1f}" '
            f'rx="3" fill="{bar_color}"/>'
            f'<text x="{pad_l+bw+6:.1f}" y="{y+bh/2+4:.1f}" font-size="11" fill="{MUTED}">'
            f'{value}{value_suffix}</text>'
        )
    threshold_line = ""
    if threshold is not None:
        tx = pad_l + (threshold / vmax) * bar_area
        threshold_line = (
            f'<line x1="{tx:.1f}" y1="{pad_t}" x2="{tx:.1f}" y2="{height-pad_b}" '
            f'stroke="{BAD}" stroke-width="1.5" stroke-dasharray="4,3"/>'
        )
    return f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}">{"".join(bars)}{threshold_line}</svg>'


def kpi_tile(label, value, sub, tone="neutral"):
    color = {"good": GOOD, "warn": WARN, "bad": BAD, "neutral": INK}[tone]
    return f'''
    <div class="tile">
      <div class="tile-label">{label}</div>
      <div class="tile-value" style="color:{color}">{value}</div>
      <div class="tile-sub">{sub}</div>
    </div>'''


def build():
    if not DB_PATH.exists():
        print("Database not found. Run: python data/seed_data.py")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    kpis = compute_kpis(conn)

    narrative_row = conn.execute(
        "SELECT * FROM ai_narratives ORDER BY narrative_id DESC LIMIT 1").fetchone()
    narrative_text = narrative_row["narrative_text"] if narrative_row else (
        "No digest generated yet. Run: python automation/run_flows.py --flow weekly_digest")
    narrative_source = narrative_row["source"] if narrative_row else "n/a"

    trend = weekly_intake_trend(conn)
    trend_svg = line_chart_svg([(w, c) for w, c in trend])

    aging = kpis["aging_buckets"]
    aging_svg = bar_chart_svg(list(aging.items()), color=ACCENT, height=140)

    util = kpis["team_utilization"]
    util_svg = bar_chart_svg(
        [(r["team_name"], r["utilization_pct"] or 0) for r in util],
        color=ACCENT_2, value_suffix="%", threshold=100)

    priority_mix = kpis["priority_mix"]
    order = ["Critical", "High", "Medium", "Low"]
    pm_svg = bar_chart_svg(
        [(p, priority_mix.get(p, 0)) for p in order if p in priority_mix or True],
        color=ACCENT, height=140)

    sla_tone = "good" if kpis["sla_compliance_pct"] >= 90 else (
        "warn" if kpis["sla_compliance_pct"] >= 75 else "bad")
    overdue_tone = "good" if kpis["overdue_count"] == 0 else (
        "warn" if kpis["overdue_count"] <= 5 else "bad")
    trend_delta = kpis["new_last_7"] - kpis["new_prior_7"]
    trend_arrow = "↑" if trend_delta > 0 else ("↓" if trend_delta < 0 else "→")

    tiles = "".join([
        kpi_tile("Open Requests", kpis["total_open"], "across all teams"),
        kpi_tile("SLA Compliance", f'{kpis["sla_compliance_pct"]}%', "trailing 90 days", sla_tone),
        kpi_tile("Avg Cycle Time", f'{kpis["avg_cycle_time_days"]}d', "submit to resolve", "neutral"),
        kpi_tile("Overdue", kpis["overdue_count"], "past SLA due date", overdue_tone),
        kpi_tile("New This Week", f'{kpis["new_last_7"]} {trend_arrow}',
                 f'vs {kpis["new_prior_7"]} prior week', "neutral"),
    ])

    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Engineering Ops Digest</title>
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 32px; background: #f4f6f9;
    font-family: -apple-system, Segoe UI, Roboto, Arial, sans-serif; color: {INK};
  }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  .subtitle {{ color: {MUTED}; font-size: 13px; margin-bottom: 24px; }}
  .tiles {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 24px; }}
  .tile {{
    background: {BG_CARD}; border: 1px solid {GRID}; border-radius: 10px;
    padding: 16px; box-shadow: 0 1px 2px rgba(20,20,30,0.04);
  }}
  .tile-label {{ font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: {MUTED}; }}
  .tile-value {{ font-size: 28px; font-weight: 700; margin: 4px 0; }}
  .tile-sub {{ font-size: 11px; color: {MUTED}; }}
  .grid {{ display: grid; grid-template-columns: 1.4fr 1fr; gap: 16px; margin-bottom: 16px; }}
  .grid3 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }}
  .card {{
    background: {BG_CARD}; border: 1px solid {GRID}; border-radius: 10px; padding: 18px;
    box-shadow: 0 1px 2px rgba(20,20,30,0.04);
  }}
  .card h2 {{ font-size: 14px; margin: 0 0 12px; }}
  .narrative {{
    background: {BG_CARD}; border: 1px solid {GRID}; border-left: 4px solid {ACCENT};
    border-radius: 10px; padding: 18px 20px; line-height: 1.55; font-size: 14px;
  }}
  .narrative .badge {{
    display: inline-block; font-size: 10px; text-transform: uppercase; letter-spacing: .05em;
    background: {GRID}; color: {MUTED}; padding: 2px 8px; border-radius: 999px; margin-bottom: 10px;
  }}
  footer {{ margin-top: 20px; font-size: 11px; color: {MUTED}; }}
</style>
</head>
<body>
  <h1>Engineering Operations &mdash; Weekly Digest</h1>
  <div class="subtitle">Simulated data &middot; as of {kpis["as_of"]} &middot; generated by build_dashboard.py</div>

  <div class="tiles">{tiles}</div>

  <div class="narrative">
    <span class="badge">AI Insight &middot; {narrative_source}</span>
    <div>{narrative_text}</div>
  </div>

  <br/>

  <div class="grid">
    <div class="card">
      <h2>Weekly Intake Volume (12 weeks)</h2>
      {trend_svg}
    </div>
    <div class="card">
      <h2>Backlog Aging</h2>
      {aging_svg}
    </div>
  </div>

  <div class="grid3">
    <div class="card">
      <h2>Team Utilization (trailing 4 weeks)</h2>
      {util_svg}
    </div>
    <div class="card">
      <h2>Open Backlog by Priority</h2>
      {pm_svg}
    </div>
  </div>

  <footer>
    Portfolio project &middot; synthetic data, no real HPE information &middot;
    see governance/kpi_definitions.md for KPI definitions.
  </footer>
</body>
</html>'''

    OUT_PATH.write_text(html, encoding="utf-8")
    conn.close()
    print(f"Dashboard written to {OUT_PATH}")


if __name__ == "__main__":
    build()
