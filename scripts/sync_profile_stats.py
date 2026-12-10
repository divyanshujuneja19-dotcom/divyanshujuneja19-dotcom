#!/usr/bin/env python3
"""Refresh the live GitHub contribution figures embedded in the profile SVGs."""
import json
import os
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "divyanshujuneja19-dotcom")
TOKEN = os.environ["GITHUB_TOKEN"]
TODAY = datetime.now(timezone.utc).date()
FROM = TODAY - timedelta(days=364)

query = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { date contributionCount }
        }
      }
    }
  }
}
"""
payload = {
    "query": query,
    "variables": {
        "login": USERNAME,
        "from": FROM.isoformat() + "T00:00:00Z",
        "to": TODAY.isoformat() + "T23:59:59Z",
    },
}
request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps(payload).encode("utf-8"),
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
    raise RuntimeError(f"GitHub user {USERNAME!r} was not found or is not accessible.")

calendar = user["contributionsCollection"]["contributionCalendar"]
days = {}
for week in calendar["weeks"]:
    for item in week["contributionDays"]:
        days[date.fromisoformat(item["date"])] = int(item["contributionCount"])

total = int(calendar["totalContributions"])
# GitHub streak convention: a streak may still be current if the latest
# contribution was yesterday and today's contribution has not happened yet.
anchor = TODAY if days.get(TODAY, 0) > 0 else TODAY - timedelta(days=1)
current_streak = 0
cursor = anchor
while days.get(cursor, 0) > 0:
    current_streak += 1
    cursor -= timedelta(days=1)

longest_streak = 0
running = 0
previous = None
for day in sorted(days):
    if days[day] > 0:
        running = running + 1 if previous == day - timedelta(days=1) else 1
        longest_streak = max(longest_streak, running)
        previous = day
    else:
        running = 0
        previous = day

date_label = TODAY.strftime("%d %b %Y").upper()
main_path = Path("unified_3d_github_profile.svg")
main_svg = main_path.read_text(encoding="utf-8")

replacements = {
    '<text x="172" y="104" text-anchor="middle" class="stat-shadow">31</text>':
        f'<text x="172" y="104" text-anchor="middle" class="stat-shadow">{total}</text>',
    '<text x="170" y="100" text-anchor="middle" class="stat-num">31</text>':
        f'<text x="170" y="100" text-anchor="middle" class="stat-num">{total}</text>',
    '<text x="170" y="142" text-anchor="middle" class="stat-label">TOTAL CONTRIBUTIONS</text>':
        '<text x="170" y="142" text-anchor="middle" class="stat-label">CONTRIBUTIONS (12 MO.)</text>',
    '<text x="170" y="168" text-anchor="middle" class="stat-date">Sep 14, 2025 - Present</text>':
        f'<text x="170" y="168" text-anchor="middle" class="stat-date">LAST 12 MONTHS · {date_label}</text>',
    '<text x="2" y="20" text-anchor="middle" class="stat-shadow">2</text>':
        f'<text x="2" y="20" text-anchor="middle" class="stat-shadow">{current_streak}</text>',
    '<text x="0" y="16" text-anchor="middle" class="stat-num">2</text>':
        f'<text x="0" y="16" text-anchor="middle" class="stat-num">{current_streak}</text>',
    '<text x="190" y="208" text-anchor="middle" class="stat-date">Dec 9 - Dec 10</text>':
        f'<text x="190" y="208" text-anchor="middle" class="stat-date">AS OF {date_label}</text>',
    '<text x="172" y="104" text-anchor="middle" class="stat-shadow">2</text>':
        f'<text x="172" y="104" text-anchor="middle" class="stat-shadow">{longest_streak}</text>',
    '<text x="170" y="100" text-anchor="middle" class="stat-num">2</text>':
        f'<text x="170" y="100" text-anchor="middle" class="stat-num">{longest_streak}</text>',
    '<text x="170" y="142" text-anchor="middle" class="stat-label">LONGEST STREAK</text>':
        '<text x="170" y="142" text-anchor="middle" class="stat-label">LONGEST STREAK (12 MO.)</text>',
    '<text x="170" y="168" text-anchor="middle" class="stat-date">Dec 9 - Dec 10</text>':
        f'<text x="170" y="168" text-anchor="middle" class="stat-date">LAST 12 MONTHS · {date_label}</text>',
    '<text x="1120" y="0" text-anchor="end" class="stat-date">SYNCED LIVE</text>':
        f'<text x="1120" y="0" text-anchor="end" class="stat-date">SYNCED {date_label}</text>',
}
for old, new in replacements.items():
    count = main_svg.count(old)
    if count != 1:
        raise RuntimeError(f"Expected one occurrence of SVG marker ({count} found): {old}")
    main_svg = main_svg.replace(old, new, 1)
main_path.write_text(main_svg, encoding="utf-8")

arcade_path = Path("3d_animated_contribution_space_invaders.svg")
arcade_svg = arcade_path.read_text(encoding="utf-8")
arcade_replacements = {
    "CONTRIBUTION MATRIX // 3D SPACE INVADERS":
        "CONTRIBUTION MATRIX // LIVE 12-MONTH DATA",
    "STATUS: DEFENDING REPO":
        f"{total} CONTRIBUTIONS // {date_label}",
}
for old, new in arcade_replacements.items():
    if arcade_svg.count(old) != 1:
        raise RuntimeError(f"Expected one arcade SVG marker: {old}")
    arcade_svg = arcade_svg.replace(old, new, 1)
arcade_path.write_text(arcade_svg, encoding="utf-8")

print(
    f"Synced {USERNAME}: {total} contributions in the last 12 months, "
    f"current streak {current_streak}, longest streak {longest_streak}."
)
