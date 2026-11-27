"""Build the animated neon panels for the GitHub profile README.

Reads public data from the GitHub GraphQL API and writes two SVG files:
  contributions.svg  - animated contribution grid
  stats.svg          - EA dot-matrix monogram, rolling numbers, monthly bars, languages

Only the Python standard library is used, so the GitHub Action needs no installs.

Usage:
  GITHUB_TOKEN=... python3 scripts/build_profile.py --login erenatasoy00 --out dist
"""
import argparse
import datetime as dt
import json
import math
import os
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

# ----------------------------------------------------------------- theme
PINK = "#ff2a6d"
CYAN = "#05d9e8"
PURPLE = "#b967ff"
YELLOW = "#f9f002"
TEXT = "#d1f7ff"
BG = "#07060d"
BAR_BG = "#120a1f"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"

LEVEL_COLORS = {
    "NONE": "#1b1528",
    "FIRST_QUARTILE": "#5a1240",
    "SECOND_QUARTILE": "#9e1a5c",
    "THIRD_QUARTILE": "#e0216a",
    "FOURTH_QUARTILE": PINK,
}
LANG_COLORS = [PINK, CYAN, PURPLE, YELLOW, "#00ff9f", "#ff8a00"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
      totalCount
      nodes {
        name
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
  }
}
"""


# ----------------------------------------------------------------- data
def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-panels-builder"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def summarize(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = [w["contributionDays"] for w in cal["weeks"]]
    days = [d for w in weeks for d in w]
    counts = [d["contributionCount"] for d in days]

    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    current = 0
    tail = counts[:-1] if counts and counts[-1] == 0 else counts  # today may still be empty
    for c in reversed(tail):
        if c == 0:
            break
        current += 1

    # last 12 calendar months, oldest first
    last = dt.date.fromisoformat(days[-1]["date"])
    keys = []
    y, m = last.year, last.month
    for _ in range(12):
        keys.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    keys.reverse()
    per_month = {k: 0 for k in keys}
    for d in days:
        dd = dt.date.fromisoformat(d["date"])
        if (dd.year, dd.month) in per_month:
            per_month[(dd.year, dd.month)] += d["contributionCount"]

    lang_bytes = {}
    for repo in user["repositories"]["nodes"]:
        if repo["name"].lower() == user["login"].lower():
            continue  # skip this profile repo itself
        for e in repo["languages"]["edges"]:
            lang_bytes[e["node"]["name"]] = lang_bytes.get(e["node"]["name"], 0) + e["size"]
    lang_bytes.pop("Jupyter Notebook", None)
    total = sum(lang_bytes.values()) or 1
    langs = sorted(((n, b / total) for n, b in lang_bytes.items()), key=lambda x: -x[1])[:5]

    return {
        "login": user["login"],
        "weeks": weeks,
        "total": cal["totalContributions"],
        "active_days": sum(1 for c in counts if c > 0),
        "longest": longest,
        "current": current,
        "best_day": max(counts) if counts else 0,
        "repos": user["repositories"]["totalCount"],
        "months": [(f"{MONTHS[m - 1]}", per_month[(y, m)]) for (y, m) in keys],
        "langs": langs,
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


# ----------------------------------------------------------------- svg helpers
def window(height, title, body, extra_style="", extra_defs=""):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<style>
  text {{ font-family: {MONO}; }}
  .cursor {{ animation: blink 1s infinite steps(1); }}
  .fade {{ opacity: 0; animation: fade .4s ease-out forwards; }}
  @keyframes blink {{ 0%,49%{{opacity:1}} 50%,100%{{opacity:0}} }}
  @keyframes fade {{ from {{ opacity: 0; transform: translateY(4px); }} to {{ opacity: 1; transform: none; }} }}
{extra_style}
</style>
<defs>
  <filter id="edge" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1.2" fill="#000" fill-opacity=".28"/></pattern>
  <clipPath id="win"><rect x="10" y="10" width="1180" height="{height - 20}" rx="14"/></clipPath>
{extra_defs}
</defs>
<rect x="10" y="10" width="1180" height="{height - 20}" rx="14" fill="{BG}" stroke="{PINK}" stroke-width="2" filter="url(#edge)"/>
<g clip-path="url(#win)">
  <rect x="10" y="10" width="1180" height="50" fill="{BAR_BG}"/>
  <rect x="10" y="59" width="1180" height="1" fill="{PINK}" fill-opacity=".5"/>
  <circle cx="44" cy="35" r="8" fill="{PINK}"/><circle cx="72" cy="35" r="8" fill="{YELLOW}"/><circle cx="100" cy="35" r="8" fill="{CYAN}"/>
  <text x="600" y="41" text-anchor="middle" font-size="16" fill="{TEXT}" fill-opacity=".7">eren@nightcity: ~ — zsh</text>
{body}
  <rect x="10" y="10" width="1180" height="{height - 20}" fill="url(#scanlines)"/>
</g>
</svg>
'''


def typed_command(cmd, y, start=0.3, dur=0.8, clip_id="typed"):
    width = len(cmd) * 13.3 + 6
    defs = (f'<clipPath id="{clip_id}"><rect x="90" y="{y - 26}" width="0" height="36">'
            f'<animate attributeName="width" from="0" to="{width:.0f}" begin="{start}s" dur="{dur}s" fill="freeze"/>'
            f'</rect></clipPath>')
    body = (f'<text x="56" y="{y}" font-size="22" font-weight="700" fill="{PINK}">❯</text>'
            f'<text x="90" y="{y}" font-size="22" fill="{CYAN}" clip-path="url(#{clip_id})">{escape(cmd)}</text>')
    return defs, body


def prompt_cursor(y, delay):
    return (f'<g class="fade" style="animation-delay:{delay:.2f}s">'
            f'<text x="56" y="{y}" font-size="22" font-weight="700" fill="{PINK}">❯</text>'
            f'<rect class="cursor" x="90" y="{y - 20}" width="13" height="24" fill="{CYAN}"/></g>')


# ----------------------------------------------------------------- contributions panel
def contributions_svg(s):
    step, cell = 20, 16
    x0, y0 = 96, 178
    weeks = s["weeks"]
    defs, cmd = typed_command("./contributions.sh --last-year", 104)

    cols, glow, months = [], [], []
    last_month = None
    for i, week in enumerate(weeks):
        x = x0 + i * step
        rects = []
        for d in week:
            y = y0 + d["weekday"] * step
            color = LEVEL_COLORS.get(d["contributionLevel"], LEVEL_COLORS["NONE"])
            rects.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}">'
                         f'<title>{d["date"]}: {d["contributionCount"]}</title></rect>')
            if d["contributionLevel"] in ("THIRD_QUARTILE", "FOURTH_QUARTILE"):
                glow.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{PINK}"/>')
        cols.append(f'<g class="col" style="animation-delay:{1.2 + i * 0.022:.3f}s">{"".join(rects)}</g>')
        first = dt.date.fromisoformat(week[0]["date"])
        if first.month != last_month and (i > 0 or first.day <= 7) and i < len(weeks) - 2:
            months.append(f'<text x="{x}" y="{y0 - 12}" font-size="14" fill="{TEXT}" fill-opacity=".6">{MONTHS[first.month - 1]}</text>')
        last_month = first.month

    grid_w = len(weeks) * step
    wd = "".join(f'<text x="{x0 - 14}" y="{y0 + r * step + 13}" text-anchor="end" font-size="13" fill="{TEXT}" fill-opacity=".5">{n}</text>'
                 for r, n in ((1, "Mon"), (3, "Wed"), (5, "Fri")))
    legend_x = x0 + grid_w - 5 * 20 - 44
    legend = "".join(f'<rect x="{legend_x + k * 20}" y="{y0 + 7 * step + 26}" width="{cell}" height="{cell}" rx="3" fill="{c}"/>'
                     for k, c in enumerate(LEVEL_COLORS.values()))
    after = 1.2 + len(weeks) * 0.022 + 0.2
    info_y = y0 + 7 * step + 40

    style = f'''  .col {{ opacity: 0; animation: pop .45s ease-out forwards; }}
  .sweep {{ animation: sweep 6s linear infinite; animation-delay: {after + 0.4:.2f}s; opacity: 0; }}
  .hot {{ animation: hot 2.4s ease-in-out infinite; }}
  @keyframes pop {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes sweep {{ 0% {{ opacity: 1; transform: translateX(0); }} 60% {{ opacity: 1; transform: translateX({grid_w + 40}px); }} 61%,100% {{ opacity: 0; transform: translateX({grid_w + 40}px); }} }}
  @keyframes hot {{ 0%,100% {{ opacity: .35; }} 50% {{ opacity: .9; }} }}'''
    defs += (f'<linearGradient id="sw" x1="0" y1="0" x2="1" y2="0">'
             f'<stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset=".8" stop-color="{CYAN}" stop-opacity=".35"/>'
             f'<stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient>'
             f'<clipPath id="gridclip"><rect x="{x0 - 4}" y="{y0 - 4}" width="{grid_w + 4}" height="{7 * step + 4}"/></clipPath>')

    body = f'''  {cmd}
  <g class="fade" style="animation-delay:1.1s">{"".join(months)}{wd}</g>
  {"".join(cols)}
  <g class="fade" style="animation-delay:{after:.2f}s"><g class="hot" filter="url(#glow)">{"".join(glow)}</g></g>
  <g clip-path="url(#gridclip)"><rect class="sweep" x="{x0 - 60}" y="{y0 - 4}" width="60" height="{7 * step + 4}" fill="url(#sw)"/></g>
  <g class="fade" style="animation-delay:{after:.2f}s">
    <text x="{x0}" y="{info_y}" font-size="20"><tspan fill="{PINK}">▸ </tspan><tspan fill="{CYAN}" font-weight="700">{s["total"]:,}</tspan><tspan fill="{TEXT}"> contributions in the last year</tspan></text>
    <text x="{legend_x - 12}" y="{info_y - 1}" text-anchor="end" font-size="13" fill="{TEXT}" fill-opacity=".55">less</text>
    {legend}
    <text x="{legend_x + 5 * 20 + 6}" y="{info_y - 1}" font-size="13" fill="{TEXT}" fill-opacity=".55">more</text>
  </g>
  {prompt_cursor(info_y + 56, after + 0.3)}
  <text x="1160" y="{info_y + 56}" text-anchor="end" font-size="12" fill="{TEXT}" fill-opacity=".35">synced {s["updated"]}</text>'''
    return window(info_y + 90, f"{s['total']} contributions in the last year", body, style, defs)


# ----------------------------------------------------------------- EA monogram
def _in_poly(x, y, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _seg_dist(px, py, a, b):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def monogram(ox, oy, field_w, field_h, sp=10):
    """Dot-matrix 'EA': lit dots inside the letters, dim LED dots elsewhere."""
    E = [(0, 0), (132, 0), (132, 46), (46, 46), (46, 92), (112, 92), (112, 138), (46, 138), (46, 184), (132, 184), (132, 230), (0, 230)]
    A_out = [(170, 230), (224, 0), (276, 0), (330, 230)]
    A_hole = [(236, 140), (250, 64), (264, 140)]
    A_gap = [(215, 231), (223, 186), (277, 186), (285, 231)]
    shapes = [(E, []), (A_out, [A_hole, A_gap])]

    lx = ox + (field_w - 330) / 2
    ly = oy + (field_h - 230) / 2
    rows = {}
    for r in range(int(field_h // sp) + 1):
        for c in range(int(field_w // sp) + 1):
            x, y = ox + c * sp + sp / 2, oy + r * sp + sp / 2
            px, py = x - lx, y - ly
            lit, edge = False, 99.0
            for outer, holes in shapes:
                if _in_poly(px, py, outer) and not any(_in_poly(px, py, h) for h in holes):
                    lit = True
                    polys = [outer] + holes
                    edge = min(_seg_dist(px, py, p[i], p[(i + 1) % len(p)]) for p in polys for i in range(len(p)))
            if lit:
                rad = 4.1 if edge > 9 else 3.1
                rows.setdefault(r, []).append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rad}"/>')
            else:
                rows.setdefault(-1, []).append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="1.3"/>')
    dim = f'<g fill="#2a2140">{"".join(rows.pop(-1, []))}</g>'
    lit_rows = []
    for k, r in enumerate(sorted(rows)):
        cls = "row gl" if k in (6, 15) else "row"
        lit_rows.append(f'<g class="{cls}" style="animation-delay:{0.9 + k * 0.045:.3f}s">{"".join(rows[r])}</g>')
    return dim, "".join(lit_rows), (lx, ly)


# ----------------------------------------------------------------- rolling numbers
def odometer(x, y, value, delay, color, size=40):
    """Digits roll like a counter and stop on the real value."""
    text = f"{value:,}"
    cw, lh = size * 0.6, size * 1.1
    parts, cx = [], x
    for ch in text:
        if ch.isdigit():
            d = int(ch)
            strip = "".join(f'<text x="{cx + cw / 2:.1f}" y="{y + k * lh:.1f}" text-anchor="middle">{k % 10}</text>' for k in range(20))
            parts.append(
                f'<g clip-path="url(#dg{int(cx)}_{int(y)})"><g class="roll r{d}" style="animation-delay:{delay:.2f}s">{strip}</g></g>')
            parts.append(f'<clipPath id="dg{int(cx)}_{int(y)}"><rect x="{cx:.1f}" y="{y - size * 0.9:.1f}" width="{cw:.1f}" height="{lh:.1f}"/></clipPath>')
            delay += 0.08
        else:
            parts.append(f'<text x="{cx + cw / 2:.1f}" y="{y}" text-anchor="middle">{escape(ch)}</text>')
        cx += cw
    g = f'<g font-size="{size}" font-weight="700" fill="{color}" filter="url(#glow)">{"".join(parts)}</g>'
    return g, cx, lh


def stats_svg(s):
    defs, cmd = typed_command("./stats --all", 104)
    dim, lit, _ = monogram(40, 132, 380, 270)
    defs += (f'<linearGradient id="mono" x1="70" y1="0" x2="390" y2="0" gradientUnits="userSpaceOnUse">'
             f'<stop offset="0" stop-color="{PINK}"/><stop offset=".55" stop-color="{PURPLE}"/><stop offset="1" stop-color="{CYAN}"/></linearGradient>'
             f'<linearGradient id="barg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}"/><stop offset=".35" stop-color="{PURPLE}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>')

    tiles = [
        ("CONTRIBUTIONS · 1Y", s["total"], "", PINK),
        ("ACTIVE DAYS · 1Y", s["active_days"], "days", CYAN),
        ("BEST DAY", s["best_day"], "contrib.", PURPLE),
        ("LONGEST STREAK", s["longest"], "days", CYAN),
        ("CURRENT STREAK", s["current"], "days", PURPLE),
        ("PUBLIC REPOS", s["repos"], "", PINK),
    ]
    rx0, tw, th, gap = 460, 224, 96, 15
    tile_svg = []
    for i, (label, val, unit, col) in enumerate(tiles):
        tx = rx0 + (i % 3) * (tw + gap)
        ty = 130 + (i // 3) * (th + gap)
        delay = 1.0 + i * 0.15
        num, end_x, _ = odometer(tx + 18, ty + 76, val, delay + 0.2, TEXT if col != PINK else "#fdf4ff")
        unit_svg = f'<text x="{end_x + 8:.0f}" y="{ty + 76}" font-size="15" fill="{col}">{unit}</text>' if unit else ""
        tile_svg.append(
            f'<g class="fade" style="animation-delay:{delay:.2f}s">'
            f'<rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="8" fill="#0f0b18" stroke="{col}" stroke-opacity=".75" stroke-width="1.5"/>'
            f'<rect x="{tx}" y="{ty + 14}" width="3" height="22" fill="{col}"/>'
            f'<text x="{tx + 18}" y="{ty + 31}" font-size="13" letter-spacing="1.5" fill="{TEXT}" fill-opacity=".65">{label}</text>'
            f'{num}{unit_svg}</g>')

    # monthly bars
    by0, bh = 492, 90
    months = s["months"]
    mx = max((v for _, v in months), default=0) or 1
    slot = (3 * tw + 2 * gap) / len(months)
    bars = []
    for i, (name, v) in enumerate(months):
        h = max(3, bh * v / mx)
        bx = rx0 + i * slot + slot * 0.18
        bw = slot * 0.64
        d = 2.0 + i * 0.07
        bars.append(f'<rect class="bar" style="animation-delay:{d:.2f}s" x="{bx:.1f}" y="{by0 - h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="3" fill="url(#barg)"/>')
        if v:
            bars.append(f'<text class="fade" style="animation-delay:{d + 0.5:.2f}s" x="{bx + bw / 2:.1f}" y="{by0 - h - 8:.1f}" text-anchor="middle" font-size="12" fill="{TEXT}" fill-opacity=".8">{v}</text>')
        bars.append(f'<text x="{bx + bw / 2:.1f}" y="{by0 + 20}" text-anchor="middle" font-size="12" fill="{TEXT}" fill-opacity=".5">{name}</text>')

    # languages
    ly = 548
    total_w = 3 * tw + 2 * gap
    segs, labels, lx = [], [], rx0
    for i, (name, frac) in enumerate(s["langs"]):
        w = total_w * frac
        segs.append(f'<rect x="{lx:.1f}" y="{ly}" width="{max(w - 3, 1):.1f}" height="8" rx="2" fill="{LANG_COLORS[i]}"/>')
        lx += w
    cx = rx0
    for i, (name, frac) in enumerate(s["langs"]):
        label = f"{name} {frac * 100:.0f}%"
        labels.append(f'<circle cx="{cx + 5}" cy="{ly + 31}" r="5" fill="{LANG_COLORS[i]}"/>'
                      f'<text x="{cx + 16}" y="{ly + 36}" font-size="14" fill="{TEXT}">{escape(label)}</text>')
        cx += 16 + len(label) * 8.6 + 26

    style = '''  .row { opacity: 0; animation: row .35s ease-out forwards; }
  .gl { animation: row .35s ease-out forwards, glitch 4s steps(1) infinite 3s; }
  .roll { animation: roll 1.4s cubic-bezier(.2,.8,.2,1) both; }
  .bar { transform-box: fill-box; transform-origin: 50% 100%; animation: grow .9s cubic-bezier(.2,.8,.2,1) both; }
  .breathe { animation: breathe 3.5s ease-in-out infinite 2.5s; }
  @keyframes row { from { opacity: 0; } to { opacity: 1; } }
  @keyframes glitch { 0%,88%,100% { transform: none; } 90% { transform: translateX(10px); } 93% { transform: translateX(-7px); } 96% { transform: translateX(3px); } }
  @keyframes grow { from { transform: scaleY(0); } to { transform: scaleY(1); } }
  @keyframes breathe { 0%,100% { opacity: 1; } 50% { opacity: .78; } }
''' + "\n".join(
        f"  .r{d} {{ animation-name: roll{d}; }} @keyframes roll{d} {{ from {{ transform: translateY(0); }} to {{ transform: translateY(-{(10 + d) * 44:.0f}px); }} }}"
        for d in range(10))

    body = f'''  {cmd}
  <g class="fade" style="animation-delay:.8s">{dim}</g>
  <g class="breathe" fill="url(#mono)" filter="url(#glow)">{lit}</g>
  <g class="fade" style="animation-delay:2.1s">
    <text x="230" y="436" text-anchor="middle" font-size="17" font-weight="700" letter-spacing="7" fill="#fdf4ff">EREN ATASOY</text>
    <text x="230" y="462" text-anchor="middle" font-size="13" letter-spacing="2" fill="{CYAN}" fill-opacity=".8">github.com/{escape(s["login"])}</text>
  </g>
  {"".join(tile_svg)}
  <text class="fade" style="animation-delay:1.9s" x="{rx0}" y="{by0 - bh - 30}" font-size="13" letter-spacing="1.5" fill="{TEXT}" fill-opacity=".65">CONTRIBUTIONS / MONTH</text>
  {"".join(bars)}
  <g class="fade" style="animation-delay:2.9s">{"".join(segs)}{"".join(labels)}</g>
  {prompt_cursor(618, 3.2)}'''
    return window(654, "stats: contributions, streaks, repositories and languages", body, style, defs)


# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", required=True)
    ap.add_argument("--out", default="dist")
    args = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set")
    s = summarize(fetch(args.login, token))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "contributions.svg").write_text(contributions_svg(s), encoding="utf-8")
    (out / "stats.svg").write_text(stats_svg(s), encoding="utf-8")
    print(f"built panels for {s['login']}: {s['total']} contributions, {s['repos']} public repos")


if __name__ == "__main__":
    main()
