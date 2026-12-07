"""Render the profile README in sou-hardo.com's design language, as a two-image bento.

Left image: a tall hero (dithered wave, mascot, handle, orgs). Right image: the
publications tile stacked on the GitHub activity tile. Both images share one
height, so GitHub lays them side by side like a single grid.

Black page, white ink, warm-grey muted text, hairline borders, one violet accent,
Helvetica for text and JetBrains Mono for small labels. GitHub strips scripts from
SVGs, so every animation is CSS (the wave's frames are pre-drawn and cross-faded).

    GH_TOKEN=... python3 scripts/build_svgs.py   # the right panel needs a token for live activity
"""

import base64
import json
import math
import os
import re
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"

BG, FG, MUTED, LINE, ACCENT = "#0a0a0a", "#f5f4f8", "#8b8794", "#2a2826", "#897aff"
WAVE_DEEP, WAVE_DRIP = "#3a2f86", "#f2a65a"
CHIP_BG, CHIP_FG, RULE = "#131217", "#c9c6d3", "#1d1c1b"
SANS = "'Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "'JetBrains Mono',ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

# Layout, in SVG units. On GitHub the two images get widths in the same ratio.
HERO_W, PANEL_W, GAP, R = 400, 788, 12, 14
PUBS_H, ACT_H = 286, 382
H = PUBS_H + GAP + ACT_H  # shared height of both images
WAVE_CELL, WAVE_ROWS, FRAMES, LOOP = 8, 19, 30, 9.0

ORGS = [("Ledgercross", "AI & DevOps lead"), ("Arché Intelligence Lab", "co-founder")]

# Google Scholar, checked 2026-12-06. A (name, note) tuple is not out yet.
CITATIONS, H_INDEX = 38, 3
PAPERS_BY_YEAR = [
    ("2024", ["Brain MRI ND-5"]),
    ("2025", ["T3SSLNet", "KbFL-XAI", "BUSegNet", "VisionOcular", "SSChNet", "VARENet",
              "Fed. brain tumour XAI", "Ethic-BERT"]),
    ("2026", ["OpthaNet", "HybridMAE-Net", "MIME", ("Hi-TGNet", "in press")]),
]


def t(s):
    return escape(str(s), quote=True)


def px(x, y, s):
    """One square pixel as a path segment."""
    return f"M{x} {y}h{s}v{s}h-{s}z"


def text(x, y, size, body, fill=FG, cls="s", extra=""):
    return f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" fill="{fill}"{extra}>{body}</text>'


def bold(x, y, size, body, fill=FG, extra=""):
    return text(x, y, size, body, fill, "s", f' font-weight="700"{extra}')


def frame(w, h, x=0, y=0):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{R}" fill="{BG}"/>'
            f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{R - .5}" fill="none" stroke="{LINE}"/>')


def svg(w, h, label, style, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{t(label)}"><style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}{style}</style>{body}</svg>\n')


# --- hero -----------------------------------------------------------------------


def wave_frame(f, width):
    """One frame of the wave as three paths: deep fill, bright edge, warm drips."""
    cols = width // WAVE_CELL
    phase = 2 * math.pi * f / FRAMES  # whole periods per loop, so it repeats without a seam
    tiers = {"deep": [], "edge": [], "drip": []}
    for gy in range(WAVE_ROWS):
        for gx in range(cols):
            u = gx / 150  # same spatial frequency as the full-width wave
            height = (0.42 + 0.16 * math.sin(u * 7 + phase) + 0.10 * math.sin(u * 17 - 2 * phase + 1.3)
                      + 0.06 * math.sin(u * 31 + 3 * phase + 0.4))
            drip = max(0.0, math.sin(u * 53 + phase + math.sin(u * 9 - phase) * 2)) ** 6 * 0.35
            depth = height + drip - gy / WAVE_ROWS
            grain = math.sin(gx * 12.9898 + gy * 78.233) * 43758.5453
            grain -= math.floor(grain)
            density = max(0.0, min(1.0, depth * 1.9 + 0.18 + (grain - 0.5) * 0.18))
            if density <= (BAYER[gy % 4][gx % 4] + 0.5) / 16:
                continue
            tier = "drip" if drip > 0.05 and depth < 0.16 else ("edge" if 0.35 < density < 0.8 else "deep")
            tiers[tier].append((gx * WAVE_CELL + 1, gy * WAVE_CELL + 1))
    paths = {}
    for tier, cells in tiers.items():
        d, last_x, last_y = [], None, None
        for x, y in cells:  # relative moves along a row keep the file small
            d.append(f"m{x - last_x} 0h6v6h-6z" if y == last_y else f"M{x} {y}h6v6h-6z")
            last_x, last_y = x, y
        paths[tier] = "".join(d)
    return paths


def hero():
    w, pad = HERO_W, 32
    slot = LOOP / FRAMES
    frames = "".join(
        f'<g class="fr" style="animation-delay:{-slot * (FRAMES - f + 1):.3f}s">'
        f'<path d="{p["deep"]}" fill="{WAVE_DEEP}"/><path d="{p["edge"]}" fill="{ACCENT}"/>'
        f'<path d="{p["drip"]}" fill="{WAVE_DRIP}"/></g>'
        for f, p in ((f, wave_frame(f, w)) for f in range(FRAMES))
    )
    style = (f".fr{{opacity:0;animation:fr {LOOP}s linear infinite}}"
             f"@keyframes fr{{0%{{opacity:0}}{100 / FRAMES:.4f}%{{opacity:1}}{200 / FRAMES:.4f}%,100%{{opacity:0}}}}"
             "@media (prefers-reduced-motion:reduce){.fr{animation:none}.fr:first-child{opacity:1}}")
    mascot = "data:image/gif;base64," + base64.b64encode((OUT / "mascot.gif").read_bytes()).decode()
    cat = 236
    orgs = "".join(
        f'<rect x="{pad}" y="{H - 82 + i * 28}" width="9" height="9" fill="{ACCENT}"/>'
        + text(pad + 18, H - 73 + i * 28, 14, f'{t(org)} <tspan fill="{MUTED}">· {t(role)}</tspan>', FG, "m")
        for i, (org, role) in enumerate(ORGS)
    )
    body = (f'<clipPath id="hc"><rect width="{w}" height="{H}" rx="{R}"/></clipPath>'
            + frame(w, H)
            + f'<g clip-path="url(#hc)">{frames}</g>'
            + f'<image href="{mascot}" x="{(w - cat) / 2:.0f}" y="{H - 232 - cat}" width="{cat}" height="{cat}" style="image-rendering:pixelated"/>'
            + bold(pad, H - 158, 42, "@devsouhardo")
            + text(pad, H - 126, 18, "AI researcher &amp; engineer, Dhaka", MUTED)
            + orgs)
    return svg(w, H, "@devsouhardo (Souhardo Rahman). AI researcher and engineer, Dhaka. "
               "Ledgercross, AI & DevOps lead. Arché Intelligence Lab, co-founder.", style, body)


# --- publications tile -----------------------------------------------------------


def in_brain(x, y):
    """Side view of a brain in unit space, front on the left: (inside, in cerebellum, in brainstem)."""
    top = x ** 2 + ((y + .02) / .72) ** 2 < 1 and y < .38 - .18 * x * x
    temporal = ((x + .15) / .82) ** 2 + ((y - .2) / .32) ** 2 < 1 and x < .35
    cbl = ((x - .55) / .34) ** 2 + ((y - .48) / .19) ** 2 < 1
    stem = abs(x - .22 - (y - .4) * .25) < .09 and .35 < y < .98
    cer = top or temporal
    return cer or cbl or stem, cbl and not cer, stem and not (cer or cbl)


def brain(ox, oy, cell=4, cols=58, rows=44):
    """Dithered brain: a slow ripple of light spreads back from the frontal lobe, a few neurons blink."""
    base, glow, sparks = [], [], []
    for gy in range(rows):
        for gx in range(cols):
            x, y = gx / cols * 2.25 - 1.08, gy / rows * 1.72 - .76
            ok, cbl, stem = in_brain(x, y)
            if not ok:
                continue
            if cbl:
                groove = (y * 30 + math.sin(x * 9)) % 1 < .3
            elif stem:
                groove = False
            else:
                v = (math.sin(x * 6.5 + 1.6 * math.sin(y * 5.5 + x * 2)) + math.sin(y * 7 - 1.4 * math.sin(x * 4.5))) * 1.25
                fissure = abs(y - (.12 - .28 * (x + .35))) < .035 and -.45 < x < .5
                groove = (v % 1) < .3 or fissure
            density = (.75 - .35 * math.hypot(x + .3, y + .35)) * (.12 if groove else 1)
            if density <= (BAYER[gy % 4][gx % 4] + .5) / 16:
                continue
            x0, y0 = ox + gx * cell, oy + gy * cell
            base.append(px(x0, y0, cell - 1))
            if groove or stem:
                continue
            if density > .5:
                glow.append((x0, y0, math.hypot(x + .55, y + .1)))
            h = math.sin(gx * 91.7 + gy * 47.3) * 9631.1
            if h - math.floor(h) < .022:
                sparks.append((x0, y0, (h * 7) % 1))
    s = cell - 1
    return (f'<path d="{"".join(base)}" fill="{WAVE_DEEP}"/>'
            + "".join(f'<rect class="gl" style="animation-delay:{d * 2.2:.2f}s" x="{x}" y="{y}" width="{s}" height="{s}" fill="{ACCENT}"/>' for x, y, d in glow)
            + "".join(f'<rect class="sp" style="animation-delay:{r * 6:.2f}s" x="{x}" y="{y}" width="{s}" height="{s}" fill="{WAVE_DRIP}"/>' for x, y, r in sparks))


def publications_tile(oy):
    """Every paper as a chip, one row per year, with the brain on the right."""
    w, pad, fs, chip_h, gap, x0 = PANEL_W, 28, 13, 30, 6, 112
    right = w - pad - 190  # chips wrap before the brain column
    body, y = [], oy + 64
    for year, papers in PAPERS_BY_YEAR:
        out = sum(isinstance(p, str) for p in papers)
        body.append(f'<line x1="{pad}" y1="{y}" x2="{right}" y2="{y}" stroke="{RULE}"/>'
                    + text(pad, y + 30, 19, year, FG, "m", ' font-weight="700"')
                    + text(pad, y + 47, 11, f'{out} paper{"s" if out > 1 else ""}', MUTED, "m"))
        cx, cy = x0, y + 12
        for p in papers:
            pending = not isinstance(p, str)
            name = " · ".join(p) if pending else p
            cw = len(name) * fs * .6 + 22
            if cx + cw > right:
                cx, cy = x0, cy + chip_h + gap
            look = (f'fill="none" stroke="{WAVE_DRIP}" stroke-dasharray="4 3"', WAVE_DRIP) if pending else (f'fill="{CHIP_BG}" stroke="{LINE}"', CHIP_FG)
            body.append(f'<rect x="{cx + .5:.1f}" y="{cy + .5}" width="{cw - 1:.1f}" height="{chip_h - 1}" rx="5" {look[0]}/>'
                        + text(f"{cx + 11:.1f}", cy + 20, fs, t(name), look[1], "m"))
            cx += cw + gap
        y = max(y + 60, cy + chip_h + 12)
    head = (bold(pad, oy + 42, 20, "Publications")
            + text(w - pad, oy + 42, 14, f'<tspan fill="{FG}" font-weight="700">{CITATIONS}</tspan> citations · h-index '
                   f'<tspan fill="{FG}" font-weight="700">{H_INDEX}</tspan>', MUTED, "m", ' text-anchor="end"'))
    assert y + 12 <= oy + PUBS_H, f"publications overflow: {y + 12 - oy} > {PUBS_H}"
    return frame(w, PUBS_H, 0, oy) + head + "".join(body) + brain(w - pad - 174, oy + 80, cell=3)


# --- activity tile --------------------------------------------------------------


def gql(query):
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("data")


def activity_data():
    data = gql(
        "{viewer{repositories(first:100,ownerAffiliations:[OWNER,COLLABORATOR,ORGANIZATION_MEMBER],isFork:false)"
        "{nodes{languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}} "
        "contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions "
        "restrictedContributionsCount contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"
    )
    if not data:
        return None
    v, langs = data["viewer"], {}
    c = v["contributionsCollection"]
    for r in v["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            langs.setdefault(e["node"]["name"], [0, e["node"]["color"] or MUTED])[0] += e["size"]
    total = sum(x[0] for x in langs.values()) or 1
    return {
        "total": c["contributionCalendar"]["totalContributions"],
        "commits": c["totalCommitContributions"] + c["restrictedContributionsCount"],
        "prs": c["totalPullRequestContributions"],
        "issues": c["totalIssueContributions"],
        "days": [d for w in c["contributionCalendar"]["weeks"] for d in w["contributionDays"]],
        "langs": [(n, sz / total * 100, col) for n, (sz, col) in sorted(langs.items(), key=lambda kv: -kv[1][0])[:8]],
    }


def terrain(days, x, base, width, max_h, cell=5):
    """Contributions as a dithered landscape: one column per week, smoothed, busiest crest in orange."""
    weeks = [sum(d["contributionCount"] for d in days[i:i + 7]) for i in range(0, len(days), 7)]
    peak, cols = max(weeks) or 1, int(width // cell)
    deep, edge, crest = [], [], []
    for gx in range(cols):
        wi = gx / (cols - 1) * (len(weeks) - 1)
        i, f = int(wi), wi - int(wi)
        v = (weeks[i] * (1 - f) + weeks[min(i + 1, len(weeks) - 1)] * f) / peak
        h, gy = max(.04, v ** .55) * max_h, 0
        while gy * cell <= h:
            top = gy * cell > h - cell * 2
            if top or .25 + .75 * (gy * cell / h) > (BAYER[gy % 4][gx % 4] + .5) / 16:
                (crest if top and v > .85 else edge if top else deep).append(px(x + gx * cell, base - gy * cell - cell + 1, cell - 1))
            gy += 1
    return (f'<g class="rise"><path d="{"".join(deep)}" fill="{WAVE_DEEP}"/>'
            f'<path d="{"".join(edge)}" fill="{ACCENT}"/><path d="{"".join(crest)}" fill="{WAVE_DRIP}"/></g>')


def activity_tile(a, oy):
    w, pad = PANEL_W, 28
    days, langs = a["days"], a["langs"]
    stats = "".join(
        bold(280 + i * 168, oy + 96, 28, f"{n:,}") + text(280 + i * 168, oy + 118, 13, label, MUTED)
        for i, (n, label) in enumerate([(a["commits"], "commits"), (a["prs"], "pull requests"), (a["issues"], "issues")])
    )
    base = oy + 236
    first = datetime.strptime(days[0]["date"], "%Y-%m-%d")
    ticks = "".join(
        text(f"{pad + (w - 2 * pad) * k / 4:.0f}", base + 18, 11, f"{datetime(2000, (first.month - 1 + k * 3) % 12 + 1, 1):%b}",
             MUTED, "m", ' text-anchor="end"' if k == 4 else "")
        for k in range(5)
    )
    ly = base + 56  # languages row: heading and bar share a line
    bar_x, bar_w, lc = pad + 112, w - 2 * pad - 112, 5
    share = sum(p for _, p, _ in langs) or 1
    bar, lx, cum = [], bar_x, 0
    for i, (_, p, col) in enumerate(langs):
        cum += p
        last = i == len(langs) - 1
        n = int((bar_x + bar_w - lx + 1) // lc) if last else max(2, int((bar_x + bar_w * cum / share - lx - 5) // lc))
        bar.append(f'<path d="{"".join(px(lx + k * lc, ly - 14 + r * lc, lc - 1) for k in range(n) for r in range(3))}" fill="{col}"/>')
        lx += n * lc + 5
    cw = (w - 2 * pad) / 4
    legend = "".join(
        f'<rect x="{pad + (i % 4) * cw:.0f}" y="{ly + 22 + (i // 4) * 30}" width="10" height="10" rx="2" fill="{col}"/>'
        + bold(f"{pad + (i % 4) * cw + 17:.0f}", ly + 32 + (i // 4) * 30, 13, t(name))
        + text(f"{pad + (i % 4) * cw + cw - 14:.0f}", ly + 32 + (i // 4) * 30, 12, f"{p:.1f}%", CHIP_FG, "m", ' text-anchor="end"')
        for i, (name, p, col) in enumerate(langs)
    )
    return (frame(w, ACT_H, 0, oy)
            + bold(pad, oy + 42, 20, "GitHub, last 12 months")
            + bold(pad, oy + 98, 50, f'{a["total"]:,}') + text(pad + 2, oy + 120, 13, "contributions", MUTED)
            + stats + terrain(days, pad, base, w - 2 * pad, 82)
            + f'<line x1="{pad}" y1="{base + 1}" x2="{w - pad}" y2="{base + 1}" stroke="{LINE}"/>{ticks}'
            + f'<line x1="{pad}" y1="{ly - 30}" x2="{w - pad}" y2="{ly - 30}" stroke="{RULE}"/>'
            + bold(pad, ly, 16, "Languages") + "".join(bar) + legend)


def panel(a):
    style = (".gl{opacity:.35;animation:gl 5s ease-in-out infinite}@keyframes gl{0%,100%{opacity:.35}50%{opacity:1}}"
             ".sp{opacity:0;animation:sp 6s ease-in-out infinite}@keyframes sp{0%,80%,100%{opacity:0}88%{opacity:1}}"
             ".rise{transform-box:fill-box;transform-origin:bottom;animation:rise 1.4s cubic-bezier(.22,1,.36,1) both}"
             "@keyframes rise{from{transform:scaleY(0)}to{transform:none}}"
             "@media (prefers-reduced-motion:reduce){.gl,.sp,.rise{animation:none}.gl{opacity:1}}")
    label = (f"Publications by year, {CITATIONS} citations, h-index {H_INDEX}: "
             + "; ".join(f"{y}: " + ", ".join(" ".join(p) if isinstance(p, tuple) else p for p in ps) for y, ps in PAPERS_BY_YEAR)
             + f'. GitHub, last 12 months: {a["total"]:,} contributions, {a["commits"]:,} commits, {a["prs"]:,} pull requests, '
             f'{a["issues"]:,} issues. Languages: ' + ", ".join(f"{n} {p:.1f}%" for n, p, _ in a["langs"]) + ".")
    return svg(PANEL_W, H, label, style, publications_tile(0) + activity_tile(a, PUBS_H + GAP))


# --- build ----------------------------------------------------------------------


def bust_cache():
    """Version the image links so GitHub's image cache fetches the new cards."""
    readme = OUT.parent / "README.md"
    v = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    readme.write_text(re.sub(r"(assets/[\w-]+\.svg)(\?v=\w+)?", rf"\1?v={v}", readme.read_text()))


def main():
    OUT.mkdir(exist_ok=True)
    cards = {"hero.svg": hero()}
    a = activity_data()
    if a:
        cards["panel.svg"] = panel(a)
    else:
        print("no GH_TOKEN: keeping the existing panel.svg")
    changed = []
    for name, content in cards.items():
        path = OUT / name
        if not path.exists() or path.read_text() != content:
            path.write_text(content)
            changed.append(name)
    if changed:
        bust_cache()
    print("wrote", ", ".join(changed) if changed else "nothing (cards unchanged)")


if __name__ == "__main__":
    main()
