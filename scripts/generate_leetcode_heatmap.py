#!/usr/bin/env python3
"""Generate a compact LeetCode profile card with live stats and a 52-week heatmap."""
import datetime as dt
import json
import os
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.getenv("LEETCODE_USERNAME", "MR-JUNEJA")
TODAY = dt.datetime.now(dt.timezone.utc).date()
WINDOW_START = TODAY - dt.timedelta(days=363)
START = WINDOW_START - dt.timedelta(days=(WINDOW_START.weekday() + 1) % 7)
YEARS = range(START.year, TODAY.year + 1)

QUERY = """
query userCard($username: String!, $year: Int!) {
  matchedUser(username: $username) {
    profile { ranking }
    submitStatsGlobal {
      acSubmissionNum { difficulty count submissions }
    }
    userCalendar(year: $year) { submissionCalendar }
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
            "User-Agent": "Mozilla/5.0 (compatible; LeetCodeProfileCard/3.0)"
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
    return user, {int(k): int(v) for k, v in calendar.items()}

activity = {}
user_stats = None
for year in YEARS:
    user, year_activity = fetch_year(year)
    user_stats = user
    activity.update(year_activity)

profile = user_stats.get("profile") or {}
ranking = profile.get("ranking") or 0
difficulty_counts = {"Easy": 0, "Medium": 0, "Hard": 0}
for item in (user_stats.get("submitStatsGlobal") or {}).get("acSubmissionNum") or []:
    if item.get("difficulty") in difficulty_counts:
        difficulty_counts[item["difficulty"]] = int(item.get("count") or 0)
total_solved = sum(difficulty_counts.values())

counts = {}
for timestamp, count in activity.items():
    day = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).date()
    if START <= day <= TODAY:
        counts[day] = count

positive = sorted(v for v in counts.values() if v > 0)
def level(count):
    if count <= 0 or not positive:
        return 0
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

# Card proportions and palette closely follow the reference LeetCode stats card.
W, H = 600, 390
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
    '<rect x="1" y="1" width="598" height="388" rx="7" fill="#101010" stroke="#454545"/>',
    '<g font-family="DejaVu Sans Mono,Menlo,Consolas,monospace" fill="#e8e8e8">',
    # Simple LeetCode-inspired mark.
    '<path d="M31 29 L18 43 L31 57 L42 51 L29 44 L40 34" fill="none" stroke="#f5f5f5" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>',
    '<path d="M31 29 L40 34" fill="none" stroke="#f7a928" stroke-width="4" stroke-linecap="round"/>',
    f'<text x="68" y="51" font-size="27" font-weight="700">{escape(USERNAME)}</text>',
    f'<text x="565" y="49" text-anchor="end" font-size="22" font-weight="700">#{ranking:,}</text>',
]
# Total solved circular badge.
parts += [
    '<circle cx="91" cy="158" r="49" fill="none" stroke="#414141" stroke-width="7"/>',
    '<path d="M91 109 A49 49 0 0 1 99 110" fill="none" stroke="#f7a928" stroke-width="7" stroke-linecap="round"/>',
    f'<text x="91" y="169" text-anchor="middle" font-size="35" font-weight="700">{total_solved}</text>',
]
bar_x, bar_w = 230, 335
for index, (difficulty, color, denominator) in enumerate([
    ("Easy", "#70b85a", 979),
    ("Medium", "#f0b34d", 2160),
    ("Hard", "#e45c62", 999),
]):
    y = 116 + index * 57
    value = difficulty_counts[difficulty]
    fraction = min(1, value / denominator)
    parts.extend([
        f'<text x="{bar_x}" y="{y}" font-size="22" font-weight="700">{difficulty}</text>',
        f'<text x="{bar_x + bar_w}" y="{y}" text-anchor="end" font-size="21" font-weight="700">{value} / {denominator}</text>',
        f'<rect x="{bar_x}" y="{y + 9}" width="{bar_w}" height="6" rx="3" fill="#414141"/>',
        f'<rect x="{bar_x}" y="{y + 9}" width="{bar_w * fraction:.1f}" height="6" rx="3" fill="{color}"/>',
    ])
parts += [
    '<path d="M12 238 H588" stroke="#3e3e3e" stroke-width="1"/>',
    '<text x="22" y="263" font-size="19">Heatmap (Last 52 Weeks)</text>',
]
# Calendar grid: 52 columns x 7 rows, with a 2px gap.
cell, gap = 9, 2
step = cell + gap
left, top = 22, 278
colors = ["#171d19", "#0e4429", "#006d32", "#26a641", "#39d353"]
for week in range(52):
    for dow in range(7):
        day = START + dt.timedelta(days=week * 7 + dow)
        if day > TODAY:
            continue
        count = counts.get(day, 0)
        x, y = left + week * step, top + dow * step
        title = f"{day.isoformat()}: {count} submission(s)"
        parts.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="1.5" '
            f'fill="{colors[level(count)]}"><title>{escape(title)}</title></rect>'
        )
parts.extend([
    f'<text x="{left}" y="375" font-size="10">{START.isoformat()}</text>',
    f'<text x="578" y="375" text-anchor="end" font-size="10">{TODAY.isoformat()}</text>',
    '</g></svg>'
])
Path("leetcode-heatmap.svg").write_text("\n".join(parts), encoding="utf-8")

# Also publish a map-only SVG for use wherever a contribution graph is shown.
MAP_W, MAP_H = 1100, 190
map_cell, map_gap = 13, 4
map_step = map_cell + map_gap
map_left, map_top = 18, 35
map_parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{MAP_W}" height="{MAP_H}" viewBox="0 0 {MAP_W} {MAP_H}">',
    '<rect width="100%" height="100%" rx="10" fill="#0B1020"/>',
    '<g font-family="Arial, sans-serif" fill="#CBD5E1">',
    '<text x="18" y="22" font-size="15" font-weight="600">LeetCode activity · Last 52 weeks</text>',
]
map_month = None
for week in range(52):
    week_start = START + dt.timedelta(days=week * 7)
    for dow in range(7):
        date = week_start + dt.timedelta(days=dow)
        if date <= TODAY and date.month != map_month:
            map_parts.append(
                f'<text x="{map_left + week * map_step}" y="31" font-size="10" fill="#94A3B8">{date.strftime("%b")}</text>'
            )
            map_month = date.month
        if date > TODAY:
            continue
        count = counts.get(date, 0)
        x, y = map_left + week * map_step, map_top + dow * map_step
        map_parts.append(
            f'<rect x="{x}" y="{y}" width="{map_cell}" height="{map_cell}" rx="3" '
            f'fill="{colors[level(count)]}"><title>{escape(date.isoformat())}: {count} submission(s)</title></rect>'
        )
map_parts.extend(['</g></svg>'])
Path("leetcode-activity-map.svg").write_text("\n".join(map_parts), encoding="utf-8")
Path("leetcode-stats.json").write_text(json.dumps({
    "username": USERNAME,
    "ranking": ranking,
    "total_solved": total_solved,
    "easy": difficulty_counts["Easy"],
    "medium": difficulty_counts["Medium"],
    "hard": difficulty_counts["Hard"],
    "submissions_12_months": total_submissions,
    "active_days_12_months": active_days,
    "max_streak_12_months": max_streak,
    "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
}, indent=2) + "\\n", encoding="utf-8")

print(
    f"Generated LeetCode card for {USERNAME}: rank {ranking}, {total_solved} solved "
    f"(Easy {difficulty_counts['Easy']}, Medium {difficulty_counts['Medium']}, "
    f"Hard {difficulty_counts['Hard']}), {total_submissions} submissions, "
    f"{active_days} active days, max streak {max_streak}."
)
