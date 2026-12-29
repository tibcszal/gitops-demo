"""Turns a report into HTML."""

import csv
import io
from html import escape

from .report import PATCH_TARGET_PERCENT, PATCH_WINDOW_DAYS, UPTIME_TARGET_PERCENT

CHART_MIN, CHART_MAX = 0, 100
CHART_TICKS = (0, 25, 50, 75, 100)


def day(d):
    return f"{d.day} {d:%b}"


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def chart_y(percent):
    """Distance from the top of the plot, 0 to 100."""
    return 100 * (CHART_MAX - percent) / (CHART_MAX - CHART_MIN)


def figure(label, value, note, met):
    state = "Meets target" if met else "Below target"
    css = "ok" if met else "warn"
    return f"""
      <div class="figure">
        <dt>{escape(label)}</dt>
        <dd class="value">{escape(value)}</dd>
        <dd class="note"><span class="state {css}">{state}</span> {escape(note)}</dd>
      </div>"""


def figures(report):
    n = len(report.incidents)
    if n:
        incident_note = f"Oldest has been open {plural(report.oldest_incident_days, 'day')}"
    else:
        incident_note = "Nothing waiting"
    return f"""
    <dl class="figures">{figure(
        "Servers patched",
        f"{report.patched_count} of {len(report.servers)}",
        f"{report.patched_percent:.0f}%, target {PATCH_TARGET_PERCENT}%",
        report.patched_percent >= PATCH_TARGET_PERCENT,
    )}{figure(
        "Uptime",
        f"{report.uptime_percent:.2f}%",
        f"{report.downtime_minutes} min down, target {UPTIME_TARGET_PERCENT}%",
        report.uptime_percent >= UPTIME_TARGET_PERCENT,
    )}
      <div class="figure">
        <dt>Open incidents</dt>
        <dd class="value">{n}</dd>
        <dd class="note">{incident_note}</dd>
      </div>
    </dl>"""


def chart(report):
    days = report.history
    step = 100 / max(len(days) - 1, 1)
    points = [(i * step, chart_y(d.percent)) for i, d in enumerate(days)]
    line = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    end_y = points[-1][1]
    target_y = chart_y(PATCH_TARGET_PERCENT)

    ticks = "".join(
        f'<span class="ytick" style="top:{chart_y(t):.2f}%">{t}%</span>' for t in CHART_TICKS
    )
    grid = "".join(
        f'<line class="grid" x1="0" x2="100" y1="{chart_y(t):.2f}" y2="{chart_y(t):.2f}"/>'
        for t in CHART_TICKS
    )
    dates = "".join(
        f'<span class="xtick" style="left:{i * step:.2f}%">{day(days[i].day)}</span>'
        for i in range(0, len(days), 7)
    )
    marks = "".join(
        f'<li data-x="{x:.2f}" data-y="{y:.2f}" data-day="{day(d.day)}" '
        f'data-value="{d.percent:.0f}%" data-count="{d.patched} of {d.total} servers"></li>'
        for (x, y), d in zip(points, days)
    )
    rows = "".join(
        f"<tr><td>{day(d.day)}</td><td class='num'>{d.patched} of {d.total}</td>"
        f"<td class='num'>{d.percent:.0f}%</td></tr>"
        for d in reversed(days)
    )
    return f"""
    <section aria-labelledby="patching">
      <h2 id="patching">Patching over the last {len(days)} days</h2>
      <p class="sub">Share of servers patched within {PATCH_WINDOW_DAYS} days</p>
      <div class="chart" id="chart" tabindex="0" role="img"
           aria-label="Share of servers patched, from {days[0].percent:.0f}% on {day(days[0].day)}
to {days[-1].percent:.0f}% on {day(days[-1].day)}, lowest {min(d.percent for d in days):.0f}%.
Use the arrow keys to read single days.">
        <div class="plot">
          {ticks}
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            {grid}
            <line class="target" x1="0" x2="100" y1="{target_y:.2f}" y2="{target_y:.2f}"/>
            <polyline class="line" points="{line}"/>
          </svg>
          <span class="target-label" style="top:{target_y:.2f}%">Target {PATCH_TARGET_PERCENT}%</span>
          <span class="dot" style="left:100%;top:{end_y:.2f}%"></span>
          <span class="end-label" style="top:{end_y:.2f}%">{days[-1].percent:.0f}%</span>
          <div class="cursor" hidden><span class="dot"></span></div>
          <div class="tip" hidden><strong></strong><span></span><span></span></div>
          {dates}
        </div>
        <ul hidden>{marks}</ul>
      </div>
      <details>
        <summary>Daily figures</summary>
        <table class="narrow">
          <thead><tr><th>Day</th><th class="num">Patched</th><th class="num">Share</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </details>
    </section>"""


def incidents(report):
    if not report.incidents:
        body = "<p>No open incidents.</p>"
    else:
        rows = "".join(
            f"<tr><td class='code'>{escape(i.id)}</td><td>{escape(i.priority)}</td>"
            f"<td class='code'>{escape(i.server)}</td><td class='wide'>{escape(i.summary)}</td>"
            f"<td class='num'>{day(i.opened)}</td></tr>"
            for i in sorted(report.incidents, key=lambda i: (i.priority, i.opened))
        )
        body = f"""
      <div class="scroll"><table>
        <thead><tr><th>Incident</th><th>Priority</th><th>Server</th><th>Summary</th>
          <th class="num">Opened</th></tr></thead>
        <tbody>{rows}</tbody>
      </table></div>"""
    return f"""
    <section aria-labelledby="incidents">
      <h2 id="incidents">Open incidents</h2>{body}
    </section>"""


def servers(report):
    rows = "".join(
        f"<tr><td class='code'>{escape(s.name)}</td>"
        f"<td>{'<span class="state warn">Overdue</span>' if s.patch_overdue else 'Up to date'}</td>"
        f"<td>{escape(s.role)}</td><td>{escape(s.os)}</td>"
        f"<td class='num'>{day(s.last_patched)}</td>"
        f"<td class='num'>{s.downtime_minutes} min</td></tr>"
        for s in sorted(report.servers, key=lambda s: (not s.patch_overdue, s.name))
    )
    return f"""
    <section aria-labelledby="servers">
      <div class="heading">
        <h2 id="servers">Servers</h2>
        <a href="/servers.csv" download>Download CSV</a>
      </div>
      <div class="scroll"><table>
        <thead><tr><th>Server</th><th>Patching</th><th>Role</th><th>System</th>
          <th class="num">Last patched</th><th class="num">Downtime</th></tr></thead>
        <tbody>{rows}</tbody>
      </table></div>
    </section>"""


def render(report, environment, version):
    first = report.history[0].day
    period = f"{day(first)} to {day(report.as_of)} {report.as_of.year}"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>Server report ({escape(environment)})</title>
  <link rel="icon" href="data:,">
  <link rel="stylesheet" href="/static/style.css">
  <script src="/static/chart.js" defer></script>
</head>
<body>
  <header>
    <div>
      <h1>Server report</h1>
      <p>{period}. Sample data.</p>
    </div>
    <p class="release"><span class="env env-{escape(environment)}">{escape(environment)}</span>
      {escape(version)}</p>
  </header>
  <main>{figures(report)}{chart(report)}{incidents(report)}{servers(report)}
  </main>
</body>
</html>
"""


def servers_csv(report):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        ["server", "role", "system", "downtime_minutes", "last_patched", "patch_overdue"]
    )
    for s in report.servers:
        writer.writerow(
            [s.name, s.role, s.os, s.downtime_minutes, s.last_patched,
             "yes" if s.patch_overdue else "no"]
        )
    return out.getvalue()
