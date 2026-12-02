"""Render the README banner / social card (assets/banner.png, docs/og.png).

The card is an HTML page screenshotted by headless Chrome at 1280x640 (the
size GitHub's social preview and Open Graph cards expect), 2x for sharpness.
Needs Google Chrome; without it the script writes the HTML and exits cleanly.

    python3 scripts/build_banner.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as C  # noqa: E402
import viz  # noqa: E402

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    shutil.which("google-chrome") or "", shutil.which("chromium") or "",
    shutil.which("chromium-browser") or "",
]

PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
* { box-sizing: border-box; margin: 0; }
html, body { width: 1280px; height: 640px; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
  background: #f6f7f4; color: #19231f; -webkit-font-smoothing: antialiased;
  display: grid; grid-template-columns: 1fr 470px; }
.left { padding: 64px 0 56px 72px; display: flex; flex-direction: column; }
.kicker { color: #196149; font-size: 17px; font-weight: 750; letter-spacing: .16em; text-transform: uppercase; }
h1 { margin-top: 18px; font-size: 76px; line-height: .98; letter-spacing: -.045em; font-weight: 800; }
.lede { margin-top: 24px; max-width: 610px; color: #3e4b44; font-size: 25px; line-height: 1.38; }
.venues { margin-top: 30px; display: flex; flex-wrap: wrap; gap: 10px; max-width: 640px; }
.venues span { padding: 7px 15px; border: 1.5px solid #cfdcd4; border-radius: 999px; color: #196149; font-size: 17px; font-weight: 650; background: #fff; }
.stats { margin-top: auto; display: flex; gap: 38px; }
.stat b { display: block; font-size: 40px; letter-spacing: -.03em; line-height: 1; }
.stat span { display: block; margin-top: 8px; color: #59665f; font-size: 16px; font-weight: 600; }
.right { margin: 28px 28px 28px 0; border-radius: 28px; background: #196149; color: #fff;
  padding: 44px 40px 34px; display: flex; flex-direction: column; }
.right h2 { font-size: 19px; font-weight: 650; opacity: .82; }
.bars { margin-top: 22px; flex: 1; display: flex; align-items: flex-end; gap: 14px; }
.bar { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; }
.bar i { display: block; width: 100%; border-radius: 6px 6px 0 0; background: #8dd3b3; }
.bar b { font-size: 17px; margin-bottom: 7px; }
.bar span { margin-top: 9px; font-size: 14px; opacity: .75; }
.turn { margin-top: 26px; padding-top: 22px; border-top: 1px solid rgba(255,255,255,.22);
  display: flex; align-items: baseline; gap: 14px; }
.turn b { font-size: 46px; letter-spacing: -.03em; color: #ffd27a; }
.turn span { font-size: 17px; line-height: 1.35; opacity: .9; }
</style></head><body>
<div class="left">
  <div class="kicker">Awesome list · AI / ML · __YEARS__</div>
  <h1>Awesome<br>Position Papers</h1>
  <p class="lede">The papers that argue what AI should believe, measure, build, or regulate — curated, mapped and searchable.</p>
  <div class="venues">__VENUES__</div>
  <div class="stats">
    <div class="stat"><b>__PAPERS__</b><span>papers</span></div>
    <div class="stat"><b>__ESSENTIALS__</b><span>essential reads</span></div>
    <div class="stat"><b>__DEBATES__</b><span>debates</span></div>
    <div class="stat"><b>__TOPICS__</b><span>topics</span></div>
  </div>
</div>
<div class="right">
  <h2>Position papers per year · ICML, NeurIPS, arXiv & more</h2>
  <div class="bars">__BARS__</div>
  <div class="turn"><b>__TURN__%</b><span>of __TURN_YEAR__ titles push back:<br>stop, not, beyond, rethink…</span></div>
</div>
</body></html>"""


def build_page() -> str:
    rows = [r for r in C.read_csv(os.path.join(C.DATA, "papers.csv"))
            if r.get("excluded", "").lower() != "true"]
    with open(os.path.join(C.DATA, "stats.json"), encoding="utf-8") as handle:
        stats = json.load(handle)
    from build_readme import load_yaml  # noqa: E402  (shares the YAML loader)
    essentials = load_yaml(os.path.join(C.DATA, "curated", "essentials.yaml"))
    debates = load_yaml(os.path.join(C.DATA, "curated", "debates.yaml"))

    growth = viz.growth_data(rows)
    totals = {y: sum(c.values()) for y, c in growth["counts"].items()}
    top = max(totals.values())
    bars = "".join(
        f'<div class="bar"><b>{n}</b><i style="height:{max(100 * n / top, 1.2):.1f}%"></i><span>{y}</span></div>'
        for y, n in totals.items())
    year, k, n = viz.critical_data(rows)[-1]
    venues = [v for v, _ in sorted(stats["per_venue"].items(), key=lambda kv: -kv[1])
              if v not in ("arXiv-only", "unspecified") and "Findings" not in v][:6] + ["arXiv"]
    replacements = {
        "__VENUES__": "".join(f"<span>{v}</span>" for v in venues),
        "__YEARS__": f"{stats['years']['min']}–{stats['years']['max']}",
        "__PAPERS__": str(stats["papers"]), "__TOPICS__": str(stats["topics"]),
        "__ESSENTIALS__": str(len(essentials["papers"])),
        "__DEBATES__": str(len(debates["debates"])),
        "__BARS__": bars, "__TURN__": str(round(100 * k / n)), "__TURN_YEAR__": str(year),
    }
    page = PAGE
    for marker, value in replacements.items():
        page = page.replace(marker, value)
    return page


def main() -> None:
    page = build_page()
    chrome = next((c for c in CHROME_CANDIDATES if c and os.path.exists(c)), None)
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "banner.html")
        with open(src, "w", encoding="utf-8") as handle:
            handle.write(page)
        if not chrome:
            print("  banner: Chrome not found; skipped (charts and site are unaffected)")
            return
        out = os.path.join(tmp, "banner.png")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=2", "--window-size=1280,640",
                        f"--screenshot={out}", f"file://{src}"],
                       check=True, capture_output=True, timeout=60)
        for dest in (os.path.join(C.ASSETS, "banner.png"), os.path.join(C.REPO, "docs", "og.png")):
            shutil.copyfile(out, dest)
    print(f"  wrote assets/banner.png, docs/og.png ({os.path.getsize(dest) // 1024} KB, 2560x1280)")


if __name__ == "__main__":
    main()
