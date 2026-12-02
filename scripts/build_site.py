"""Generate the GitHub Pages site in docs/.

Pages (all static HTML that search engines can read without running JS):
  index.html                          hero, trends (interactive charts), topics, paper browser
  topics/<slug>.html                  every paper in one topic, pre-rendered
  debates.html                        the curated debates, side by side
  how-to-write-a-position-paper.html  argument moves, exemplars, where to publish
  papers.json, style.css, sitemap.xml, og.png (og.png comes from build_banner.py)
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as C  # noqa: E402
import viz  # noqa: E402
from build_readme import SITE, as_list, load_yaml  # noqa: E402

REPO_URL = "https://github.com/liuyaojialiuyaojia/Awesome-Position-Papers"
CSV_URL = REPO_URL.replace("github.com", "raw.githubusercontent.com") + "/main/data/papers.csv"
AUTHOR = "Zhichao Liu"
HOWTO = "how-to-write-a-position-paper.html"


def esc(text) -> str:
    return html.escape(str(text if text is not None else ""), quote=True)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("&", " ")).strip("-")


def short_title(title: str) -> str:
    return re.sub(r"^Position(?: Paper)?\s*:\s*", "", title.strip())


# ---------------------------------------------------------------- stylesheet

CSS = r"""
:root {
  color-scheme: light;
  --bg: #f6f7f4; --surface: #ffffff; --ink: #19231f; --muted: #59665f;
  --line: #dce2dd; --accent: #196149; --accent-soft: #e5f1eb; --on-accent: #ffffff;
  --shadow: 0 8px 28px rgba(25, 35, 31, 0.05);
  --grid: #e6ebe7; --axis: #c3ccc6;
  --series-1: #1f7a57; --series-2: #f47230; --series-3: #257de0; --series-4: #f2a600;
  --ramp-0: #eef6f1; --ramp-1: #cfe7da; --ramp-2: #9fd0b6; --ramp-3: #5fae88; --ramp-4: #2e8661; --ramp-5: #196149;
  --ramp-ink-lo: #19231f; --ramp-ink-hi: #ffffff; --highlight: #b7791f;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #111713; --surface: #18201b; --ink: #edf3ef; --muted: #abb8b0;
  --line: #334139; --accent: #8dd3b3; --accent-soft: #223c30; --on-accent: #10251b; --shadow: none;
  --grid: #2a352f; --axis: #46544b;
  --series-1: #3fae7f; --series-2: #e76624; --series-3: #338ced; --series-4: #d28e05;
  --ramp-0: #1f2a24; --ramp-1: #24412f; --ramp-2: #2c5c42; --ramp-3: #3b7d5c; --ramp-4: #59a67f; --ramp-5: #8dd3b3;
  --ramp-ink-lo: #edf3ef; --ramp-ink-hi: #10251b; --highlight: #ffd27a;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; background: var(--bg); color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; line-height: 1.55; -webkit-font-smoothing: antialiased; }
button, input, select { font: inherit; }
button, summary, select { cursor: pointer; }
a { color: var(--accent); text-decoration-thickness: 1px; text-underline-offset: 3px; }
a:hover { text-decoration-thickness: 2px; }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
[hidden] { display: none !important; }
.container { width: min(1120px, calc(100% - 40px)); margin-inline: auto; }
.narrow { width: min(820px, calc(100% - 40px)); margin-inline: auto; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }
.skip-link { position: fixed; top: 8px; left: 8px; z-index: 20; padding: 10px 14px; background: var(--surface); transform: translateY(-150%); }
.skip-link:focus { transform: translateY(0); }

/* header */
.site-header { position: sticky; top: 0; z-index: 10; border-bottom: 1px solid var(--line);
  background: color-mix(in srgb, var(--surface) 92%, transparent); backdrop-filter: blur(10px); }
.header-inner { min-height: 64px; display: flex; align-items: center; gap: 18px; }
.brand { color: var(--ink); font-weight: 780; text-decoration: none; letter-spacing: -0.02em; white-space: nowrap; }
.brand-mark { display: inline-grid; place-items: center; width: 26px; height: 26px; margin-right: 8px; border-radius: 7px;
  background: var(--accent); color: var(--on-accent); font-size: 0.8rem; vertical-align: -6px; }
.nav { display: flex; gap: 2px; margin-left: 8px; overflow-x: auto; scrollbar-width: none; }
.nav a { padding: 8px 12px; border-radius: 8px; color: var(--muted); font-weight: 650; font-size: 0.93rem; text-decoration: none; white-space: nowrap; }
.nav a:hover { color: var(--accent); }
.nav a[aria-current="page"] { background: var(--accent-soft); color: var(--accent); }
.header-actions { display: flex; gap: 8px; margin-left: auto; }
.btn { display: inline-flex; align-items: center; gap: 7px; min-height: 38px; padding: 7px 13px; border: 1px solid var(--line);
  border-radius: 9px; background: transparent; color: var(--ink); font-weight: 650; font-size: 0.9rem; text-decoration: none; white-space: nowrap; }
.btn:hover { border-color: var(--accent); color: var(--accent); }
.btn-primary { background: var(--accent); border-color: var(--accent); color: var(--on-accent); }
.btn-primary:hover { color: var(--on-accent); filter: brightness(1.08); }
.btn svg { width: 16px; height: 16px; fill: currentColor; }

/* hero */
.hero { padding: 64px 0 30px; display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 40px; align-items: end; }
.kicker { margin: 0 0 14px; color: var(--accent); font-size: 0.78rem; font-weight: 760; letter-spacing: 0.13em; text-transform: uppercase; }
h1 { margin: 0; font-size: clamp(2.3rem, 6vw, 4.1rem); line-height: 1.04; letter-spacing: -0.045em; }
.lede { max-width: 640px; margin: 20px 0 0; color: var(--muted); font-size: 1.1rem; }
.hero-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 26px; }
.hero-actions .btn { min-height: 44px; padding-inline: 18px; font-size: 0.97rem; }
.stat-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin: 0; padding: 0; list-style: none; }
.stat-grid li { padding: 18px 20px; border: 1px solid var(--line); border-radius: 16px; background: var(--surface); }
.stat-grid b { display: block; font-size: 2.1rem; line-height: 1; letter-spacing: -0.04em; }
.stat-grid span { display: block; margin-top: 6px; color: var(--muted); font-size: 0.88rem; font-weight: 600; }
.stat-grid li.stat-accent { background: var(--accent); border-color: var(--accent); color: var(--on-accent); }
.stat-grid li.stat-accent span { color: var(--on-accent); opacity: 0.85; }
.venues { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 22px; padding: 0; list-style: none; }
.venues li { padding: 3px 11px; border: 1px solid var(--line); border-radius: 999px; color: var(--muted); font-size: 0.82rem; font-weight: 650; background: var(--surface); }

/* sections */
.section { padding-top: 56px; scroll-margin-top: 70px; }
.section-head { display: flex; align-items: end; justify-content: space-between; gap: 20px; margin-bottom: 20px; }
.section-head h2 { margin: 0; font-size: clamp(1.6rem, 3.6vw, 2.25rem); letter-spacing: -0.03em; line-height: 1.15; }
.section-head p { max-width: 640px; margin: 8px 0 0; color: var(--muted); }
.card { border: 1px solid var(--line); border-radius: 16px; background: var(--surface); box-shadow: var(--shadow); }

/* charts */
.chart-grid { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 16px; }
.chart-card { padding: 8px; overflow: hidden; display: flex; align-items: center; }
.wide { grid-column: 1 / -1; }
.chart-card svg { display: block; width: 100%; height: auto; }
.chart-card svg > rect:first-of-type { fill: transparent; }
.chart .mark { cursor: pointer; outline: none; }
.chart .mark:hover rect, .chart .mark:hover path, .chart .mark:focus-visible rect, .chart .mark:focus-visible path { filter: brightness(1.12) saturate(1.1); }
.chart .mark:focus-visible { outline: 2px solid var(--accent); }
.chart-note { margin: 10px 4px 0; color: var(--muted); font-size: 0.84rem; }
.tooltip { position: fixed; z-index: 30; max-width: 280px; padding: 8px 11px; border-radius: 9px; pointer-events: none;
  background: var(--ink); color: var(--bg); font-size: 0.84rem; line-height: 1.4; box-shadow: 0 6px 20px rgba(0,0,0,.18); }
.top-cited { margin: 0; padding: 6px 18px 10px; list-style: none; counter-reset: rank; columns: 2; column-gap: 36px; }
.top-cited li { break-inside: avoid; display: grid; grid-template-columns: 28px minmax(0, 1fr) auto; gap: 10px; align-items: baseline; padding: 11px 0; border-bottom: 1px solid var(--line); counter-increment: rank; }
.top-cited li:last-child { border-bottom: 0; }
.top-cited li::before { content: counter(rank); color: var(--muted); font-weight: 700; font-size: 0.9rem; }
.top-cited a { color: var(--ink); font-weight: 650; text-decoration-color: var(--line); }
.top-cited a:hover { color: var(--accent); }
.top-cited small { display: block; color: var(--muted); font-size: 0.8rem; }
.top-cited .cites { font-weight: 750; font-variant-numeric: tabular-nums; }
.card-title { margin: 0; padding: 18px 18px 0; font-size: 1.05rem; }
.card-sub { margin: 4px 0 0; padding: 0 18px; color: var(--muted); font-size: 0.84rem; }

/* topic cards */
.topic-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; }
.topic-card { display: block; padding: 18px; color: var(--ink); text-decoration: none; transition: border-color .15s, transform .15s; }
.topic-card:hover { border-color: var(--accent); transform: translateY(-2px); }
.topic-card b { display: block; font-size: 1.02rem; letter-spacing: -0.01em; }
.topic-card .count { display: flex; align-items: baseline; gap: 6px; margin-top: 10px; color: var(--muted); font-size: 0.84rem; }
.topic-card .count strong { color: var(--accent); font-size: 1.5rem; letter-spacing: -0.03em; }
.spark { display: flex; align-items: flex-end; gap: 3px; height: 28px; margin-top: 10px; }
.spark i { flex: 1; border-radius: 2px 2px 0 0; background: var(--ramp-3); min-height: 2px; }

/* browser */
.controls { padding: 22px; }
.control-top { display: grid; grid-template-columns: minmax(0, 1fr) 220px; gap: 16px; }
.control-label { display: block; margin-bottom: 7px; font-size: 0.83rem; font-weight: 700; }
.search-input, .sort-select { width: 100%; min-height: 46px; border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; background: var(--bg); color: var(--ink); }
.search-input::placeholder { color: var(--muted); opacity: 0.85; }
.filter-groups { display: grid; gap: 16px; margin-top: 20px; padding-top: 18px; border-top: 1px solid var(--line); }
fieldset { min-width: 0; margin: 0; padding: 0; border: 0; }
legend { margin-bottom: 8px; padding: 0; color: var(--muted); font-size: 0.78rem; font-weight: 750; text-transform: uppercase; letter-spacing: 0.06em; }
.chips { display: flex; flex-wrap: wrap; gap: 7px; }
.chips.collapsed .chip.extra { display: none; }
.chip { min-height: 34px; padding: 5px 12px; border: 1px solid var(--line); border-radius: 999px; background: transparent; color: var(--muted); font-size: 0.86rem; }
.chip:hover { border-color: var(--accent); color: var(--accent); }
.chip[aria-pressed="true"] { border-color: var(--accent); background: var(--accent); color: var(--on-accent); font-weight: 650; }
.chip.toggle { border-style: dashed; }
.filter-footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 18px; }
.essential-control { display: inline-flex; align-items: center; gap: 9px; min-height: 40px; font-size: 0.9rem; font-weight: 650; cursor: pointer; }
.essential-control input { width: 18px; height: 18px; margin: 0; accent-color: var(--accent); }
.results-bar { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin: 26px 0 14px; }
.result-count { margin: 0; font-weight: 700; }
.draft-note { margin: 0; color: var(--muted); font-size: 0.82rem; }
.paper-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.paper-card { min-width: 0; padding: 22px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); display: flex; flex-direction: column; }
.paper-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; margin-bottom: 12px; color: var(--muted); font-size: 0.79rem; }
.topic-label { color: var(--accent); font-weight: 700; text-decoration: none; }
.badge { padding: 2px 8px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); font-weight: 750; }
.paper-card h2, .paper-card h3 { margin: 0; font-size: 1.07rem; line-height: 1.4; letter-spacing: -0.012em; overflow-wrap: anywhere; }
.paper-card h2 a, .paper-card h3 a { color: var(--ink); text-decoration-color: var(--line); }
.paper-card h2 a:hover, .paper-card h3 a:hover { color: var(--accent); text-decoration-color: var(--accent); }
.authors { margin: 6px 0 0; color: var(--muted); font-size: 0.82rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.stance { margin: 12px 0 0; }
.why { margin: 12px 0 0; padding-left: 11px; border-left: 3px solid var(--accent); color: var(--muted); font-size: 0.88rem; }
.card-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 14px; margin-top: auto; padding-top: 14px; }
.card-actions > * { margin-top: 0; }
.link-button { min-height: 34px; padding: 0; border: 0; background: none; color: var(--accent); font-size: 0.86rem; font-weight: 700; text-decoration: none; display: inline-flex; align-items: center; }
.link-button:hover { text-decoration: underline; }
.abstract-details { width: 100%; order: 9; }
.abstract-details summary { min-height: 34px; display: inline-flex; align-items: center; color: var(--accent); font-size: 0.86rem; font-weight: 700; }
.abstract { margin: 4px 0 2px; color: var(--muted); font-size: 0.91rem; line-height: 1.65; }
.more-wrap { display: flex; justify-content: center; margin: 26px 0 0; }
.more-button { min-height: 44px; padding: 8px 18px; border: 1px solid var(--accent); border-radius: 9px; background: transparent; color: var(--accent); font-weight: 650; }
.more-button:hover { background: var(--accent-soft); }
.empty-state { margin-top: 20px; padding: 36px 22px; border: 1px dashed var(--line); border-radius: 14px; text-align: center; }
.empty-state h2 { margin: 0 0 8px; font-size: 1.15rem; }
.empty-state p { margin: 0; color: var(--muted); }
.clear-button { min-height: 34px; padding: 5px 12px; border: 1px solid var(--line); border-radius: 8px; background: transparent; color: var(--muted); font-weight: 650; font-size: 0.84rem; }
.clear-button:hover { color: var(--accent); border-color: var(--accent); }

/* debates */
.page-hero { padding: 56px 0 26px; }
.page-hero h1 { font-size: clamp(2rem, 5vw, 3.2rem); }
.debate-list { display: grid; gap: 22px; }
.debate-card { padding: 26px; scroll-margin-top: 80px; }
.debate-card h2 { margin: 0; font-size: 1.32rem; line-height: 1.35; letter-spacing: -0.02em; }
.debate-card h2 a { color: inherit; text-decoration: none; }
.debate-context { margin: 10px 0 20px; color: var(--muted); }
.sides { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; position: relative; }
.sides.two { grid-template-columns: minmax(0, 1fr) 44px minmax(0, 1fr); gap: 0; }
.versus { display: grid; place-items: center; }
.versus span { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 50%; background: var(--ink); color: var(--bg); font-size: 0.78rem; font-weight: 800; letter-spacing: 0.02em; }
.side { min-width: 0; padding: 18px; border-radius: 12px; background: var(--bg); border-top: 4px solid var(--series-1); }
.side.s2 { border-top-color: var(--series-2); }
.side.s3 { border-top-color: var(--series-3); }
.side-label { display: inline-block; margin-bottom: 8px; color: var(--muted); font-size: 0.75rem; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; }
.side .claim { margin: 0 0 12px; font-size: 1rem; font-weight: 650; line-height: 1.45; }
.side h3 { margin: 0; font-size: 0.9rem; line-height: 1.4; overflow-wrap: anywhere; font-weight: 600; }
.side h3 a { color: var(--muted); }
.side .side-meta { margin-top: 4px; color: var(--muted); font-size: 0.78rem; }

/* prose pages */
.prose h2 { margin: 46px 0 10px; font-size: 1.6rem; letter-spacing: -0.025em; }
.prose p, .prose li { color: var(--ink); }
.prose .muted { color: var(--muted); }
.move { margin: 16px 0; padding: 22px; }
.move h3 { margin: 0; font-size: 1.15rem; }
.move .move-n { color: var(--accent); font-weight: 800; margin-right: 6px; }
.move p { margin: 8px 0 12px; }
.move ul, .plain-list { margin: 0; padding-left: 20px; }
.move li, .plain-list li { margin: 6px 0; }
.thesis { margin: 12px 0; padding: 16px 18px; }
.thesis b { display: block; }
.thesis p { margin: 6px 0 0; color: var(--muted); font-size: 0.93rem; }
.venue-table { width: 100%; border-collapse: collapse; font-size: 0.93rem; }
.venue-table th, .venue-table td { padding: 9px 10px; border-bottom: 1px solid var(--line); text-align: left; }
.venue-table td.n { text-align: right; font-variant-numeric: tabular-nums; }
.crumbs { margin: 0 0 14px; color: var(--muted); font-size: 0.88rem; }
.callout { margin-top: 28px; padding: 20px 22px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px; }
.callout p { margin: 0; font-weight: 650; }

.site-footer { margin-top: 72px; padding: 30px 0 38px; border-top: 1px solid var(--line); color: var(--muted); font-size: 0.85rem; }
.footer-inner { display: grid; grid-template-columns: 1.4fr 1fr; gap: 20px 40px; }
.footer-inner p { margin: 0 0 6px; }
.footer-links { display: flex; flex-wrap: wrap; gap: 6px 16px; }
.footer-links a { color: var(--muted); }

@media (max-width: 860px) {
  .hero { grid-template-columns: 1fr; gap: 28px; padding-top: 40px; }
  .chart-grid { grid-template-columns: 1fr; }
  .top-cited { columns: 1; }
}
@media (max-width: 720px) {
  .container, .narrow { width: calc(100% - 32px); }
  .site-header { position: static; }
  .brand-extra { display: none; }
  .header-inner { flex-wrap: wrap; gap: 0 10px; min-height: 0; padding: 10px 0 0; }
  .btn { min-height: 36px; padding: 6px 10px; }
  .chart-card.wide { display: block; overflow-x: auto; }
  .chart-card.wide svg { min-width: 720px; }
  .nav { order: 3; width: 100%; margin: 6px -4px 0; padding-bottom: 6px; }
  .btn-label { display: none; }
  .control-top, .paper-list { grid-template-columns: 1fr; }
  .controls { padding: 16px; }
  .results-bar { align-items: flex-start; flex-direction: column; gap: 3px; }
  .debate-card { padding: 18px; }
  .sides.two { grid-template-columns: 1fr; }
  .versus { padding: 8px 0; }
  .footer-inner { grid-template-columns: 1fr; }
  .stat-grid b { font-size: 1.7rem; }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after { transition: none !important; }
}
"""

GITHUB_ICON = ('<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>')

THEME_JS = r"""(function () {
  var saved = null;
  try { saved = localStorage.getItem("position-papers-theme"); } catch (error) {}
  var dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = saved === "light" || saved === "dark" ? saved : (dark ? "dark" : "light");
}());"""

THEME_BUTTON_JS = r"""(function () {
  var button = document.getElementById("theme-button");
  function sync() {
    var dark = document.documentElement.dataset.theme === "dark";
    button.textContent = dark ? "Light" : "Dark";
    button.setAttribute("aria-label", "Switch to " + (dark ? "light" : "dark") + " theme");
    document.querySelector('meta[name="theme-color"]').content = dark ? "#111713" : "#f6f7f4";
  }
  button.addEventListener("click", function () {
    var theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("position-papers-theme", theme); } catch (error) {}
    sync();
  });
  sync();
}());"""


# ------------------------------------------------------------ page skeleton

STYLE_VERSION = "0"  # set in main() to a hash of CSS, so browsers drop a stale cache


def page(*, title: str, description: str, path: str, body: str, active: str,
         root: str = "", head_extra: str = "", scripts: str = "") -> str:
    url = SITE + path
    nav_items = [("papers", "Papers", f"{root}index.html#browse"),
                 ("trends", "Trends", f"{root}index.html#trends"),
                 ("debates", "Debates", f"{root}debates.html"),
                 ("howto", "How to write one", f"{root}{HOWTO}")]
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{href}"{current if key == active else ""}>{label}</a>'
                  for key, label, href in nav_items)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{url}">
  <meta name="theme-color" content="#f6f7f4">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Awesome Position Papers">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{SITE}og.png">
  <meta property="og:image:width" content="2560">
  <meta property="og:image:height" content="1280">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{SITE}og.png">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%23196149'/%3E%3Ctext x='16' y='22' font-family='Arial' font-weight='700' font-size='16' text-anchor='middle' fill='white'%3EP%3C/text%3E%3C/svg%3E">
  <link rel="stylesheet" href="{root}style.css?v={STYLE_VERSION}">
  <script>{THEME_JS}</script>
{head_extra}</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{root}index.html"><span class="brand-mark" aria-hidden="true">P</span><span class="brand-extra">Awesome </span>Position Papers</a>
      <nav class="nav" aria-label="Sections">{nav}</nav>
      <div class="header-actions">
        <a class="btn" href="{REPO_URL}" aria-label="Star on GitHub">{GITHUB_ICON}<span class="btn-label">Star on GitHub</span></a>
        <button class="btn" id="theme-button" type="button">Dark</button>
      </div>
    </div>
  </header>
{body}
  <footer class="site-footer">
    <div class="container footer-inner">
      <div>
        <p><strong>Awesome Position Papers</strong>: a curated, data-backed list of AI/ML position papers.</p>
        <p>Data and text: CC BY 4.0. Papers remain their authors’ work. Stances and topics are abstract-level drafts; <a href="{REPO_URL}/blob/main/CONTRIBUTING.md">corrections welcome</a>.</p>
      </div>
      <div class="footer-links">__FOOTER_LINKS__</div>
    </div>
  </footer>
  <script>{THEME_BUTTON_JS}</script>
{scripts}</body>
</html>
"""


def footer_links(topics: list[str], root: str) -> str:
    links = [f'<a href="{root}topics/{slug(t)}.html">{esc(t)}</a>' for t in topics]
    links += [f'<a href="{root}debates.html">Debates</a>', f'<a href="{root}{HOWTO}">How to write a position paper</a>',
              f'<a href="{REPO_URL}">GitHub</a>', f'<a href="{CSV_URL}">Data (CSV)</a>']
    return "".join(links)


# --------------------------------------------------------------- fragments

def paper_card_html(p: dict, root: str, heading: str = "h3") -> str:
    meta = [f'<a class="topic-label" href="{root}topics/{slug(p["topic"])}.html">{esc(p["topic"])}</a>',
            f'<span>{esc(p["venue"])} · {p["year"]}</span>']
    if p.get("citations"):
        meta.append(f'<span>{p["citations"]:,} citation{"s" if p["citations"] != 1 else ""}</span>')
    if p.get("essential"):
        meta.append('<span class="badge">Essential</span>')
    title = (f'<a href="{esc(p["url"])}">{esc(p["title"])}</a>' if p.get("url") else esc(p["title"]))
    why = f'<p class="why">Why read it: {esc(p["why"])}</p>' if p.get("why") else ""
    arxiv = (f'<a class="link-button" href="https://arxiv.org/abs/{esc(p["arxiv"])}">arXiv</a>'
             if p.get("arxiv") else "")
    return (f'<article class="paper-card"><div class="paper-meta">{"".join(meta)}</div>'
            f'<{heading}>{title}</{heading}><p class="authors">{esc(p["authors"])}</p>'
            f'<p class="stance">{esc(p["stance"])}</p>{why}'
            f'<div class="card-actions">{arxiv}<details class="abstract-details"><summary>Abstract</summary>'
            f'<p class="abstract">{esc(p["abstract"])}</p></details></div></article>')


def debate_html(debate: dict) -> str:
    sides = debate["papers"]
    parts = []
    for i, paper in enumerate(sides):
        if len(sides) == 2 and i == 1:
            parts.append('<div class="versus" aria-hidden="true"><span>VS</span></div>')
        side, _, rest = paper["side"].partition(":")
        claim, detail = (side.strip(), rest.strip()) if rest else ("", paper["side"])
        detail = detail[:1].upper() + detail[1:]
        label = f"Side {chr(65 + i)}" + (f" · {esc(claim)}" if claim else "")
        title = (f'<a href="{esc(paper["url"])}">{esc(short_title(paper["title"]))}</a>'
                 if paper.get("url") else esc(short_title(paper["title"])))
        parts.append(f'<section class="side s{i + 1}"><span class="side-label">{label}</span>'
                     f'<p class="claim">{esc(detail)}</p><h3>{title}</h3>'
                     f'<p class="side-meta">{esc(paper["venue"])} · {paper["year"]}</p></section>')
    cls = "sides two" if len(sides) == 2 else "sides"
    return (f'<article class="debate-card card" id="{esc(debate["id"])}">'
            f'<h2><a href="#{esc(debate["id"])}">{esc(debate["question"])}</a></h2>'
            f'<p class="debate-context">{esc(debate["context"])}</p><div class="{cls}">{"".join(parts)}</div></article>')


# ------------------------------------------------------------------- pages

INDEX_JS = r"""
(function () {
  "use strict";
  var PAGE_SIZE = 40;
  var papers = [], filtered = [], visible = PAGE_SIZE;
  var state = { topic: "all", venue: "all", year: "all", query: "", essential: false, sort: "newest" };
  var byId = function (id) { return document.getElementById(id); };
  var TOPIC_PAGES = __TOPIC_PAGES__;

  function element(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  /* ---------- tooltips + chart clicks ---------- */
  var tip = byId("tooltip");
  function showTip(event, mark) {
    tip.textContent = mark.dataset.tip; tip.hidden = false;
    var r = mark.getBoundingClientRect();
    var x = event && event.clientX ? event.clientX : r.left + r.width / 2;
    var y = event && event.clientY ? event.clientY : r.top;
    var w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, x - w / 2)) + "px";
    tip.style.top = Math.max(8, y - h - 14) + "px";
  }
  document.querySelectorAll(".chart .mark").forEach(function (mark) {
    mark.setAttribute("role", "button");
    mark.setAttribute("aria-label", mark.dataset.tip + ". Show these papers.");
    mark.addEventListener("mousemove", function (e) { showTip(e, mark); });
    mark.addEventListener("mouseleave", function () { tip.hidden = true; });
    mark.addEventListener("focus", function () { showTip(null, mark); });
    mark.addEventListener("blur", function () { tip.hidden = true; });
    function activate() {
      tip.hidden = true;
      setFilters({ topic: mark.dataset.topic || "all", year: mark.dataset.year || "all", venue: "all" });
      byId("browse").scrollIntoView();
    }
    mark.addEventListener("click", activate);
    mark.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); activate(); } });
  });

  /* ---------- filters ---------- */
  function buildFilter(group, label, values, allLabel, limit) {
    var fieldset = element("fieldset");
    fieldset.dataset.group = group;
    fieldset.appendChild(element("legend", "", label));
    var chips = element("div", "chips");
    ["all"].concat(values).forEach(function (value, index) {
      var button = element("button", "chip" + (limit && index > limit ? " extra" : ""), value === "all" ? allLabel : value);
      button.type = "button";
      button.dataset.value = value;
      button.addEventListener("click", function () { var u = {}; u[group] = value; setFilters(u); });
      chips.appendChild(button);
    });
    if (limit && values.length > limit) {
      chips.classList.add("collapsed");
      var more = element("button", "chip toggle", "+" + (values.length - limit) + " more");
      more.type = "button";
      more.addEventListener("click", function () {
        var collapsed = chips.classList.toggle("collapsed");
        more.textContent = collapsed ? "+" + (values.length - limit) + " more" : "Fewer";
      });
      chips.appendChild(more);
    }
    fieldset.appendChild(chips);
    byId("filter-groups").appendChild(fieldset);
  }
  function countBy(key) {
    var c = {}; papers.forEach(function (p) { c[p[key]] = (c[p[key]] || 0) + 1; }); return c;
  }
  function buildFilters() {
    var topicCount = countBy("topic"), venueCount = countBy("venue");
    var topics = Object.keys(topicCount).sort(function (a, b) { return topicCount[b] - topicCount[a]; });
    var venues = Object.keys(venueCount).sort(function (a, b) { return venueCount[b] - venueCount[a] || a.localeCompare(b); });
    var years = Object.keys(countBy("year")).sort().reverse();
    byId("filter-groups").replaceChildren();
    buildFilter("topic", "Topic", topics, "All topics");
    buildFilter("venue", "Venue", venues, "All venues", 8);
    buildFilter("year", "Year", years, "All years");
  }
  function syncChips() {
    byId("filter-groups").querySelectorAll("fieldset").forEach(function (fs) {
      var group = fs.dataset.group;
      fs.querySelectorAll(".chip[data-value]").forEach(function (chip) {
        var on = chip.dataset.value === String(state[group]);
        chip.setAttribute("aria-pressed", String(on));
        if (on && chip.classList.contains("extra")) { fs.querySelector(".chips").classList.remove("collapsed"); }
      });
    });
    byId("search").value = state.query;
    byId("essential-only").checked = state.essential;
    byId("sort").value = state.sort;
  }
  function setFilters(update) {
    Object.keys(update).forEach(function (k) { state[k] = update[k]; });
    syncChips(); applyFilters(); writeUrl();
  }
  function writeUrl() {
    var params = new URLSearchParams();
    ["topic", "venue", "year"].forEach(function (k) { if (state[k] !== "all") { params.set(k, state[k]); } });
    if (state.query) { params.set("q", state.query); }
    if (state.essential) { params.set("essential", "1"); }
    if (state.sort !== "newest") { params.set("sort", state.sort); }
    var qs = params.toString();
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
  }
  function readUrl() {
    var params = new URLSearchParams(location.search);
    ["topic", "venue", "year"].forEach(function (k) { if (params.get(k)) { state[k] = params.get(k); } });
    state.query = (params.get("q") || "").toLowerCase();
    state.essential = params.get("essential") === "1";
    if (params.get("sort")) { state.sort = params.get("sort"); }
  }

  /* ---------- BibTeX ---------- */
  function bibtex(p) {
    var first = (p.authors.split(",")[0] || "anon").trim().split(/\s+/).pop().toLowerCase().replace(/[^a-z]/g, "") || "anon";
    var word = (p.title.replace(/^Position( Paper)?\s*:\s*/i, "").match(/[A-Za-z]{4,}/) || ["paper"])[0].toLowerCase();
    var key = first + p.year + word;
    var authors = p.authors.split(/,\s*/).filter(Boolean).join(" and ");
    var conf = /^(ICML|NeurIPS|ICLR|ACL|EMNLP|NAACL|EACL|AAAI|IJCAI|FAccT|AIES|COLM|CVPR|ICCV|ECCV)/.test(p.venue);
    var lines = [];
    if (p.arxiv && (p.venue === "arXiv-only" || p.venue === "Preprint")) {
      lines = ["@misc{" + key, "  title = {" + p.title + "}", "  author = {" + authors + "}", "  year = {" + p.year + "}",
               "  eprint = {" + p.arxiv + "}", "  archivePrefix = {arXiv}", "  url = {" + p.url + "}"];
    } else if (conf) {
      lines = ["@inproceedings{" + key, "  title = {" + p.title + "}", "  author = {" + authors + "}",
               "  booktitle = {" + p.venue + " " + p.year + "}", "  year = {" + p.year + "}", "  url = {" + p.url + "}"];
    } else {
      lines = ["@article{" + key, "  title = {" + p.title + "}", "  author = {" + authors + "}",
               "  journal = {" + p.venue + "}", "  year = {" + p.year + "}", "  url = {" + p.url + "}"];
    }
    return lines.join(",\n") + "\n}";
  }
  function copyBibtex(button, paper) {
    var text = bibtex(paper);
    var done = function () { button.textContent = "Copied ✓"; setTimeout(function () { button.textContent = "Copy BibTeX"; }, 1600); };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, function () { window.prompt("BibTeX", text); });
    } else { window.prompt("BibTeX", text); }
  }

  /* ---------- cards ---------- */
  function paperCard(paper) {
    var card = element("article", "paper-card");
    var meta = element("div", "paper-meta");
    var topic = element("a", "topic-label", paper.topic);
    topic.href = TOPIC_PAGES[paper.topic] || "#";
    meta.appendChild(topic);
    meta.appendChild(element("span", "", paper.venue + " · " + paper.year));
    if (paper.citations) { meta.appendChild(element("span", "", paper.citations.toLocaleString() + (paper.citations === 1 ? " citation" : " citations"))); }
    if (paper.essential) { meta.appendChild(element("span", "badge", "Essential")); }
    card.appendChild(meta);
    var h = element("h2");
    if (paper.url) { var a = element("a", "", paper.title); a.href = paper.url; h.appendChild(a); } else { h.textContent = paper.title; }
    card.appendChild(h);
    if (paper.authors) { var au = element("p", "authors", paper.authors); au.title = paper.authors; card.appendChild(au); }
    card.appendChild(element("p", "stance", paper.stance));
    if (paper.why) { card.appendChild(element("p", "why", "Why read it: " + paper.why)); }
    var actions = element("div", "card-actions");
    var bib = element("button", "link-button", "Copy BibTeX");
    bib.type = "button";
    bib.addEventListener("click", function () { copyBibtex(bib, paper); });
    actions.appendChild(bib);
    if (paper.arxiv) { var ax = element("a", "link-button", "arXiv"); ax.href = "https://arxiv.org/abs/" + paper.arxiv; actions.appendChild(ax); }
    var details = element("details", "abstract-details");
    details.appendChild(element("summary", "", "Abstract"));
    details.appendChild(element("p", "abstract", paper.abstract));
    actions.appendChild(details);
    card.appendChild(actions);
    return card;
  }
  function renderPapers() {
    var fragment = document.createDocumentFragment();
    filtered.slice(0, visible).forEach(function (paper) { fragment.appendChild(paperCard(paper)); });
    byId("paper-list").replaceChildren(fragment);
    var count = filtered.length;
    byId("result-count").textContent = count + (count === 1 ? " paper" : " papers") + (count > visible ? " · showing " + visible : "");
    byId("empty-state").hidden = count !== 0;
    var remaining = Math.max(0, count - visible);
    byId("more-button").hidden = remaining === 0;
    byId("more-button").textContent = remaining ? "Show more (" + remaining + " remaining)" : "Show more";
    byId("clear-button").hidden = !(state.topic !== "all" || state.venue !== "all" || state.year !== "all" || state.query || state.essential);
  }
  function applyFilters() {
    var terms = state.query.split(/\s+/).filter(Boolean);
    filtered = papers.filter(function (p) {
      return (state.topic === "all" || p.topic === state.topic) && (state.venue === "all" || p.venue === state.venue) &&
        (state.year === "all" || String(p.year) === String(state.year)) && (!state.essential || p.essential) &&
        terms.every(function (t) { return p.searchText.includes(t); });
    });
    filtered.sort(function (a, b) {
      if (state.sort === "oldest") { return a.year - b.year || a.title.localeCompare(b.title); }
      if (state.sort === "citations") { return (b.citations === null ? -1 : b.citations) - (a.citations === null ? -1 : a.citations) || b.year - a.year; }
      return b.year - a.year || (b.essential - a.essential) || a.title.localeCompare(b.title);
    });
    visible = PAGE_SIZE;
    renderPapers();
  }

  var typing;
  byId("search").addEventListener("input", function (e) {
    clearTimeout(typing);
    var value = e.target.value.trim().toLowerCase();
    typing = setTimeout(function () { setFilters({ query: value }); }, 120);
  });
  byId("essential-only").addEventListener("change", function (e) { setFilters({ essential: e.target.checked }); });
  byId("sort").addEventListener("change", function (e) { setFilters({ sort: e.target.value }); });
  byId("more-button").addEventListener("click", function () { visible += PAGE_SIZE; renderPapers(); });
  byId("clear-button").addEventListener("click", function () {
    setFilters({ topic: "all", venue: "all", year: "all", query: "", essential: false });
    byId("search").focus();
  });
  document.querySelectorAll("[data-essential-link]").forEach(function (link) {
    link.addEventListener("click", function () { setFilters({ topic: "all", venue: "all", year: "all", query: "", essential: true }); });
  });

  fetch("papers.json")
    .then(function (r) { if (!r.ok) { throw new Error("HTTP " + r.status); } return r.json(); })
    .then(function (data) {
      papers = data.papers;
      papers.forEach(function (p) { p.searchText = [p.title, p.stance, p.authors, p.topic, p.venue, p.year].join(" ").toLowerCase(); });
      readUrl(); buildFilters(); syncChips(); applyFilters();
    })
    .catch(function (error) {
      byId("result-count").textContent = "Paper data could not be loaded.";
      byId("empty-state").hidden = false;
      console.error(error);
    })
    .finally(function () { byId("paper-list").setAttribute("aria-busy", "false"); });
}());
"""


def index_page(payload: dict, rows: list[dict], stats: dict, topics: list[str]) -> str:
    papers = payload["papers"]
    n = len(papers)
    essentials = sum(p["essential"] for p in papers)
    growth = viz.growth_data(rows)
    critical = viz.critical_data(rows)
    heat = viz.topic_year_data(rows)
    css = viz.THEMES["css"]
    last_year, k, total = critical[-1]
    venues = [v for v, _ in sorted(stats["per_venue"].items(), key=lambda kv: -kv[1])
              if v not in ("arXiv-only", "unspecified")][:9]

    cited = sorted((p for p in papers if p["citations"]), key=lambda p: -p["citations"])[:10]
    cited_html = "".join(
        f'<li><span><a href="{esc(p["url"])}">{esc(short_title(p["title"]))}</a>'
        f'<small>{esc(p["venue"])} · {p["year"]}</small></span><span class="cites">{p["citations"]:,}</span></li>'
        for p in cited)

    years = heat["years"]
    topic_cards = []
    for topic in topics:
        counts = [heat["cells"][(topic, y)] for y in years]
        top = max(counts) or 1
        spark = "".join(f'<i style="height:{max(100 * c / top, 6):.0f}%"></i>' for c in counts)
        topic_cards.append(
            f'<a class="topic-card card" href="topics/{slug(topic)}.html"><b>{esc(topic)}</b>'
            f'<span class="count"><strong>{sum(counts)}</strong> papers · {counts[-1]} in {years[-1]}</span>'
            f'<span class="spark" aria-hidden="true">{spark}</span></a>')

    jsonld = {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": "Awesome Position Papers",
        "alternateName": "A data-backed map of AI/ML position papers",
        "description": (f"A curated dataset of {n} AI and machine learning position papers "
                        f"({stats['years']['min']}–{stats['years']['max']}) from the ICML and NeurIPS position "
                        "paper tracks, arXiv, ACL, FAccT, AIES and landmark lab reports, with topics, one-line "
                        "stances, essential reads, debates and OpenAlex citation counts."),
        "url": SITE, "sameAs": REPO_URL,
        "keywords": ["position paper", "AI", "machine learning", "LLM", "AI safety", "AI alignment",
                     "AI governance", "AI agents", "evaluation", "ICML", "NeurIPS", "awesome list"],
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "isAccessibleForFree": True,
        "creator": {"@type": "Person", "name": AUTHOR},
        "temporalCoverage": f"{stats['years']['min']}/{stats['years']['max']}",
        "dateModified": payload["generated_at"],
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": CSV_URL},
            {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "papers.json"},
        ],
    }
    head_extra = ('  <script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False) + "</script>\n")
    citation_note = (f" Citations: OpenAlex, {payload['citation_fetched_at']}."
                     if payload.get("citation_fetched_at") else "")
    venue_list = "".join(f"<li>{esc(v)}</li>" for v in venues) + "<li>arXiv</li>"

    body = f"""
  <main id="main">
    <div class="container">
      <section class="hero" aria-labelledby="page-title">
        <div>
          <p class="kicker">Awesome list · AI / ML position papers</p>
          <h1 id="page-title">Position papers, mapped.</h1>
          <p class="lede">{n} papers that argue what AI should believe, measure, build, or regulate: the ICML and NeurIPS position tracks, arXiv, ACL, FAccT, AIES and landmark lab reports. Search them, see where the field is heading, or start with the essentials.</p>
          <div class="hero-actions">
            <a class="btn btn-primary" href="#browse">Browse all {n} papers</a>
            <a class="btn" href="#browse" data-essential-link>Start with {essentials} essentials</a>
            <a class="btn" href="{HOWTO}">How to write one</a>
          </div>
          <ul class="venues" aria-label="Sources">{venue_list}</ul>
        </div>
        <ul class="stat-grid" aria-label="Collection summary">
          <li><b>{n}</b><span>papers, {stats['years']['min']}–{stats['years']['max']}</span></li>
          <li><b>{stats['topics']}</b><span>topics</span></li>
          <li><b>{len(payload['debates'])}</b><span><a href="debates.html">debates</a>, side by side</span></li>
          <li class="stat-accent"><b>{round(100 * k / total)}%</b><span>of {last_year} titles push back</span></li>
        </ul>
      </section>

      <section class="section" id="trends" aria-labelledby="trends-heading">
        <div class="section-head"><div>
          <h2 id="trends-heading">Where the field is heading</h2>
          <p>Hover for numbers; click a bar or a cell to list those papers.</p>
        </div></div>
        <div class="chart-grid">
          <div class="card chart-card">{viz.growth_svg(growth, css, interactive=True)}</div>
          <div class="card chart-card">{viz.critical_svg(critical, css, width=560, interactive=True)}</div>
          <div class="card chart-card wide">{viz.heatmap_svg(heat, css, width=1080, interactive=True)}</div>
          <div class="card wide">
            <h3 class="card-title">Most cited</h3>
            <p class="card-sub">OpenAlex citation counts{', ' + payload['citation_fetched_at'] if payload.get('citation_fetched_at') else ''}.</p>
            <ol class="top-cited">{cited_html}</ol>
          </div>
        </div>
      </section>

      <section class="section" id="topics" aria-labelledby="topics-heading">
        <div class="section-head"><div>
          <h2 id="topics-heading">Browse by topic</h2>
          <p>Each topic has its own page with every paper and its one-line stance.</p>
        </div></div>
        <div class="topic-grid">{"".join(topic_cards)}</div>
      </section>

      <section class="section" id="browse" aria-labelledby="papers-heading">
        <div class="section-head"><div>
          <h2 id="papers-heading">All papers</h2>
          <p>Search titles, stances and authors; filter by topic, venue and year; copy BibTeX.</p>
        </div></div>
        <div class="controls card" aria-label="Search and filter papers">
          <div class="control-top">
            <div>
              <label class="control-label" for="search">Search</label>
              <input class="search-input" id="search" type="search" placeholder="Title, stance, author, or topic" autocomplete="off">
            </div>
            <div>
              <label class="control-label" for="sort">Sort by</label>
              <select class="sort-select" id="sort">
                <option value="newest">Year: newest first</option>
                <option value="oldest">Year: oldest first</option>
                <option value="citations">Citations: most first</option>
              </select>
            </div>
          </div>
          <div class="filter-groups" id="filter-groups"></div>
          <div class="filter-footer">
            <label class="essential-control" for="essential-only"><input id="essential-only" type="checkbox"> Essential reads only</label>
            <button class="clear-button" id="clear-button" type="button" hidden>Clear filters</button>
          </div>
        </div>
        <div class="results-bar">
          <p class="result-count" id="result-count" role="status" aria-live="polite">Loading papers…</p>
          <p class="draft-note">Stances and topics are abstract-level drafts.{citation_note}</p>
        </div>
        <div class="paper-list" id="paper-list" aria-busy="true"></div>
        <div class="empty-state" id="empty-state" hidden><h2>No papers match</h2><p>Try a broader search or clear the filters.</p></div>
        <div class="more-wrap"><button class="more-button" id="more-button" type="button" hidden>Show more</button></div>
        <noscript><p class="empty-state">The search needs JavaScript. Every paper is also listed on the <a href="#topics">topic pages</a>.</p></noscript>
      </section>
    </div>
    <div class="tooltip" id="tooltip" role="tooltip" hidden></div>
  </main>
"""
    topic_pages = json.dumps({t: f"topics/{slug(t)}.html" for t in topics})
    scripts = "  <script>" + INDEX_JS.replace("__TOPIC_PAGES__", topic_pages) + "</script>\n"
    return page(
        title=f"Awesome Position Papers: {n} AI/ML position papers (ICML, NeurIPS, arXiv)",
        description=(f"A curated, searchable list of {n} AI and machine learning position papers from the ICML "
                     "and NeurIPS position tracks, arXiv and more: LLMs, AI safety and alignment, agents, "
                     "evaluation, governance. With trends, debates and essential reads."),
        path="", body=body, active="papers", head_extra=head_extra, scripts=scripts)


def topic_page(topic: str, papers: list[dict], all_topics: list[str]) -> str:
    items = sorted((p for p in papers if p["topic"] == topic),
                   key=lambda p: (not p["essential"], -(p["citations"] or 0), -p["year"], p["title"]))
    n = len(items)
    essentials = sum(p["essential"] for p in items)
    years = Counter(p["year"] for p in items)
    span = f"{min(years)}–{max(years)}"
    cards = "".join(paper_card_html(p, "../") for p in items)
    body = f"""
  <main id="main" class="container">
    <section class="page-hero">
      <p class="crumbs"><a href="../index.html#topics">All topics</a> / {esc(topic)}</p>
      <p class="kicker">Position papers · {esc(topic)}</p>
      <h1>{esc(topic)}: {n} AI/ML position papers</h1>
      <p class="lede">Every position paper in the collection on {esc(topic.lower())}, {span}: essential reads first, then by citations. Each card gives the paper's one-line stance.</p>
      <div class="hero-actions">
        <a class="btn btn-primary" href="../index.html?topic={esc(topic)}#browse">Search and filter these {n} papers</a>
        {"<span class='badge'>" + str(essentials) + " essential reads</span>" if essentials else ""}
      </div>
    </section>
    <div class="paper-list">{cards}</div>
  </main>
"""
    others = ", ".join(t for t in all_topics if t != topic)
    return page(
        title=f"{topic} position papers ({n}) · Awesome Position Papers",
        description=(f"{n} AI/ML position papers on {topic.lower()} ({span}) from ICML and NeurIPS position "
                     f"tracks, arXiv and more, each with a one-line stance. Related topics: {others}."),
        path=f"topics/{slug(topic)}.html", body=body, active="", root="../")


def debates_page(payload: dict) -> str:
    debates = payload["debates"]
    cards = "".join(debate_html(d) for d in debates)
    toc = "".join(f'<li><a href="#{esc(d["id"])}">{esc(d["question"])}</a></li>' for d in debates)
    body = f"""
  <main id="main" class="container">
    <section class="page-hero">
      <p class="kicker">Hot debates in AI research</p>
      <h1>{len(debates)} questions, different answers.</h1>
      <p class="lede">Concrete questions where position papers disagree, side by side. Each side summarizes an abstract-level claim; the papers are not necessarily direct replies to one another.</p>
      <details class="card" style="margin-top:22px;padding:14px 18px"><summary><strong>All {len(debates)} questions</strong></summary><ol class="plain-list">{toc}</ol></details>
    </section>
    <div class="debate-list">{cards}</div>
  </main>
"""
    questions = "; ".join(d["question"] for d in debates[:3])
    return page(
        title=f"{len(debates)} hot debates in AI research, side by side · Awesome Position Papers",
        description=f"Position papers that give different answers to the same question: {questions} …",
        path="debates.html", body=body, active="debates")


def howto_page(rows_by_id: dict, payload: dict, synthesis: dict, essentials: dict, stats: dict) -> str:
    by_id = {p["id"]: p for p in payload["papers"]}

    def link(pid: str) -> str:
        p = by_id[pid]
        return (f'<a href="{esc(p["url"])}">{esc(short_title(p["title"]))}</a> '
                f'<span class="muted">({esc(p["venue"])} {p["year"]})</span>')

    moves = "".join(
        f'<div class="move card"><h3><span class="move-n">{i}.</span>{esc(m["name"])}</h3><p>{esc(m["how"])}</p>'
        f'<ul>{"".join("<li>" + link(pid) + "</li>" for pid in as_list(m["ids"]))}</ul></div>'
        for i, m in enumerate(synthesis["moves"], 1))
    starter_ids = as_list(synthesis["starter"]["ids"])
    starter = "".join(
        f'<li>{link(pid)}<br><span class="muted">{esc(by_id[pid].get("why") or by_id[pid]["stance"])}</span></li>'
        for pid in starter_ids)
    theses = "".join(
        f'<div class="thesis card"><b>{esc(t["claim"])}</b><p>{esc(t["body"])}</p></div>'
        for t in synthesis["theses"])
    tracks = stats.get("per_track_year", {}).get("Position Paper Track", {})
    venue_year = stats["per_venue_year"]
    rows = []
    for venue in ("ICML", "NeurIPS"):
        years = venue_year.get(venue, {})
        rows.append(f"<tr><td>{venue} position paper track</td><td>{', '.join(sorted(years))}</td>"
                    f"<td class='n'>{sum(years.values())}</td></tr>")
    for venue, count in sorted(stats["per_venue"].items(), key=lambda kv: -kv[1]):
        if venue in ("ICML", "NeurIPS", "unspecified") or count < 5:
            continue
        rows.append(f"<tr><td>{esc(venue)}</td><td>{', '.join(sorted(venue_year.get(venue, {})))}</td>"
                    f"<td class='n'>{count}</td></tr>")
    del tracks
    n = len(payload["papers"])
    body = f"""
  <main id="main" class="narrow prose">
    <section class="page-hero">
      <p class="kicker">Writing guide</p>
      <h1>How to write a strong ML position paper</h1>
      <p class="lede">Lessons from {n} AI/ML position papers. Most are agenda roadmaps ("field Y should adopt X"), and the title already gives away the claim. The ones worth reading in full usually make one of four argumentative moves.</p>
    </section>

    <h2>Four moves that make a position paper worth reading</h2>
    {moves}

    <h2>Read these ten first</h2>
    <p class="muted">{esc(synthesis['starter']['intro'])}</p>
    <ol class="plain-list">{starter}</ol>

    <h2>What the field already argues</h2>
    <p class="muted">Before you write, check whether your claim is one of these. Each is a cross-cutting thesis of the 2024–2026 position tracks; a new paper should extend, split or contest one rather than restate it.</p>
    {theses}

    <h2>Where position papers are published</h2>
    <p class="muted">Counts in this collection. ICML has run a dedicated position paper track since 2024 and NeurIPS since 2025; elsewhere position papers go through the main track, a journal, or arXiv.</p>
    <div class="card" style="padding:6px 16px"><table class="venue-table"><thead><tr><th>Venue</th><th>Years</th><th style="text-align:right">Papers</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>

    <div class="callout card"><p>See how {n} position papers argue, by topic.</p><a class="btn btn-primary" href="index.html#topics">Browse by topic</a></div>
  </main>
"""
    return page(
        title="How to write a strong ML position paper (ICML / NeurIPS) · Awesome Position Papers",
        description=(f"How to write a machine learning position paper for the ICML or NeurIPS position track: "
                     f"four argument moves with examples, ten exemplars and the field's main theses, "
                     f"drawn from {n} AI/ML position papers."),
        path=HOWTO, body=body, active="howto")


# ------------------------------------------------------------------ payload

def build_payload(rows: list[dict], essentials: dict, debates: dict, generated_at: str) -> dict:
    public = [row for row in rows if row.get("excluded", "").lower() != "true"]
    by_id = {row["id"]: row for row in public}
    essential_notes = {item["id"]: item["why"] for item in essentials["papers"]}
    if len(essential_notes) != len(essentials["papers"]):
        raise ValueError("Essential read ids must be unique")

    debate_ids = [debate["id"] for debate in debates["debates"]]
    if len(debate_ids) != len(set(debate_ids)):
        raise ValueError("Debate ids must be unique")
    curated_ids = set(essential_notes)
    curated_ids.update(paper["id"] for debate in debates["debates"] for paper in debate["papers"])
    missing = sorted(curated_ids - set(by_id))
    if missing:
        raise ValueError(f"Curated site ids missing from public CSV: {', '.join(missing)}")

    papers = []
    for row in public:
        citations = int(row["citations"]) if row.get("citations", "").strip() else None
        paper = {
            "id": row["id"], "title": row["title"], "authors": row["authors"],
            "year": int(row["year"]), "venue": row["venue"], "topic": row["topic"],
            "url": row["url"], "stance": row["stance_summary"], "abstract": row["abstract"],
            "citations": citations, "essential": row["id"] in essential_notes,
            "arxiv": row.get("arxiv_id", "") or None,
        }
        if paper["essential"]:
            paper["why"] = essential_notes[row["id"]]
        papers.append(paper)

    mapped_debates = []
    for debate in debates["debates"]:
        mapped = {key: debate[key] for key in ("id", "question", "context")}
        mapped["papers"] = []
        for item in debate["papers"]:
            row = by_id[item["id"]]
            mapped["papers"].append({
                "id": row["id"], "title": row["title"], "year": int(row["year"]),
                "venue": row["venue"], "url": row["url"], "side": item["side"],
            })
        mapped_debates.append(mapped)

    return {"generated_at": generated_at, "papers": papers, "debates": mapped_debates}


def sitemap(paths: list[str], lastmod: str) -> str:
    urls = "".join(f"  <url><loc>{SITE}{p}</loc><lastmod>{lastmod}</lastmod></url>\n" for p in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")


def main() -> None:
    global STYLE_VERSION
    STYLE_VERSION = hashlib.sha1(CSS.encode()).hexdigest()[:8]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=os.path.join(C.DATA, "papers.csv"))
    parser.add_argument("--stats", default=os.path.join(C.DATA, "stats.json"))
    parser.add_argument("--out", default=os.path.join(C.REPO, "docs"))
    args = parser.parse_args()

    with open(args.stats, encoding="utf-8") as handle:
        stats = json.load(handle)
    essentials = load_yaml(os.path.join(C.DATA, "curated", "essentials.yaml"))
    debates = load_yaml(os.path.join(C.DATA, "curated", "debates.yaml"))
    synthesis = load_yaml(os.path.join(C.DATA, "curated", "synthesis.yaml"))
    rows = C.read_csv(args.csv)
    payload = build_payload(rows, essentials, debates, stats["generated_at"])
    citation_path = os.path.join(C.DATA, "citations.json")
    if os.path.exists(citation_path):
        with open(citation_path, encoding="utf-8") as handle:
            snapshot = json.load(handle)
        payload["citation_source"] = snapshot["source"]
        payload["citation_fetched_at"] = snapshot["fetched_at"]

    public = [r for r in rows if r.get("excluded", "").lower() != "true"]
    rows_by_id = {r["id"]: r for r in public}
    topics = [t for t, _ in Counter(p["topic"] for p in payload["papers"]).most_common()]

    out = args.out
    os.makedirs(os.path.join(out, "topics"), exist_ok=True)
    pages: dict[str, str] = {
        "index.html": index_page(payload, public, stats, topics),
        "debates.html": debates_page(payload),
        HOWTO: howto_page(rows_by_id, payload, synthesis, essentials, stats),
    }
    for topic in topics:
        pages[f"topics/{slug(topic)}.html"] = topic_page(topic, payload["papers"], topics)

    links = footer_links(topics, "")
    for path, content in pages.items():
        root = "../" if "/" in path else ""
        content = content.replace("__FOOTER_LINKS__", footer_links(topics, root) if root else links)
        with open(os.path.join(out, path), "w", encoding="utf-8") as handle:
            handle.write(content)
    with open(os.path.join(out, "style.css"), "w", encoding="utf-8") as handle:
        handle.write(CSS.lstrip())
    with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8") as handle:
        handle.write(sitemap(["" if p == "index.html" else p for p in pages], stats["generated_at"]))
    json_path = os.path.join(out, "papers.json")
    with open(json_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")

    essential_count = sum(p["essential"] for p in payload["papers"])
    citation_count = sum(p["citations"] is not None for p in payload["papers"])
    print(f"  wrote {len(payload['papers'])} papers, {essential_count} essentials, "
          f"{len(payload['debates'])} debates, {len(pages)} pages -> {os.path.relpath(out, C.REPO)}/")
    print(f"  citations on {citation_count} papers; papers.json: {os.path.getsize(json_path):,} bytes")


if __name__ == "__main__":
    main()
