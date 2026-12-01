"""Append hand-verified additions to data/papers.csv.

Two curated files widen coverage beyond the scraped position tracks:

  data/curated/additions_orgs.jsonl    influential lab / institute position and
                                       agenda papers that never went through a
                                       position track (arXiv reports, Science, ...)
  data/curated/additions_venues.jsonl  self-described position papers from other
                                       peer-reviewed venues (ACL family, FAccT,
                                       AIES, TMLR, ...)

Runs after build_dataset.py. Rows already present (same normalised title or
arXiv id) are skipped, so the scraped track row always wins. Citation counts are
taken from data/citations.json when fetch_citations.py has seen the row.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as C  # noqa: E402

SOURCES = [
    ("additions_orgs.jsonl", "curated_org"),
    ("additions_venues.jsonl", "curated_venue"),
]
TOPICS = {
    "Evaluation & benchmarks", "Agents & autonomy", "Safety & alignment",
    "Governance & policy", "AI for science", "Research & open science",
    "Data & compute", "Models, reasoning & theory", "People & society",
    "Multimodal & generative media",
}
REQUIRED = ("title", "authors", "year", "venue", "url", "topic", "stance_summary")


def load(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            rec = json.loads(line)
            missing = [k for k in REQUIRED if not str(rec.get(k, "")).strip()]
            if missing:
                raise ValueError(f"{os.path.basename(path)}:{n} missing {missing}")
            if rec["topic"] not in TOPICS:
                raise ValueError(f"{os.path.basename(path)}:{n} unknown topic {rec['topic']!r}")
            out.append(rec)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", default=os.path.join(C.DATA, "papers.csv"))
    args = ap.parse_args()

    rows = C.read_csv(args.csv)
    rows = [r for r in rows if not r.get("source", "").startswith("curated_")]  # idempotent
    fields = list(rows[0].keys())
    for extra in ("org", "influence"):
        if extra not in fields:
            fields.append(extra)
    titles = {C.norm_title(r["title"]) for r in rows}
    arxiv = {r["arxiv_id"] for r in rows if r.get("arxiv_id")}

    citations = {}
    cit_path = os.path.join(C.DATA, "citations.json")
    if os.path.exists(cit_path):
        with open(cit_path, encoding="utf-8") as fh:
            citations = json.load(fh).get("papers", {})

    added = skipped = 0
    for name, source in SOURCES:
        for rec in load(os.path.join(C.DATA, "curated", name)):
            aid = (rec.get("arxiv_id") or "").strip()
            key = C.norm_title(rec["title"])
            if key in titles or (aid and aid in arxiv):
                skipped += 1
                continue
            titles.add(key)
            if aid:
                arxiv.add(aid)
            pid = C.make_id(rec["title"], aid)
            row = {f: "" for f in fields}
            row.update({
                "id": pid, "title": rec["title"].strip(), "authors": rec["authors"].strip(),
                "year": int(rec["year"]), "venue": rec["venue"].strip(), "track": "",
                "arxiv_id": aid, "url": rec["url"].strip(),
                "abstract": (rec.get("abstract") or "").strip(),
                "topic": rec["topic"], "stance_summary": rec["stance_summary"].strip(),
                "citations": citations.get(pid, {}).get("citations", ""),
                "source": source, "excluded": "false",
                "org": (rec.get("org") or "").strip(),
                "influence": (rec.get("influence") or "").strip(),
            })
            rows.append(row)
            added += 1

    for r in rows:
        for f in fields:
            r.setdefault(f, "")
    rows.sort(key=lambda r: (-int(r["year"]), r["venue"], r["title"].lower()))
    C.write_csv(rows, args.csv)
    print(f"  merged additions: {added} added, {skipped} already present -> "
          f"{os.path.relpath(args.csv, C.REPO)} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
