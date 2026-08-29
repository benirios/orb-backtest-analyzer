#!/usr/bin/env python3
"""Local ORB backtest dashboard. Reads CSV live each request, no state cached."""
import csv, html, json
from http.server import BaseHTTPRequestHandler, HTTPServer

CSV_PATH = "/Users/beni/Dev/ORBANALYZER/orb-backtest-journal.csv"
PORT = 8420


def load_rows():
    try:
        with open(CSV_PATH, newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_stats(rows):
    closed = [r for r in rows if r["status"] in ("target_hit", "stop_hit", "be_stopped")]
    open_rows = [r for r in rows if r["status"] == "open"]
    wins = [r for r in closed if r["status"] == "target_hit"]
    losses = [r for r in closed if r["status"] in ("stop_hit", "be_stopped")]
    win_rate = (len(wins) / len(closed) * 100) if closed else None

    total_r = sum(to_float(r["pnl_r"]) or 0 for r in closed)
    total_dollars = sum(to_float(r["pnl_dollars"]) or 0 for r in closed)

    equity_curve = []
    cum = 0.0
    for r in sorted(closed, key=lambda r: r.get("exit_at_et") or r.get("logged_at_et") or ""):
        pnl_r = to_float(r["pnl_r"]) or 0
        cum += pnl_r
        equity_curve.append({
            "label": r.get("exit_at_et") or r.get("logged_at_et") or r["id"],
            "symbol": r["symbol"],
            "cum_r": round(cum, 3),
            "trade_r": round(pnl_r, 3),
        })

    by_grade = {}
    for r in closed:
        g = r["grade"] or "N/A"
        by_grade.setdefault(g, {"count": 0, "wins": 0, "sum_r": 0.0})
        by_grade[g]["count"] += 1
        if r["status"] == "target_hit":
            by_grade[g]["wins"] += 1
        by_grade[g]["sum_r"] += to_float(r["pnl_r"]) or 0

    grade_table = []
    for g, d in sorted(by_grade.items()):
        grade_table.append({
            "grade": g,
            "count": d["count"],
            "win_rate": round(d["wins"] / d["count"] * 100, 1) if d["count"] else 0,
            "avg_r": round(d["sum_r"] / d["count"], 3) if d["count"] else 0,
        })

    return {
        "total_signals": len(rows),
        "open_count": len(open_rows),
        "closed_count": len(closed),
        "win_count": len(wins),
        "loss_count": len(losses),
        "win_rate": round(win_rate, 1) if win_rate is not None else None,
        "total_r": round(total_r, 3),
        "total_dollars": round(total_dollars, 2),
        "equity_curve": equity_curve,
        "by_grade": grade_table,
        "open_rows": open_rows,
        "closed_rows": sorted(closed, key=lambda r: r.get("exit_at_et") or "", reverse=True)[:10],
    }


def row_table(rows, cols):
    if not rows:
        return "<tr><td colspan='%d' class='empty'>none</td></tr>" % len(cols)
    out = []
    for r in rows:
        out.append("<tr>" + "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols) + "</tr>")
    return "".join(out)


PAGE_TMPL = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>ORB Backtest Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"></script>
<style>
  :root {{ color-scheme: dark; }}
  body {{ background:#0f1115; color:#e6e8ec; font-family:-apple-system,Segoe UI,Roboto,sans-serif; margin:0; padding:24px 32px; }}
  h1 {{ font-size:20px; margin:0 0 4px; }}
  .sub {{ color:#8a8f98; font-size:13px; margin-bottom:24px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:12px; margin-bottom:28px; }}
  .card {{ background:#1a1d24; border:1px solid #2a2e37; border-radius:8px; padding:14px 16px; }}
  .card .v {{ font-size:22px; font-weight:600; }}
  .card .l {{ font-size:11px; color:#8a8f98; text-transform:uppercase; letter-spacing:.04em; margin-top:2px; }}
  .pos {{ color:#3ecf8e; }} .neg {{ color:#f16565; }} .neu {{ color:#e6e8ec; }}
  .chart-wrap {{ background:#1a1d24; border:1px solid #2a2e37; border-radius:8px; padding:16px; margin-bottom:28px; }}
  h2 {{ font-size:14px; color:#c8ccd4; margin:0 0 12px; text-transform:uppercase; letter-spacing:.04em; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:6px 10px; border-bottom:1px solid #2a2e37; }}
  th {{ color:#8a8f98; font-weight:500; }}
  .empty {{ color:#5a5f68; text-align:center; padding:16px; }}
  .grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:20px; }}
  @media (max-width:800px) {{ .grid2 {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<h1>ORB Backtest Dashboard</h1>
<div class="sub">source: {csv_path} &middot; auto-refreshes on reload</div>

<div class="cards">
  <div class="card"><div class="v">{total_signals}</div><div class="l">Total Signals</div></div>
  <div class="card"><div class="v">{open_count}</div><div class="l">Open</div></div>
  <div class="card"><div class="v">{closed_count}</div><div class="l">Closed</div></div>
  <div class="card"><div class="v {win_rate_cls}">{win_rate_disp}</div><div class="l">Win Rate</div></div>
  <div class="card"><div class="v {total_r_cls}">{total_r}R</div><div class="l">Total R</div></div>
  <div class="card"><div class="v {total_dollars_cls}">${total_dollars}</div><div class="l">Total P/L</div></div>
</div>

<div class="chart-wrap">
  <h2>Equity Curve (Cumulative R, closed trades)</h2>
  <canvas id="equityChart" height="90"></canvas>
</div>

<div class="grid2">
  <div class="chart-wrap">
    <h2>By Grade</h2>
    <table>
      <tr><th>Grade</th><th>Count</th><th>Win %</th><th>Avg R</th></tr>
      {grade_rows}
    </table>
  </div>
  <div class="chart-wrap">
    <h2>Open Positions</h2>
    <table>
      <tr><th>ID</th><th>Symbol</th><th>Dir</th><th>Entry</th><th>Stop</th><th>Target</th><th>R:R</th></tr>
      {open_rows}
    </table>
  </div>
</div>

<div class="chart-wrap" style="margin-top:20px;">
  <h2>Last 10 Closed Trades</h2>
  <table>
    <tr><th>ID</th><th>Symbol</th><th>Dir</th><th>Status</th><th>Exit</th><th>PnL $</th><th>PnL R</th></tr>
    {closed_rows}
  </table>
</div>

<script>
const eq = {equity_json};
new Chart(document.getElementById('equityChart'), {{
  type: 'line',
  data: {{
    labels: eq.map(e => e.label),
    datasets: [{{
      label: 'Cumulative R',
      data: eq.map(e => e.cum_r),
      borderColor: '#3ecf8e',
      backgroundColor: 'rgba(62,207,142,0.1)',
      fill: true,
      tension: 0.15,
      pointRadius: 3,
    }}]
  }},
  options: {{
    responsive: true,
    plugins: {{ legend: {{ display: false }} }},
    scales: {{
      x: {{ ticks: {{ color: '#8a8f98' }}, grid: {{ color: '#2a2e37' }} }},
      y: {{ ticks: {{ color: '#8a8f98' }}, grid: {{ color: '#2a2e37' }} }}
    }}
  }}
}});
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path != "/" and self.path != "/index.html":
            self.send_response(404)
            self.end_headers()
            return
        rows = load_rows()
        s = build_stats(rows)

        def r_cls(v):
            if v is None:
                return "neu"
            return "pos" if v > 0 else ("neg" if v < 0 else "neu")

        page = PAGE_TMPL.format(
            csv_path=CSV_PATH,
            total_signals=s["total_signals"],
            open_count=s["open_count"],
            closed_count=s["closed_count"],
            win_rate_disp=f'{s["win_rate"]}%' if s["win_rate"] is not None else "n/a",
            win_rate_cls=r_cls(s["win_rate"]),
            total_r=s["total_r"],
            total_r_cls=r_cls(s["total_r"]),
            total_dollars=s["total_dollars"],
            total_dollars_cls=r_cls(s["total_dollars"]),
            grade_rows=row_table(s["by_grade"], ["grade", "count", "win_rate", "avg_r"]),
            open_rows=row_table(s["open_rows"], ["id", "symbol", "direction", "entry", "stop", "target", "rr"]),
            closed_rows=row_table(s["closed_rows"], ["id", "symbol", "direction", "status", "exit_price", "pnl_dollars", "pnl_r"]),
            equity_json=json.dumps(s["equity_curve"]),
        )
        body = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    print(f"ORB dashboard: http://127.0.0.1:{PORT}")
    server.serve_forever()
