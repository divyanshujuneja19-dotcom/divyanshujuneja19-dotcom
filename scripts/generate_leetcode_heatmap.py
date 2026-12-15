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


# Render a premium holographic dashboard with a readable, near-horizontal
# 52-week matrix. The contribution cells stay date-accurate and data-driven.
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math

GW, GH, FRAME_COUNT = 1000, 650, 24
try:
    FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    f_micro = ImageFont.truetype(BOLD, 10)
    f_small = ImageFont.truetype(FONT, 11)
    f_label = ImageFont.truetype(BOLD, 15)
    f_head = ImageFont.truetype(BOLD, 19)
    f_num = ImageFont.truetype(BOLD, 43)
    f_rank = ImageFont.truetype(BOLD, 28)
except OSError:
    f_micro = f_small = f_label = f_head = f_num = f_rank = ImageFont.load_default()

def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

def shade(rgb, factor):
    return tuple(max(0, min(255, int(ch * factor))) for ch in rgb)

def panel(draw, box, radius=17):
    x1,y1,x2,y2=box
    rounded(draw,(x1+3,y1+7,x2+3,y2+8),radius,(0,0,0,145))
    rounded(draw,box,radius,(15,25,47,250),(83,111,159,190),1)
    draw.line((x1+14,y1+2,x2-14,y1+2),fill=(180,213,255,45),width=1)

def draw_orb(draw, frame):
    cx,cy=205,205
    # Soft radial halo, layered glass rings and a bright central core.
    for r,alpha in [(112,18),(94,22),(77,26)]:
        draw.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(48,110,207,alpha))
    draw.ellipse((cx-73,cy-73,cx+73,cy+73),fill=(13,25,57,255),outline=(94,132,209,220),width=2)
    draw.ellipse((cx-62,cy-62,cx+62,cy+62),fill=(27,43,91,255),outline=(82,225,222,145),width=2)
    draw.ellipse((cx-50,cy-50,cx+50,cy+50),fill=(43,69,139,255),outline=(173,152,255,150),width=2)
    # Animated elliptical orbital paths, restrained so they frame rather than obscure the score.
    phase=2*math.pi*frame/FRAME_COUNT
    draw.ellipse((cx-103,cy-38,cx+103,cy+38),outline=(83,239,223,170),width=2)
    draw.arc((cx-111,cy-51,cx+111,cy+51),int(phase*180/math.pi),int(phase*180/math.pi)+205,fill=(187,137,255,220),width=2)
    draw.arc((cx-86,cy-94,cx+86,cy+94),int(-phase*180/math.pi),int(-phase*180/math.pi)+190,fill=(98,164,255,160),width=2)
    for a,rr,col in [(phase,103,(142,255,240,255)),(phase+2.1,105,(221,169,255,255)),(phase+4.2,94,(121,177,255,255))]:
        x=cx+rr*math.cos(a); y=cy+37*math.sin(a)
        draw.ellipse((x-5,y-5,x+5,y+5),fill=col)
        draw.ellipse((x-9,y-9,x+9,y+9),outline=(*col[:3],85),width=2)
    draw.ellipse((cx-37,cy-37,cx+37,cy+37),fill=(91,124,231,255),outline=(173,248,255,255),width=2)
    draw.text((cx,cy-6),str(total_solved),font=f_num,anchor="mm",fill=(255,255,255,255),stroke_width=1,stroke_fill=(119,183,255,170))
    draw.text((cx,cy+25),"SOLVED",font=f_micro,anchor="mm",fill=(199,245,255,255))

# Precompute the 52 x 7 matrix in chronological order.
matrix=[]
for week in range(52):
    col=[]
    for dow in range(7):
        day=START+dt.timedelta(days=week*7+dow)
        col.append((day,counts.get(day,0)) if day<=TODAY else (day,None))
    matrix.append(col)

heat_colors=[(22,34,54),(12,75,77),(12,133,116),(31,192,158),(128,255,220)]
difficulty_rows=[
    ("EASY",difficulty_counts["Easy"],979,(91,238,178)),
    ("MEDIUM",difficulty_counts["Medium"],2160,(255,202,105)),
    ("HARD",difficulty_counts["Hard"],999,(255,121,161))
]
frames=[]
for frame in range(FRAME_COUNT):
    # Premium midnight gradient background.
    im=Image.new("RGB",(GW,GH))
    px=im.load()
    for yy in range(GH):
        for xx in range(GW):
            a=max(0,1-math.sqrt(((xx-170)/660)**2+((yy-180)/520)**2))
            b=max(0,1-math.sqrt(((xx-900)/420)**2+((yy-40)/390)**2))
            px[xx,yy]=(int(5+9*a+10*b),int(9+17*a+5*b),int(20+31*a+25*b))
    im=im.convert("RGBA")
    d=ImageDraw.Draw(im,"RGBA")

    # Fine technical grid and ambient specks.
    for x in range(28,GW,40): d.line((x,0,x,GH),fill=(112,155,225,8),width=1)
    for y in range(22,GH,40): d.line((0,y,GW,y),fill=(112,155,225,8),width=1)
    for i in range(34):
        x=(i*193+47)%GW; y=(i*107+31)%GH
        d.ellipse((x,y,x+2,y+2),fill=(163,220,255,35))

    # Layered outer chassis with cyan-to-violet rails.
    rounded(d,(23,22,980,630),30,(1,4,13,255),(79,101,151,210),3)
    rounded(d,(17,16,974,624),28,(8,14,30,255),(116,130,194,225),2)
    rounded(d,(24,23,967,617),23,(10,18,37,255),(61,221,209,95),1)
    d.line((48,26,350,26),fill=(76,245,226,220),width=2)
    d.line((650,614,944,614),fill=(184,116,255,205),width=2)
    d.line((45,104,950,104),fill=(93,119,165,105),width=1)

    # Header identity and live status.
    d.text((53,43),"LIVE ALGORITHM PROFILE  /  01",font=f_micro,fill=(117,237,231,255))
    d.text((53,62),USERNAME,font=f_head,fill=(246,249,255,255))
    d.text((55,87),"PROBLEM SOLVING  ·  CONSISTENCY  ·  GROWTH",font=f_micro,fill=(139,162,200,255))
    rounded(d,(743,43,944,79),18,(8,45,48,255),(57,225,198,220),1)
    d.ellipse((759,56,768,65),fill=(91,255,211,255))
    d.text((779,53),"LIVE LEETCODE DATA",font=f_micro,fill=(184,255,238,255))

    # Orbital performance core, plus a separate rank glass tile.
    draw_orb(d,frame)
    d.text((205,315),"HOLOGRAPHIC PERFORMANCE CORE",font=f_micro,anchor="mm",fill=(142,174,215,255))
    panel(d,(63,337,347,416),15)
    d.text((83,355),"GLOBAL LEETCODE RANK",font=f_micro,fill=(145,169,207,255))
    d.text((83,377),f"#{ranking:,}",font=f_rank,fill=(248,251,255,255))
    d.line((276,394,292,380,308,386,326,365),fill=(95,239,224,255),width=2)
    d.ellipse((322,361,330,369),fill=(158,255,240,255))

    # Recessed difficulty cards with clean bars and live counts.
    for idx,(label,value,denom,color) in enumerate(difficulty_rows):
        y=126+idx*77
        panel(d,(390,y,944,y+65),15)
        d.ellipse((414,y+20,425,y+31),fill=(*color,255))
        d.text((440,y+16),label,font=f_label,fill=(*color,255))
        d.text((918,y+15),f"{value:,} / {denom:,}",font=f_label,anchor="ra",fill=(239,246,255,255))
        rounded(d,(414,y+44,919,y+52),4,(4,9,20,255))
        rounded(d,(414,y+43,919,y+48),3,(43,58,82,255))
        bar=max(8,505*min(1,value/denom))
        rounded(d,(414,y+43,414+bar,y+49),3,(*color,255))
        d.line((416,y+44,414+bar-2,y+44),fill=(255,255,255,80),width=1)

    # Floating isometric voxel matrix: each day is a raised 3D tile on a
    # perspective glass plane, rather than a flat calendar or diagonal ribbon.
    panel(d,(63,438,944,610),18)
    d.text((83,451),"HOLOGRAPHIC ACTIVITY MATRIX",font=f_micro,fill=(181,215,246,255))
    d.text((924,451),f"{total_submissions:,} SUBMISSIONS  ·  {active_days} ACTIVE DAYS  ·  {max_streak} DAY BEST STREAK",font=f_micro,anchor="ra",fill=(151,190,218,255))
    d.rounded_rectangle((806,458,923,477),radius=9,fill=(8,49,52,230),outline=(65,231,208,190),width=1)
    d.text((864,463),"3D VOXEL GRID",font=f_micro,anchor="mm",fill=(126,255,230,255))

    # A perspective glass platform beneath the contribution voxels.
    plane=[(82,482),(913,459),(936,579),(102,603)]
    d.polygon(plane,fill=(7,18,35,220),outline=(60,221,213,180))
    d.line((102,603,936,579),fill=(54,235,217,220),width=2)
    d.line((82,482,913,459),fill=(149,139,255,180),width=2)
    # Subtle perspective guide lines on the platform.
    for k in range(1,8):
        yy=482+k*14
        xx1=82+k*2.5
        xx2=913+k*2.5
        d.line((xx1,yy,xx2,yy-23),fill=(88,139,185,28),width=1)
    for k in range(1,13):
        xx=82+k*64
        d.line((xx,482-(xx-82)*.027,xx+20,603-(xx-82)*.027),fill=(88,139,185,24),width=1)

    # Month labels follow the 52-week timeline.
    previous_month=None
    for week in range(52):
        first_day=matrix[week][0][0]
        if first_day.month!=previous_month:
            mx=88+week*15.85
            my=476-week*.43
            d.text((mx,my),first_day.strftime("%b").upper(),font=f_micro,fill=(122,157,199,255))
            previous_month=first_day.month

    # Isometric diamonds with dark extruded sides, bevel highlights and
    # data-driven emerald/cyan luminosity. Perspective gently recedes left.
    tile_top=486
    for week in range(52):
        for dow in range(7):
            day,count=matrix[week][dow]
            if count is None:
                continue
            lev=level(count)
            base=heat_colors[lev]
            x=86+week*15.85+dow*2.0
            y=tile_top+week*.43+dow*12.7
            # Slightly darker inactive cells still catch the holographic edge light.
            top=base if lev else (23,39,57)
            front=shade(top,.43)
            side=shade(top,.30)
            p0=(x,y); p1=(x+7,y-3.4); p2=(x+14,y); p3=(x+7,y+3.4)
            # Extruded front and right walls create visible thickness.
            d.polygon([p0,p3,(x+7,y+8.2),(x,y+4.8)],fill=(*shade(front,.82),255))
            d.polygon([p3,p2,(x+14,y+4.8),(x+7,y+8.2)],fill=(*side,255))
            d.polygon([p0,p1,p2,p3],fill=(*top,255),outline=(*shade(top,1.65),220))
            # Fine upper bevel catches light on every tile; active cells glow.
            d.line((x+1,y-.2,x+7,y-3.0,x+13,y-.2),fill=(211,255,249,105 if lev else 42),width=1)
            if lev:
                d.line((x+2,y+.5,x+7,y-2.0),fill=(232,255,249,150),width=1)
                if lev>=3:
                    d.ellipse((x+4,y-2,x+10,y+3),outline=(84,255,219,80),width=1)

    # A slim scanning beam and orbit arc reinforce the holographic depth
    # without crossing or obscuring the contribution values.
    beam_x=96+((frame*37)%(52*15))
    d.line((beam_x,477,beam_x+8,585),fill=(91,255,232,100),width=2)
    d.line((beam_x+3,477,beam_x+11,585),fill=(179,255,247,38),width=5)
    phase=2*math.pi*frame/FRAME_COUNT
    arc_box=(250,555,760,624)
    d.arc(arc_box,190,350,fill=(69,236,218,125),width=2)
    d.arc((270,560,740,615),int(190+phase*8),int(290+phase*8),fill=(170,126,255,100),width=2)

    d.text((83,597),START.isoformat(),font=f_micro,fill=(139,169,202,255))
    d.text((924,597),TODAY.isoformat(),font=f_micro,anchor="ra",fill=(139,169,202,255))
    d.text((500,630),f"● LIVE LEETCODE TELEMETRY   ·   {total_submissions:,} SUBMISSIONS   ·   AUTO-SYNC 30 MIN",font=f_micro,anchor="mm",fill=(144,225,220,255))
    frames.append(im.convert("RGB").quantize(colors=192))

frames[0].save("leetcode-holographic.gif",save_all=True,append_images=frames[1:],
               duration=110,loop=0,optimize=True)
