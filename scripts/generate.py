#!/usr/bin/env python3
"""Contribution-square GitHub profile generator.

Builds every section of the profile README as an animated SVG, in a dark
and a light version, from profile.config.json + scripts/data.json.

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
W = 880
CH = 0.6  # monospace glyph width / font size

THEMES = {
    "dark": dict(
        text="#e6edf3", muted="#8b949e", faint="#30363d", empty="#161b22", edge="#21262d", bg="#0d1117",
        lv=["#161b22", "#4a0e13", "#8f1520", "#d11f2c", "#ff3344"], hi="#ff8a93", accent="#ff3344",
        lang=["#ff3344", "#e6edf3", "#a3121d", "#ff9aa2", "#8b949e", "#5c1016", "#3b4048"],
    ),
    "light": dict(
        text="#1f2328", muted="#656d76", faint="#d0d7de", empty="#ebedf0", edge="#d8dee4", bg="#ffffff",
        lv=["#ebedf0", "#ffd0d4", "#ff8f99", "#ec3341", "#b80f1c"], hi="#ff5c69", accent="#d0121f",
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


# ---------------------------------------------------------------- helpers
def rnd(*key):
    """Deterministic 0..1 noise so every regeneration looks the same."""
    return int(hashlib.md5(repr(key).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def tw(s, size):
    return len(s) * size * CH


def txt(x, y, s, size, fill, weight=None, anchor=None, extra=""):
    a = f' font-weight="{weight}"' if weight else ""
    a += f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{f(x)}" y="{f(y)}" font-size="{size}" fill="{fill}"{a}{extra}>{escape(s)}</text>'


def base_css(t):
    return f"""
text{{font-family:{MONO};white-space:pre}}
.fade{{animation:fade .6s ease-out both}}
@keyframes fade{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
.pop{{transform-box:fill-box;transform-origin:center;animation:pop .4s cubic-bezier(.2,.9,.3,1.35) both}}
@keyframes pop{{from{{opacity:0;transform:scale(.1)}}to{{opacity:1;transform:scale(1)}}}}
.lit{{animation:lit .55s ease-out both}}
@keyframes lit{{0%{{fill:{t['empty']}}}45%{{fill:{t['hi']}}}}}
@keyframes tw{{0%,100%{{fill:{t['lv'][4]}}}50%{{fill:{t['lv'][2]}}}}}
.blink{{animation:blink 1.1s steps(1) infinite}}
@keyframes blink{{50%{{opacity:0}}}}
.pulse{{transform-box:fill-box;transform-origin:center;animation:pulse 1.8s ease-in-out infinite}}
@keyframes pulse{{0%,100%{{opacity:1;transform:scale(1)}}50%{{opacity:.35;transform:scale(.8)}}}}
.draw{{animation:draw 2.2s ease-out .3s both}}
@keyframes draw{{from{{stroke-dashoffset:var(--len)}}to{{stroke-dashoffset:0}}}}
.grow{{transform-box:fill-box;transform-origin:left center;animation:grow 1.2s ease-out both}}
@keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}
"""


PANEL = False  # True when theme is "dark": every SVG carries its own dark background


def wrap_svg(t, w, h, title, body, css="", pad=(28, 24), rx=16):
    pre, post = "", ""
    if PANEL:
        px, py = pad
        if px or py:
            pre = (f'<rect x=".5" y=".5" width="{w + 2 * px - 1}" height="{h + 2 * py - 1}" rx="{rx}" '
                   f'fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g transform="translate({px} {py})">\n')
            post = "\n</g>"
        else:
            pre = f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{rx}" fill="{t["bg"]}"/>\n'
        w, h = w + 2 * px, h + 2 * py
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{escape(title)}">\n<title>{escape(title)}</title>\n'
        f"<style>{base_css(t)}{css}</style>\n" + pre + "\n".join(body) + post + "\n</svg>\n"
    )


def section_head(t, x, y, label, cmd="", delay=0.0):
    out = [f'<g class="fade" style="animation-delay:{f(delay)}s">',
           f'<rect x="{x}" y="{y - 10}" width="10" height="10" rx="2" fill="{t["accent"]}"/>',
           txt(x + 18, y, label, 14, t["text"], weight=700)]
    if cmd:
        out.append(txt(x + 18 + tw(label, 14) + 12, y, cmd, 12, t["muted"]))
    out.append("</g>")
    return "".join(out)


def pixel_text(t, s, x, y, cell, size, delay0=0.0, step=0.012, empties=True, twinkle=0, key="px"):
    """Draws text as contribution squares that light up one by one."""
    out, idx = [], 0
    for i, chr_ in enumerate(s):
        g = FONT.get(chr_.upper(), FONT[" "])
        gx = x + i * 6 * cell
        for c in range(5):
            for r in range(7):
                px, py = gx + c * cell, y + r * cell
                if empties:
                    out.append(f'<rect x="{f(px)}" y="{f(py)}" width="{f(size)}" height="{f(size)}" rx="{f(size * .2)}" fill="{t["empty"]}"/>')
                if g[r][c] == "1":
                    n = rnd(key, i, c, r)
                    lvl = 4 if n < .62 else 3
                    d = delay0 + idx * step
                    anim = f"lit .55s ease-out {f(d)}s both"
                    if twinkle and rnd(key, "tw", i, c, r) < twinkle:
                        anim += f", tw {f(3 + 3 * n)}s ease-in-out {f(d + 2 + 4 * n)}s infinite"
                    out.append(f'<rect x="{f(px)}" y="{f(py)}" width="{f(size)}" height="{f(size)}" rx="{f(size * .2)}" '
                               f'fill="{t["lv"][lvl]}" style="animation:{anim}"/>')
                    idx += 1
    return out, idx


def typed(uid, x, y, w, h, begin, dur, content):
    """Reveals content left-to-right like it's being typed (SMIL, works inside <img>)."""
    return (f'<clipPath id="{uid}"><rect x="{f(x)}" y="{f(y)}" width="0" height="{f(h)}">'
            f'<animate attributeName="width" from="0" to="{f(w)}" begin="{f(begin)}s" dur="{f(dur)}s" fill="freeze"/>'
            f'</rect></clipPath><g clip-path="url(#{uid})">{content}</g>')


# ---------------------------------------------------------------- data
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
    return dict(
        total=sum(n for _, n in last_year),
        active=sum(1 for _, n in last_year if n),
        cur=cur, best=best,
        repos=data["user"]["public_repos"],
        days=days,
    )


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
    # largest-remainder rounding to exactly 100 squares
    raw = [(k, v * 100 / s) for k, v in top]
    cells = [[k, int(p), p - int(p)] for k, p in raw]
    for i in sorted(range(len(cells)), key=lambda i: -cells[i][2])[: 100 - sum(c[1] for c in cells)]:
        cells[i][1] += 1
    return [(k, n, p) for (k, n, _), (_, p) in zip(cells, raw)]


# ---------------------------------------------------------------- sections
def sec_header(t, cfg, data, st):
    H = 252
    body = []
    # --- pixel avatar
    av = data["avatar"]
    r0, c0, n = av["crop"]
    grid = [row[c0:c0 + n] for row in av["grid"][r0:r0 + n]]
    box, pad = 212, 6
    cell = (box - 2 * pad) / n
    size = cell * 0.84
    ax, ay = 4, 18
    body.append(f'<rect x="{ax}" y="{ay}" width="{box}" height="{box}" rx="16" fill="none" stroke="{t["edge"]}"/>')
    body.append('<g opacity=".55">')
    for r in range(n):
        for c in range(n):
            body.append(f'<rect x="{f(ax + pad + c * cell)}" y="{f(ay + pad + r * cell)}" width="{f(size)}" height="{f(size)}" rx="1" fill="{t["empty"]}"/>')
    body.append("</g>")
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
            d = .15 + 1.5 * (.55 * dist + .45 * rnd("avd", r, c))
            body.append(f'<rect class="pop" x="{f(ax + pad + c * cell)}" y="{f(ay + pad + r * cell)}" width="{f(size)}" height="{f(size)}" rx="1" '
                        f'fill="{t["lv"][lvl]}" style="animation-delay:{f(d)}s"/>')
    # scan line
    body.append(f'<clipPath id="avclip"><rect x="{ax}" y="{ay}" width="{box}" height="{box}" rx="16"/></clipPath>'
                f'<g clip-path="url(#avclip)"><rect class="scan" x="{ax}" y="{ay}" width="{box}" height="3" fill="{t["accent"]}"/></g>')

    # --- pixel name
    name = cfg["pixel_name"].upper()
    nx, ny, cell2 = 252, 24, 13.0
    sq, idx = pixel_text(t, name, nx, ny, cell2, cell2 - 2.4, delay0=.45, step=.014, twinkle=.09, key="name")
    body += sq
    # blinking cursor column after the name
    cx = nx + len(name) * 6 * cell2
    end_t = .45 + idx * .014 + .4
    body.append(f'<g class="fade" style="animation-delay:{f(end_t)}s"><g class="blink">')
    for r in range(7):
        body.append(f'<rect x="{f(cx)}" y="{f(ny + r * cell2)}" width="{f(cell2 - 2.4)}" height="{f(cell2 - 2.4)}" rx="2" fill="{t["accent"]}"/>')
    body.append("</g></g>")

    # --- typed lines
    y1 = ny + 7 * cell2 + 36
    l1a, l1b = cfg["full_name"], f"  //  {cfg['role']}"
    w1 = tw(l1a, 19) + tw(l1b, 14) + 4
    line1 = txt(nx, y1, l1a, 19, t["text"], weight=700) + txt(nx + tw(l1a, 19) + 2, y1, l1b, 14, t["muted"])
    body.append(typed("ty1", nx, y1 - 20, w1, 28, end_t, 1.0, line1))
    y2 = y1 + 28
    body.append(typed("ty2", nx, y2 - 14, tw("> " + cfg["tagline"], 13) + 6, 20, end_t + .9, .9,
                      txt(nx, y2, "> ", 13, t["accent"], weight=700) + txt(nx + tw("> ", 13), y2, cfg["tagline"], 13, t["text"])))
    y3 = y2 + 22
    body.append(typed("ty3", nx, y3 - 14, tw("> " + cfg["tagline2"], 13) + 6, 20, end_t + 1.7, 1.1,
                      txt(nx, y3, "> ", 13, t["accent"], weight=700) + txt(nx + tw("> ", 13), y3, cfg["tagline2"], 13, t["muted"])))
    y4 = y3 + 30
    status = f"{st['cur']}-day streak  ·  {st['total']} contributions this year  ·  {st['repos']} public repos"
    body.append(f'<g class="fade" style="animation-delay:{f(end_t + 2.6)}s">'
                f'<rect class="pulse" x="{nx}" y="{y4 - 9}" width="9" height="9" rx="2" fill="{t["accent"]}"/>'
                + txt(nx + 17, y4, status, 12, t["muted"]) + "</g>")
    css = (".scan{animation:scan 6s ease-in-out 2.2s infinite;opacity:0}"
           f"@keyframes scan{{0%{{transform:translateY(0);opacity:0}}6%{{opacity:.7}}40%{{transform:translateY({box - 3}px);opacity:0}}100%{{transform:translateY({box - 3}px);opacity:0}}}}")
    title = f"{cfg['full_name']} ({cfg['login']}) — {cfg['role']}"
    return wrap_svg(t, W, H, title, body, css)


def sec_about(t, cfg, data, st):
    rows = cfg["about"]
    top, step = 60, 31
    H = top + (len(rows) - 1) * step + 28
    body = [section_head(t, 0, 22, "about", "git log --oneline --graph")]
    x0 = 14
    y_end = top + (len(rows) - 1) * step
    L = y_end - top
    body.append(f'<line x1="{x0}" y1="{top}" x2="{x0}" y2="{y_end}" stroke="{t["faint"]}" stroke-width="2"/>')
    body.append(f'<line class="draw" x1="{x0}" y1="{top}" x2="{x0}" y2="{y_end}" stroke="{t["accent"]}" stroke-width="2" '
                f'stroke-dasharray="{L}" style="--len:{L}"/>')
    for i, row in enumerate(rows):
        y = top + i * step
        d = .35 + i * .3
        h = row.get("hash") or hashlib.sha1(row["msg"].encode()).hexdigest()[:7]
        g = [f'<g class="fade" style="animation-delay:{f(d)}s">',
             f'<rect x="{x0 - 6}" y="{y - 6}" width="12" height="12" rx="3" fill="{t["bg"]}" stroke="{t["accent"]}" stroke-width="2"/>']
        if i == 0:
            g.append(f'<rect class="pulse" x="{x0 - 2.5}" y="{y - 2.5}" width="5" height="5" rx="1" fill="{t["accent"]}"/>')
        x = 34
        g.append(txt(x, y + 4.5, h, 13, t["accent"]))
        x += tw(h, 13) + 10
        if row.get("ref"):
            ref = f"({row['ref']})"
            g.append(txt(x, y + 4.5, ref, 13, t["hi"], weight=700))
            x += tw(ref, 13) + 10
        g.append(txt(x, y + 4.5, row["msg"], 13, t["text"]))
        g.append("</g>")
        body.append("".join(g))
    return wrap_svg(t, W, H, "about — git log", body)


def sec_stack(t, cfg, data, st):
    items = cfg["stack"]
    n = len(items)
    tile = 74
    gap = (W - n * tile) / max(n - 1, 1)
    gap = min(gap, 22)
    x0 = (W - (n * tile + (n - 1) * gap)) / 2
    ty = 42
    H = ty + tile + 34
    body = [section_head(t, 0, 22, "stack", f"ls ~/stack | wc -l  ->  {n}")]
    for i, it in enumerate(items):
        x = x0 + i * (tile + gap)
        d = .2 + i * .12
        body.append(f'<rect class="pop" x="{f(x)}" y="{ty}" width="{tile}" height="{tile}" rx="12" fill="{t["empty"]}" '
                    f'stroke="{t["edge"]}" style="animation-delay:{f(d)}s"/>')
        mono = it["mono"][:2]
        cell = 4.4
        mw = (len(mono) * 6 - 1) * cell
        sq, _ = pixel_text(t, mono, x + (tile - mw) / 2, ty + (tile - 7 * cell) / 2, cell, cell - .8,
                           delay0=d + .2, step=.008, empties=False, key=("st", i))
        body += sq
        body.append(f'<g class="fade" style="animation-delay:{f(d + .3)}s">'
                    + txt(x + tile / 2, ty + tile + 20, it["label"], 11, t["muted"], anchor="middle") + "</g>")
    return wrap_svg(t, W, H, "tech stack", body)


def sec_stats(t, cfg, data, st):
    H = 266
    body = [section_head(t, 0, 22, "stats", "git shortlog -s")]
    bars = [("contribs", st["total"]), ("active days", st["active"]), ("streak", st["cur"]),
            ("best streak", st["best"]), ("repos", st["repos"])]
    mx = max(v for _, v in bars) or 1
    base, cell, cols, maxrows = 238, 12, 3, 12
    slot = 410 / len(bars)
    for i, (label, v) in enumerate(bars):
        rows = max(2, round(maxrows * (v / mx) ** .5))
        bx = i * slot + (slot - cols * cell) / 2
        d0 = .3 + i * .16
        for r in range(rows):
            col = t["hi"] if r == rows - 1 else t["lv"][4] if r % 3 == 2 else t["lv"][3]
            for c in range(cols):
                body.append(f'<rect class="pop" x="{f(bx + c * cell)}" y="{f(base - (r + 1) * cell)}" width="{cell - 2}" height="{cell - 2}" '
                            f'rx="2" fill="{col}" style="animation-delay:{f(d0 + r * .06)}s"/>')
        top = base - rows * cell
        body.append(f'<g class="fade" style="animation-delay:{f(d0 + rows * .06)}s">'
                    + txt(bx + cols * cell / 2 - 1, top - 10, f"{v:,}", 16, t["text"], weight=700, anchor="middle") + "</g>")
        body.append(txt(bx + cols * cell / 2 - 1, base + 22, label, 11, t["muted"], anchor="middle"))
    body.append(f'<line x1="0" y1="{base + 2}" x2="410" y2="{base + 2}" stroke="{t["faint"]}"/>')

    # languages waffle
    lx = 470
    body.append(section_head(t, lx, 22, "languages", "by bytes", delay=.1))
    langs = languages(cfg, data)
    seq = []
    for k, (name, cnt, _) in enumerate(langs):
        seq += [k] * cnt
    wc, wy = 15.5, 48
    for idx, k in enumerate(seq[:100]):
        r, c = divmod(idx, 10)
        body.append(f'<rect class="pop" x="{f(lx + c * wc)}" y="{f(wy + r * wc)}" width="{f(wc - 2.5)}" height="{f(wc - 2.5)}" rx="2" '
                    f'fill="{t["lang"][k % len(t["lang"])]}" style="animation-delay:{f(.4 + idx * .014)}s"/>')
    gx = lx + 10 * wc + 26
    for k, (name, cnt, pct) in enumerate(langs):
        y = wy + 12 + k * 23
        body.append(f'<g class="fade" style="animation-delay:{f(.6 + k * .12)}s">'
                    f'<rect x="{f(gx)}" y="{y - 10}" width="11" height="11" rx="2" fill="{t["lang"][k % len(t["lang"])]}"/>'
                    + txt(gx + 20, y, name, 12, t["text"])
                    + txt(W - 2, y, f"{pct:.1f}%", 12, t["muted"], anchor="end") + "</g>")
    return wrap_svg(t, W, H, "GitHub stats and languages", body)


def sec_streak(t, cfg, data, st):
    days = st["days"]
    end = days[-1][0]
    start = end - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    m = {d: n for d, n in days}
    cell, x0, y0 = 15, 34, 62
    H = 214
    body = [section_head(t, 0, 22, "streak",
                         f"{st['cur']} days current  ·  {st['best']} best  ·  {st['total']} contributions in the last year")]
    for r, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body.append(txt(0, y0 + r * cell + 10, lab, 10, t["muted"]))
    d, col, last_month = start, 0, None
    pos = {}
    while d <= end:
        r = (d.weekday() + 1) % 7
        if r == 0 and d.month != last_month and d.day <= 7:
            body.append(txt(x0 + col * cell, y0 - 9, d.strftime("%b"), 10, t["muted"]))
            last_month = d.month
        n = m.get(d, 0)
        x, y = x0 + col * cell, y0 + r * cell
        pos[d] = (x, y)
        if n == 0:
            body.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2.5" fill="{t["empty"]}"/>')
        else:
            lvl = 1 if n <= 3 else 2 if n <= 6 else 3 if n <= 10 else 4
            body.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2.5" fill="{t["lv"][lvl]}" '
                        f'style="animation:lit .55s ease-out {f(.3 + col * .035 + r * .012)}s both"/>')
        if r == 6:
            col += 1
        d += dt.timedelta(days=1)
    # today ring
    tx, ty = pos[end]
    body.append(f'<rect class="pulse" x="{tx - 2.5}" y="{ty - 2.5}" width="17" height="17" rx="4" fill="none" stroke="{t["accent"]}" stroke-width="1.5"/>')
    # current streak bar
    yb = y0 + 7 * cell + 8
    if st["cur"]:
        s0 = end - dt.timedelta(days=st["cur"] - 1)
        while s0 not in pos:
            s0 += dt.timedelta(days=1)
        bx0, bx1 = pos[s0][0], tx + 12
        body.append(f'<rect class="grow" x="{bx0}" y="{yb}" width="{bx1 - bx0}" height="3" rx="1.5" fill="{t["accent"]}" style="animation-delay:2.4s"/>')
        lab = f"current streak: {s0.strftime('%b %d')} -> {end.strftime('%b %d')}"
        body.append(f'<g class="fade" style="animation-delay:3s">' + txt(bx1, yb + 22, lab, 11, t["accent"], anchor="end") + "</g>")
    # legend
    lx = x0
    body.append(txt(lx, yb + 22, "less", 10, t["muted"]))
    for i in range(5):
        body.append(f'<rect x="{lx + 30 + i * 15}" y="{yb + 12}" width="12" height="12" rx="2.5" fill="{t["lv"][i]}"/>')
    body.append(txt(lx + 30 + 5 * 15 + 4, yb + 22, "more", 10, t["muted"]))
    return wrap_svg(t, W, H, "contribution streak", body)


def sec_projects_head(t, cfg, data, st):
    since = data["user"]["created_at"][:4]
    body = [section_head(t, 0, 24, "projects", "ls ~/repos --sort=updated"),
            f'<g class="fade" style="animation-delay:.2s">' + txt(W, 24, f"{st['repos']} public repos  ·  since {since}", 12, t["muted"], anchor="end") + "</g>"]
    return wrap_svg(t, W, 36, "projects", body, pad=(28, 12))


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
    w, h = 430, 132
    repo = next((r for r in data["repos"] if r["name"] == p["repo"]), {})
    d0 = .15 + (i % 2) * .15
    body = [f'<g class="fade" style="animation-delay:{f(d0)}s">',
            f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="none" stroke="{t["edge"]}"/>']
    # 2x2 pixel repo glyph
    for k, (cx, cy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
        body.append(f'<rect x="{20 + cx * 6}" y="{20 + cy * 6}" width="5" height="5" rx="1" fill="{t["lv"][4 if k != 2 else 2]}"/>')
    name = p["repo"] if len(p["repo"]) <= 34 else p["repo"][:33] + "…"
    body.append(txt(40, 31, name, 15, t["accent"], weight=700))
    pill = "public"
    pw = tw(pill, 11) + 16
    body.append(f'<rect x="{w - 18 - pw}" y="17" width="{f(pw)}" height="19" rx="9.5" fill="none" stroke="{t["faint"]}"/>'
                + txt(w - 18 - pw / 2, 30.5, pill, 11, t["muted"], anchor="middle"))
    for k, line in enumerate(wrap_words(p["desc"], 52)[:2]):
        body.append(txt(20, 62 + k * 19, line, 12.5, t["text"]))
    x = 20
    for k, tag in enumerate(p.get("tags", [])[:4]):
        body.append(f'<rect x="{x}" y="{h - 30}" width="10" height="10" rx="2" fill="{t["lang"][k % 4 if k % 4 != 1 else 2]}"/>')
        body.append(txt(x + 16, h - 21, tag, 11.5, t["muted"]))
        x += 16 + tw(tag, 11.5) + 18
    if repo.get("pushed"):
        dd = dt.date.fromisoformat(repo["pushed"][:10])
        for upd in (dd.strftime("updated %b %d, %Y"), dd.strftime("%b %d, %Y"), dd.strftime("%b %Y")):
            if x - 10 < w - 18 - tw(upd, 11):
                body.append(txt(w - 18, h - 21, upd, 11, t["muted"], anchor="end"))
                break
    body.append("</g>")
    return w, h, wrap_svg(t, w, h, f"{p['repo']} — {p['desc']}", body, pad=(0, 0), rx=12)


def sec_connect_head(t, cfg, data, st):
    return wrap_svg(t, W, 36, "connect", [section_head(t, 0, 24, "connect", "open --links")], pad=(28, 12))


def sec_social(t, cfg, data, st, i, s):
    w, h = 280, 54
    d0 = .1 + i * .15
    body = [f'<g class="fade" style="animation-delay:{f(d0)}s">',
            f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="10" fill="none" stroke="{t["edge"]}"/>']
    mono = s.get("mono", s["label"][:2])[:2]
    sq, _ = pixel_text(t, mono, 18, (h - 7 * 3.4) / 2, 3.4, 2.8, delay0=d0 + .2, step=.01, empties=False, key=("so", i))
    body += sq
    body.append(txt(18 + 12 * 3.4 + 10, 25, s["label"], 13.5, t["text"], weight=700))
    body.append(txt(18 + 12 * 3.4 + 10, 42, s.get("handle", ""), 11.5, t["muted"]))
    body.append(txt(w - 18, 33, "->", 13, t["accent"], weight=700, anchor="end"))
    body.append("</g>")
    return w, h, wrap_svg(t, w, h, f"{s['label']} {s.get('handle', '')}", body, pad=(0, 0), rx=10)


def sec_footer(t, cfg, data, st):
    H = 132
    n = max(st["total"], 1)
    login = cfg["login"]
    body = []
    y1 = 26
    cmd = "git push origin main"
    body.append(typed("tyf", 0, y1 - 16, tw("$ " + cmd, 14) + 4, 22, .3, 1.1,
                      txt(0, y1, "$ ", 14, t["accent"], weight=700) + txt(tw("$ ", 14), y1, cmd, 14, t["text"], weight=700)))
    lines = [(f"Enumerating objects: {n}, done.", 1.5), (f"Writing objects: 100% ({n}/{n}), done.", 1.9),
             (f"To github.com/{login}/{login}", 3.4)]
    for k, (s, d) in enumerate(lines):
        y = y1 + 25 + k * 22
        body.append(f'<g class="fade" style="animation-delay:{d}s">' + txt(0, y, s, 12.5, t["muted"]) + "</g>")
    # progress squares on the "Writing objects" line
    py = y1 + 25 + 22 - 10
    px0 = tw(lines[1][0], 12.5) + 24
    count = 30
    for k in range(count):
        body.append(f'<rect x="{f(px0 + k * 12)}" y="{py}" width="10" height="10" rx="2" fill="{t["lv"][4] if k < count - 1 else t["hi"]}" '
                    f'style="animation:lit .4s ease-out {f(2.0 + k * .045)}s both"/>')
    y4 = y1 + 25 + 2 * 22 + 22
    last = f"   main -> main"
    body.append(f'<g class="fade" style="animation-delay:3.6s">' + txt(0, y4, last, 12.5, t["text"])
                + f'<rect class="blink" x="{f(tw(last, 12.5) + 6)}" y="{y4 - 11}" width="8" height="13" fill="{t["accent"]}"/></g>')
    upd = dt.date.fromisoformat(data["fetched_at"][:10]).strftime("%b %d, %Y")
    body.append(f'<g class="fade" style="animation-delay:3.8s">' + txt(W, y4, f"thanks for stopping by  ·  updated {upd}", 11, t["muted"], anchor="end") + "</g>")
    return wrap_svg(t, W, H, "git push origin main", body)


# ---------------------------------------------------------------- refresh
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
            out.append(dict(name=r["name"], pushed=r["pushed_at"], fork=r["fork"], stars=r["stargazers_count"],
                            languages=gh(r["languages_url"], token)))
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


# ---------------------------------------------------------------- readme
def picture(name, alt, width="100%"):
    if PANEL:
        return f'<img src="assets/dark/{name}" alt="{escape(alt)}" width="{width}">'
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/{name}">'
            f'<img src="assets/light/{name}" alt="{escape(alt)}" width="{width}"></picture>')


def build_readme(cfg, data, st):
    login = cfg["login"]
    P = []
    P.append("<!-- Generated by scripts/generate.py. Edit profile.config.json, then run the script (or let the daily workflow do it). -->")
    P.append(f'<p align="center">{picture("header.svg", cfg["full_name"] + " — " + cfg["role"])}</p>\n')
    P.append(f'<p align="center">{picture("about.svg", "about: git log of what I am building")}</p>\n')
    P.append(f'<p align="center">{picture("stack.svg", "tech stack: " + ", ".join(s["label"] for s in cfg["stack"]))}</p>\n')
    P.append(f'<p align="center">{picture("stats.svg", "GitHub stats and top languages")}</p>\n')
    P.append(f'<p align="center">{picture("streak.svg", "contribution streak: %d days" % st["cur"])}</p>\n')
    P.append(f'<p align="center">{picture("projects.svg", "projects")}</p>\n')
    cards = []
    for i, p in enumerate(cfg["projects"]):
        cards.append(f'<a href="https://github.com/{login}/{p["repo"]}">{picture(f"project-{i + 1}.svg", p["repo"] + ": " + p["desc"], "49%")}</a>')
    for k in range(0, len(cards), 2):
        P.append('<p align="center">\n' + "\n".join(cards[k:k + 2]) + "\n</p>\n")
    P.append(f'<p align="center">{picture("connect.svg", "connect")}</p>\n')
    soc = [f'<a href="{s["url"]}">{picture(f"social-{i + 1}.svg", s["label"] + " " + s.get("handle", ""), "32%")}</a>'
           for i, s in enumerate(cfg["socials"])]
    P.append('<p align="center">\n' + "\n".join(soc) + "\n</p>\n")
    P.append(f'<p align="center">{picture("footer.svg", "git push origin main")}</p>\n')
    return "\n".join(P)


def main():
    cfg = json.load(open(CFG_PATH))
    data = json.load(open(DATA_PATH))
    if "--refresh" in sys.argv:
        data = refresh(cfg, data)
    st = stats(cfg, data)
    global PANEL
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
            "about.svg": sec_about(t, cfg, data, st),
            "stack.svg": sec_stack(t, cfg, data, st),
            "stats.svg": sec_stats(t, cfg, data, st),
            "streak.svg": sec_streak(t, cfg, data, st),
            "projects.svg": sec_projects_head(t, cfg, data, st),
            "connect.svg": sec_connect_head(t, cfg, data, st),
            "footer.svg": sec_footer(t, cfg, data, st),
        }
        for i, p in enumerate(cfg["projects"]):
            files[f"project-{i + 1}.svg"] = sec_project_card(t, cfg, data, st, i, p)[2]
        for i, s in enumerate(cfg["socials"]):
            files[f"social-{i + 1}.svg"] = sec_social(t, cfg, data, st, i, s)[2]
        for fn, svg in files.items():
            with open(os.path.join(out, fn), "w") as fh:
                fh.write(svg)
    with open(os.path.join(ROOT, "README.md"), "w") as fh:
        fh.write(build_readme(cfg, data, st))
    print(f"ok: {st['total']} contributions, streak {st['cur']} (best {st['best']}), {st['active']} active days")


if __name__ == "__main__":
    main()
