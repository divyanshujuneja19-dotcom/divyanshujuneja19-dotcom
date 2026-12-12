#!/usr/bin/env python3
"""Generate a LeetCode 52-week activity heatmap SVG from the public calendar API."""
import datetime as dt
import json
import os
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.getenv("LEETCODE_USERNAME", "MR-JUNEJA")
TODAY = dt.datetime.now(dt.timezone.utc).date()
START = TODAY - dt.timedelta(days=363)
START -= dt.timedelta(days=(START.weekday() + 1) % 7)  # Sunday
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
            "User-Agent": "Mozilla/5.0 (compatible; LeetCodeHeatmap/1.0)"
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

# Convert LeetCode's Unix-second day keys to UTC dates.
counts = {}
for timestamp, count in activity.items():
    day = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).date()
    if START <= day <= TODAY:
        counts[day] = count

max_count = max(counts.values(), default=0)
def level(count):
    if count <= 0 or max_count <= 0:
        return 0
    return min(4, max(1, (count * 4 + max_count - 1) // max_count))

colors = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
cell, gap, left, top = 11, 3, 42, 42
days = (TODAY - START).days + 1
weeks = (days + 6) // 7
width = left + weeks * (cell + gap) + 8
height = top + 7 * (cell + gap) + 36
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
    '<rect width="100%" height="100%" rx="10" fill="#0d1117"/>',
    '<g font-family="ui-monospace,SFMono-Regular,Menlo,monospace" fill="#c9d1d9">',
    '<text x="12" y="23" font-size="15" font-weight="600">LeetCode activity · Last 52 weeks</text>',
]
for week in range(weeks):
    for dow in range(7):
        day = START + dt.timedelta(days=week * 7 + dow)
        if day > TODAY:
            continue
        count = counts.get(day, 0)
        x = left + week * (cell + gap)
        y = top + dow * (cell + gap)
        title = f"{day.isoformat()}: {count} submission(s)"
        parts.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
            f'fill="{colors[level(count)]}"><title>{escape(title)}</title></rect>'
        )
parts.extend([
    f'<text x="{left}" y="{height-9}" font-size="10">{START.isoformat()}</text>',
    f'<text x="{width-8}" y="{height-9}" text-anchor="end" font-size="10">{TODAY.isoformat()}</text>',
    '</g></svg>'
])
Path("leetcode-heatmap.svg").write_text("\n".join(parts), encoding="utf-8")
print(f"Generated heatmap for {USERNAME}: {len(counts)} active days, {sum(counts.values())} submissions.")
