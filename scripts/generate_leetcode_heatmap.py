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


# Render a genuinely dimensional voxel-style telemetry card as an animated GIF.
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math

GW, GH, FRAME_COUNT = 1000, 650, 24
try:
    FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    f_head = ImageFont.truetype(BOLD, 18)
    f_small = ImageFont.truetype(FONT, 10)
    f_num = ImageFont.truetype(BOLD, 38)
except OSError:
    f_head = f_small = f_num = ImageFont.load_default()

# Deep navy environment with radial cyan/violet illumination.
background = Image.new("RGB", (GW, GH))
bp = background.load()
for yy in range(GH):
    for xx in range(GW):
        c = max(0, 1-math.sqrt(((xx-190)/620)**2+((yy-180)/450)**2))
        v = max(0, 1-math.sqrt(((xx-870)/390)**2+((yy-80)/360)**2))
        bp[xx,yy] = (int(5+10*c+8*v), int(8+15*c+4*v), int(18+32*c+24*v))

def shade(rgb, factor):
    return tuple(max(0,min(255,int(ch*factor))) for ch in rgb)

frames=[]
heat_colors=[(23,40,48),(9,105,73),(8,151,84),(26,205,105),(105,255,170)]
for frame in range(FRAME_COUNT):
    phase=2*math.pi*frame/FRAME_COUNT
    im=background.copy().convert("RGBA")
    d=ImageDraw.Draw(im,"RGBA")

    # Ambient perspective grid and floating particles.
    for x in range(25,GW,38): d.line((x,0,x,GH),fill=(110,160,225,10),width=1)
    for y in range(20,GH,38): d.line((0,y,GW,y),fill=(110,160,225,10),width=1)
    for i in range(40):
        x=(i*179+61)%GW; y=(i*97+29)%GH
        d.ellipse((x,y,x+2,y+2),fill=(155,220,255,38))

    # Extruded enclosure: offset dark body, front glass face, bevel highlights.
    d.rounded_rectangle((27,25,984,638),radius=28,fill=(2,4,12,255),outline=(64,90,139,170),width=3)
    d.rounded_rectangle((20,17,977,630),radius=27,fill=(10,15,29,248),outline=(89,120,173,210),width=2)
    d.rounded_rectangle((25,22,972,625),radius=23,outline=(108,87,190,95),width=1)
    d.line((48,27,330,27),fill=(94,255,235,145),width=2)
    d.line((675,620,948,620),fill=(177,119,255,130),width=2)

    # Header and recessed global rank plate.
    d.rounded_rectangle((46,38,83,75),radius=11,fill=(38,31,17,255),outline=(255,190,61,255),width=2)
    d.text((64,56),"L",font=f_head,anchor="mm",fill=(255,205,90,255))
    d.text((98,42),USERNAME,font=f_head,fill=(242,247,255,255))
    d.rounded_rectangle((226,45,294,68),radius=11,fill=(8,48,38,255),outline=(47,212,135,190),width=1)
    d.ellipse((236,53,244,61),fill=(74,255,154,255))
    d.text((251,50),"ACTIVE",font=f_small,fill=(151,255,195,255))
    d.rounded_rectangle((779,34,950,81),radius=12,fill=(4,8,18,255),outline=(75,94,142,210),width=2)
    d.line((790,37,937,37),fill=(159,125,255,100),width=2)
    d.text((934,41),f"#{ranking:,}",font=f_head,anchor="ra",fill=(255,220,113,255))
    d.text((934,66),"GLOBAL RANK",font=f_small,anchor="ra",fill=(142,157,188,255))
    d.line((45,96,952,96),fill=(90,109,145,115),width=1)

    # Solved ring built from multiple concentric bevels and a moving specular marker.
    cx,cy,radius=170,218,68
    d.ellipse((cx-radius-5,cy-radius+5,cx+radius+5,cy+radius+15),fill=(3,5,12,255),outline=(3,5,12,255),width=12)
    d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill=(11,19,36,255),outline=(81,94,121,255),width=13)
    d.ellipse((cx-radius+8,cy-radius+8,cx+radius-8,cy+radius-8),outline=(29,43,67,255),width=4)
    solved_fraction=min(1.0,total_solved/3000)
    d.arc((cx-radius,cy-radius,cx+radius,cy+radius),-90,-90+360*solved_fraction,fill=(255,183,48,255),width=12)
    d.arc((cx-radius+5,cy-radius+5,cx+radius-5,cy+radius-5),-90,-90+360*solved_fraction,fill=(255,231,140,180),width=3)
    a=-math.pi/2+phase
    dot=(cx+radius*math.cos(a),cy+radius*math.sin(a))
    d.ellipse((dot[0]-10,dot[1]-10,dot[0]+10,dot[1]+10),fill=(255,197,66,70))
    d.ellipse((dot[0]-5,dot[1]-5,dot[0]+5,dot[1]+5),fill=(255,245,195,255))
    d.text((cx,cy-5),str(total_solved),font=f_num,anchor="mm",fill=(247,250,255,255))
    d.text((cx,cy+29),"SOLVED",font=f_small,anchor="mm",fill=(151,211,218,255))

    # Raised, bevelled difficulty modules.
    rows=[
      ("Easy",difficulty_counts["Easy"],979,(103,232,143)),
      ("Medium",difficulty_counts["Medium"],2160,(255,195,75)),
      ("Hard",difficulty_counts["Hard"],999,(255,103,133))
    ]
    for idx,(label,value,denom,color) in enumerate(rows):
        y=126+idx*68
        d.rounded_rectangle((365,y+5,951,y+62),radius=15,fill=(2,5,13,255),outline=(3,5,12,255),width=3)
        d.rounded_rectangle((360,y,946,y+57),radius=14,fill=(19,28,49,255),outline=(78,101,148,190),width=1)
        d.line((375,y+2,930,y+2),fill=(190,211,255,45),width=1)
        d.ellipse((380,y+17,391,y+28),fill=(*color,255))
        d.text((402,y+12),label,font=f_head,fill=(238,245,255,255))
        d.text((924,y+12),f"{value:,} / {denom:,}",font=f_head,anchor="ra",fill=(237,243,255,255))
        d.rounded_rectangle((382,y+39,923,y+47),radius=4,fill=(4,7,15,255))
        d.rounded_rectangle((382,y+38,923,y+43),radius=3,fill=(52,62,83,255))
        width=max(7,541*min(1,value/denom))
        d.rounded_rectangle((382,y+38,382+width,y+44),radius=3,fill=(*color,255))
        d.line((384,y+39,382+width-2,y+39),fill=(255,255,255,80),width=1)

    d.line((45,341,952,341),fill=(95,111,145,130),width=1)
    d.text((54,355),"Heatmap (Last 52 Weeks)",font=f_head,fill=(238,244,255,255))
    d.rounded_rectangle((759,352,850,375),radius=9,fill=(8,39,39,255),outline=(53,195,165,190),width=1)
    d.text((804,364),"3D VOXEL MAP",font=f_small,anchor="mm",fill=(145,255,218,255))

    # Isometric contribution platform: a balanced, readable 3D matrix.
    # The weekly axis is almost horizontal, avoiding the overly steep ribbon look.
    base_x,base_y=91,411
    vx,vy=15.0,-0.62        # weekly axis: 52 weeks across the panel
    rx,ry=1.15,12.0         # weekday axis: seven clearly separated rows
    half_w,half_h=6.1,4.0
    plane=[(base_x-13,base_y-5),(base_x+51*vx+13,base_y+51*vy-5),
           (base_x+51*vx+7*rx+13,base_y+51*vy+7*ry+5),
           (base_x+7*rx-13,base_y+7*ry+5)]
    d.polygon([(x+4,y+15) for x,y in plane],fill=(0,0,0,125))
    d.polygon([(x,y+9) for x,y in plane],fill=(5,17,32,255),outline=(27,191,190,150))
    d.polygon(plane,fill=(9,21,39,220),outline=(69,211,210,125))
    d.line((plane[0][0],plane[0][1],plane[1][0],plane[1][1]),
           fill=(114,255,236,165),width=2)
    for week in range(52):
        for dow in range(7):
            day=START+dt.timedelta(days=week*7+dow)
            if day>TODAY: continue
            count=counts.get(day,0)
            lev=level(count)
            top=heat_colors[lev]
            x=base_x+week*vx+dow*rx
            y=base_y+week*vy+dow*ry
            depth=5+lev*1.2
            # Shadow below and behind each voxel.
            shadow=[(x-half_w+2,y+half_h+depth+2),(x+2,y+half_h+depth+2),
                    (x+half_w+2,y+2*half_h+depth+2),(x+2,y+3*half_h+depth+2)]
            d.polygon(shadow,fill=(0,0,0,105))
            # Left and right vertical faces create real cube volume.
            left_face=[(x-half_w,y),(x,y+half_h),(x,y+half_h+depth),(x-half_w,y+depth)]
            right_face=[(x,y+half_h),(x+half_w,y),(x+half_w,y+depth),(x,y+half_h+depth)]
            d.polygon(left_face,fill=(*shade(top,.48),255),outline=(4,22,25,255))
            d.polygon(right_face,fill=(*shade(top,.68),255),outline=(4,22,25,255))
            # Diamond top face, brighter and slightly reflective.
            top_face=[(x-half_w,y),(x,y-half_h),(x+half_w,y),(x,y+half_h)]
            d.polygon(top_face,fill=(*top,255),outline=(*shade(top,1.35),255))
            d.line((x-half_w+1,y-1,x,y-half_h+1),fill=(218,255,229,150),width=1)
            if count and abs(week-((frame*2.2)%52))<2:
                d.ellipse((x-4,y-3,x+4,y+3),fill=(210,255,230,95))

    # Restrained holographic base rings and a scanning beam above the platform.
    d.arc((205,452,820,535),8,170,fill=(71,236,220,125),width=2)
    d.arc((230,458,795,526),190,345,fill=(142,111,255,105),width=2)
    beam_x=91+(frame*34)%790
    d.line((beam_x,365,beam_x-12,474),fill=(130,255,228,105),width=2)
    d.line((beam_x+2,365,beam_x-10,474),fill=(185,255,244,40),width=6)

    d.text((54,550),START.isoformat(),font=f_small,fill=(189,204,225,255))
    d.text((946,550),TODAY.isoformat(),font=f_small,anchor="ra",fill=(189,204,225,255))
    d.rounded_rectangle((220,574,780,612),radius=16,fill=(7,17,34,235),outline=(70,188,190,115),width=1)
    d.ellipse((241,589,249,597),fill=(81,245,192,255))
    d.text((260,583),f"{total_submissions:,} SUBMISSIONS",font=f_small,fill=(210,230,249,255))
    d.text((430,583),f"{active_days} ACTIVE DAYS",font=f_small,fill=(210,230,249,255))
    d.text((580,583),f"{max_streak} DAY BEST STREAK",font=f_small,fill=(210,230,249,255))
    d.text((500,601),"AUTO-SYNC EVERY 30 MIN",font=f_small,anchor="mm",fill=(116,230,221,255))
    frames.append(im.convert("RGB").quantize(colors=160))

frames[0].save("leetcode-holographic.gif",save_all=True,append_images=frames[1:],
               duration=100,loop=0,optimize=True)
