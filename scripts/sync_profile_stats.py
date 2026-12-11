#!/usr/bin/env python3
"""Sync live GitHub contribution metrics into the profile's SVG assets."""
import json
import os
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "divyanshujuneja19-dotcom")
TOKEN = os.environ["GITHUB_TOKEN"]
TODAY = datetime.now(timezone.utc).date()
START = TODAY - timedelta(days=364)

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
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
with urllib.request.urlopen(request, timeout=30) as response:
    result = json.load(response)

if result.get("errors"):
    raise RuntimeError("GitHub GraphQL error: " + json.dumps(result["errors"]))
user = result.get("data", {}).get("user")
if not user:
    raise RuntimeError(f"GitHub user {USERNAME!r} was not found.")

calendar = user["contributionsCollection"]["contributionCalendar"]
days = {
    date.fromisoformat(day["date"]): int(day["contributionCount"])
    for week in calendar["weeks"]
    for day in week["contributionDays"]
}
total = int(calendar["totalContributions"])
anchor = TODAY if days.get(TODAY, 0) else TODAY - timedelta(days=1)
current = 0
cursor = anchor
while days.get(cursor, 0) > 0:
    current += 1
    cursor -= timedelta(days=1)

longest = 0
running = 0
previous = None
for day in sorted(days):
    if days[day] > 0:
        running = running + 1 if previous == day - timedelta(days=1) else 1
        longest = max(longest, running)
    else:
        running = 0
    previous = day

stamp = TODAY.strftime("%d %b %Y").upper()
svg_path = Path("unified_3d_github_profile.svg")
svg = svg_path.read_text(encoding="utf-8")

def replace_once(old, new):
    global svg
    count = svg.count(old)
    if count != 1:
        raise RuntimeError(f"Expected one SVG marker, found {count}: {old}")
    svg = svg.replace(old, new, 1)

replace_once('<text x="172" y="104" text-anchor="middle" class="stat-shadow">31</text>',
             f'<text x="172" y="104" text-anchor="middle" class="stat-shadow">{total}</text>')
replace_once('<text x="170" y="100" text-anchor="middle" class="stat-num">31</text>',
             f'<text x="170" y="100" text-anchor="middle" class="stat-num">{total}</text>')
replace_once('<text x="170" y="142" text-anchor="middle" class="stat-label">TOTAL CONTRIBUTIONS</text>',
             '<text x="170" y="142" text-anchor="middle" class="stat-label">CONTRIBUTIONS · LAST 12 MONTHS</text>')
replace_once('<text x="170" y="168" text-anchor="middle" class="stat-date">Sep 14, 2025 - Present</text>',
             f'<text x="170" y="168" text-anchor="middle" class="stat-date">AS OF {stamp}</text>')
replace_once('<text x="2" y="20" text-anchor="middle" class="stat-shadow">2</text>',
             f'<text x="2" y="20" text-anchor="middle" class="stat-shadow">{current}</text>')
replace_once('<text x="0" y="16" text-anchor="middle" class="stat-num">2</text>',
             f'<text x="0" y="16" text-anchor="middle" class="stat-num">{current}</text>')
replace_once('<text x="190" y="208" text-anchor="middle" class="stat-date">Dec 9 - Dec 10</text>',
             f'<text x="190" y="208" text-anchor="middle" class="stat-date">AS OF {stamp}</text>')
replace_once('<text x="172" y="104" text-anchor="middle" class="stat-shadow">2</text>',
             f'<text x="172" y="104" text-anchor="middle" class="stat-shadow">{longest}</text>')
replace_once('<text x="170" y="100" text-anchor="middle" class="stat-num">2</text>',
             f'<text x="170" y="100" text-anchor="middle" class="stat-num">{longest}</text>')
replace_once('<text x="170" y="142" text-anchor="middle" class="stat-label">LONGEST STREAK</text>',
             '<text x="170" y="142" text-anchor="middle" class="stat-label">LONGEST STREAK · LAST 12 MONTHS</text>')
replace_once('<text x="170" y="168" text-anchor="middle" class="stat-date">Dec 9 - Dec 10</text>',
             f'<text x="170" y="168" text-anchor="middle" class="stat-date">AS OF {stamp}</text>')
replace_once('<text x="1120" y="0" text-anchor="end" class="stat-date">SYNCED LIVE</text>',
             f'<text x="1120" y="0" text-anchor="end" class="stat-date">SYNCED {stamp}</text>')
svg_path.write_text(svg, encoding="utf-8")

# A compact live card for the Markdown Developer Dashboard.
dashboard = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1050" height="250" viewBox="0 0 1050 250">
<defs>
 <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#090D18"/><stop offset="1" stop-color="#21113F"/></linearGradient>
 <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#38BDF8"/><stop offset="1" stop-color="#C084FC"/></linearGradient>
</defs>
<rect x="2" y="2" width="1046" height="246" rx="22" fill="url(#bg)" stroke="url(#edge)" stroke-width="2"/>
<text x="35" y="42" fill="#67E8F9" font-family="monospace" font-size="14" letter-spacing="3">GITHUB CONTRIBUTION TELEMETRY · LIVE SYNC</text>
<g font-family="Arial,sans-serif" text-anchor="middle">
 <g transform="translate(180 78)"><rect width="250" height="125" rx="16" fill="#FFFFFF" fill-opacity=".06" stroke="#8B5CF6" stroke-opacity=".55"/><text x="125" y="62" fill="#FFFFFF" font-size="43" font-weight="700">{total}</text><text x="125" y="93" fill="#C4B5FD" font-size="14" letter-spacing="1.5">CONTRIBUTIONS · 12 MO.</text></g>
 <g transform="translate(465 78)"><rect width="250" height="125" rx="16" fill="#FFFFFF" fill-opacity=".06" stroke="#38BDF8" stroke-opacity=".65"/><text x="125" y="62" fill="#FFFFFF" font-size="43" font-weight="700">{current}</text><text x="125" y="93" fill="#7DD3FC" font-size="14" letter-spacing="1.5">CURRENT STREAK</text></g>
 <g transform="translate(750 78)"><rect width="250" height="125" rx="16" fill="#FFFFFF" fill-opacity=".06" stroke="#C084FC" stroke-opacity=".65"/><text x="125" y="62" fill="#FFFFFF" font-size="43" font-weight="700">{longest}</text><text x="125" y="93" fill="#D8B4FE" font-size="14" letter-spacing="1.5">LONGEST STREAK</text></g>
</g>
<text x="1015" y="230" text-anchor="end" fill="#94A3B8" font-family="monospace" font-size="11">UPDATED {stamp} · SOURCE: GITHUB CONTRIBUTION CALENDAR</text>
</svg>
"""
Path("github-live-stats.svg").write_text(dashboard, encoding="utf-8")
print(f"Synced {USERNAME}: {total} contributions, current streak {current}, longest streak {longest} ({stamp}).")
