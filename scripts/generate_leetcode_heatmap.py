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

# Premium holographic LeetCode dashboard. All displayed metrics remain live API data.
W, H = 1000, 700
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
    """<defs>
      <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#070d1d"/><stop offset=".52" stop-color="#10152f"/><stop offset="1" stop-color="#17102e"/></linearGradient>
      <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#54f4e8"/><stop offset=".48" stop-color="#7c83ff"/><stop offset="1" stop-color="#ed7bff"/></linearGradient>
      <linearGradient id="glass" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#172747" stop-opacity=".94"/><stop offset="1" stop-color="#0b1328" stop-opacity=".94"/></linearGradient>
      <radialGradient id="aura"><stop stop-color="#2ce4ec" stop-opacity=".34"/><stop offset=".55" stop-color="#7567ff" stop-opacity=".14"/><stop offset="1" stop-color="#7567ff" stop-opacity="0"/></radialGradient>
      <radialGradient id="orb"><stop stop-color="#e6ffff"/><stop offset=".12" stop-color="#70f7f0"/><stop offset=".42" stop-color="#6678ff"/><stop offset=".76" stop-color="#282e70"/><stop offset="1" stop-color="#11172f"/></radialGradient>
      <linearGradient id="easy" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#39e6b0"/><stop offset="1" stop-color="#8bffbb"/></linearGradient>
      <linearGradient id="medium" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#ffc45d"/><stop offset="1" stop-color="#fff0a3"/></linearGradient>
      <linearGradient id="hard" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#ff668e"/><stop offset="1" stop-color="#ffb0d0"/></linearGradient>
      <filter id="glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="7" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      <filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="18"/></filter>
      <pattern id="grid" width="34" height="34" patternUnits="userSpaceOnUse"><path d="M34 0H0V34" fill="none" stroke="#8ea9ff" stroke-opacity=".075" stroke-width="1"/></pattern>
      <style>
        @keyframes float {0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}
        @keyframes orbit {from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
        @keyframes counter {from{transform:rotate(0deg)}to{transform:rotate(-360deg)}}
        @keyframes pulse {0%,100%{opacity:.45}50%{opacity:1}}
        @keyframes scan {0%{transform:translateY(-180px)}100%{transform:translateY(220px)}}
        .float{animation:float 6s ease-in-out infinite}.orbit{transform-origin:205px 245px;animation:orbit 28s linear infinite}.counter{transform-origin:205px 245px;animation:counter 19s linear infinite}.pulse{animation:pulse 3.4s ease-in-out infinite}.scan{animation:scan 8s linear infinite}
        text{font-family:Inter,Segoe UI,Arial,sans-serif;fill:#edf6ff}
        .muted{fill:#91a4c8}.micro{font-size:11px;letter-spacing:2.4px;font-weight:700}.label{font-size:14px;letter-spacing:1.6px;font-weight:700}.number{font-size:30px;font-weight:800}.panel{fill:url(#glass);stroke:#6d8bb8;stroke-opacity:.3;stroke-width:1.2}
      </style>
    </defs>""",
    '<rect width="1000" height="600" rx="28" fill="url(#bg)"/>',
    '<rect width="1000" height="600" rx="28" fill="url(#grid)"/>',
    '<ellipse cx="215" cy="240" rx="240" ry="230" fill="url(#aura)"/>',
    '<ellipse cx="810" cy="90" rx="230" ry="160" fill="#7b55ff" opacity=".12" filter="url(#soft)"/>',
    '<rect x="8" y="8" width="984" height="584" rx="24" fill="none" stroke="url(#edge)" stroke-width="2" opacity=".9"/>',
    '<path d="M34 70V34H70 M930 34H966V70 M34 530V566H70 M930 566H966V530" fill="none" stroke="url(#edge)" stroke-width="2.5" opacity=".9"/>',
    '<g opacity=".25" stroke="#93baff" fill="none"><path d="M0 120H1000M0 395H1000"/></g>',
    '<text x="54" y="54" class="micro" fill="#79f5e8">LIVE ALGORITHM PROFILE / 01</text>',
    f'<text x="54" y="103" font-size="35" font-weight="800">{escape(USERNAME)}</text>',
    '<text x="56" y="128" class="micro muted">PROBLEM SOLVING · CONSISTENCY · GROWTH</text>',
    '<g transform="translate(745 48)"><rect width="205" height="38" rx="19" fill="#102e38" stroke="#43e8d1" stroke-opacity=".8"/><circle cx="21" cy="19" r="5" fill="#53f4d5" filter="url(#glow)"/><text x="38" y="24" font-size="12" font-weight="700" letter-spacing="1.4" fill="#a8fff0">LIVE LEETCODE DATA</text></g>',
    # Floating holographic orb with multiple orbital planes.
    '<g class="float">',
    '<circle cx="205" cy="245" r="150" fill="none" stroke="#7e9cff" stroke-opacity=".16"/>',
    '<circle cx="205" cy="245" r="126" fill="url(#aura)" opacity=".7"/>',
    '<circle cx="205" cy="245" r="81" fill="url(#orb)" opacity=".92" stroke="#8ef8f0" stroke-opacity=".65" stroke-width="1.5"/>',
    '<circle cx="205" cy="245" r="68" fill="none" stroke="#d4ffff" stroke-opacity=".26"/>',
    '<g class="orbit"><ellipse cx="205" cy="245" rx="132" ry="48" fill="none" stroke="#5df5e6" stroke-width="2" opacity=".75"/><circle cx="337" cy="245" r="5" fill="#a7fff4" filter="url(#glow)"/></g>',
    '<g class="counter"><ellipse cx="205" cy="245" rx="54" ry="139" fill="none" stroke="#b38cff" stroke-width="1.8" opacity=".8"/><circle cx="205" cy="106" r="4" fill="#e9b7ff" filter="url(#glow)"/></g>',
    '<ellipse cx="205" cy="245" rx="114" ry="114" fill="none" stroke="#8da5ff" stroke-opacity=".3" stroke-dasharray="3 8"/>',
    '<path d="M91 245H319M205 131V359" stroke="#a9e9ff" stroke-opacity=".18" stroke-dasharray="3 7"/>',
    '<text x="205" y="239" text-anchor="middle" font-size="54" font-weight="800" filter="url(#glow)">' + str(total_solved) + '</text>',
    '<text x="205" y="264" text-anchor="middle" class="micro" fill="#c4fff7">SOLVED</text>',
    '<text x="205" y="390" text-anchor="middle" class="micro muted">HOLOGRAPHIC PERFORMANCE CORE</text>',
    '</g>',
    # Rank panel.
    '<g class="float" style="animation-delay:-2s"><rect x="62" y="418" width="286" height="88" rx="16" class="panel"/>',
    '<text x="84" y="446" class="micro muted">GLOBAL LEETCODE RANK</text>',
    f'<text x="84" y="482" font-size="29" font-weight="800" fill="#e8f7ff">#{ranking:,}</text>',
    '<path d="M270 466l12-12 12 7 17-23 13 8" fill="none" stroke="#62eee0" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>',
    '<circle cx="324" cy="446" r="4" fill="#a3fff4" filter="url(#glow)"/></g>',
]
# Difficulty panels with live accepted-solution counts and proportional progress bars.
for index, (difficulty, color, gradient, denominator) in enumerate([
    ("EASY", "#73efb9", "easy", 979),
    ("MEDIUM", "#ffd27a", "medium", 2160),
    ("HARD", "#ff8caf", "hard", 999),
]):
    y = 150 + index * 94
    value = difficulty_counts[difficulty.title()]
    fraction = min(1, value / denominator)
    parts.extend([
        f'<g class="float" style="animation-delay:-{index * 1.2}s">',
        f'<rect x="405" y="{y}" width="545" height="76" rx="16" class="panel"/>',
        f'<circle cx="435" cy="{y+27}" r="5" fill="{color}" filter="url(#glow)"/>',
        f'<text x="455" y="{y+32}" class="label" fill="{color}">{difficulty}</text>',
        f'<text x="920" y="{y+34}" text-anchor="end" font-size="25" font-weight="800">{value:,} <tspan class="muted" font-size="17">/ {denominator:,}</tspan></text>',
        f'<rect x="430" y="{y+52}" width="490" height="7" rx="3.5" fill="#293653"/>',
        f'<rect x="430" y="{y+52}" width="{490*fraction:.1f}" height="7" rx="3.5" fill="url(#{gradient})"/>',
        '</g>',
    ])
# Heatmap panel.
parts.extend([
    '<rect x="62" y="520" width="888" height="160" rx="13" fill="#0b1429" stroke="#7792c0" stroke-opacity=".3"/>',
    '<text x="80" y="542" class="micro muted">52-WEEK SUBMISSION MATRIX</text>',
    f'<text x="930" y="542" text-anchor="end" font-size="12" fill="#8ea5c8">{total_submissions:,} SUBMISSIONS  ·  {active_days} ACTIVE DAYS  ·  {max_streak} DAY BEST STREAK</text>',
])
# Dense 52-week calendar across the lower panel; each cell is date-addressable.
cell, gap = 11, 4
step = cell + gap
left, top = 80, 550
colors = ["#19243a", "#075b58", "#078c80", "#25cbb1", "#a0fff0"]
for week in range(52):
    for dow in range(7):
        day = START + dt.timedelta(days=week * 7 + dow)
        if day > TODAY:
            continue
        count = counts.get(day, 0)
        x, y = left + week * step, top + dow * step
        title = f"{day.isoformat()}: {count} submission(s)"
        parts.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
            f'fill="{colors[level(count)]}"><title>{escape(title)}</title></rect>'
        )
parts.extend([
    '<text x="80" y="675" font-size="10" class="muted">' + START.isoformat() + '</text>',
    '<text x="930" y="592" text-anchor="end" font-size="10" class="muted">' + TODAY.isoformat() + '</text>',
    '<path class="scan" d="M50 160H950" stroke="#8fffee" stroke-opacity=".12" stroke-width="2"/>',
    '</svg>'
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
}, indent=2) + "\n", encoding="utf-8")

print(
    f"Generated LeetCode card for {USERNAME}: rank {ranking}, {total_solved} solved "
    f"(Easy {difficulty_counts['Easy']}, Medium {difficulty_counts['Medium']}, "
    f"Hard {difficulty_counts['Hard']}), {total_submissions} submissions, "
    f"{active_days} active days, max streak {max_streak}."
)


# GitHub README supports animated GIFs reliably; render real frames rather than
# depending on CSS animation in an embedded SVG.
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math

GW, GH, N = 1000, 620, 20
try:
    fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
    fm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
    fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
except OSError:
    fb = fm = fs = ImageFont.load_default()

# Reuse one rendered gradient background for all frames.
background = Image.new("RGB", (GW, GH))
p = background.load()
for yy in range(GH):
    for xx in range(GW):
        a = max(0, 1-math.sqrt(((xx-230)/470)**2+((yy-250)/390)**2))
        b = max(0, 1-math.sqrt(((xx-850)/420)**2+((yy-80)/300)**2))
        p[xx,yy] = (int(7+12*a+10*b), int(12+15*a+4*b), int(27+38*a+25*b))
frames=[]
for fi in range(N):
    phase=2*math.pi*fi/N
    im=background.copy().convert("RGBA")
    d=ImageDraw.Draw(im,"RGBA")
    for x in range(25,GW,40): d.line((x,0,x,GH),fill=(125,155,220,13))
    for y in range(20,GH,40): d.line((0,y,GW,y),fill=(125,155,220,13))
    d.rounded_rectangle((8,8,992,612),radius=25,outline=(80,230,222,210),width=2)
    d.rounded_rectangle((14,14,986,606),radius=22,outline=(150,120,255,100),width=1)
    d.text((48,35),"MR-JUNEJA  /  LEETCODE PERFORMANCE",font=fs,fill=(115,245,232,255))
    d.text((48,60),"Algorithm Profile",font=fb,fill=(240,247,255,255))
    d.rounded_rectangle((755,38,951,77),radius=19,fill=(12,43,52,235),outline=(62,231,208,230))
    d.ellipse((771,52,782,63),fill=(84,255,220,255))
    d.text((791,49),"LIVE LEETCODE DATA",font=fs,fill=(179,255,240,255))
    # Holographic sphere with parallax orbital paths and animated light nodes.
    cx,cy=235,280
    glow=Image.new("RGBA",(GW,GH),(0,0,0,0)); gd=ImageDraw.Draw(glow)
    gd.ellipse((cx-130,cy-130,cx+130,cy+130),fill=(69,100,255,70))
    glow=glow.filter(ImageFilter.GaussianBlur(35)); im=Image.alpha_composite(im,glow); d=ImageDraw.Draw(im,"RGBA")
    d.ellipse((cx-91,cy-91,cx+91,cy+91),fill=(25,40,98,245),outline=(104,245,240,220),width=2)
    d.ellipse((cx-75,cy-77,cx+70,cy+67),fill=(44,65,140,180),outline=(158,151,255,170),width=2)
    d.ellipse((cx-60,cy-67,cx+20,cy+12),fill=(142,225,255,45))
    d.ellipse((cx-39,cy-57,cx+2,cy-16),fill=(220,255,255,100))
    for off,col in [(0,(76,250,225,255)),(1.05,(180,135,255,230)),(2.1,(110,165,255,210))]:
        ang=phase+off; pts=[]
        for k in range(121):
            t=2*math.pi*k/120
            pts.append((cx+math.cos(t)*138*math.cos(ang)-math.sin(t)*37*math.sin(ang),
                        cy+math.cos(t)*138*math.sin(ang)*.52+math.sin(t)*37*math.cos(ang)))
        d.line(pts,fill=col,width=3)
        q=pts[(fi*6+int(off*12))%120]
        d.ellipse((q[0]-7,q[1]-7,q[0]+7,q[1]+7),fill=(215,255,250,255),outline=col,width=2)
    d.text((cx,cy-12),str(total_solved),font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",48),anchor="mm",fill=(248,253,255,255))
    d.text((cx,cy+29),"SOLVED",font=fs,anchor="mm",fill=(171,255,244,255))
    d.text((cx,428),"HOLOGRAPHIC CORE",font=fs,anchor="mm",fill=(145,168,220,255))
    d.rounded_rectangle((55,462,415,560),radius=17,fill=(16,28,53,235),outline=(86,126,190,170))
    d.text((77,482),"GLOBAL LEETCODE RANK",font=fs,fill=(142,169,213,255))
    d.text((77,510),f"#{ranking:,}",font=fb,fill=(240,249,255,255))
    for idx,(label,val,den,col) in enumerate([
        ("EASY",difficulty_counts["Easy"],979,(84,235,174,255)),
        ("MEDIUM",difficulty_counts["Medium"],2160,(255,202,103,255)),
        ("HARD",difficulty_counts["Hard"],999,(255,112,160,255))]):
        y=135+idx*108
        d.rounded_rectangle((455,y,949,y+88),radius=16,fill=(17,29,54,235),outline=(95,124,183,165))
        d.ellipse((477,y+22,487,y+32),fill=col)
        d.text((501,y+17),label,font=fs,fill=col)
        d.text((925,y+12),f"{val:,} / {den:,}",font=fm,anchor="ra",fill=(239,246,255,255))
        d.rounded_rectangle((480,y+57,923,y+65),radius=4,fill=(48,61,87,255))
        d.rounded_rectangle((480,y+57,480+max(5,443*min(1,val/den)),y+65),radius=4,fill=col)
    d.text((455,474),"52-WEEK SUBMISSION MATRIX",font=fs,fill=(151,180,222,255))
    heat=[(24,36,57,255),(7,91,88,255),(8,140,128,255),(37,203,177,255),(160,255,240,255)]
    for week in range(52):
        for dow in range(7):
            day=START+dt.timedelta(days=week*7+dow)
            if day<=TODAY:
                x=458+week*9; y=497+dow*9
                d.rounded_rectangle((x,y,x+6,y+6),radius=1,fill=heat[level(counts.get(day,0))])
    beam=70+(fi*47)%860
    d.line((beam,112,beam,448),fill=(113,255,241,45),width=3)
    d.text((80,584),f"{total_submissions:,} SUBMISSIONS  ·  {active_days} ACTIVE DAYS  ·  {max_streak} DAY BEST STREAK",font=fs,fill=(147,174,216,255))
    frames.append(im.convert("RGB").quantize(colors=128))
frames[0].save("leetcode-holographic.gif",save_all=True,append_images=frames[1:],duration=100,loop=0,optimize=True)
