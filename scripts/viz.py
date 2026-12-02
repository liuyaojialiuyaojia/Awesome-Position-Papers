"""Hand-written SVG charts shared by the README (static light/dark files) and
the website (inlined, themed through CSS variables, made interactive by JS).

Every chart is built from plain dicts so the same function serves both
outputs: pass `THEMES["light"]` / `THEMES["dark"]` for files, or
`THEMES["css"]` to emit `var(--…)` references the page defines.

Palette: four categorical slots validated with the dataviz skill's
validate_palette.js (adjacent CVD ΔE ≥ 10, normal-vision ΔE ≥ 25, both modes);
orange and yellow sit under 3:1 on the light surface, so every chart carries a
legend, totals and (on the site) tooltips plus a table view.
"""

from __future__ import annotations

import html
import re
from collections import Counter, defaultdict

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

GROUPS = [  # stacking order, bottom to top; colours follow the entity
    ("icml", "ICML position track"),
    ("neurips", "NeurIPS position track"),
    ("arxiv", "arXiv “Position:” papers"),
    ("other", "Other venues & lab reports"),
]

THEMES = {
    "light": {
        "surface": "#ffffff", "ink": "#19231f", "muted": "#59665f",
        "grid": "#e6ebe7", "axis": "#c3ccc6",
        "series": ["#1f7a57", "#f47230", "#257de0", "#f2a600"],
        "accent": "#196149",
        "ramp": ["#eef6f1", "#cfe7da", "#9fd0b6", "#5fae88", "#2e8661", "#196149"],
        "ramp_ink_lo": "#19231f", "ramp_ink_hi": "#ffffff",
    },
    "dark": {
        "surface": "#18201b", "ink": "#edf3ef", "muted": "#abb8b0",
        "grid": "#2a352f", "axis": "#46544b",
        "series": ["#3fae7f", "#e76624", "#338ced", "#d28e05"],
        "accent": "#8dd3b3",
        "ramp": ["#1f2a24", "#24412f", "#2c5c42", "#3b7d5c", "#59a67f", "#8dd3b3"],
        "ramp_ink_lo": "#edf3ef", "ramp_ink_hi": "#10251b",
    },
    # Website: every colour resolves through CSS custom properties.
    "css": {
        "surface": "var(--surface)", "ink": "var(--ink)", "muted": "var(--muted)",
        "grid": "var(--grid)", "axis": "var(--axis)",
        "series": [f"var(--series-{i})" for i in range(1, 5)],
        "accent": "var(--accent)",
        "ramp": [f"var(--ramp-{i})" for i in range(6)],
        "ramp_ink_lo": "var(--ramp-ink-lo)", "ramp_ink_hi": "var(--ramp-ink-hi)",
    },
}

CRITICAL_TITLE = re.compile(
    r"\b(stop|not|n't|cannot|can't|beyond|myth|misleading|before|isn.t|no longer|"
    r"is not enough|bullshit|overlook|fail|rethink|reconsider|pitfall|illusion|harm)\b", re.I)


def source_group(source: str) -> str:
    if source.startswith("icml"):
        return "icml"
    if source.startswith("neurips"):
        return "neurips"
    if source == "arxiv_title_scan":
        return "arxiv"
    return "other"


def esc(text) -> str:
    return html.escape(str(text), quote=True)


# --------------------------------------------------------------------- data

def growth_data(rows: list[dict]) -> dict:
    counts: dict[int, Counter] = defaultdict(Counter)
    for row in rows:
        counts[int(row["year"])][source_group(row.get("source", ""))] += 1
    years = sorted(counts)
    return {"years": years, "counts": {y: dict(counts[y]) for y in years}}


def critical_data(rows: list[dict]) -> list[tuple[int, int, int]]:
    """(year, push-back titles, all titles) on the track + arXiv corpus."""
    out: dict[int, list[int]] = {}
    for row in rows:
        if row.get("source", "").startswith("curated_"):
            continue
        year = int(row["year"])
        out.setdefault(year, [0, 0])
        out[year][0] += bool(CRITICAL_TITLE.search(row["title"]))
        out[year][1] += 1
    return [(y, h, n) for y, (h, n) in sorted(out.items()) if n >= 20]


def topic_year_data(rows: list[dict]) -> dict:
    topics = [t for t, _ in Counter(r["topic"] for r in rows).most_common()]
    years = sorted({int(r["year"]) for r in rows})
    cells = Counter((r["topic"], int(r["year"])) for r in rows)
    return {"topics": topics, "years": years,
            "cells": {(t, y): cells.get((t, y), 0) for t in topics for y in years}}


# ------------------------------------------------------------------ helpers

def _svg_open(w: int, h: int, title: str, desc: str, theme: dict, cls: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-labelledby="{cls}-t {cls}-d" class="chart {cls}" '
        f'font-family="{esc(FONT)}">',
        f'<title id="{cls}-t">{esc(title)}</title><desc id="{cls}-d">{esc(desc)}</desc>',
        f'<rect width="{w}" height="{h}" rx="14" fill="{theme["surface"]}"/>',
    ]


def _nice_max(value: int) -> tuple[int, int]:
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500):
        if value / step <= 5:
            return step * -(-value // step), step
    return value, value


def _rounded_top(x: float, y: float, w: float, h: float, r: float = 4) -> str:
    """Bar path with rounded top corners only (data end), square at the base."""
    r = min(r, w / 2, h)
    return (f"M{x:.1f},{y + h:.1f}V{y + r:.1f}Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f}"
            f"H{x + w - r:.1f}Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f}V{y + h:.1f}Z")


# ------------------------------------------------------------------- charts

def growth_svg(data: dict, theme: dict, width: int = 760, interactive: bool = False) -> str:
    years, counts = data["years"], data["counts"]
    totals = {y: sum(counts[y].values()) for y in years}
    top, step = _nice_max(max(totals.values()))
    left, right, head, foot = 46, 18, 92, 40
    h = 360
    plot_w, plot_h = width - left - right, h - head - foot
    band = plot_w / len(years)
    bar_w = min(64, band * 0.56)
    out = _svg_open(width, h, "Position papers per year, by source",
                    "Stacked bars: " + "; ".join(f"{y}: {totals[y]}" for y in years),
                    theme, "growth")
    out.append(f'<text x="24" y="38" font-size="17" font-weight="700" fill="{theme["ink"]}">'
               f'Position papers per year</text>')
    out.append(f'<text x="24" y="60" font-size="12.5" fill="{theme["muted"]}">'
               f'Dedicated position tracks (ICML from 2024, NeurIPS from 2025) turned a genre into a pipeline.</text>')
    # legend
    lx = 24
    for i, (_, label) in enumerate(GROUPS):
        out.append(f'<rect x="{lx}" y="72" width="10" height="10" rx="2" fill="{theme["series"][i]}"/>')
        out.append(f'<text x="{lx + 15}" y="81" font-size="11.5" fill="{theme["muted"]}">{esc(label)}</text>')
        lx += 15 + len(label) * 6.1 + 18
    base = head + plot_h
    for k in range(0, top + 1, step):
        y = base - plot_h * k / top
        colour = theme["axis"] if k == 0 else theme["grid"]
        out.append(f'<line x1="{left}" x2="{width - right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{colour}" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" font-size="11" text-anchor="end" fill="{theme["muted"]}">{k}</text>')
    for j, year in enumerate(years):
        cx = left + band * (j + 0.5)
        x = cx - bar_w / 2
        y_cursor = base
        segments = [(i, key, counts[year].get(key, 0)) for i, (key, _) in enumerate(GROUPS)]
        present = [s for s in segments if s[2]]
        tip = f"{year}: {totals[year]} papers — " + ", ".join(
            f"{GROUPS[i][1]} {n}" for i, _, n in present)
        attrs = (f' class="mark" tabindex="0" data-year="{year}" data-tip="{esc(tip)}"'
                 if interactive else "")
        out.append(f"<g{attrs}>")
        for idx, (i, key, n) in enumerate(present):
            seg_h = plot_h * n / top
            y = y_cursor - seg_h
            draw_h = max(seg_h - (2 if idx > 0 else 0), 0.8)  # 2px surface gap between fills
            if idx == len(present) - 1:
                out.append(f'<path d="{_rounded_top(x, y, bar_w, draw_h)}" fill="{theme["series"][i]}"/>')
            else:
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{draw_h:.1f}" fill="{theme["series"][i]}"/>')
            y_cursor = y
        if interactive:  # generous hit target
            out.append(f'<rect x="{cx - band / 2:.1f}" y="{head}" width="{band:.1f}" height="{plot_h}" fill="transparent"/>')
        out.append("</g>")
        out.append(f'<text x="{cx:.1f}" y="{y_cursor - 7:.1f}" font-size="12.5" font-weight="700" '
                   f'text-anchor="middle" fill="{theme["ink"]}">{totals[year]}</text>')
        out.append(f'<text x="{cx:.1f}" y="{base + 20:.1f}" font-size="12" text-anchor="middle" fill="{theme["muted"]}">{year}</text>')
    out.append("</svg>")
    return "\n".join(out)


def critical_svg(data: list[tuple[int, int, int]], theme: dict, width: int = 760,
                 interactive: bool = False) -> str:
    h = 250
    left, right, head = 24, 24, 78
    out = _svg_open(width, h, "Share of position-paper titles that push back",
                    "; ".join(f"{y}: {round(100 * k / n)}% of {n}" for y, k, n in data),
                    theme, "critical")
    out.append(f'<text x="24" y="38" font-size="17" font-weight="700" fill="{theme["ink"]}">'
               f'The field is turning critical</text>')
    out.append(f'<text x="24" y="60" font-size="12.5" fill="{theme["muted"]}">'
               f'Titles that push back: stop, not, beyond, rethink… (track + arXiv)</text>')
    row_h = (h - head - 18) / len(data)
    label_w = 52
    bar_max = width - left - right - label_w - 120
    top_share = max(k / n for _, k, n in data)
    for i, (year, k, n) in enumerate(data):
        share = k / n
        y = head + i * row_h
        bh = min(26, row_h * 0.62)
        last = i == len(data) - 1
        colour = theme["accent"] if last else theme["ramp"][2 + i if 2 + i < 5 else 4]
        w = max(bar_max * share / top_share, 3)
        attrs = (f' class="mark" tabindex="0" data-year="{year}" '
                 f'data-tip="{year}: {k} of {n} titles push back ({round(100 * share)}%)"'
                 if interactive else "")
        out.append(f"<g{attrs}>")
        out.append(f'<text x="{left}" y="{y + bh / 2 + 4.5:.1f}" font-size="12.5" fill="{theme["muted"]}">{year}</text>')
        x0 = left + label_w
        out.append(f'<path d="M{x0},{y:.1f}H{x0 + w - 4:.1f}Q{x0 + w:.1f},{y:.1f} {x0 + w:.1f},{y + 4:.1f}'
                   f'V{y + bh - 4:.1f}Q{x0 + w:.1f},{y + bh:.1f} {x0 + w - 4:.1f},{y + bh:.1f}H{x0}Z" fill="{colour}"/>')
        weight = "800" if last else "650"
        size = "20" if last else "14"
        out.append(f'<text x="{x0 + w + 10:.1f}" y="{y + bh / 2 + (7 if last else 5):.1f}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{theme["ink"]}">{round(100 * share)}%'
                   f'<tspan font-size="11.5" font-weight="400" fill="{theme["muted"]}" dx="6">of {n}</tspan></text>')
        if interactive:
            out.append(f'<rect x="{left}" y="{y - 4:.1f}" width="{width - left - right}" height="{bh + 8:.1f}" fill="transparent"/>')
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out)


def heatmap_svg(data: dict, theme: dict, width: int = 760, interactive: bool = False) -> str:
    topics, years, cells = data["topics"], data["years"], data["cells"]
    label_w, right, head = 232, 74, 84
    cell_h = 30
    h = head + cell_h * len(topics) + 22
    col_w = (width - label_w - right) / len(years)
    vmax = max(cells.values()) or 1
    out = _svg_open(width, h, "Position papers per topic and year",
                    "Heatmap of paper counts by topic (rows) and year (columns).", theme, "heatmap")
    out.append(f'<text x="24" y="38" font-size="17" font-weight="700" fill="{theme["ink"]}">'
               f'What position papers argue about</text>')
    out.append(f'<text x="24" y="60" font-size="12.5" fill="{theme["muted"]}">'
               f'Papers per topic and year; darker = more. Topics sorted by total.</text>')
    for j, year in enumerate(years):
        out.append(f'<text x="{label_w + col_w * (j + 0.5):.1f}" y="{head - 8}" font-size="11.5" '
                   f'text-anchor="middle" fill="{theme["muted"]}">{year}</text>')
    out.append(f'<text x="{width - 24}" y="{head - 8}" font-size="11.5" text-anchor="end" '
               f'fill="{theme["muted"]}">Total</text>')
    for i, topic in enumerate(topics):
        y = head + i * cell_h
        total = sum(cells[(topic, yr)] for yr in years)
        out.append(f'<text x="24" y="{y + cell_h / 2 + 4:.1f}" font-size="12.5" fill="{theme["ink"]}">{esc(topic)}</text>')
        out.append(f'<text x="{width - 24}" y="{y + cell_h / 2 + 4:.1f}" font-size="12.5" font-weight="650" '
                   f'text-anchor="end" fill="{theme["ink"]}">{total}</text>')
        for j, year in enumerate(years):
            n = cells[(topic, year)]
            level = 0 if n == 0 else 1 + min(4, int(4.999 * (n / vmax) ** 0.6))
            x = label_w + j * col_w
            attrs = (f' class="mark" tabindex="0" data-topic="{esc(topic)}" data-year="{year}" '
                     f'data-tip="{esc(topic)}, {year}: {n} paper{"s" if n != 1 else ""}"'
                     if interactive and n else "")
            out.append(f"<g{attrs}>")
            out.append(f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{col_w - 2:.1f}" height="{cell_h - 2}" rx="4" '
                       f'fill="{theme["ramp"][level]}"/>')
            if n:
                ink = theme["ramp_ink_hi"] if level >= 4 else theme["ramp_ink_lo"]
                out.append(f'<text x="{x + col_w / 2:.1f}" y="{y + cell_h / 2 + 4:.1f}" font-size="11.5" '
                           f'text-anchor="middle" fill="{ink}">{n}</text>')
            out.append("</g>")
    out.append("</svg>")
    return "\n".join(out)
