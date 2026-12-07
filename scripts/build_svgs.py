"""Render the profile README's cards (hero, publications, activity) in sou-hardo.com's design language.

Black page, white ink, warm-grey muted text, hairline border, one violet accent,
Helvetica for text and JetBrains Mono for small labels. A dithered wave drifts
across the top: GitHub strips scripts from SVGs, so its frames are pre-drawn
and cross-faded with CSS.

    GH_TOKEN=... python3 scripts/build_svgs.py   # activity card needs a token; others don't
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
SANS = "'Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "'JetBrains Mono',ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"

W, H = 1200, 380
CELL, ROWS, FRAMES, LOOP = 8, 21, 30, 9.0  # wave grid, frame count, seconds per loop
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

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


def wave_frame(f):
    """One frame of the wave as three paths: deep fill, bright edge, warm drips."""
    cols = W // CELL
    phase = 2 * math.pi * f / FRAMES  # whole periods per loop, so it repeats without a seam
    tiers = {"deep": [], "edge": [], "drip": []}
    for gy in range(ROWS):
        for gx in range(cols):
            u = gx / cols
            height = (0.42 + 0.16 * math.sin(u * 7 + phase) + 0.10 * math.sin(u * 17 - 2 * phase + 1.3)
                      + 0.06 * math.sin(u * 31 + 3 * phase + 0.4))
            drip = max(0.0, math.sin(u * 53 + phase + math.sin(u * 9 - phase) * 2)) ** 6 * 0.35
            depth = height + drip - gy / ROWS
            grain = math.sin(gx * 12.9898 + gy * 78.233) * 43758.5453
            grain -= math.floor(grain)
            density = max(0.0, min(1.0, depth * 1.9 + 0.18 + (grain - 0.5) * 0.18))
            if density <= (BAYER[gy % 4][gx % 4] + 0.5) / 16:
                continue
            tier = "drip" if drip > 0.05 and depth < 0.16 else ("edge" if 0.35 < density < 0.8 else "deep")
            tiers[tier].append((gx * CELL + 1, gy * CELL + 1))
    paths = {}
    for tier, cells in tiers.items():
        d, px, py = [], None, None
        for x, y in cells:  # relative moves along a row keep the file small
            d.append(f"m{x - px} 0h6v6h-6z" if y == py else f"M{x} {y}h6v6h-6z")
            px, py = x, y
        paths[tier] = "".join(d)
    return paths


def header():
    slot = LOOP / FRAMES
    frames = []
    for f in range(FRAMES):
        p = wave_frame(f)
        frames.append(
            f'<g class="fr" style="animation-delay:{-slot * (FRAMES - f + 1):.3f}s">'
            f'<path d="{p["deep"]}" fill="{WAVE_DEEP}"/><path d="{p["edge"]}" fill="{ACCENT}"/>'
            f'<path d="{p["drip"]}" fill="{WAVE_DRIP}"/></g>'
        )
    style = (
        f"<style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}"
        f".fr{{opacity:0;animation:fr {LOOP}s linear infinite}}"
        f"@keyframes fr{{0%{{opacity:0}}{100 / FRAMES:.4f}%{{opacity:1}}{200 / FRAMES:.4f}%,100%{{opacity:0}}}}"
        ".cur{animation:bl 1.1s step-end infinite}@keyframes bl{50%{opacity:0}}"
        "@media (prefers-reduced-motion:reduce){.fr,.cur{animation:none}.fr:first-child{opacity:1}}</style>"
    )
    orgs = "".join(
        f'<rect x="40" y="{303 + i * 30}" width="9" height="9" fill="{ACCENT}"/>'
        f'<text x="58" y="{312 + i * 30}" class="m" font-size="15" fill="{FG}">{t(org)} '
        f'<tspan fill="{MUTED}">· {t(role)}</tspan></text>'
        for i, (org, role) in enumerate(ORGS)
    )
    mascot = "data:image/gif;base64," + base64.b64encode((OUT / "mascot.gif").read_bytes()).decode()
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="@devsouhardo (Souhardo Rahman). AI researcher and engineer, Dhaka. Ledgercross, Arché Intelligence Lab.">{style}'
        f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>'
        f'<g>{"".join(frames)}</g>'
        f'<text x="40" y="232" class="s" font-size="48" font-weight="700" fill="{FG}">@devsouhardo</text>'
        f'<text x="40" y="270" class="s" font-size="20" fill="{MUTED}">AI researcher &amp; engineer, Dhaka'
        f'<tspan class="cur" fill="{ACCENT}"> ▍</tspan></text>'
        f"{orgs}"
        f'<image href="{mascot}" x="920" y="120" width="240" height="240" style="image-rendering:pixelated"/>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="none" stroke="{LINE}"/>'
        "</svg>\n"
    )


def in_brain(x, y):
    """Side view of a brain in unit space, front on the left: (inside, in cerebellum, in brainstem)."""
    top = x ** 2 + ((y + .02) / .72) ** 2 < 1 and y < .38 - .18 * x * x
    temporal = ((x + .15) / .82) ** 2 + ((y - .2) / .32) ** 2 < 1 and x < .35
    cbl = ((x - .55) / .34) ** 2 + ((y - .48) / .19) ** 2 < 1
    stem = abs(x - .22 - (y - .4) * .25) < .09 and .35 < y < .98
    cer = top or temporal
    return cer or cbl or stem, cbl and not cer, stem and not (cer or cbl)


def brain(ox, oy, cell=5, cols=58, rows=44):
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
            px, py = ox + gx * cell, oy + gy * cell
            base.append(f"M{px} {py}h{cell - 1}v{cell - 1}h-{cell - 1}z")
            if groove or stem:
                continue
            if density > .5:
                glow.append((px, py, math.hypot(x + .55, y + .1)))
            h = math.sin(gx * 91.7 + gy * 47.3) * 9631.1
            if h - math.floor(h) < .022:
                sparks.append((px, py, (h * 7) % 1))
    s = cell - 1
    return (f'<path d="{"".join(base)}" fill="{WAVE_DEEP}"/>'
            + "".join(f'<rect class="gl" style="animation-delay:{d * 2.2:.2f}s" x="{x}" y="{y}" width="{s}" height="{s}" fill="{ACCENT}"/>' for x, y, d in glow)
            + "".join(f'<rect class="sp" style="animation-delay:{r * 6:.2f}s" x="{x}" y="{y}" width="{s}" height="{s}" fill="{WAVE_DRIP}"/>' for x, y, r in sparks))


def publications():
    """Every paper as a chip, one row per year, with the brain on the right."""
    w, pad, fs, chip_h, gap, x0, brain_w = 1200, 48, 17, 40, 10, 190, 300
    body, y = [], 118
    for year, papers in PAPERS_BY_YEAR:
        out = sum(isinstance(p, str) for p in papers)
        body.append(f'<line x1="{pad}" y1="{y}" x2="{w - pad - brain_w + 20}" y2="{y}" stroke="{LINE}"/>'
                    f'<text x="{pad}" y="{y + 44}" class="m" font-size="24" font-weight="700" fill="{FG}">{year}</text>'
                    f'<text x="{pad}" y="{y + 68}" class="m" font-size="14" fill="{MUTED}">{out} paper{"s" if out > 1 else ""}</text>')
        cx, cy = x0, y + 20
        for p in papers:
            pending = not isinstance(p, str)
            name = " · ".join(p) if pending else p
            cw = len(name) * fs * .6 + 32
            if cx + cw > w - pad - brain_w:
                cx, cy = x0, cy + chip_h + gap
            look = (f'fill="none" stroke="{WAVE_DRIP}" stroke-dasharray="4 3"', WAVE_DRIP) if pending else (f'fill="#131217" stroke="{LINE}"', "#c9c6d3")
            body.append(f'<g>'
                        f'<rect x="{cx + .5}" y="{cy + .5}" width="{cw - 1:.1f}" height="{chip_h - 1}" rx="6" {look[0]}/>'
                        f'<text x="{cx + 16}" y="{cy + 26}" class="m" font-size="{fs}" fill="{look[1]}">{t(name)}</text></g>')
            cx += cw + gap
        y = max(y + 92, cy + chip_h + 24)
    h = y + 30
    style = (f"<style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}"
             ".gl{opacity:.35;animation:gl 5s ease-in-out infinite}@keyframes gl{0%,100%{opacity:.35}50%{opacity:1}}"
             ".sp{opacity:0;animation:sp 6s ease-in-out infinite}@keyframes sp{0%,80%,100%{opacity:0}88%{opacity:1}}"
             "@media (prefers-reduced-motion:reduce){.gl,.sp{animation:none}.gl{opacity:1}}</style>")
    head = (f'<text x="{pad}" y="74" class="s" font-size="26" font-weight="700" fill="{FG}">Publications</text>'
            f'<text x="{w - pad}" y="74" class="m" font-size="18" fill="{MUTED}" text-anchor="end">'
            f'<tspan fill="{FG}" font-weight="700">{CITATIONS}</tspan> citations · h-index '
            f'<tspan fill="{FG}" font-weight="700">{H_INDEX}</tspan></text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Publications by year. {CITATIONS} citations, h-index {H_INDEX}.">{style}'
            f'<rect width="{w}" height="{h}" rx="14" fill="{BG}"/>{head}{"".join(body)}{brain(w - pad - 290, 172)}'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="none" stroke="{LINE}"/></svg>\n')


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


def activity(a):
    """Contributions as a dithered terrain (one column per week, smoothed), stats on top, languages below."""
    w, pad, base, max_h, cell = 1200, 48, 360, 150, 6
    days = a["days"]
    weeks = [sum(d["contributionCount"] for d in days[i:i + 7]) for i in range(0, len(days), 7)]
    peak = max(weeks) or 1
    cols = (w - 2 * pad) // cell
    deep, edge, crest = [], [], []
    for gx in range(cols):
        wi = gx / (cols - 1) * (len(weeks) - 1)
        i, f = int(wi), wi - int(wi)
        v = (weeks[i] * (1 - f) + weeks[min(i + 1, len(weeks) - 1)] * f) / peak
        h = max(.03, v ** .55) * max_h
        gy = 0
        while gy * cell <= h:
            top = gy * cell > h - cell * 2
            density = .25 + .75 * (gy * cell / h)
            if top or density > (BAYER[gy % 4][gx % 4] + .5) / 16:
                (crest if top and v > .85 else edge if top else deep).append(
                    f"M{pad + gx * cell} {base - gy * cell - cell + 1}h{cell - 1}v{cell - 1}h-{cell - 1}z")
            gy += 1
    terrain = (f'<g class="rise"><path d="{"".join(deep)}" fill="{WAVE_DEEP}"/>'
               f'<path d="{"".join(edge)}" fill="{ACCENT}"/><path d="{"".join(crest)}" fill="{WAVE_DRIP}"/></g>')

    first = datetime.strptime(days[0]["date"], "%Y-%m-%d")
    ticks = ""
    for k in range(5):
        m = (first.month - 1 + k * 3) % 12
        x = pad + (w - 2 * pad) * k / 4
        anchor = ' text-anchor="end"' if k == 4 else ""
        ticks += f'<text x="{x:.0f}" y="{base + 26}" class="m" font-size="12" fill="{MUTED}"{anchor}>{datetime(2000, m + 1, 1):%b}</text>'

    stats = "".join(
        f'<text x="{470 + i * 230}" y="140" class="s" font-size="36" font-weight="700" fill="{FG}">{n:,}</text>'
        f'<text x="{470 + i * 230}" y="170" class="s" font-size="16" fill="{MUTED}">{label}</text>'
        for i, (n, label) in enumerate([(a["commits"], "commits"), (a["prs"], "pull requests"), (a["issues"], "issues")])
    )

    ly, bw, lc = base + 60, w - 2 * pad, 6
    langs = a["langs"]
    share = sum(p for _, p, _ in langs) or 1
    bar, lx, cum = [], pad, 0
    for i, (_, p, col) in enumerate(langs):
        cum += p
        end = pad + bw * cum / share
        n = max(2, int((end - lx - (6 if i < len(langs) - 1 else 0)) // lc))
        bar.append(f'<path d="{"".join(f"M{lx + x * lc} {ly + 32 + y * lc}h{lc - 1}v{lc - 1}h-{lc - 1}z" for x in range(n) for y in range(4))}" fill="{col}"/>')
        lx += n * lc + 6
    legend = ""
    for i, (name, p, col) in enumerate(langs):
        cw = bw / 4
        cx, cy = pad + (i % 4) * cw, ly + 96 + (i // 4) * 40
        legend += (f'<rect x="{cx:.0f}" y="{cy - 13}" width="13" height="13" rx="2" fill="{col}"/>'
                   f'<text x="{cx + 24:.0f}" y="{cy}" class="s" font-size="18" font-weight="700" fill="{FG}">{t(name)}</text>'
                   f'<text x="{cx + cw - 28:.0f}" y="{cy}" class="m" font-size="15" fill="#c9c6d3" text-anchor="end">{p:.1f}%</text>'
                   f'<line x1="{cx:.0f}" y1="{cy + 14}" x2="{cx + cw - 28:.0f}" y2="{cy + 14}" stroke="#1d1c1b"/>')
    h = ly + 96 + ((len(langs) + 3) // 4) * 40 + 20

    style = (f"<style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}"
             ".rise{transform-box:fill-box;transform-origin:bottom;animation:rise 1.4s cubic-bezier(.22,1,.36,1) both}"
             "@keyframes rise{from{transform:scaleY(0)}to{transform:none}}"
             "@media (prefers-reduced-motion:reduce){.rise{animation:none}}</style>")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="GitHub, last 12 months: {a["total"]:,} contributions, {a["commits"]:,} commits, {a["prs"]:,} pull requests, '
        f'{a["issues"]:,} issues. Languages: {t(", ".join(f"{n} {p:.1f}%" for n, p, _ in langs))}.">{style}'
        f'<rect width="{w}" height="{h}" rx="14" fill="{BG}"/>'
        f'<text x="{pad}" y="68" class="s" font-size="22" font-weight="700" fill="{FG}">GitHub, last 12 months</text>'
        f'<text x="{pad}" y="140" class="s" font-size="64" font-weight="700" fill="{FG}">{a["total"]:,}</text>'
        f'<text x="{pad}" y="172" class="s" font-size="16" fill="{MUTED}">contributions</text>{stats}{terrain}'
        f'<line x1="{pad}" y1="{base + 1}" x2="{w - pad}" y2="{base + 1}" stroke="{LINE}"/>{ticks}'
        f'<line x1="{pad}" y1="{ly - 20}" x2="{w - pad}" y2="{ly - 20}" stroke="{LINE}"/>'
        f'<text x="{pad}" y="{ly + 14}" class="s" font-size="18" font-weight="700" fill="{FG}">Languages</text>'
        f'{"".join(bar)}{legend}'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="none" stroke="{LINE}"/></svg>\n'
    )


def bust_cache():
    """Version the image link so GitHub's image cache fetches the new card."""
    readme = OUT.parent / "README.md"
    v = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    readme.write_text(re.sub(r"(assets/[\w-]+\.svg)(\?v=\w+)?", rf"\1?v={v}", readme.read_text()))


def main():
    OUT.mkdir(exist_ok=True)
    changed = []
    cards = {"header.svg": header(), "publications.svg": publications()}
    a = activity_data()
    if a:
        cards["activity.svg"] = activity(a)
    else:
        print("no GH_TOKEN: keeping the existing activity.svg")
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
