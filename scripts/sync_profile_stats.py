#!/usr/bin/env python3
"""Refresh live GitHub contribution telemetry and the 3D contribution matrix."""
import base64
import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "divyanshujuneja19-dotcom")
TOKEN = os.environ["GITHUB_TOKEN"]
TODAY = datetime.now(timezone.utc).date()
START = TODAY - timedelta(days=363)
STAMP = TODAY.strftime("%d %b %Y").upper()

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!, $yearFrom: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      totalRepositoriesWithContributedPullRequests
      totalRepositoriesWithContributedPullRequestReviews
    }
    yearToDate: contributionsCollection(from: $yearFrom, to: $to) {
      totalCommitContributions
    }
  }
} 
"""
payload = {
    "query": QUERY,
    "variables": {
        "login": USERNAME,
        "from": START.isoformat() + "T00:00:00Z",
        "to": TODAY.isoformat() + "T23:59:59Z",
        "yearFrom": date(TODAY.year, 1, 1).isoformat() + "T00:00:00Z",
    },
}
request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps(payload).encode(),
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "github-profile-live-sync",
    },
)
with urllib.request.urlopen(request, timeout=45) as response:
    result = json.load(response)
if result.get("errors"):
    raise RuntimeError("GitHub GraphQL error: " + json.dumps(result["errors"]))
user = (result.get("data") or {}).get("user")
if not user:
    raise RuntimeError(f"GitHub user {USERNAME!r} was not found.")
collection = user["contributionsCollection"]
calendar = collection["contributionCalendar"]
pr_total = int(collection.get("totalPullRequestContributions", 0))
review_total = int(collection.get("totalPullRequestReviewContributions", 0))
issue_total = int(collection.get("totalIssueContributions", 0))
pr_repos = int(collection.get("totalRepositoriesWithContributedPullRequests", 0))
review_repos = int(collection.get("totalRepositoriesWithContributedPullRequestReviews", 0))

# Supplement contribution-calendar metrics with public repository metadata.
def github_get(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-profile-live-sync",
        },
    )
    with urllib.request.urlopen(req, timeout=45) as response:
        return json.load(response)

profile_data = github_get(f"/users/{USERNAME}")
avatar_url = profile_data["avatar_url"]
avatar_request = urllib.request.Request(
    avatar_url,
    headers={"User-Agent": "github-profile-live-sync"},
)
with urllib.request.urlopen(avatar_request, timeout=45) as avatar_response:
    avatar_content_type = avatar_response.headers.get("Content-Type", "image/png").split(";")[0]
    avatar_bytes = avatar_response.read()
avatar_data_uri = f"data:{avatar_content_type};base64," + base64.b64encode(avatar_bytes).decode("ascii")

repositories = github_get(f"/users/{USERNAME}/repos?per_page=100&type=owner&sort=updated")
public_repos = len(repositories)
stars = sum(int(item.get("stargazers_count", 0)) for item in repositories)
year_commits = int(user.get("yearToDate", {}).get("totalCommitContributions", 0))
language_bytes = {}
for repository in repositories:
    if repository.get("fork") and not repository.get("owner", {}).get("login") == USERNAME:
        continue
    try:
        language_map = github_get(f"/repos/{USERNAME}/{repository['name']}/languages")
        for language, byte_count in language_map.items():
            language_bytes[language] = language_bytes.get(language, 0) + int(byte_count)
    except Exception as error:
        print(f"Skipping language data for {repository.get('name')}: {error}")
language_total = sum(language_bytes.values())
top_languages = sorted(language_bytes.items(), key=lambda item: item[1], reverse=True)[:6]
language_rows = [
    (name, amount, amount * 100 / language_total if language_total else 0)
    for name, amount in top_languages
]
days = {
    date.fromisoformat(day["date"]): int(day["contributionCount"])
    for week in calendar["weeks"]
    for day in week["contributionDays"]
}
total = int(calendar["totalContributions"])

# Streak is measured from today, or yesterday if today has not had a contribution yet.
anchor = TODAY if days.get(TODAY, 0) else TODAY - timedelta(days=1)
current = 0
cursor = anchor
while days.get(cursor, 0) > 0:
    current += 1
    cursor -= timedelta(days=1)

longest = running = 0
previous = None
for day in sorted(days):
    if days[day] > 0:
        running = running + 1 if previous == day - timedelta(days=1) else 1
        longest = max(longest, running)
    else:
        running = 0
    previous = day

# Read the fresh LeetCode metrics generated earlier in this workflow.
leetcode_stats_path = Path("leetcode-stats.json")
if not leetcode_stats_path.exists():
    raise RuntimeError("LeetCode metrics file is missing; run scripts/generate_leetcode_heatmap.py first.")
leetcode_stats = json.loads(leetcode_stats_path.read_text(encoding="utf-8"))
leetcode_solved = int(leetcode_stats["total_solved"])

# Refresh the premium Engineering Snapshot with current platform values.
snapshot_path = Path("engineering-snapshot.svg")
snapshot_svg = snapshot_path.read_text(encoding="utf-8")

def replace_snapshot_text(element_id, value):
    import re
    global snapshot_svg
    pattern = rf'(<text\b[^>]*\bid="{re.escape(element_id)}"[^>]*>)(.*?)(</text>)'
    snapshot_svg, count = re.subn(pattern, lambda match: match.group(1) + escape(str(value)) + match.group(3), snapshot_svg, count=1, flags=re.DOTALL)
    if count != 1:
        raise RuntimeError(f"Could not update Engineering Snapshot field {element_id!r}.")

replace_snapshot_text("metric-leetcode-solved", leetcode_solved)
replace_snapshot_text("metric-github-commits", year_commits)
replace_snapshot_text("metric-github-prs", pr_total)
replace_snapshot_text("metric-github-repos", public_repos)
replace_snapshot_text("snapshot-updated", f"Updated {STAMP}  ·  Metrics from GitHub & LeetCode")
snapshot_path.write_text(snapshot_svg, encoding="utf-8")

# Update the telemetry section embedded in the long-form animated profile SVG.
svg_path = Path("unified_3d_github_profile.svg")
svg = svg_path.read_text(encoding="utf-8")
start_marker = "<!-- SECTION 5:"
end_marker = "<!-- SECTION 6:"
start_at = svg.find(start_marker)
end_at = svg.find(end_marker, start_at + 1)
if start_at < 0 or end_at < 0:
    raise RuntimeError("Could not locate the GitHub telemetry section in unified profile SVG.")
section = svg[start_at:end_at]

def replace_text(pattern, value, occurrence=0):
    import re
    global section
    matches = list(re.finditer(pattern, section))
    if occurrence >= len(matches):
        raise RuntimeError(f"Expected telemetry occurrence {occurrence} for {pattern!r}; found {len(matches)}.")
    match = matches[occurrence]
    replacement = match.group(1) + str(value) + match.group(3)
    section = section[:match.start()] + replacement + section[match.end():]

replace_text(r'(<text x="172" y="104" text-anchor="middle" class="stat-shadow">)(.*?)(</text>)', total, 0)
replace_text(r'(<text x="170" y="100" text-anchor="middle" class="stat-num">)(.*?)(</text>)', total, 0)
replace_text(r'(<text x="2" y="20" text-anchor="middle" class="stat-shadow">)(.*?)(</text>)', current)
replace_text(r'(<text x="0" y="16" text-anchor="middle" class="stat-num">)(.*?)(</text>)', current)
replace_text(r'(<text x="172" y="104" text-anchor="middle" class="stat-shadow">)(.*?)(</text>)', longest, 1)
replace_text(r'(<text x="170" y="100" text-anchor="middle" class="stat-num">)(.*?)(</text>)', longest, 1)
import re
section, n1 = re.subn(r'(class="stat-date">SYNCED )(.*?)(</text>)', rf'\g<1>{STAMP}\g<3>', section, count=1)
section, n2 = re.subn(r'(class="stat-date">AS OF )(.*?)(</text>)', rf'\g<1>{STAMP}\g<3>', section)
if n1 != 1 or n2 < 3:
    raise RuntimeError(f"Telemetry date fields were not found as expected (synced={n1}, as_of={n2}).")
svg = svg[:start_at] + section + svg[end_at:]
svg_path.write_text(svg, encoding="utf-8")

# Generate a real 52-week isometric contribution matrix in the same arcade palette.
# The grid uses the actual daily contribution counts; cubes are taller/brighter on busier days.
palette = ["#17152B", "#4C1D95", "#0284C7", "#059669", "#22D3EE"]
positive = sorted(v for d, v in days.items() if START <= d <= TODAY and v > 0)

def level(count):
    if count <= 0 or not positive:
        return 0
    rank = sum(1 for value in positive if value <= count)
    return min(4, max(1, (rank * 4 + len(positive) - 1) // len(positive)))

W, H = 1200, 380
origin_x, origin_y = 600, 83
week_vec = (9.5, 1.95)
day_vec = (-70.0, 14.0)
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="1200" height="380">',
    '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#05050A"/><stop offset=".52" stop-color="#0F0B1E"/><stop offset="1" stop-color="#190E36"/></linearGradient>',
    '<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#38BDF8"/><stop offset=".55" stop-color="#8B5CF6"/><stop offset="1" stop-color="#EC4899"/></linearGradient></defs>',
    '<rect width="1200" height="380" rx="20" fill="url(#bg)"/>',
    '<rect x="30" y="24" width="1140" height="332" rx="18" fill="#FFFFFF" fill-opacity=".025" stroke="url(#edge)" stroke-opacity=".4"/>',
    '<circle cx="74" cy="56" r="4" fill="#38BDF8"/>',
    '<text x="94" y="60" fill="#38BDF8" font-family="monospace" font-size="11" font-weight="700" letter-spacing="1.5">CONTRIBUTION MATRIX // LIVE 12-MONTH DATA</text>',
    f'<text x="1140" y="60" text-anchor="end" fill="#94A3B8" font-family="monospace" font-size="11" letter-spacing="1.2">{total} CONTRIBUTIONS // {STAMP}</text>',
    '<polygon points="600,83 1094,184 600,285 106,184" fill="#090714" fill-opacity=".82" stroke="#8B5CF6" stroke-opacity=".32" stroke-width="1.2"/>',
]
# Grid cells are projected onto the isometric floor. Each active day rises as a small 3D block.
for week in range(52):
    for dow in range(7):
        day = START + timedelta(days=week * 7 + dow)
        if day > TODAY:
            continue
        count = days.get(day, 0)
        lvl = level(count)
        x = origin_x + week * week_vec[0] + dow * day_vec[0]
        y = origin_y + week * week_vec[1] + dow * day_vec[1]
        # Top-face parallelogram.
        p1 = (x, y)
        p2 = (x + week_vec[0], y + week_vec[1])
        p3 = (x + day_vec[0], y + day_vec[1])
        p4 = (x + week_vec[0] + day_vec[0], y + week_vec[1] + day_vec[1])
        color = palette[lvl]
        title = escape(f"{day.isoformat()}: {count} contributions")
        if lvl:
            h = 3 + lvl * 3.5
            # Left and right vertical faces plus the bright top.
            parts.append(
                f'<polygon points="{p3[0]:.1f},{p3[1]:.1f} {p4[0]:.1f},{p4[1]:.1f} {p4[0]:.1f},{p4[1]-h:.1f} {p3[0]:.1f},{p3[1]-h:.1f}" fill="{palette[max(1,lvl-1)]}" opacity=".95"/>'
            )
            parts.append(
                f'<polygon points="{p2[0]:.1f},{p2[1]:.1f} {p4[0]:.1f},{p4[1]:.1f} {p4[0]:.1f},{p4[1]-h:.1f} {p2[0]:.1f},{p2[1]-h:.1f}" fill="{palette[lvl]}" opacity=".78"/>'
            )
            top_shift = -h
            top_points = f'{p1[0]:.1f},{p1[1]+top_shift:.1f} {p2[0]:.1f},{p2[1]+top_shift:.1f} {p4[0]:.1f},{p4[1]+top_shift:.1f} {p3[0]:.1f},{p3[1]+top_shift:.1f}'
            parts.append(f'<polygon points="{top_points}" fill="{palette[lvl]}" stroke="#FFFFFF" stroke-opacity=".12" stroke-width=".45"><title>{title}</title></polygon>')
        else:
            points = f'{p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} {p4[0]:.1f},{p4[1]:.1f} {p3[0]:.1f},{p3[1]:.1f}'
            parts.append(f'<polygon points="{points}" fill="{color}" stroke="#8B5CF6" stroke-opacity=".10" stroke-width=".35"><title>{title}</title></polygon>')

parts.extend([
    '<g font-family="monospace" font-size="10" fill="#94A3B8">',
    '<text x="58" y="336">LESS</text>',
])
for i, color in enumerate(palette):
    parts.append(f'<rect x="{98 + i*18}" y="326" width="13" height="13" rx="3" fill="{color}"/>')
parts.extend([
    '<text x="198" y="336">MORE</text>',
    '<text x="1140" y="336" text-anchor="end">ISOMETRIC 3D // LIVE GITHUB ACTIVITY</text>',
    '</g></svg>',
])
Path("3d_animated_contribution_space_invaders.svg").write_text("\\n".join(parts), encoding="utf-8")

# Premium contribution calendar: familiar GitHub weekly grid, rendered as raised
# beveled tiles with side walls, soft shadows, glass panels and live summary metrics.
CW, CH = 1100, 430
cell, gap = 13, 4
grid_x, grid_y = 76, 154
grid_w = 53 * (cell + gap) - gap
best_day = max(days.items(), key=lambda item: (item[1], item[0])) if days else (TODAY, 0)
best_date, best_count = best_day
contrib_months = []
last_month = None
for week in range(53):
    first = START + timedelta(days=week * 7)
    if first > TODAY:
        break
    if first.month != last_month:
        contrib_months.append((week, first.strftime("%b")))
        last_month = first.month

def hex_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i+2], 16) for i in (0, 2, 4))

def hex_shade(value, factor):
    rgb = hex_rgb(value)
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(c * factor))) for c in rgb)

heat = ["#17152B", "#5420A6", "#7C3AED", "#A855F7", "#F472B6"]
contrib_parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{CW}" height="{CH}" viewBox="0 0 {CW} {CH}">',
    '<defs>',
    '<linearGradient id="ca-bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#080817"/><stop offset=".52" stop-color="#160D2B"/><stop offset="1" stop-color="#071C2C"/></linearGradient>',
    '<linearGradient id="ca-edge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#F472B6"/><stop offset=".52" stop-color="#8B5CF6"/><stop offset="1" stop-color="#22D3EE"/></linearGradient>',
    '<linearGradient id="ca-glass" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#FFFFFF" stop-opacity=".105"/><stop offset="1" stop-color="#FFFFFF" stop-opacity=".018"/></linearGradient>',
    '<filter id="ca-shadow" x="-40%" y="-40%" width="180%" height="190%"><feGaussianBlur stdDeviation="3"/></filter>',
    '</defs>',
    '<rect width="1100" height="430" rx="26" fill="url(#ca-bg)"/>',
    '<rect x="8" y="8" width="1084" height="414" rx="24" fill="url(#ca-glass)" stroke="url(#ca-edge)" stroke-width="1.8"/>',
    '<path d="M34 54 Q550 -30 1066 54" fill="none" stroke="#B794F6" stroke-opacity=".13" stroke-width="1"/>',
    '<text x="42" y="57" fill="#F8FAFC" font-family="Arial,sans-serif" font-size="27" font-weight="700">Contribution Activity</text>',
    f'<text x="43" y="84" fill="#C4B5FD" font-family="Arial,sans-serif" font-size="14">{total:,} contributions in the last year</text>',
    '<text x="825" y="57" fill="#A78BFA" font-family="monospace" font-size="10" letter-spacing="1.5">LIVE GITHUB TELEMETRY</text>',
    '<g font-family="monospace" font-size="10" fill="#A5A0C6"><text x="842" y="91">LESS</text>',
]
for i, color in enumerate(heat):
    contrib_parts.append(f'<rect x="{884+i*21}" y="78" width="15" height="15" rx="4" fill="{color}" stroke="#FFFFFF" stroke-opacity=".13"/>')
contrib_parts.append('<text x="997" y="91">MORE</text></g>')
for week, month in contrib_months:
    x = grid_x + week * (cell + gap)
    contrib_parts.append(f'<text x="{x}" y="128" fill="#A7A0C9" font-family="monospace" font-size="11">{month}</text>')
for row, label in [(0, "Mon"), (2, "Wed"), (4, "Fri")]:
    y = grid_y + row * (cell + gap) + 10
    contrib_parts.append(f'<text x="43" y="{y}" fill="#9189B8" font-family="monospace" font-size="10">{label}</text>')
for week in range(53):
    for dow in range(7):
        day = START + timedelta(days=week * 7 + dow)
        if day > TODAY:
            continue
        count = days.get(day, 0)
        lvl = level(count)
        x = grid_x + week * (cell + gap)
        y = grid_y + dow * (cell + gap)
        h = 2 + lvl * 2.1
        top = heat[lvl]
        title = escape(f"{day.isoformat()} · {count} contributions")
        contrib_parts.append(f'<rect x="{x+1}" y="{y+3}" width="{cell}" height="{cell}" rx="3" fill="#000000" opacity=".52" filter="url(#ca-shadow)"/>')
        if lvl:
            contrib_parts.append(f'<path d="M{x} {y+3} l{cell} 0 l0 {h} l-{cell} 0 Z" fill="{hex_shade(top,.42)}"/>')
            contrib_parts.append(f'<path d="M{x+cell} {y} l3 2 l0 {cell} l-3 {h+1} Z" fill="{hex_shade(top,.66)}"/>')
            contrib_parts.append(f'<rect x="{x}" y="{y-h}" width="{cell}" height="{cell}" rx="3" fill="{top}" stroke="{hex_shade(top,1.35)}" stroke-width=".8"><title>{title}</title></rect>')
            contrib_parts.append(f'<path d="M{x+2} {y-h+2} h{cell-4}" stroke="#FFFFFF" stroke-opacity=".42" stroke-width="1"/>')
            if lvl >= 3:
                contrib_parts.append(f'<rect x="{x+2}" y="{y-h+2}" width="{cell-4}" height="2" rx="1" fill="#FFFFFF" opacity=".20"/>')
        else:
            contrib_parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{top}" stroke="#8B5CF6" stroke-opacity=".10" stroke-width=".5"><title>{title}</title></rect>')
contrib_parts.append(f'<path d="M{grid_x-4} 287 H{grid_x+grid_w+5}" stroke="url(#ca-edge)" stroke-opacity=".25"/>')
metrics = [
    (44, "#F472B6", f"{total:,}", "TOTAL CONTRIBUTIONS", "Last 12 months"),
    (310, "#C084FC", str(best_count), "BEST DAY", best_date.strftime("%b %d")),
    (575, "#22D3EE", f"{longest} days", "LONGEST STREAK", "Consecutive active days"),
    (840, "#FBBF24", f"{current} days", "CURRENT STREAK", "As of " + TODAY.strftime("%b %d")),
]
for x, color, value, label, note in metrics:
    contrib_parts.append(f'<text x="{x}" y="337" fill="{color}" font-family="Arial,sans-serif" font-size="29" font-weight="700">{escape(value)}</text>')
    contrib_parts.append(f'<text x="{x+1}" y="360" fill="#C4B5FD" font-family="monospace" font-size="10" letter-spacing="1.3">{label}</text>')
    contrib_parts.append(f'<text x="{x+1}" y="380" fill="#8E8AAE" font-family="Arial,sans-serif" font-size="10">{escape(note)}</text>')
contrib_parts.extend([
    f'<text x="43" y="407" fill="#777493" font-family="monospace" font-size="9">{START.isoformat()}</text>',
    f'<text x="1055" y="407" text-anchor="end" fill="#777493" font-family="monospace" font-size="9">{TODAY.isoformat()}</text>',
    '<path d="M35 393 H1065" stroke="#A78BFA" stroke-opacity=".12"/>',
    '<text x="550" y="407" text-anchor="middle" fill="#9B95BC" font-family="monospace" font-size="9" letter-spacing="1">GITHUB CONTRIBUTION GRAPH · AUTO-SYNC EVERY 30 MIN</text>',
    '</svg>',
])
Path("contribution-activity-3d.svg").write_text("\n".join(contrib_parts), encoding="utf-8")

# Avatar image bytes are embedded in the SVG so GitHub can render the profile photo reliably.
# Generate the classic dark GitHub stats card, with live repository and language metrics.
LANG_COLORS = ["#388BFD", "#F1E05A", "#563D7C", "#3572A5", "#E34C26", "#F34B7D"]
W, H = 1050, 500
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
    '<defs><linearGradient id="panel" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0D1020"/><stop offset="1" stop-color="#11152A"/></linearGradient><linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#A78BFA"/><stop offset="1" stop-color="#7C3AED"/></linearGradient></defs>',
    '<rect width="1050" height="500" rx="16" fill="#090D19"/>',
    '<rect x="0" y="0" width="1050" height="208" rx="14" fill="url(#panel)"/>',
    '<text x="24" y="36" fill="#C4B5FD" font-family="Arial,sans-serif" font-size="19" font-weight="700">Divyanshu Juneja&#39;s GitHub Stats</text>',
]
stat_rows = [
    ("☆", "Total Stars Earned:", str(stars)),
    ("◷", f"Total Commits ({TODAY.year}):", str(year_commits)),
    ("⇧", "Total PRs:", str(pr_total)),
    ("ⓘ", "Total Issues:", str(issue_total)),
    ("▣", "Public Repos:", str(public_repos)),
]
for i, (symbol, label, value) in enumerate(stat_rows):
    y = 70 + i * 28
    parts.append(f'<text x="25" y="{y}" fill="#B9A7FF" font-family="Arial,sans-serif" font-size="18">{symbol}</text>')
    parts.append(f'<text x="51" y="{y}" fill="#E2E8F0" font-family="Arial,sans-serif" font-size="14" font-weight="600">{escape(label)}</text>')
    parts.append(f'<text x="260" y="{y}" fill="#F8FAFC" font-family="Arial,sans-serif" font-size="14" font-weight="700">{escape(value)}</text>')
# Circular profile marker echoes the reference card's badge.
parts.extend([
    '<circle cx="392" cy="116" r="43" fill="none" stroke="#292D46" stroke-width="7"/>',
    '<defs><clipPath id="profileAvatarClip"><circle cx="392" cy="116" r="34"/></clipPath></defs>',
    f'<image href="{avatar_data_uri}" x="358" y="82" width="68" height="68" preserveAspectRatio="xMidYMid slice" clip-path="url(#profileAvatarClip)"/>',
    '<circle cx="392" cy="116" r="43" fill="none" stroke="#A78BFA" stroke-width="5" stroke-linecap="round" stroke-dasharray="48 270" transform="rotate(-90 392 116)"/>',
    '<rect x="500" y="0" width="1" height="208" fill="#20263B"/>',
])
if language_total:
    bar_x, bar_y, bar_w = 540, 26, 410
    cursor = bar_x
    for i, (name, amount, pct) in enumerate(language_rows):
        width = bar_w * pct / 100
        color = LANG_COLORS[i % len(LANG_COLORS)]
        parts.append(f'<rect x="{cursor:.1f}" y="{bar_y}" width="{width:.1f}" height="13" fill="{color}"/>')
        cursor += width
    for i, (name, amount, pct) in enumerate(language_rows):
        col = i % 2
        row = i // 2
        x = 540 + col * 215
        y = 82 + row * 42
        color = LANG_COLORS[i % len(LANG_COLORS)]
        parts.append(f'<circle cx="{x+8}" cy="{y-5}" r="8" fill="{color}"/>')
        parts.append(f'<text x="{x+25}" y="{y}" fill="#E2E8F0" font-family="Arial,sans-serif" font-size="15">{escape(name)} {pct:.2f}%</text>')
else:
    parts.append('<text x="540" y="95" fill="#CBD5E1" font-family="Arial,sans-serif" font-size="15">Language statistics are not available yet.</text>')
parts.extend([
    '<text x="1008" y="194" text-anchor="end" fill="#94A3B8" font-family="Arial,sans-serif" font-size="11">LIVE DATA · GITHUB API</text>',
    '<rect x="140" y="222" width="770" height="260" rx="14" fill="#0D1020"/>',
    '<text x="175" y="256" fill="#CBD5E1" font-family="Arial,sans-serif" font-size="13">CONTRIBUTION ACTIVITY</text>',
    f'<text x="175" y="318" fill="#F8FAFC" font-family="Arial,sans-serif" font-size="40" font-weight="700">{total}</text>',
    '<text x="175" y="354" fill="#CBD5E1" font-family="Arial,sans-serif" font-size="17">Total Contributions</text>',
    f'<text x="175" y="392" fill="#94A3B8" font-family="Arial,sans-serif" font-size="14">{(TODAY - timedelta(days=363)).strftime("%b %d, %Y")} – Present</text>',
    '<path d="M 390 266 V 450 M 650 266 V 450" stroke="#8B5CF6" stroke-opacity=".55" stroke-width="1.5"/>',
    '<circle cx="520" cy="335" r="57" fill="none" stroke="#28223F" stroke-width="9"/>',
    f'<circle cx="520" cy="335" r="57" fill="none" stroke="url(#ring)" stroke-width="9" stroke-linecap="round" stroke-dasharray="358 358" transform="rotate(-90 520 335)"/>',
    '<text x="520" y="266" text-anchor="middle" fill="#F472B6" font-family="Arial,sans-serif" font-size="22">♨</text>',
    f'<text x="520" y="345" text-anchor="middle" fill="#F8FAFC" font-family="Arial,sans-serif" font-size="34" font-weight="700">{current}</text>',
    '<text x="520" y="421" text-anchor="middle" fill="#C4B5FD" font-family="Arial,sans-serif" font-size="18" font-weight="700">Current Streak</text>',
    f'<text x="520" y="452" text-anchor="middle" fill="#94A3B8" font-family="Arial,sans-serif" font-size="14">{(anchor - timedelta(days=current-1)).strftime("%b %d")} – {anchor.strftime("%b %d") if current else "No active streak"}</text>',
    f'<text x="780" y="318" text-anchor="middle" fill="#F8FAFC" font-family="Arial,sans-serif" font-size="40" font-weight="700">{longest}</text>',
    '<text x="780" y="354" text-anchor="middle" fill="#CBD5E1" font-family="Arial,sans-serif" font-size="17">Longest Streak</text>',
    f'<text x="780" y="392" text-anchor="middle" fill="#94A3B8" font-family="Arial,sans-serif" font-size="14">{STAMP}</text>',
    f'<text x="1020" y="493" text-anchor="end" fill="#64748B" font-family="monospace" font-size="10">AUTO-UPDATED EVERY 30 MIN · {STAMP}</text>',
    '</svg>',
])
Path("classic-github-stats.svg").write_text("\n".join(parts), encoding="utf-8")
print(f"Synced {USERNAME}: {total} contributions, {year_commits} commits, {pr_total} PRs, {stars} stars, {public_repos} public repos; streak {current}/{longest}.")



# Dedicated open-source panel: account-wide GitHub contributionCollection metrics.
# These count qualifying contributions across repositories, not just this profile repo.
open_source_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="340" viewBox="0 0 1100 340">
<defs><linearGradient id="osbg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#080D19"/><stop offset="1" stop-color="#1C1235"/></linearGradient><linearGradient id="osline"><stop stop-color="#38BDF8"/><stop offset="1" stop-color="#C084FC"/></linearGradient></defs>
<rect x="2" y="2" width="1096" height="336" rx="22" fill="url(#osbg)" stroke="url(#osline)" stroke-width="2"/>
<text x="36" y="42" fill="#67E8F9" font-family="monospace" font-size="14" letter-spacing="2">OPEN SOURCE // GITHUB CONTRIBUTIONS</text>
<text x="1060" y="42" text-anchor="end" fill="#94A3B8" font-family="monospace" font-size="11">UPDATED {STAMP}</text>
<g font-family="Arial,sans-serif" text-anchor="middle">
<g transform="translate(35 75)"><rect width="245" height="112" rx="15" fill="#FFFFFF" fill-opacity=".055" stroke="#38BDF8" stroke-opacity=".65"/><text x="122" y="55" fill="#F8FAFC" font-size="42" font-weight="700">{pr_total}</text><text x="122" y="84" fill="#7DD3FC" font-size="13" font-weight="700">PULL REQUESTS</text></g>
<g transform="translate(305 75)"><rect width="245" height="112" rx="15" fill="#FFFFFF" fill-opacity=".055" stroke="#8B5CF6" stroke-opacity=".7"/><text x="122" y="55" fill="#F8FAFC" font-size="42" font-weight="700">{review_total}</text><text x="122" y="84" fill="#C4B5FD" font-size="13" font-weight="700">CODE REVIEWS</text></g>
<g transform="translate(575 75)"><rect width="245" height="112" rx="15" fill="#FFFFFF" fill-opacity=".055" stroke="#EC4899" stroke-opacity=".7"/><text x="122" y="55" fill="#F8FAFC" font-size="42" font-weight="700">{issue_total}</text><text x="122" y="84" fill="#F9A8D4" font-size="13" font-weight="700">ISSUE CONTRIBUTIONS</text></g>
<g transform="translate(845 75)"><rect width="220" height="112" rx="15" fill="#FFFFFF" fill-opacity=".055" stroke="#10B981" stroke-opacity=".7"/><text x="110" y="55" fill="#F8FAFC" font-size="42" font-weight="700">{pr_repos}</text><text x="110" y="84" fill="#6EE7B7" font-size="13" font-weight="700">PR REPOSITORIES</text></g>
</g>
<rect x="35" y="220" width="1030" height="1" fill="#64748B" opacity=".35"/>
<text x="36" y="254" fill="#CBD5E1" font-family="Arial,sans-serif" font-size="15">Review activity across repositories: {review_repos} repositories</text>
<text x="36" y="283" fill="#94A3B8" font-family="Arial,sans-serif" font-size="12">Counts come from GitHub's account-wide contribution calendar. Qualifying public activity only; GitHub may apply contribution eligibility rules.</text>
<text x="1060" y="315" text-anchor="end" fill="#67E8F9" font-family="monospace" font-size="11">AUTO-SYNCED BY GITHUB ACTIONS</text>
</svg>
"""
Path("open-source-contributions.svg").write_text(open_source_svg, encoding="utf-8")
print(f"Open source: {pr_total} PRs, {review_total} reviews, {issue_total} issues across {pr_repos} PR repositories.")
