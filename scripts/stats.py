"""Compute data/stats.json and the README charts (SVG, light + dark) from data/papers.csv."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys

import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as C  # noqa: E402
import viz  # noqa: E402

def write_svg_charts(rows: list[dict]) -> list[str]:
    """README charts: one light and one dark SVG per chart (see scripts/viz.py)."""
    builders = {
        "growth": lambda t: viz.growth_svg(viz.growth_data(rows), t),
        "critical": lambda t: viz.critical_svg(viz.critical_data(rows), t),
        "topics": lambda t: viz.heatmap_svg(viz.topic_year_data(rows), t),
    }
    written = []
    for name, build in builders.items():
        for mode in ("light", "dark"):
            rel = f"assets/{name}{'' if mode == 'light' else '-dark'}.svg"
            with open(os.path.join(C.REPO, rel), "w", encoding="utf-8") as handle:
                handle.write(build(viz.THEMES[mode]) + "\n")
            written.append(rel)
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", default=os.path.join(C.DATA, "papers.csv"))
    args = ap.parse_args()

    df = pd.read_csv(args.csv, keep_default_na=False)
    if "excluded" in df:
        df = df[df["excluded"].astype(str).str.lower() != "true"].copy()
    df["year"] = pd.to_numeric(df["year"], errors="coerce")

    os.makedirs(C.ASSETS, exist_ok=True)
    rows = df.dropna(subset=["year"]).to_dict("records")
    charts = write_svg_charts(rows)

    def counts(col: str) -> dict:
        vc = df[col].fillna("").astype(str).replace("", "unspecified").value_counts()
        return {str(k): int(v) for k, v in vc.items()}

    topic_year: dict[str, dict[str, int]] = {}
    for (topic, year), n in df.dropna(subset=["year"]).groupby(["topic", "year"]).size().items():
        topic_year.setdefault(str(topic), {})[str(int(year))] = int(n)

    # Which venue/year combinations the data actually contains: the README
    # builds its coverage sentence from this, so it cannot claim a track that
    # produced no rows (or miss one that did).
    venue_year: dict[str, dict[str, int]] = {}
    for (venue, year), n in df.dropna(subset=["year"]).groupby(["venue", "year"]).size().items():
        venue_year.setdefault(str(venue), {})[str(int(year))] = int(n)

    track_year: dict[str, dict[str, int]] = {}
    for (track, year), n in df.dropna(subset=["year"]).groupby(["track", "year"]).size().items():
        if str(track):
            track_year.setdefault(str(track), {})[str(int(year))] = int(n)

    stats = {
        "generated_at": dt.date.today().isoformat(),
        "papers": int(len(df)),
        "topics": int(df["topic"].nunique()),
        "years": {"min": int(df["year"].min()), "max": int(df["year"].max())},
        "per_topic": counts("topic"),
        "per_venue": counts("venue"),
        "per_year": {str(int(k)): int(v) for k, v in df["year"].value_counts().sort_index().items()},
        "per_source": counts("source"),
        "per_topic_year": topic_year,
        "per_venue_year": venue_year,
        "per_track_year": track_year,
        "with_arxiv_id": int((df["arxiv_id"].astype(str).str.len() > 0).sum()),
        "per_group_year": {str(y): v for y, v in viz.growth_data(rows)["counts"].items()},
        "critical_titles": [{"year": y, "push_back": k, "titles": n}
                            for y, k, n in viz.critical_data(rows)],
        "charts": charts,
    }
    C.write_json(stats, os.path.join(C.DATA, "stats.json"))
    print(f"stats: {stats['papers']} papers, {stats['topics']} topics, "
          f"years {stats['years']['min']}-{stats['years']['max']}, "
          f"{stats['with_arxiv_id']} with arXiv id")
    print("  wrote data/stats.json + " + ", ".join(stats["charts"]))


if __name__ == "__main__":
    main()
