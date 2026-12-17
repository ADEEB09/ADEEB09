#!/usr/bin/env python3
"""Contribution-square GitHub profile generator (v2: dense + 3D).

Builds every section of the profile README as an animated SVG from
profile.config.json + scripts/data.json. GitHub shows them as <img>, so all
motion is CSS/SMIL inside the SVG; browsers hold an image's animation until it
scrolls into view, so each panel tilts in and builds itself as you scroll.

    python scripts/generate.py            # render from the saved data snapshot
    python scripts/generate.py --refresh  # pull fresh GitHub data first (needs GITHUB_TOKEN)
"""
import datetime as dt
import hashlib
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = os.path.join(ROOT, "profile.config.json")
DATA_PATH = os.path.join(ROOT, "scripts", "data.json")

MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
W = 880          # content width of a full section
CH = 0.6         # monospace glyph width / font size
PANEL = False    # True when theme is "dark": every SVG carries its own dark panel

THEMES = {
    "dark": dict(
        text="#e6edf3", muted="#8b949e", faint="#30363d", empty="#161b22", edge="#262c36", bg="#0d1117",
        lv=["#161b22", "#4a0e13", "#8f1520", "#d11f2c", "#ff3344"], hi="#ff8a93", accent="#ff3344",
        deep="#2a0609", key="#141920", keyside="#07090c",
        lang=["#ff3344", "#e6edf3", "#a3121d", "#ff9aa2", "#8b949e", "#5c1016", "#3b4048"],
    ),
    "light": dict(
        text="#1f2328", muted="#656d76", faint="#d0d7de", empty="#ebedf0", edge="#d8dee4", bg="#ffffff",
        lv=["#ebedf0", "#ffd0d4", "#ff8f99", "#ec3341", "#b80f1c"], hi="#ff5c69", accent="#d0121f",
        deep="#f3b3b9", key="#f6f8fa", keyside="#d0d7de",
        lang=["#d0121f", "#1f2328", "#ff6b76", "#ffb3b9", "#8c959f", "#7a0c15", "#d0d7de"],
    ),
}

FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    " ": ["00000"] * 7,
    "#": ["01010", "01010", "11111", "01010", "11111", "01010", "01010"],
    "<": ["00010", "00100", "01000", "10000", "01000", "00100", "00010"],
    ">": ["01000", "00100", "00010", "00001", "00010", "00100", "01000"],
    "{": ["00110", "00100", "00100", "01000", "00100", "00100", "00110"],
    "}": ["01100", "00100", "00100", "00010", "00100", "00100", "01100"],
    "@": ["01110", "10001", "10111", "10101", "10111", "10000", "01111"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
}

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# ================================================================ helpers
def rnd(*key):
    """Deterministic 0..1 noise so every regeneration looks the same."""
    return int(hashlib.md5(repr(key).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def tw(s, size):
    return len(s) * size * CH


def mix(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def txt(x, y, s, size, fill, weight=None, anchor=None, extra=""):
    a = f' font-weight="{weight}"' if weight else ""
    a += f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{f(x)}" y="{f(y)}" font-size="{size}" fill="{fill}"{a}{extra}>{escape(s)}</text>'


def poly(pts, fill, extra=""):
    return f'<polygon points="{" ".join(f(x) + "," + f(y) for x, y in pts)}" fill="{fill}"{extra}/>'


def fade(d, inner):
    return f'<g class="fade" style="animation-delay:{f(d)}s">{inner}</g>'


def extrude_filter(fid, color, steps=3, step=1.0):
    offs = "".join(f'<feOffset in="s" dx="{f(step * k)}" dy="{f(step * k)}" result="o{k}"/>' for k in range(1, steps + 1))
    merge = "".join(f'<feMergeNode in="o{k}"/>' for k in range(steps, 0, -1))
    return (f'<filter id="{fid}" x="-10%" y="-10%" width="130%" height="130%">'
            f'<feFlood flood-color="{color}"/><feComposite in2="SourceAlpha" operator="in" result="s"/>'
            f'{offs}<feMerge>{merge}<feMergeNode in="SourceGraphic"/></feMerge></filter>')


def base_css(t):
    return f"""
text{{font-family:{MONO};white-space:pre}}
.fade{{animation:fade .6s ease-out both}}
@keyframes fade{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
.pop{{transform-box:fill-box;transform-origin:center;animation:pop .4s cubic-bezier(.2,.9,.3,1.35) both}}
@keyframes pop{{from{{opacity:0;transform:scale(.1)}}to{{opacity:1;transform:scale(1)}}}}
@keyframes lit{{0%{{opacity:0;fill:{t['hi']}}}35%{{opacity:1;fill:{t['hi']}}}}}
@keyframes tw{{0%,100%{{fill:{t['lv'][4]}}}50%{{fill:{t['lv'][2]}}}}}
.blink{{animation:blink 1.1s steps(1) infinite}}
@keyframes blink{{50%{{opacity:0}}}}
.pulse{{transform-box:fill-box;transform-origin:center;animation:pulse 1.8s ease-in-out infinite}}
@keyframes pulse{{0%,100%{{opacity:1;transform:scale(1)}}50%{{opacity:.35;transform:scale(.8)}}}}
.draw{{animation:draw 2.2s ease-out .5s both}}
@keyframes draw{{from{{stroke-dashoffset:var(--len)}}to{{stroke-dashoffset:0}}}}
.grow{{transform-box:fill-box;transform-origin:left center;animation:grow 1.2s ease-out both}}
@keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
.rise{{transform-box:fill-box;transform-origin:50% 100%;animation:rise .7s cubic-bezier(.2,1.3,.4,1) both}}
@keyframes rise{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
.drop{{animation:drop .55s cubic-bezier(.2,1.2,.4,1) both}}
@keyframes drop{{from{{opacity:0;transform:translateY(-26px)}}to{{opacity:1;transform:none}}}}
.flipx{{transform-box:fill-box;transform-origin:50% 0;animation:flipx .7s cubic-bezier(.2,.9,.3,1.15) both}}
@keyframes flipx{{from{{opacity:0;transform:perspective(500px) rotateX(-95deg)}}to{{opacity:1;transform:none}}}}
.enter{{transform-box:view-box;transform-origin:50% 100%;animation:enter 1.1s cubic-bezier(.16,.84,.24,1) both}}
@keyframes enter{{0%{{opacity:0;transform:perspective(1400px) rotateX(38deg) translateY(28px) scale(.94)}}55%{{opacity:1}}100%{{opacity:1;transform:none}}}}
.flipin{{transform-box:view-box;transform-origin:0 50%;animation:flipin 1s cubic-bezier(.16,.84,.24,1) both}}
@keyframes flipin{{0%{{opacity:0;transform:perspective(900px) rotateY(-62deg) translateX(-14px)}}60%{{opacity:1}}100%{{opacity:1;transform:none}}}}
.hov{{transform-box:view-box;transform-origin:50% 50%;animation:hov 13s ease-in-out infinite}}
@keyframes hov{{0%,100%{{transform:none}}25%{{transform:perspective(1600px) rotateX(2.6deg) rotateY(-1.6deg)}}75%{{transform:perspective(1600px) rotateX(-2.2deg) rotateY(1.4deg)}}}}
.hovc{{transform-box:view-box;transform-origin:50% 50%;animation:hovc 12s ease-in-out infinite}}
@keyframes hovc{{0%,100%{{transform:none}}25%{{transform:perspective(900px) rotateX(3.5deg) rotateY(-6deg)}}75%{{transform:perspective(900px) rotateX(-3deg) rotateY(5deg)}}}}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}
"""


def wrap_svg(t, w, h, title, body, css="", pad=(28, 24), rx=16, defs="", entry="enter", entry_delay=0.0):
    """Wraps a section: dark panel, 3D tilt-in on entry, and a light sheen."""
    pre, post = "", ""
    tw_, th_ = w, h
    if PANEL:
        px, py = pad
        tw_, th_ = w + 2 * px, h + 2 * py
        seed = rnd(title)
        sheen_d = 1.4 + 3 * seed
        pre = (f'<clipPath id="pclip"><rect x=".5" y=".5" width="{tw_ - 1}" height="{th_ - 1}" rx="{rx}"/></clipPath>'
               f'<rect x=".5" y=".5" width="{tw_ - 1}" height="{th_ - 1}" rx="{rx}" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n'
               f'<g transform="translate({px} {py})">\n')
        post = (f'\n</g><g clip-path="url(#pclip)"><g transform="skewX(-22)"><rect class="sheen" x="-240" y="0" width="150" '
                f'height="{th_}" fill="url(#sheen)" style="animation-delay:{f(sheen_d)}s"/></g></g>')
        defs += ('<linearGradient id="sheen" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                 '<stop offset=".5" stop-color="#fff" stop-opacity=".07"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
        css += (f".sheen{{animation:sheen 10s ease-in-out infinite}}"
                f"@keyframes sheen{{0%{{transform:translateX(0)}}18%{{transform:translateX({tw_ + 520}px)}}100%{{transform:translateX({tw_ + 520}px)}}}}")
    # after landing, every panel keeps floating gently in 3D (cards a little more)
    M = 5 if PANEL else 0
    hov = "hovc" if entry == "flipin" else "hov"
    period = 11 + 5 * rnd(title, "p")
    hdelay = entry_delay + 1.3 + 2 * rnd(title, "d")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" width="{tw_ + 2 * M}" height="{th_ + 2 * M}" '
        f'viewBox="0 0 {tw_ + 2 * M} {th_ + 2 * M}" role="img" aria-label="{escape(title)}">\n<title>{escape(title)}</title>\n'
        f"<style>{base_css(t)}{css}</style>\n<defs>{defs}</defs>\n"
        f'<g transform="translate({M} {M})"><g class="{entry}" style="animation-delay:{f(entry_delay)}s">'
        f'<g class="{hov}" style="animation-duration:{f(period)}s;animation-delay:{f(hdelay)}s">'
        + pre + "\n".join(body) + post + "</g></g></g>\n</svg>\n"
    )


def section_head(t, x, y, label, cmd="", delay=0.2):
    out = [f'<rect x="{x}" y="{y - 10}" width="10" height="10" rx="2" fill="{t["accent"]}"/>',
           txt(x + 18, y, label, 14, t["text"], weight=700)]
    if cmd:
        out.append(txt(x + 18 + tw(label, 14) + 12, y, cmd, 12, t["muted"]))
    return fade(delay, "".join(out))


def pixel_text(t, s, x, y, cell, size, delay0=0.0, step=0.012, empties=True, twinkle=0, key="px", levels=(4, 3)):
    """Text drawn as contribution squares that light up one by one. Returns (empties, lit, count)."""
    emp, lit, idx = [], [], 0
    for i, chr_ in enumerate(s):
        g = FONT.get(chr_.upper(), FONT[" "])
        gx = x + i * 6 * cell
        for c in range(5):
            for r in range(7):
                px, py = gx + c * cell, y + r * cell
                if empties:
                    emp.append(f'<rect x="{f(px)}" y="{f(py)}" width="{f(size)}" height="{f(size)}" rx="{f(size * .2)}" fill="{t["empty"]}"/>')
                if g[r][c] == "1":
                    n = rnd(key, i, c, r)
                    lvl = levels[0] if n < .62 else levels[1]
                    d = delay0 + idx * step
                    anim = f"lit .55s ease-out {f(d)}s both"
                    if twinkle and rnd(key, "tw", i, c, r) < twinkle:
                        anim += f", tw {f(3 + 3 * n)}s ease-in-out {f(d + 2 + 4 * n)}s infinite"
                    lit.append(f'<rect x="{f(px)}" y="{f(py)}" width="{f(size)}" height="{f(size)}" rx="{f(size * .2)}" '
                               f'fill="{t["lv"][lvl]}" style="animation:{anim}"/>')
                    idx += 1
    return emp, lit, idx


def typed(uid, x, y, w, h, begin, dur, content):
    """Reveals content left-to-right like it's being typed (SMIL, works inside <img>)."""
    return (f'<clipPath id="{uid}"><rect x="{f(x)}" y="{f(y)}" width="0" height="{f(h)}">'
            f'<animate attributeName="width" from="0" to="{f(w)}" begin="{f(begin)}s" dur="{f(dur)}s" fill="freeze"/>'
            f'</rect></clipPath><g clip-path="url(#{uid})">{content}</g>')


def prism(X, Y, w, h, dx, dy, front, top, side, top_extra=""):
    """Oblique 3D box: (X, Y) is the bottom-left of the front face."""
    return (poly([(X + w, Y), (X + w, Y - h), (X + w + dx, Y - h - dy), (X + w + dx, Y - dy)], side)
            + poly([(X, Y - h), (X + w, Y - h), (X + w + dx, Y - h - dy), (X + dx, Y - h - dy)], top, top_extra)
            + f'<rect x="{f(X)}" y="{f(Y - h)}" width="{f(w)}" height="{f(h)}" fill="{front}"/>')


def faces(t, col):
    return col, mix(col, "#ffffff", .28), mix(col, "#000000", .5)


def keycap(t, x, y, w, h, depth=5, rx=9, top=None):
    """A 3D key: darker base peeking out below a lighter top."""
    top = top or t["key"]
    return (f'<rect x="{f(x)}" y="{f(y + depth)}" width="{f(w)}" height="{f(h)}" rx="{rx}" fill="{t["keyside"]}" stroke="{t["edge"]}"/>'
            f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{rx}" fill="{top}" stroke="{t["edge"]}"/>')


# ================================================================ data
def contrib_days(data):
    c = data["contributions"]
    start, end = dt.date.fromisoformat(c["start"]), dt.date.fromisoformat(c["end"])
    days, d = [], start
    while d <= end:
        days.append((d, int(c["days"].get(d.isoformat(), 0))))
        d += dt.timedelta(days=1)
    return days


def streaks(days):
    cur = 0
    for i in range(len(days) - 1, -1, -1):
        if days[i][1] > 0:
            cur += 1
        elif i == len(days) - 1:
            continue  # today may simply not have a commit yet
        else:
            break
    best = run = 0
    for _, n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    return cur, best


def stats(cfg, data):
    days = contrib_days(data)
    last_year = days[-365:]
    cur, best = streaks(days)
    total = sum(n for _, n in last_year)
    active = sum(1 for _, n in last_year if n)
    busiest = max(last_year, key=lambda dn: dn[1])
    wk = [0] * 7
    for d, n in last_year:
        wk[d.weekday()] += n
    end = days[-1][0]
    months = []
    y, m = end.year, end.month
    for _ in range(12):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    mon = [sum(n for d, n in days if (d.year, d.month) == ym) for ym in months]
    repos = [r for r in data["repos"] if not r.get("fork")]
    latest = max(repos, key=lambda r: r.get("pushed", "")) if repos else None
    newest = max(repos, key=lambda r: r.get("created", "")) if repos else None
    return dict(total=total, active=active, cur=cur, best=best, repos=data["user"]["public_repos"], days=days,
                busiest=busiest, weekdays=wk, months=months, month_totals=mon, latest=latest, newest=newest,
                avg=(total / active) if active else 0)


def languages(cfg, data):
    lc = cfg.get("languages", {})
    ex, skip, ren = set(lc.get("exclude", [])), set(lc.get("skip_repos", [])), lc.get("rename", {})
    tot = {}
    for r in data["repos"]:
        if r.get("fork") or r["name"] in skip:
            continue
        for k, v in r["languages"].items():
            if k in ex:
                continue
            k = ren.get(k, k)
            tot[k] = tot.get(k, 0) + v
    items = sorted(tot.items(), key=lambda kv: -kv[1])
    s = sum(tot.values()) or 1
    top = items[:6]
    rest = sum(v for _, v in items[6:])
    if rest:
        top.append(("other", rest))
    raw = [(k, v * 100 / s) for k, v in top]
    cells = [[k, int(p), p - int(p)] for k, p in raw]
    for i in sorted(range(len(cells)), key=lambda i: -cells[i][2])[: 100 - sum(c[1] for c in cells)]:
        cells[i][1] += 1
    return [(k, n, p) for (k, n, _), (_, p) in zip(cells, raw)]


def short_date(iso):
    return dt.date.fromisoformat(iso[:10]).strftime("%b %d")


# ================================================================ sections
def sec_header(t, cfg, data, st):
    H = 238
    body, defs = [], extrude_filter("exA", t["deep"], 2, 1) + extrude_filter("exN", t["deep"], 3, 1)

    # --- voxel avatar, floating in 3D
    av = data["avatar"]
    r0, c0, n = av["crop"]
    grid = [row[c0:c0 + n] for row in av["grid"][r0:r0 + n]]
    box, pad = 232, 8
    cell = (box - 2 * pad) / n
    size = cell * 0.82
    ax, ay = 0, 2
    defs += (f'<pattern id="avg" x="{f(ax + pad)}" y="{f(ay + pad)}" width="{f(cell)}" height="{f(cell)}" patternUnits="userSpaceOnUse">'
             f'<rect width="{f(size)}" height="{f(size)}" rx="1" fill="{t["empty"]}"/></pattern>')
    av_body = [f'<rect x="{ax}" y="{ay}" width="{box}" height="{box}" rx="16" fill="{t["bg"]}" stroke="{t["edge"]}"/>',
               f'<rect x="{f(ax + pad)}" y="{f(ay + pad)}" width="{f(cell * n)}" height="{f(cell * n)}" fill="url(#avg)" opacity=".6"/>',
               '<g filter="url(#exA)">']
    photo = cfg.get("avatar_mode") == "photo"
    for r in range(n):
        for c in range(n):
            ch = grid[r][c]
            if ch == ".":
                continue
            v = int(ch, 16)
            if photo and t is THEMES["dark"]:
                v = 15 - v
            lvl = 1 if v <= 3 else 2 if v <= 7 else 3 if v <= 10 else 4
            k = rnd("av", r, c)
            if lvl == 3 and k < .18:
                lvl = 4
            elif lvl == 3 and k > .9:
                lvl = 2
            dist = ((r - n / 2) ** 2 + (c - n / 2) ** 2) ** .5 / (n * .71)
            d = .5 + 1.5 * (.55 * dist + .45 * rnd("avd", r, c))
            av_body.append(f'<rect class="pop" x="{f(ax + pad + c * cell)}" y="{f(ay + pad + r * cell)}" width="{f(size)}" height="{f(size)}" rx="1" '
                           f'fill="{t["lv"][lvl]}" style="animation-delay:{f(d)}s"/>')
    av_body.append("</g>")
    av_body.append(f'<clipPath id="avclip"><rect x="{ax}" y="{ay}" width="{box}" height="{box}" rx="16"/></clipPath>'
                   f'<g clip-path="url(#avclip)"><rect class="scan" x="{ax}" y="{ay}" width="{box}" height="3" fill="{t["accent"]}"/></g>')
    body.append('<g class="float">' + "".join(av_body) + "</g>")

    # --- extruded pixel name with a glitch
    name = cfg["pixel_name"].upper()
    nx, ny, cell2 = 266, 4, 11.5
    emp, lit, idx = pixel_text(t, name, nx, ny, cell2, cell2 - 2.2, delay0=.6, step=.013, twinkle=.09, key="name")
    body += emp
    body.append('<g class="glitch"><g filter="url(#exN)">' + "".join(lit) + "</g></g>")
    cx = nx + len(name) * 6 * cell2
    end_t = .6 + idx * .013 + .4
    cur = "".join(f'<rect x="{f(cx)}" y="{f(ny + r * cell2)}" width="{f(cell2 - 2.2)}" height="{f(cell2 - 2.2)}" rx="2" fill="{t["accent"]}"/>' for r in range(7))
    body.append(fade(end_t, f'<g class="blink">{cur}</g>'))

    # --- system panel on the right
    sx = 706
    body.append(f'<line x1="{sx - 14}" y1="6" x2="{sx - 14}" y2="{H - 70}" stroke="{t["edge"]}"/>')
    top_lang = languages(cfg, data)[0][0] if data["repos"] else "-"
    rows = [("user", cfg["login"]), ("since", data["user"]["created_at"][:4]), ("repos", str(st["repos"])),
            ("top", top_lang), ("streak", f"{st['cur']} days"), ("status", "active")]
    for i, (k, v) in enumerate(rows):
        y = 16 + i * 23
        extra = ""
        if k == "status":
            extra = f'<rect class="pulse" x="{f(sx + 62 + tw(v, 12) + 8)}" y="{y - 8}" width="7" height="7" rx="1.5" fill="{t["accent"]}"/>'
        body.append(fade(.5 + i * .12, txt(sx, y, k, 11, t["muted"]) + txt(sx + 62, y, v, 12, t["text"], weight=700 if i == 0 else None) + extra))

    # --- typed lines
    y1 = ny + 7 * cell2 + 34
    l1a, l1b = cfg["full_name"], f"  //  {cfg['role']}"
    w1 = tw(l1a, 19) + tw(l1b, 14) + 4
    line1 = txt(nx, y1, l1a, 19, t["text"], weight=700) + txt(nx + tw(l1a, 19) + 2, y1, l1b, 14, t["muted"])
    body.append(typed("ty1", nx, y1 - 20, w1, 28, end_t, 1.0, line1))
    y2 = y1 + 25
    body.append(typed("ty2", nx, y2 - 14, tw("> " + cfg["tagline"], 12.5) + 6, 20, end_t + .9, .9,
                      txt(nx, y2, "> ", 12.5, t["accent"], weight=700) + txt(nx + tw("> ", 12.5), y2, cfg["tagline"], 12.5, t["text"])))
    y3 = y2 + 20
    body.append(typed("ty3", nx, y3 - 14, tw("> " + cfg["tagline2"], 12.5) + 6, 20, end_t + 1.7, 1.1,
                      txt(nx, y3, "> ", 12.5, t["accent"], weight=700) + txt(nx + tw("> ", 12.5), y3, cfg["tagline2"], 12.5, t["muted"])))

    # --- 52-week heat strip under everything on the right
    days = st["days"][-364:]
    weeks = [sum(n for _, n in days[i:i + 7]) for i in range(0, len(days), 7)]
    hy = H - 26
    body.append(fade(end_t + 2.2, txt(nx, hy - 8, "52w", 10, t["muted"])))
    wx0, wcell = nx + 30, (W - nx - 30) / len(weeks)
    for i, v in enumerate(weeks):
        lvl = 0 if v == 0 else 1 if v <= 5 else 2 if v <= 15 else 3 if v <= 30 else 4
        style = f' style="animation:lit .5s ease-out {f(end_t + 2.2 + i * .025)}s both"' if lvl else ""
        body.append(f'<rect x="{f(wx0 + i * wcell)}" y="{hy - 17}" width="{f(wcell - 2.4)}" height="12" rx="2" fill="{t["lv"][lvl]}"{style}/>')
    body.append(fade(end_t + 3.4, txt(W, hy + 12, f"{st['total']} contributions  ·  {st['active']} active days  ·  best streak {st['best']}", 10.5, t["muted"], anchor="end")))
    body.append(fade(end_t + 3.4, f'<rect class="pulse" x="{nx}" y="{hy + 3}" width="8" height="8" rx="2" fill="{t["accent"]}"/>'
                     + txt(nx + 14, hy + 11, "online", 10.5, t["accent"])))

    css = (f".scan{{animation:scan 6s ease-in-out 2.6s infinite;opacity:0}}"
           f"@keyframes scan{{0%{{transform:translateY(0);opacity:0}}6%{{opacity:.7}}40%{{transform:translateY({box - 3}px);opacity:0}}100%{{transform:translateY({box - 3}px);opacity:0}}}}"
           ".float{transform-box:fill-box;transform-origin:center;animation:float 8s ease-in-out 1.2s infinite}"
           "@keyframes float{0%,100%{transform:perspective(700px) rotateY(0) rotateX(0)}25%{transform:perspective(700px) rotateY(-14deg) rotateX(5deg)}"
           "75%{transform:perspective(700px) rotateY(14deg) rotateX(-4deg)}}"
           ".glitch{transform-box:fill-box;transform-origin:center;animation:glitch 7s steps(1) 4s infinite}"
           "@keyframes glitch{0%,100%{transform:none}90%{transform:translate(3px,0) skewX(-8deg)}91%{transform:translate(-4px,1px)}"
           "92%{transform:translate(2px,-1px) skewX(5deg)}93%{transform:none}}")
    return wrap_svg(t, W, H, f"{cfg['full_name']} ({cfg['login']}) — {cfg['role']}", body, css, defs=defs)


def sec_ticker(t, cfg, data, st):
    H = 22
    langs = languages(cfg, data)
    items = [f"{st['total']} contributions in the last year", f"{st['cur']}-day streak", f"{st['active']} active days",
             f"busiest day {st['busiest'][0].strftime('%b %d')}: {st['busiest'][1]}", f"{st['repos']} public repos"]
    items += [f"{k} {p:.1f}%" for k, _, p in langs[:3]]
    if st["latest"]:
        items.append(f"latest push: {st['latest']['name']}")
    sep = "    +    "
    line = sep.join(items) + sep
    L = tw(line, 12)
    parts, x = [], 0.0
    for k, it in enumerate(items):
        parts.append(txt(x, 15, it, 12, t["text"] if k % 2 == 0 else t["muted"]))
        x += tw(it, 12)
        parts.append(txt(x, 15, sep, 12, t["accent"], weight=700))
        x += tw(sep, 12)
    one = "".join(parts)
    dur = L / 45
    defs = ('<linearGradient id="fadeg" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset=".06" stop-color="#fff"/><stop offset=".94" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="fm"><rect width="{W}" height="{H}" fill="url(#fadeg)"/></mask>')
    body = [f'<g mask="url(#fm)"><g class="tick">{one}<g transform="translate({f(L)} 0)">{one}</g>'
            f'<g transform="translate({f(2 * L)} 0)">{one}</g></g></g>']
    css = f".tick{{animation:tick {f(dur)}s linear infinite}}@keyframes tick{{from{{transform:translateX(0)}}to{{transform:translateX(-{f(L)}px)}}}}"
    return wrap_svg(t, W, H, "live stats ticker", body, css, pad=(20, 12), rx=12)


def sec_about(t, cfg, data, st):
    rows = cfg["about"]
    top, step = 58, 31
    H = max(top + (len(rows) - 1) * step + 22, 236)
    body = [section_head(t, 0, 20, "about", "git log --oneline --graph")]
    x0 = 14
    y_end = top + (len(rows) - 1) * step
    L = y_end - top
    body.append(f'<line x1="{x0}" y1="{top}" x2="{x0}" y2="{y_end}" stroke="{t["faint"]}" stroke-width="2"/>')
    body.append(f'<line class="draw" x1="{x0}" y1="{top}" x2="{x0}" y2="{y_end}" stroke="{t["accent"]}" stroke-width="2" '
                f'stroke-dasharray="{L}" style="--len:{L}"/>')
    # a side branch that merges back, for a real git-graph feel
    if len(rows) >= 4:
        ya, yb = top + step * 1, top + step * 3
        bp = f"M{x0} {yb} C{x0 + 16} {yb - 8} {x0 + 16} {yb - 14} {x0 + 16} {(ya + yb) / 2} S{x0} {ya + 8} {x0} {ya}"
        body.append(f'<path class="draw" d="{bp}" fill="none" stroke="{t["lv"][2]}" stroke-width="2" stroke-dasharray="90" style="--len:90;animation-delay:1.4s"/>')
    for i, row in enumerate(rows):
        y = top + i * step
        d = .5 + i * .28
        h = row.get("hash") or hashlib.sha1(row["msg"].encode()).hexdigest()[:7]
        g = [f'<rect x="{x0 - 6}" y="{y - 6}" width="12" height="12" rx="3" fill="{t["bg"]}" stroke="{t["accent"]}" stroke-width="2"/>']
        if i == 0:
            g.append(f'<rect class="pulse" x="{x0 - 2.5}" y="{y - 2.5}" width="5" height="5" rx="1" fill="{t["accent"]}"/>')
        x = 40
        g.append(txt(x, y + 4.5, h, 12, t["accent"]))
        x += tw(h, 12) + 10
        if row.get("ref"):
            ref = f"({row['ref']})"
            g.append(txt(x, y + 4.5, ref, 12, t["hi"], weight=700))
            x += tw(ref, 12) + 10
        g.append(txt(x, y + 4.5, row["msg"], 12, t["text"]))
        body.append(fade(d, "".join(g)))

    # facts panel
    fx = 640
    body.append(f'<line x1="{fx - 16}" y1="4" x2="{fx - 16}" y2="{H - 4}" stroke="{t["edge"]}"/>')
    body.append(section_head(t, fx, 20, "facts", "cat ~/.stats", delay=.3))
    b = st["busiest"]
    facts = []
    if st["latest"]:
        facts.append(("latest push", f"{st['latest']['name']} · {short_date(st['latest']['pushed'])}"))
    if st["newest"] and st["newest"].get("created"):
        facts.append(("newest repo", f"{st['newest']['name']} · {short_date(st['newest']['created'])}"))
    facts.append(("busiest day", f"{b[0].strftime('%b %d, %Y')} · {b[1]} commits"))
    wi = max(range(7), key=lambda i: st["weekdays"][i])
    facts.append(("favourite weekday", f"{WEEKDAYS[wi]} · {st['weekdays'][wi]} contributions"))
    facts.append(("avg per active day", f"{st['avg']:.1f} contributions"))
    for i, (k, v) in enumerate(facts):
        y = 50 + i * 37
        vv = v if len(v) <= 34 else v[:33] + "…"
        body.append(fade(.7 + i * .2, txt(fx, y, k, 10.5, t["muted"]) + txt(fx, y + 16, vv, 11.5, t["text"])))
    return wrap_svg(t, W, H, "about — git log and facts", body)


def sec_stack(t, cfg, data, st):
    items = cfg["stack"]
    per_row = 7 if len(items) > 7 else len(items)
    gap = 14
    kw = (W - (per_row - 1) * gap) / per_row
    kh, depth = 62, 6
    rows = (len(items) + per_row - 1) // per_row
    ty = 38
    H = ty + rows * (kh + depth + 14) - 8
    body = [section_head(t, 0, 20, "stack", f"ls ~/stack | wc -l  ->  {len(items)}")]
    css = ""
    for i, it in enumerate(items):
        r, c = divmod(i, per_row)
        x, y = c * (kw + gap), ty + r * (kh + depth + 14)
        d = .45 + i * .07
        mono = it["mono"][:2]
        cell = 3.6
        emp, lit, _ = pixel_text(t, mono, x + 14, y + 13, cell, cell - .7, delay0=d + .35, step=.006, empties=False, key=("st", i))
        label = txt(x + 14, y + kh - 13, it["label"], 11, t["muted"])
        dot = f'<rect x="{f(x + kw - 18)}" y="{y + 13}" width="6" height="6" rx="1.5" fill="{t["lv"][2]}"/>'
        cap = (f'<rect x="{f(x)}" y="{f(y + depth)}" width="{f(kw)}" height="{kh}" rx="10" fill="{t["keyside"]}" stroke="{t["edge"]}"/>'
               f'<g class="press" style="animation-delay:{f(3 + i * .55)}s">'
               f'<rect x="{f(x)}" y="{y}" width="{f(kw)}" height="{kh}" rx="10" fill="{t["key"]}" stroke="{t["edge"]}"/>'
               + "".join(lit) + label + dot + "</g>")
        body.append(f'<g class="flipx" style="animation-delay:{f(d)}s">{cap}</g>')
    period = .55 * len(items) + 2
    css += (f".press{{animation:press {f(period)}s ease-in-out infinite}}"
            f"@keyframes press{{0%,{f(100 * .5 / period)}%{{transform:none}}{f(100 * .2 / period)}%{{transform:translateY({depth - 1}px)}}}}")
    return wrap_svg(t, W, H, "tech stack: " + ", ".join(s["label"] for s in items), body, css)


def sec_stats(t, cfg, data, st):
    H = 236
    body = [section_head(t, 0, 20, "stats", "git shortlog -s")]
    defs = extrude_filter("exS", t["deep"], 2, 1)
    tiles = [(st["total"], "contributions"), (st["active"], "active days"), (st["cur"], "current streak"),
             (st["best"], "best streak"), (st["repos"], "public repos"), (st["busiest"][1], "busiest day")]
    gap, tw_, th_, depth = 12, (436 - 24) / 3, 84, 5
    for i, (v, label) in enumerate(tiles):
        r, c = divmod(i, 3)
        x, y = c * (tw_ + gap), 38 + r * (th_ + depth + 12)
        d = .45 + i * .12
        num = str(v)
        cell = 4.4
        emp, lit, _ = pixel_text(t, num, x + 14, y + 13, cell, cell - .8, delay0=d + .3, step=.008, empties=False, key=("sn", i))
        body.append(f'<g class="flipx" style="animation-delay:{f(d)}s">' + keycap(t, x, y, tw_, th_, depth)
                    + f'<g filter="url(#exS)">{"".join(lit)}</g>'
                    + txt(x + 14, y + th_ - 13, label, 11, t["muted"])
                    + f'<rect x="{f(x + tw_ - 18)}" y="{y + 13}" width="6" height="6" rx="1.5" fill="{t["accent"]}"/></g>')

    # isometric 3D languages
    lx = 468
    body.append(section_head(t, lx, 20, "languages", "by bytes", delay=.3))
    langs = languages(cfg, data)
    seq = []
    for k, (_, cnt, _) in enumerate(langs):
        seq += [k] * cnt
    a, b = 9.0, 4.5
    ox, oy = lx + 10 * a + 2, 58 + 18
    heights = [16, 11, 8, 6, 5, 4, 3]
    tiles3d = []
    for idx, k in enumerate(seq[:100]):
        r, c = divmod(idx, 10)
        X, Y = ox + (c - r) * a, oy + (c + r) * b
        h = heights[min(k, len(heights) - 1)]
        col = t["lang"][k % len(t["lang"])]
        top, left, right = mix(col, "#ffffff", .12), mix(col, "#000000", .35), mix(col, "#000000", .55)
        sa, sb = a * .9, b * .9
        cxp, cyp = X, Y + b
        T = [(cxp, cyp - sb - h), (cxp + sa, cyp - h), (cxp, cyp + sb - h), (cxp - sa, cyp - h)]
        Lf = [(cxp - sa, cyp - h), (cxp, cyp + sb - h), (cxp, cyp + sb), (cxp - sa, cyp)]
        Rf = [(cxp, cyp + sb - h), (cxp + sa, cyp - h), (cxp + sa, cyp), (cxp, cyp + sb)]
        d = .55 + (r + c) * .045 + rnd("lt", idx) * .1
        tiles3d.append(((r + c), f'<g class="drop" style="animation-delay:{f(d)}s">{poly(Lf, left)}{poly(Rf, right)}{poly(T, top)}</g>'))
    body += [s for _, s in sorted(tiles3d, key=lambda z: z[0])]
    gx = lx + 20 * a + 26
    for k, (name, cnt, pct) in enumerate(langs):
        y = 54 + k * 23
        body.append(fade(.7 + k * .12, f'<rect x="{f(gx)}" y="{y - 10}" width="11" height="11" rx="2" fill="{t["lang"][k % len(t["lang"])]}"/>'
                         + txt(gx + 20, y, name, 12, t["text"]) + txt(W, y, f"{pct:.1f}%", 12, t["muted"], anchor="end")))
    return wrap_svg(t, W, H, "GitHub stats and top languages", body, defs=defs)


def sec_city(t, cfg, data, st):
    days = st["days"]
    end = days[-1][0]
    start = end - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    m = {d: n for d, n in days}
    mx = max([n for _, n in days] + [1])
    cw, ox_, oy_ = 15.0, 7.0, 7.5
    w, dx, dy = 11.5, 5.6, 6.0
    maxh = 80
    x0, y0 = 10, 40 + 6 * oy_ + maxh + 6
    H = 372
    body = [section_head(t, 0, 20, "activity", f"3D contribution city  ·  {st['total']} contributions  ·  {st['cur']}-day streak")]
    # floor
    fl = [(x0 - 6, y0 + 4), (x0 + 53 * cw + 2, y0 + 4), (x0 + 53 * cw + 2 + 7 * ox_, y0 + 4 - 7 * oy_), (x0 - 6 + 7 * ox_, y0 + 4 - 7 * oy_)]
    body.append(fade(.3, poly(fl, t["empty"], f' opacity=".35" stroke="{t["edge"]}"')))
    cols = []
    d, col = start, 0
    while d <= end:
        r = (d.weekday() + 1) % 7         # 0 = Sunday (back row)
        cols.append((col, r, d))
        if r == 6:
            col += 1
        d += dt.timedelta(days=1)
    last_col = cols[-1][0]
    month_marks, marker = [], ""
    for depth_row in range(7):            # back row first
        r = depth_row
        dep = 6 - r
        for c, rr, dd in cols:
            if rr != r:
                continue
            n = m.get(dd, 0)
            X = x0 + c * cw + dep * ox_
            Y = y0 - dep * oy_
            if r == 0 and dd.day <= 7:
                month_marks.append((c, dd))
            if n == 0:
                body.append(poly([(X, Y - 1.5), (X + w, Y - 1.5), (X + w + dx, Y - 1.5 - dy), (X + dx, Y - 1.5 - dy)], "#1a1f27" if PANEL or t is THEMES["dark"] else t["empty"]))
                continue
            lvl = 1 if n <= 3 else 2 if n <= 6 else 3 if n <= 10 else 4
            h = 6 + (maxh - 6) * (n / mx) ** .6
            fr, tp, sd = faces(t, t["lv"][lvl])
            delay = .6 + c * .03 + dep * .02
            wave = f' class="wv" style="animation-delay:{f(3 + c * .05)}s"'
            body.append(f'<g class="rise" style="animation-delay:{f(delay)}s">{prism(X, Y, w, h, dx, dy, fr, tp, sd, wave)}</g>')
            if dd == end:
                marker = (f'<g class="bob">{poly([(X + w / 2 + dx / 2 - 5, Y - h - dy - 16), (X + w / 2 + dx / 2 + 5, Y - h - dy - 16), (X + w / 2 + dx / 2, Y - h - dy - 9)], t["accent"])}'
                            + txt(X + w / 2 + dx / 2, Y - h - dy - 21, "today", 10, t["accent"], weight=700, anchor="middle") + "</g>")
    if marker:
        body.append(fade(2.8, marker))
    # month labels along the front edge
    seen = set()
    for c, dd in month_marks:
        if dd.month in seen and c < 4:
            continue
        seen.add(dd.month)
        body.append(fade(1 + c * .02, txt(x0 + c * cw, y0 + 20, dd.strftime("%b"), 10, t["muted"])))
    # streak bar
    yb = y0 + 30
    if st["cur"]:
        s0 = end - dt.timedelta(days=st["cur"] - 1)
        sc = next(c for c, rr, dd in cols if dd >= s0)
        bx0, bx1 = x0 + sc * cw, x0 + last_col * cw + w
        body.append(f'<rect class="grow" x="{f(bx0)}" y="{yb}" width="{f(bx1 - bx0)}" height="3" rx="1.5" fill="{t["accent"]}" style="animation-delay:2.6s"/>')
        body.append(fade(3, txt(bx1, yb + 19, f"current streak: {s0.strftime('%b %d')} -> {end.strftime('%b %d')}", 11, t["accent"], anchor="end")))
    body.append(txt(x0, yb + 19, "less", 10, t["muted"]))
    for i in range(5):
        body.append(f'<rect x="{x0 + 30 + i * 15}" y="{yb + 9}" width="12" height="12" rx="2.5" fill="{t["lv"][i]}"/>')
    body.append(txt(x0 + 30 + 5 * 15 + 4, yb + 19, "more", 10, t["muted"]))

    # weekday + month 3D bars
    by = H - 22
    bmaxh = 72
    body.append(fade(.8, txt(0, by - bmaxh - 30, "by weekday", 11.5, t["text"], weight=700) + txt(tw("by weekday", 11.5) + 10, by - bmaxh - 30, "last 365 days", 10.5, t["muted"])))
    wk = st["weekdays"]
    order = [6, 0, 1, 2, 3, 4, 5]          # Sun..Sat
    wmx = max(wk) or 1
    slot = 400 / 7
    for k, wd in enumerate(order):
        v = wk[wd]
        h = 4 + (bmaxh - 4) * v / wmx
        X = k * slot + 8
        col = t["lv"][4] if v == wmx else t["lv"][3]
        fr, tp, sd = faces(t, col)
        body.append(f'<g class="rise" style="animation-delay:{f(1.2 + k * .1)}s">{prism(X, by, 26, h, 9, 8, fr, tp, sd)}</g>')
        body.append(fade(1.6 + k * .1, txt(X + 17, by - h - 13, str(v), 10.5, t["text"], anchor="middle")))
        body.append(txt(X + 13, by + 15, WEEKDAYS[wd][:2], 10, t["muted"], anchor="middle"))
    mx0 = 470
    body.append(fade(.9, txt(mx0, by - bmaxh - 30, "by month", 11.5, t["text"], weight=700) + txt(mx0 + tw("by month", 11.5) + 10, by - bmaxh - 30, "last 12 months", 10.5, t["muted"])))
    mt = st["month_totals"]
    mmx = max(mt) or 1
    slot = (W - mx0) / 12
    for k, ((yy, mm), v) in enumerate(zip(st["months"], mt)):
        h = 3 + (bmaxh - 3) * v / mmx
        X = mx0 + k * slot + 2
        col = t["lv"][4] if v == mmx else t["lv"][3] if v else t["lv"][1]
        fr, tp, sd = faces(t, col)
        body.append(f'<g class="rise" style="animation-delay:{f(1.3 + k * .07)}s">{prism(X, by, 19, h, 7, 6, fr, tp, sd)}</g>')
        if v:
            body.append(fade(1.7 + k * .07, txt(X + 12, by - h - 10, str(v), 10, t["text"], anchor="middle")))
        body.append(txt(X + 9.5, by + 15, dt.date(yy, mm, 1).strftime("%b")[:1], 10, t["muted"], anchor="middle"))
    css = (f".wv{{animation:wv 7s ease-in-out infinite}}@keyframes wv{{0%,12%,100%{{}}5%{{fill:{t['hi']}}}}}"
           ".bob{animation:bob 1.6s ease-in-out infinite}@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}")
    return wrap_svg(t, W, H, "3D contribution city and activity by weekday and month", body, css)


def sec_projects_head(t, cfg, data, st):
    since = data["user"]["created_at"][:4]
    body = [section_head(t, 0, 24, "projects", "ls ~/repos --sort=updated"),
            fade(.3, txt(W, 24, f"{st['repos']} public repos  ·  since {since}", 12, t["muted"], anchor="end"))]
    return wrap_svg(t, W, 36, "projects", body, pad=(28, 10))


def wrap_words(s, width):
    lines, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + (1 if cur else 0) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    if cur:
        lines.append(cur)
    return lines


def sec_project_card(t, cfg, data, st, i, p):
    w, h, depth = 290, 170, 5
    repo = next((r for r in data["repos"] if r["name"] == p["repo"]), {})
    body = [f'<rect x="1" y="{1 + depth}" width="{w - 2}" height="{h - 2 - depth}" rx="12" fill="{t["keyside"]}" stroke="{t["edge"]}"/>',
            f'<rect x="1" y="1" width="{w - 2}" height="{h - 2 - depth}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>']
    for k, (cx, cy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
        body.append(f'<rect x="{18 + cx * 6}" y="{19 + cy * 6}" width="5" height="5" rx="1" fill="{t["lv"][4 if k != 2 else 2]}"/>')
    name = p["repo"] if len(p["repo"]) <= 27 else p["repo"][:26] + "…"
    body.append(txt(37, 30, name, 13.5, t["accent"], weight=700))
    for k, line in enumerate(wrap_words(p["desc"], 37)[:3]):
        body.append(fade(.5 + k * .1, txt(18, 56 + k * 17, line, 11.5, t["text"])))
    langs = sorted(repo.get("languages", {}).items(), key=lambda kv: -kv[1])
    tot = sum(v for _, v in langs) or 1
    shown = langs[:3]
    rest = sum(v for _, v in langs[3:])
    if rest:
        shown.append(("other", rest))
    bx, by_, bw = 18, 112, w - 36
    x = bx
    for k, (ln, v) in enumerate(shown):
        seg = bw * v / tot
        body.append(f'<rect class="grow" x="{f(x)}" y="{by_}" width="{f(max(seg - 1.5, 1))}" height="7" rx="2" '
                    f'fill="{t["lang"][k % len(t["lang"])]}" style="animation-delay:{f(.8 + k * .15)}s"/>')
        x += seg
    x = bx
    for k, (ln, v) in enumerate(shown[:3]):
        label = f"{ln} {100 * v / tot:.0f}%"
        if x + tw(label, 10.5) + 14 > w - 14:
            break
        body.append(fade(1 + k * .1, f'<rect x="{f(x)}" y="{by_ + 16}" width="8" height="8" rx="2" fill="{t["lang"][k % len(t["lang"])]}"/>'
                         + txt(x + 12, by_ + 24, label, 10.5, t["muted"])))
        x += 12 + tw(label, 10.5) + 12
    if repo.get("pushed"):
        body.append(txt(18, h - depth - 13, dt.date.fromisoformat(repo["pushed"][:10]).strftime("updated %b %d, %Y"), 10.5, t["muted"]))
    body.append(txt(w - 16, h - depth - 13, "open ->", 11, t["accent"], weight=700, anchor="end"))
    return wrap_svg(t, w, h, f"{p['repo']} — {p['desc']}", body, pad=(0, 0), rx=12, entry="flipin", entry_delay=(i % 3) * .18)


def sec_connect_head(t, cfg, data, st):
    return wrap_svg(t, W, 36, "connect", [section_head(t, 0, 24, "connect", "open --links")], pad=(28, 10))


def sec_social(t, cfg, data, st, i, s):
    w, h, depth = 290, 62, 5
    body = [keycap(t, 1, 1, w - 2, h - 2 - depth, depth, 10, t["bg"])]
    mono = s.get("mono", s["label"][:2])[:2]
    emp, lit, _ = pixel_text(t, mono, 18, (h - depth - 7 * 3.4) / 2, 3.4, 2.8, delay0=.5, step=.01, empties=False, key=("so", i))
    body += lit
    body.append(txt(18 + 12 * 3.4 + 10, 25, s["label"], 13.5, t["text"], weight=700))
    body.append(txt(18 + 12 * 3.4 + 10, 42, s.get("handle", ""), 11.5, t["muted"]))
    body.append(txt(w - 18, 33, "->", 13, t["accent"], weight=700, anchor="end"))
    return wrap_svg(t, w, h, f"{s['label']} {s.get('handle', '')}", body, pad=(0, 0), rx=10, entry="flipin", entry_delay=i * .18)


def sec_footer(t, cfg, data, st):
    H = 150
    n = max(st["total"], 1)
    login = cfg["login"]
    body = []
    y1 = 18
    cmd = "git push origin main"
    body.append(typed("tyf", 0, y1 - 16, tw("$ " + cmd, 14) + 4, 22, .5, 1.1,
                      txt(0, y1, "$ ", 14, t["accent"], weight=700) + txt(tw("$ ", 14), y1, cmd, 14, t["text"], weight=700)))
    lines = [(f"Enumerating objects: {n}, done.", 1.6, False), (f"Compressing objects: 100% ({st['active']}/{st['active']}), done.", 2.0, True),
             (f"Writing objects: 100% ({n}/{n}), done.", 2.9, True), (f"To github.com/{login}/{login}", 3.9, False)]
    bar_x = max(tw(s, 12) for s, _, _ in lines) + 24
    for k, (s, d, bar) in enumerate(lines):
        y = y1 + 24 + k * 21
        body.append(fade(d, txt(0, y, s, 12, t["muted"])))
        if bar:
            count = 26
            for j in range(count):
                body.append(f'<rect x="{f(bar_x + j * 12)}" y="{y - 10}" width="10" height="10" rx="2" fill="{t["lv"][4] if j < count - 1 else t["hi"]}" '
                            f'style="animation:lit .4s ease-out {f(d + .1 + j * .03)}s both"/>')
    y5 = y1 + 24 + 4 * 21
    last = "   main -> main"
    body.append(fade(4.2, txt(0, y5, last, 12, t["text"]) + f'<rect class="blink" x="{f(tw(last, 12) + 6)}" y="{y5 - 11}" width="8" height="13" fill="{t["accent"]}"/>'))
    upd = dt.date.fromisoformat(data["fetched_at"][:10]).strftime("%b %d, %Y")
    body.append(fade(4.4, txt(W, y5, f"thanks for stopping by  ·  updated {upd}", 11, t["muted"], anchor="end")))
    return wrap_svg(t, W, H, "git push origin main", body)


# ================================================================ refresh
def gh(url, token, payload=None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "profile-generator"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def refresh(cfg, data):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("no GITHUB_TOKEN; keeping saved data")
        return data
    login = cfg["login"]
    try:
        u = gh(f"https://api.github.com/users/{login}", token)
        data["user"].update(name=u.get("name") or data["user"]["name"], created_at=u["created_at"],
                            public_repos=u["public_repos"], followers=u["followers"])
        repos = gh(f"https://api.github.com/users/{login}/repos?per_page=100&sort=pushed", token)
        out = []
        for r in repos:
            if r["name"] == login:
                continue
            out.append(dict(name=r["name"], pushed=r["pushed_at"], created=r["created_at"], fork=r["fork"],
                            stars=r["stargazers_count"], languages=gh(r["languages_url"], token)))
        data["repos"] = out
    except Exception as e:  # keep the snapshot if the API is unhappy
        print("repo refresh failed:", e)
    try:
        q = """query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{
               weeks{contributionDays{date contributionCount}}}}}}"""
        res = gh("https://api.github.com/graphql", token, {"query": q, "variables": {"l": login}})
        weeks = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        flat = [d for w in weeks for d in w["contributionDays"]]
        data["contributions"] = dict(start=flat[0]["date"], end=flat[-1]["date"],
                                     days={d["date"]: d["contributionCount"] for d in flat if d["contributionCount"]})
    except Exception as e:
        print("contribution refresh failed:", e)
    try:
        from PIL import Image
        import io
        with urllib.request.urlopen(f"https://github.com/{login}.png?size=256", timeout=30) as r:
            im = Image.open(io.BytesIO(r.read())).convert("L").resize((40, 40), Image.LANCZOS)
        px = list(im.getdata())
        rows = []
        for y in range(40):
            rows.append("".join("." if v > 240 else format(min(15, round((240 - v) / 240 * 15)), "x")
                                for v in px[y * 40:(y + 1) * 40]))
        r0, c0, n = data.get("avatar", {}).get("crop", [0, 0, 40])
        inside = all(ch == "." or (r0 <= y < r0 + n and c0 <= x < c0 + n)
                     for y, row in enumerate(rows) for x, ch in enumerate(row))
        data["avatar"] = {"crop": [r0, c0, n] if inside else [0, 0, 40], "grid": rows}
    except Exception as e:
        print("avatar refresh skipped:", e)
    data["fetched_at"] = dt.date.today().isoformat()
    with open(DATA_PATH, "w") as fh:
        json.dump(data, fh, indent=1)
    return data


# ================================================================ readme
def picture(name, alt, width="100%"):
    if PANEL:
        return f'<img src="assets/dark/{name}" alt="{escape(alt)}" width="{width}">'
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/{name}">'
            f'<img src="assets/light/{name}" alt="{escape(alt)}" width="{width}"></picture>')


def build_readme(cfg, data, st):
    login = cfg["login"]
    full = [("header.svg", f"{cfg['full_name']} — {cfg['role']}"), ("ticker.svg", "live stats ticker"),
            ("about.svg", "about: git log and facts"),
            ("stack.svg", "tech stack: " + ", ".join(s["label"] for s in cfg["stack"])),
            ("stats.svg", "GitHub stats and top languages"),
            ("city.svg", "3D contribution city: %d contributions, %d-day streak" % (st["total"], st["cur"])),
            ("projects.svg", "projects")]
    lines = [picture(n, a) for n, a in full]
    cards = [f'<a href="https://github.com/{login}/{p["repo"]}">{picture(f"project-{i + 1}.svg", p["repo"] + ": " + p["desc"], "32.5%")}</a>'
             for i, p in enumerate(cfg["projects"])]
    for k in range(0, len(cards), 3):
        lines.append("\n".join(cards[k:k + 3]))
    lines.append(picture("connect.svg", "connect"))
    lines.append("\n".join(f'<a href="{s["url"]}">{picture(f"social-{i + 1}.svg", s["label"] + " " + s.get("handle", ""), "32.5%")}</a>'
                           for i, s in enumerate(cfg["socials"])))
    lines.append(picture("footer.svg", "git push origin main"))
    return ("<!-- Generated by scripts/generate.py. Edit profile.config.json, then run the script (or let the daily workflow do it). -->\n"
            '<p align="center">\n' + "\n<br>\n".join(lines) + "\n</p>\n")


def main():
    global PANEL
    cfg = json.load(open(CFG_PATH))
    data = json.load(open(DATA_PATH))
    if "--refresh" in sys.argv:
        data = refresh(cfg, data)
    st = stats(cfg, data)
    PANEL = cfg.get("theme", "auto") == "dark"
    themes = {"dark": THEMES["dark"]} if PANEL else THEMES
    if PANEL:
        import shutil
        shutil.rmtree(os.path.join(ROOT, "assets", "light"), ignore_errors=True)
    for name, t in themes.items():
        out = os.path.join(ROOT, "assets", name)
        os.makedirs(out, exist_ok=True)
        for fn in os.listdir(out):
            if fn.endswith(".svg"):
                os.remove(os.path.join(out, fn))
        files = {
            "header.svg": sec_header(t, cfg, data, st),
            "ticker.svg": sec_ticker(t, cfg, data, st),
            "about.svg": sec_about(t, cfg, data, st),
            "stack.svg": sec_stack(t, cfg, data, st),
            "stats.svg": sec_stats(t, cfg, data, st),
            "city.svg": sec_city(t, cfg, data, st),
            "projects.svg": sec_projects_head(t, cfg, data, st),
            "connect.svg": sec_connect_head(t, cfg, data, st),
            "footer.svg": sec_footer(t, cfg, data, st),
        }
        for i, p in enumerate(cfg["projects"]):
            files[f"project-{i + 1}.svg"] = sec_project_card(t, cfg, data, st, i, p)
        for i, s in enumerate(cfg["socials"]):
            files[f"social-{i + 1}.svg"] = sec_social(t, cfg, data, st, i, s)
        for fn, svg in files.items():
            with open(os.path.join(out, fn), "w") as fh:
                fh.write(svg)
    with open(os.path.join(ROOT, "README.md"), "w") as fh:
        fh.write(build_readme(cfg, data, st))
    print(f"ok: {st['total']} contributions, streak {st['cur']} (best {st['best']}), {st['active']} active days")


if __name__ == "__main__":
    main()
