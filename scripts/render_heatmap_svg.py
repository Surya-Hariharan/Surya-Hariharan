#!/usr/bin/env python3
"""
Render data/contributions.json (produced by fetch_contributions.py) as an
isometric "contribution skyline" SVG -- a static port of the Contribution
Skyline design: every day is a box on a week x weekday grid, seen from the
corner, with height = activity. Bars rise once in a wave from the oldest week
to the newest (CSS keyframes, plays on load then freezes), and the four stats
(1 year total, busiest day, longest streak, current streak) sit in the empty
corners beside the skyline, with a Less -> More legend underneath.

Run by .github/workflows/update-heatmap.yml after fetch_contributions.py.
"""
import datetime
import json
import math
import os

HERE = os.path.dirname(__file__)
IN_PATH = os.path.join(HERE, "..", "data", "contributions.json")
OUT_PATH = os.path.join(HERE, "..", "contrib-heatmap.svg")

# GitHub dark ramp, lightest activity -> heaviest (level 1..4); level 0 is derived.
PALETTE = ["#0e4429", "#006d32", "#26a641", "#39d353"]
EMPTY = "#1c2230"

BG = "#0a0e14"
BG2 = "#0d1420"
FRAME = "#30363d"
MUTED = "#7d8590"
INK = "#e6edf3"
ACCENT = PALETTE[3]

W = 860
TITLEBAR_H = 30
PAD = 24

# camera (matches the component's 3D view: yaw 45deg, elevation 34deg)
YAW = math.pi / 4
ELEV = math.radians(34)
CS, SN = math.cos(YAW), math.sin(YAW)
SE, CE = math.sin(ELEV), math.cos(ELEV)

BOX = 0.9  # box footprint inside a 1x1 cell
OFF = (1 - BOX) / 2


def project(x, y, z):
    return (x * CS - y * SN, (x * SN + y * CS) * SE - z * CE)


def bar_height(count, mx):
    return 0.4 + (count / mx) ** 0.85 * 7.2 if count > 0 and mx > 0 else 0.2


def build_grid(days):
    """Sunday-first weeks. Returns list of (week, weekday, date, count)."""
    first = datetime.date.fromisoformat(days[0]["date"])
    cells = []
    week = 0
    for d in days:
        date = datetime.date.fromisoformat(d["date"])
        wd = (date.weekday() + 1) % 7
        if cells and wd == 0:
            week += 1
        cells.append((week, wd, d["date"], d["count"]))
    return cells, week + 1


def levels(cells):
    nz = sorted(c[3] for c in cells if c[3] > 0)
    busy = nz[int(0.95 * (len(nz) - 1))] if nz else 0
    out = []
    for _, _, _, c in cells:
        if c <= 0:
            out.append(0)
        elif busy <= 0:
            out.append(4)
        else:
            out.append(1 + min(3, int(c / busy * 4)))
    return out


def shade(hex_color, k):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"#{round(r*k):02x}{round(g*k):02x}{round(b*k):02x}"


def fmt_day(s, year=False):
    d = datetime.date.fromisoformat(s)
    return f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if year else "")


def render(data):
    cells, weeks = build_grid(data["days"])
    lv = levels(cells)
    mx = max(c[3] for c in cells) or 1
    full = [EMPTY] + PALETTE

    # Fit the skyline: bounds of the full-height scene at unit scale.
    xs, ys = [], []
    for (wk, wd, _, cnt) in cells:
        z = bar_height(cnt, mx)
        for dx, dy_, zz in [(0, 0, z), (BOX, 0, z), (0, BOX, z), (BOX, BOX, 0), (0, BOX, 0), (BOX, 0, 0)]:
            px, py = project(wk + OFF + dx, wd + OFF + dy_, zz)
            xs.append(px)
            ys.append(py)
    for x, y in [(0, 7.9), (weeks, 7.9)]:  # month labels run along the front edge
        px, py = project(x, y, 0)
        xs.append(px)
        ys.append(py + 0.9)
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)

    scale = (W - 2 * PAD) / (maxx - minx)
    scene_h = (maxy - miny) * scale
    top = TITLEBAR_H + 16
    ox = PAD - minx * scale
    oy = top - miny * scale

    legend_h = 40
    H = round(top + scene_h + legend_h + 6)

    def sx(x, y, z=0):
        p = project(x, y, z)
        return ox + p[0] * scale, oy + p[1] * scale

    css = """
@keyframes rise {
  0%   { opacity: 0; transform: scaleY(0.02); }
  100% { opacity: 1; transform: scaleY(1); }
}
@keyframes fade { 0% { opacity: 0; } 100% { opacity: 1; } }
.b { opacity: 0; transform-box: fill-box; transform-origin: 50% 100%;
     animation: rise .7s cubic-bezier(.2,.8,.2,1) both; }
.s { opacity: 0; animation: fade .6s ease both; animation-delay: 1.1s; }
""".strip()

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
        f"<style>{css}</style>",
        '<defs><linearGradient id="hbg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/></linearGradient></defs>',
        f'<rect width="{W}" height="{H}" rx="12" fill="url(#hbg)"/>',
        f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="none" stroke="{FRAME}"/>',
        f'<line x1="0" y1="{TITLEBAR_H}" x2="{W}" y2="{TITLEBAR_H}" stroke="{FRAME}" stroke-opacity="0.7"/>',
    ]
    for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        parts.append(f'<circle cx="{PAD + i*16}" cy="{TITLEBAR_H/2}" r="5" fill="{c}"/>')
    parts.append(f'<text x="{W/2}" y="{TITLEBAR_H/2 + 4}" fill="{MUTED}" font-size="12" '
                 f'text-anchor="middle">surya@github: ~/contributions --skyline</text>')

    # painter's order: far -> near
    order = sorted(range(len(cells)), key=lambda i: (cells[i][0] + .5) * SN + (cells[i][1] + .5) * CS)
    for i in order:
        wk, wd, date, cnt = cells[i]
        z = bar_height(cnt, mx)
        base = full[lv[i]]
        x0, y0 = wk + OFF, wd + OFF
        x1, y1 = x0 + BOX, y0 + BOX
        def pts(*pp):
            return " ".join(f"{sx(*p)[0]:.1f},{sx(*p)[1]:.1f}" for p in pp)
        left = pts((x0, y1, 0), (x1, y1, 0), (x1, y1, z), (x0, y1, z))
        right = pts((x1, y0, 0), (x1, y1, 0), (x1, y1, z), (x1, y0, z))
        topf = pts((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))
        delay = wk / max(1, weeks - 1) * 0.9 + wd * 0.02
        plural = "" if cnt == 1 else "s"
        parts.append(
            f'<g class="b" style="animation-delay:{delay:.2f}s">'
            f'<polygon points="{left}" fill="{shade(base, .84)}"/>'
            f'<polygon points="{right}" fill="{shade(base, .68)}"/>'
            f'<polygon points="{topf}" fill="{base}"/>'
            f'<title>{date}: {cnt} contribution{plural}</title></g>'
        )

    # month labels along the front edge
    parts.append('<g class="s" fill="%s" font-size="11">' % MUTED)
    last_x = -1e9
    prev = None
    for (wk, wd, date, _) in cells:
        d = datetime.date.fromisoformat(date)
        if wd != 0 or (d.year, d.month) == prev:
            continue
        prev = (d.year, d.month)
        x, y = sx(wk + 0.5, 7.4)
        if x < last_x + 34 or x > W - PAD - 20:
            continue
        parts.append(f'<text x="{x:.1f}" y="{y + 12:.1f}">{d.strftime("%b")}</text>')
        last_x = x
    parts.append("</g>")

    # stats in the empty corners
    cs, ls = data["current_streak"], data["longest_streak"]
    rng = data["range"]
    best = data["best_day"]

    total = f'{data["total_contributions"]:,}'
    parts.append('<g class="s">')
    # top-right: value to the left of its unit block, right aligned overall
    rx = W - PAD
    for (yy, label, value, unit, sub) in [
        (top + 6, "1 year total", total, "contributions",
         f'{fmt_day(rng["start"], True)} &#8212; {fmt_day(rng["end"], True)}'),
        (top + 84, "Busiest day", str(best["count"]), "contributions", fmt_day(best["date"])),
    ]:
        sub_w = max(len(unit) * 8.4, len(sub.replace("&#8212;", "-")) * 7.2)
        vx = rx - sub_w - 10
        parts.append(f'<text x="{rx}" y="{yy}" fill="{MUTED}" font-size="12" text-anchor="end">{label}</text>')
        parts.append(f'<text x="{vx:.0f}" y="{yy + 40}" fill="{ACCENT}" font-size="44" font-weight="700" '
                     f'text-anchor="end">{value}</text>')
        parts.append(f'<text x="{rx}" y="{yy + 24}" fill="{INK}" font-size="14" text-anchor="end">{unit}</text>')
        parts.append(f'<text x="{rx}" y="{yy + 40}" fill="{MUTED}" font-size="12" text-anchor="end">{sub}</text>')

    def day_range(s):
        return f'{fmt_day(s["start"])} &#8212; {fmt_day(s["end"])}' if s.get("start") else "&#8212;"

    lx = PAD
    ly = top + scene_h - 150
    for (yy, label, st) in [(ly, "Longest streak", ls), (ly + 78, "Current streak", cs)]:
        n = st["length"]
        parts.append(f'<text x="{lx}" y="{yy}" fill="{MUTED}" font-size="12">{label}</text>')
        parts.append(f'<text x="{lx}" y="{yy + 40}" fill="{ACCENT}" font-size="44" font-weight="700">{n}</text>')
        ux = lx + len(str(n)) * 26.5 + 8
        parts.append(f'<text x="{ux:.0f}" y="{yy + 24}" fill="{INK}" font-size="14">{"day" if n == 1 else "days"}</text>')
        parts.append(f'<text x="{ux:.0f}" y="{yy + 40}" fill="{MUTED}" font-size="12">{day_range(st)}</text>')
    parts.append("</g>")

    # legend: Less [][][][][] More
    leg_y = top + scene_h + 14
    sw = 11
    lx2 = W - PAD - (5 * (sw + 5) + 80)
    parts.append(f'<g class="s"><text x="{lx2}" y="{leg_y + 9}" fill="{MUTED}" font-size="11" text-anchor="end">Less</text>')
    x = lx2 + 8
    for color in full:
        parts.append(f'<rect x="{x}" y="{leg_y}" width="{sw}" height="{sw}" rx="2" fill="{color}"/>')
        x += sw + 5
    parts.append(f'<text x="{x + 3}" y="{leg_y + 9}" fill="{MUTED}" font-size="11">More</text></g>')

    parts.append("</svg>")
    return "".join(parts)


if __name__ == "__main__":
    data = json.load(open(IN_PATH))
    svg = render(data)
    with open(OUT_PATH, "w") as f:
        f.write(svg)
    print(f"wrote {OUT_PATH} ({len(svg)} bytes)")
