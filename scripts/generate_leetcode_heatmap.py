#!/usr/bin/env python3
"""Generate a LeetCode-style 52-week activity heatmap from public calendar data."""
import datetime as dt
import json
import os
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.getenv("LEETCODE_USERNAME", "MR-JUNEJA")
TODAY = dt.datetime.now(dt.timezone.utc).date()
WINDOW_START = TODAY - dt.timedelta(days=363)
# Keep exactly 52 Sunday-to-Saturday columns, like LeetCode's contribution calendar.
START = WINDOW_START - dt.timedelta(days=(WINDOW_START.weekday() + 1) % 7)
END = START + dt.timedelta(days=363)
YEARS = range(START.year, TODAY.year + 1)

QUERY = """
query userCalendar($username: String!, $year: Int!) {
  matchedUser(username: $username) {
    userCalendar(year: $year) {
      submissionCalendar
    }
  }
}
"""

def fetch_year(year):
    payload = json.dumps({
        "query": QUERY,
        "variables": {"username": USERNAME, "year": year}
    }).encode()
    req = urllib.request.Request(
        "https://leetcode.com/graphql/",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Referer": f"https://leetcode.com/{USERNAME}/",
            "User-Agent": "Mozilla/5.0 (compatible; LeetCodeHeatmap/2.0)"
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        body = json.loads(response.read().decode())
    if body.get("errors"):
        raise RuntimeError("LeetCode GraphQL returned errors: " + str(body["errors"]))
    user = (body.get("data") or {}).get("matchedUser")
    if not user:
        raise RuntimeError(f"LeetCode user {USERNAME!r} was not found or is not publicly accessible.")
    calendar = (user.get("userCalendar") or {}).get("submissionCalendar") or "{}"
    if isinstance(calendar, str):
        calendar = json.loads(calendar)
    return {int(k): int(v) for k, v in calendar.items()}

activity = {}
for year in YEARS:
    activity.update(fetch_year(year))

counts = {}
for timestamp, count in activity.items():
    day = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).date()
    if START <= day <= TODAY:
        counts[day] = count

# Use LeetCode-like intensity bands based on the observed positive daily counts.
positive = sorted(v for v in counts.values() if v > 0)
def level(count):
    if count <= 0 or not positive:
        return 0
    if len(positive) < 4:
        return min(4, 1 + positive.index(count))
    rank = sum(1 for value in positive if value <= count)
    return min(4, max(1, (rank * 4 + len(positive) - 1) // len(positive)))

total_submissions = sum(counts.values())
active_days = sum(1 for value in counts.values() if value > 0)
max_streak = streak = 0
day = TODAY
while day >= TODAY - dt.timedelta(days=364):
    if counts.get(day, 0) > 0:
        streak += 1
        max_streak = max(max_streak, streak)
    else:
        streak = 0
    day -= dt.timedelta(days=1)

# LeetCode-style dark calendar, with month labels and weekday guides.
colors = ["#3a3a3a", "#0e4429", "#006d32", "#26a641", "#39d353"]
cell, gap = 14, 4
step = cell + gap
left, top = 62, 105
weeks, rows = 52, 7
grid_width = weeks * step - gap
width, height = 1100, 265
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
    '<rect width="100%" height="100%" rx="12" fill="#1f1f1f"/>',
    '<g font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif" fill="#bdbdbd">',
    f'<text x="18" y="29" font-size="25" font-weight="700" fill="#f5f5f5">{total_submissions}</text>',
    '<text x="105" y="29" font-size="20">submissions in the past one year</text>',
    f'<text x="18" y="65" font-size="16">Total active days: <tspan fill="#f5f5f5" font-weight="600">{active_days}</tspan></text>',
    f'<text x="205" y="65" font-size="16">Max streak: <tspan fill="#f5f5f5" font-weight="600">{max_streak}</tspan></text>',
]
# Month labels sit above the first week that contains each month.
last_month = None
for week in range(weeks):
    week_start = START + dt.timedelta(days=week * 7)
    for offset in range(7):
        date = week_start + dt.timedelta(days=offset)
        if date > TODAY:
            continue
        if date.month != last_month and date.day <= 7:
            x = left + week * step
            parts.append(f'<text x="{x}" y="91" font-size="14">{date.strftime("%b")}</text>')
            last_month = date.month

weekday_labels = {1: "Mon", 3: "Wed", 5: "Fri"}
for row, label in weekday_labels.items():
    y = top + row * step + 11
    parts.append(f'<text x="16" y="{y}" font-size="11" fill="#8b8b8b">{label}</text>')

for week in range(weeks):
    for dow in range(rows):
        day = START + dt.timedelta(days=week * 7 + dow)
        if day > TODAY:
            continue
        count = counts.get(day, 0)
        x = left + week * step
        y = top + dow * step
        title = f"{day.isoformat()}: {count} submission(s)"
        parts.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" '
            f'fill="{colors[level(count)]}"><title>{escape(title)}</title></rect>'
        )

parts.extend([
    f'<text x="{left}" y="245" font-size="12" fill="#a0a0a0">{START.isoformat()}</text>',
    f'<text x="{left + grid_width}" y="245" text-anchor="end" font-size="12" fill="#a0a0a0">{TODAY.isoformat()}</text>',
    '<text x="900" y="245" font-size="11" fill="#a0a0a0">Less</text>',
])
for index, color in enumerate(colors):
    parts.append(f'<rect x="{934 + index * 19}" y="232" width="13" height="13" rx="3" fill="{color}"/>')
parts.append('<text x="1036" y="245" font-size="11" fill="#a0a0a0">More</text>')
parts.append('</g></svg>')

Path("leetcode-heatmap.svg").write_text("\n".join(parts), encoding="utf-8")
print(
    f"Generated heatmap for {USERNAME}: {total_submissions} submissions, "
    f"{active_days} active days, max streak {max_streak}."
)
