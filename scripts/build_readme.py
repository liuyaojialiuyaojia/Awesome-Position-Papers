"""Generate concise English and Chinese reading guides from the curated data."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as C  # noqa: E402
import tag_topics  # noqa: E402

SITE = "https://liuyaojialiuyaojia.github.io/Awesome-Position-Papers/"
REPO_URL = "https://github.com/liuyaojialiuyaojia/Awesome-Position-Papers"
LICENSE_BADGE = ("![license: CC BY 4.0](https://img.shields.io/badge/license-"
                 "CC%20BY%204.0-lightgrey)")
# Live badge: shows the real last commit instead of a date baked in at build time.
UPDATED_BADGE = (f"[![last update](https://img.shields.io/github/last-commit/"
                 f"liuyaojialiuyaojia/Awesome-Position-Papers?label=last%20update&color=green)]"
                 f"({REPO_URL}/commits/main)")
ADD_PAPER = f"{REPO_URL}/issues/new?template=add-paper.yml"

ZH_EMOJI = {
    "Evaluation & benchmarks": "📏", "Agents & autonomy": "🤖",
    "Safety & alignment": "🛟", "Governance & policy": "⚖️",
    "AI for science": "🔬", "Research & open science": "📚",
    "Data & compute": "🗂️", "Models, reasoning & theory": "🧠",
    "People & society": "🙋", "Multimodal & generative media": "🎨",
}


def load_yaml(path: str) -> dict:
    """Parse the nested mappings and lists used by the curated YAML files."""
    tokens = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip() and not line.lstrip().startswith("#"):
                tokens.append((len(line) - len(line.lstrip(" ")), line.strip()))

    def scalar(text: str):
        if text.startswith('"') and text.endswith('"'):
            return json.loads(text)
        if text.startswith("'") and text.endswith("'"):
            return text[1:-1].replace("''", "'")
        return text

    def mapping(i: int, indent: int) -> tuple[dict, int]:
        node = {}
        while i < len(tokens) and tokens[i][0] == indent and not tokens[i][1].startswith("- "):
            key, _, rest = tokens[i][1].partition(":")
            i += 1
            if rest.strip():
                node[key.strip()] = scalar(rest.strip())
            elif i < len(tokens) and tokens[i][0] > indent:
                node[key.strip()], i = block(i, tokens[i][0])
            else:
                node[key.strip()] = None
        return node, i

    def block(i: int, indent: int):
        if not tokens[i][1].startswith("- "):
            return mapping(i, indent)
        items = []
        while i < len(tokens) and tokens[i][0] == indent and tokens[i][1].startswith("- "):
            rest = tokens[i][1][2:].strip()
            i += 1
            if ":" not in rest:
                items.append(scalar(rest))
                continue
            key, _, value = rest.partition(":")
            item = {key.strip(): scalar(value.strip()) if value.strip() else None}
            if i < len(tokens) and tokens[i][0] > indent:
                extra, i = mapping(i, tokens[i][0])
                item.update(extra)
            items.append(item)
        return items, i

    value, _ = block(0, tokens[0][0])
    return value


def md_text(text: str) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return (text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
            .replace("`", "\\`").replace("<", "&lt;"))


def paper_url(row: dict) -> str:
    return row.get("url") or (f"https://arxiv.org/abs/{row['arxiv_id']}"
                              if row.get("arxiv_id") else "")


def paper_link(row: dict) -> str:
    title = md_text(row["title"])
    url = paper_url(row)
    return f"[{title}]({url})" if url else title


def year_span(stats: dict, venue: str) -> str:
    years = sorted(int(y) for y in stats["per_venue_year"].get(venue, {}))
    if not years:
        return ""
    if len(years) == years[-1] - years[0] + 1:
        return str(years[0]) if len(years) == 1 else f"{years[0]}–{years[-1]}"
    return ", ".join(map(str, years))


CRITICAL_TITLE = re.compile(
    r"\b(stop|not|n't|cannot|can't|beyond|myth|misleading|before|isn.t|no longer|"
    r"is not enough|bullshit|overlook|fail|rethink|reconsider|pitfall|illusion|harm)\b", re.I)


def as_list(value) -> list:
    if isinstance(value, list):
        return value
    return json.loads(value) if value else []


def short_link(row: dict, limit: int = 64) -> str:
    title = re.sub(r"^Position(?: Paper)?\s*:\s*", "", row["title"].strip())
    if len(title) > limit:
        title = title[:limit].rsplit(" ", 1)[0] + "…"
    url = paper_url(row)
    return f"[{md_text(title)}]({url})" if url else md_text(title)


def critical_trend(rows: list[dict]) -> dict[int, tuple[int, int]]:
    out: dict[int, list[int]] = {}
    for row in rows:
        if row.get("source", "").startswith("curated_"):
            continue  # keep the trend on the track/arXiv corpus it was measured on
        year = int(row["year"])
        hit = bool(CRITICAL_TITLE.search(row["title"]))
        out.setdefault(year, [0, 0])
        out[year][0] += hit
        out[year][1] += 1
    return {y: (h, n) for y, (h, n) in sorted(out.items()) if n >= 20}


def trend_sentence(rows: list[dict], chinese: bool = False) -> str:
    trend = critical_trend(rows)
    parts = [f"{y}: {round(100 * h / n)}%" for y, (h, n) in trend.items()]
    if chinese:
        return ("立场论文越来越「唱反调」：标题里带 stop / not / beyond / before / rethink 等反驳词的比例，"
                f"{' → '.join(parts)}。议程从「X 应该成为 Y 的基础模型」转向「先证明你的主张」。")
    return ("Position papers are turning critical: the share of titles that push back "
            f"(stop / not / beyond / before / rethink …) went {' → '.join(parts)}. "
            "The agenda is shifting from \"X should become a foundation model for Y\" to \"prove your claim first\".")


def thesis_block(rows_by_id: dict, synthesis: dict, chinese: bool = False) -> str:
    lines = []
    for n, t in enumerate(synthesis["theses"], 1):
        claim = t["claim_zh"] if chinese else t["claim"]
        body = t["body_zh"] if chinese else t["body"]
        refs = " · ".join(short_link(rows_by_id[i], 58) for i in as_list(t["ids"]))
        label = "代表论文" if chinese else "Read"
        lines += [f"{n}. **{claim}** {body}", f"   <br><sub>{label}: {refs}</sub>", ""]
    return "\n".join(lines).strip()


def moves_table(rows_by_id: dict, synthesis: dict, chinese: bool = False) -> str:
    head = ("| 论证招式 | 怎么做 | 例子 |\n|---|---|---|" if chinese
            else "| Move | What it does | Examples |\n|---|---|---|")
    lines = [head]
    for m in synthesis["moves"]:
        refs = "<br>".join(short_link(rows_by_id[i], 44) for i in as_list(m["ids"]))
        name = m["name_zh"] if chinese else m["name"]
        how = m["how_zh"] if chinese else m["how"]
        lines.append(f"| **{name}** | {md_text(how)} | {refs} |")
    return "\n".join(lines)


def starter_list(rows_by_id: dict, synthesis: dict, essentials: dict) -> str:
    why = {p["id"]: p["why"] for p in essentials["papers"]}
    lines = []
    for n, pid in enumerate(as_list(synthesis["starter"]["ids"]), 1):
        row = rows_by_id[pid]
        note = why.get(pid) or row.get("stance_summary", "")
        lines.append(f"{n}. {paper_link(row)} <sub>({row['venue']} {row['year']})</sub> — {md_text(note)}")
    return "\n".join(lines)


def load_org_notes() -> dict[str, dict]:
    path = os.path.join(C.DATA, "curated", "additions_orgs.jsonl")
    if not os.path.exists(path):
        return {}
    notes = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rec = json.loads(line)
                notes[C.norm_title(rec["title"])] = rec
    return notes


def landmark_list(rows: list[dict]) -> tuple[str, int, int]:
    notes = load_org_notes()
    orgs = [r for r in rows if r.get("source") == "curated_org"]
    marks = [r for r in orgs if r.get("influence") == "landmark"]
    marks.sort(key=lambda r: int(r["year"]))
    lines = []
    for row in marks:
        rec = notes.get(C.norm_title(row["title"]), {})
        note = rec.get("why") or row.get("stance_summary", "")
        org = row.get("org") or rec.get("org", "")
        lines.append(f"- {paper_link(row)} <sub>({md_text(org)}, {row['year']})</sub> — {md_text(note)}")
    return "\n".join(lines), len(marks), len(orgs)


def venue_counts(rows: list[dict]) -> str:
    counts: dict[str, int] = {}
    for row in rows:
        if row.get("source") == "curated_venue":
            venue = row["venue"].replace(" Findings", "")
            if venue in {"ACL", "EMNLP", "NAACL", "EACL", "CL", "TACL", "COLM"}:
                venue = "ACL Anthology"
            counts[venue] = counts.get(venue, 0) + 1
    return ", ".join(f"{v} {n}" for v, n in sorted(counts.items(), key=lambda kv: -kv[1]))


def picture(name: str, alt: str) -> str:
    """A light/dark chart pair from assets/ (written by stats.py)."""
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img src="assets/{name}.svg" alt="{html.escape(alt)}" width="100%"></picture>')


BANNER = ('<p align="center"><a href="{site}"><img src="assets/banner.png" '
          'alt="{alt}" width="100%"></a></p>')


def slug(text: str) -> str:
    """Topic slug shared by lists/<slug>.md and the site's topics/<slug>.html."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("&", " ")).strip("-")


def cited(row: dict) -> int:
    try:
        return int(float(row.get("citations") or 0))
    except ValueError:
        return 0


def venue_label(row: dict) -> str:
    venue = row.get("venue") or ""
    if venue in ("", "arXiv-only", "unspecified"):
        venue = "arXiv"
    track = " position track" if row.get("track") == "Position Paper Track" else ""
    return f"{venue} {row['year']}{track}"


def paper_entry(row: dict, essential_ids: set) -> str:
    """One full-list entry: linked title, one-line stance, then venue/citation metadata."""
    meta = [venue_label(row)]
    if row.get("org"):
        meta.append(md_text(row["org"]))
    if cited(row):
        meta.append(f"{cited(row):,} citations")
    url = paper_url(row)
    if row.get("arxiv_id") and "arxiv.org" not in url:
        meta.append(f"[arXiv](https://arxiv.org/abs/{row['arxiv_id']})")
    star = "⭐ " if row["id"] in essential_ids else ""
    stance = md_text(row.get("stance_summary", ""))
    return (f"- {star}{paper_link(row)}"
            + (f"<br>{stance}" if stance else "")
            + f"<br><sub>{' · '.join(meta)}</sub>")


def topic_order(row: dict, essential_ids: set) -> tuple:
    return (-int(row["year"]), row["id"] not in essential_ids, -cited(row), row["title"].lower())


def write_topic_lists(rows: list[dict], tax: dict, essentials: dict) -> list[dict]:
    """Write lists/<topic>.md (every public paper, newest first) and lists/README.md.

    Returns one summary per topic for the README tables."""
    essential_ids = {p["id"] for p in essentials["papers"]}
    with open(os.path.join(C.DATA, "citations.json"), encoding="utf-8") as fh:
        cited_at = json.load(fh).get("fetched_at", "")
    out_dir = os.path.join(C.REPO, "lists")
    os.makedirs(out_dir, exist_ok=True)
    marker = ("<!-- Generated by scripts/build_readme.py from data/papers.csv; "
              "edit the data and rerun, do not hand-edit. -->\n\n")
    summaries = []
    for spec in tax["topics"].values():
        label = spec["label"]
        papers = sorted((r for r in rows if r["topic"] == label),
                        key=lambda r: topic_order(r, essential_ids))
        if not papers:
            continue
        name = slug(label)
        years: dict[str, list[dict]] = {}
        for row in papers:
            years.setdefault(str(row["year"]), []).append(row)
        jump = " · ".join(f"[{y}](#{y}-{len(ps)})" for y, ps in years.items())
        parts = [
            f"# {label}: {len(papers)} position papers", "",
            f"[← All topics](README.md) · [Main guide](../README.md) · "
            f"[Search and filter on the website]({SITE}topics/{name}.html)", "",
            md_text(spec.get("description", "")), "",
            f"Newest first. Within a year, ⭐ essential reads come first, then the most cited "
            f"(OpenAlex, {cited_at}). The line under each title is the paper's position in one "
            f"sentence, drafted from its abstract; "
            f"[report a wrong stance or topic]({REPO_URL}/issues/new?template=fix-entry.yml).", "",
            f"**Jump to:** {jump}", "",
        ]
        for year, group in years.items():
            parts += [f"## {year} ({len(group)})", ""]
            parts += [paper_entry(r, essential_ids) for r in group]
            parts.append("")
        with open(os.path.join(out_dir, f"{name}.md"), "w", encoding="utf-8") as fh:
            fh.write(marker + "\n".join(parts).rstrip() + "\n")
        top = max(papers, key=cited)
        summaries.append({
            "label": label, "label_zh": spec.get("label_zh", label), "file": f"lists/{name}.md",
            "count": len(papers), "new": sum(str(r["year"]) == max(years) for r in papers),
            "newest_year": max(years), "top": top if cited(top) else None,
        })
    index = [
        "# All position papers, by topic", "",
        f"[Main guide](../README.md) · [Search all {len(rows)} on the website]({SITE})", "",
        f"Every public paper in `data/papers.csv`, one page per topic. "
        f"Each entry gives the title, the paper's position in one sentence, venue, year and "
        f"OpenAlex citations ({cited_at}). ⭐ marks the 40 essential reads.", "",
        topic_table(summaries, prefix=""),
    ]
    with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(marker + "\n".join(index).rstrip() + "\n")
    return summaries


def topic_table(summaries: list[dict], prefix: str = "lists/", chinese: bool = False) -> str:
    head = ("| 主题 | 论文数 | 被引最多 |\n|---|---:|---|" if chinese
            else "| Topic | Papers | Most cited |\n|---|---:|---|")
    lines = [head]
    for s in summaries:
        label = s["label_zh"] if chinese else s["label"]
        link = s["file"].removeprefix("lists/")
        top = (f"{short_link(s['top'], 52)} ({cited(s['top']):,})" if s["top"] else "—")
        lines.append(f"| [{md_text(label)}]({prefix}{link}) | {s['count']} | {top} |")
    return "\n".join(lines)


def news_list(news: dict, chinese: bool = False, limit: int = 4) -> str:
    key = "text_zh" if chinese else "text"
    return "\n".join(f"- **{item['date']}** {md_text(item[key])}"
                     for item in news["news"][:limit])


def essential_sections(rows_by_id: dict, essentials: dict, tax: dict,
                       chinese: bool = False) -> str:
    grouped = {}
    for item in essentials["papers"]:
        row = rows_by_id[item["id"]]
        grouped.setdefault(row["topic"], []).append((row, item["why"]))

    labels = {spec["label"]: spec.get("label_zh", spec["label"])
              for spec in tax["topics"].values()}
    lines = []
    for spec in tax["topics"].values():
        topic = spec["label"]
        if topic not in grouped:
            continue
        heading = labels[topic] if chinese else topic
        prefix = f"{ZH_EMOJI.get(topic, '🔹')} " if chinese else ""
        lines.extend(["<details>",
                      f"<summary><strong>{prefix}{html.escape(heading)}</strong> "
                      f"({len(grouped[topic])})</summary>", ""])
        for row, why in grouped[topic]:
            lines.append(f"- {paper_link(row)} — {md_text(why)}")
        lines.extend(["", "</details>", ""])
    return "\n".join(lines).strip()


def debate_cards(rows_by_id: dict, debates: dict) -> str:
    cards = []
    for debate in debates["debates"]:
        cards.extend([
            "<details>",
            f"<summary>⚖️ <strong>{html.escape(debate['question'])}</strong></summary>",
            "",
        ])
        for paper in debate["papers"]:
            row = rows_by_id[paper["id"]]
            cards.append(f"- {paper_link(row)} — {md_text(paper['side'])}")
        cards.extend(["", "</details>", ""])
    return "\n".join(cards).strip()


def bibtex(papers: int) -> str:
    return f"""```bibtex
@misc{{awesome_position_papers,
  title        = {{Awesome Position Papers: A Data-Backed Map of AI/ML Position Papers}},
  author       = {{Zhichao Liu}},
  year         = {{2026}},
  howpublished = {{\\url{{https://github.com/liuyaojialiuyaojia/Awesome-Position-Papers}}}},
  note         = {{{papers} papers, CC BY 4.0}}
}}
```"""


def coverage_line(rows: list[dict], stats: dict, chinese: bool = False) -> str:
    venues = venue_counts(rows)
    orgs = sum(r.get("source") == "curated_org" for r in rows)
    if chinese:
        line = (f"来源：**ICML {year_span(stats, 'ICML')}**、**NeurIPS {year_span(stats, 'NeurIPS')}** 立场论文赛道；"
                "标题以 `Position:` 开头的 arXiv 论文")
        if venues:
            line += f"；其他会议/期刊中自称 position paper 的论文（{venues}）"
        if orgs:
            line += f"；{orgs} 篇未走会议赛道、但被反复引用的实验室/研究机构立场报告"
        return line + "。"
    line = (f"Sources: **ICML {year_span(stats, 'ICML')}** and **NeurIPS {year_span(stats, 'NeurIPS')}** "
            "position tracks; arXiv titles beginning `Position:`")
    if venues:
        line += f"; self-described position papers from other venues ({venues})"
    if orgs:
        line += f"; {orgs} widely cited lab and institute position reports that never went through a track"
    return line + "."


def build_en(rows: list[dict], rows_by_id: dict, stats: dict, tax: dict,
             essentials: dict, debates: dict, synthesis: dict,
             topics: list[dict], news: dict) -> str:
    essential_count = len(essentials["papers"])
    debate_count = len(debates["debates"])
    landmarks, n_marks, n_orgs = landmark_list(rows)
    landmark_section = ""
    if n_marks:
        landmark_section = f"""## Landmark reports outside the tracks

{n_marks} lab and institute papers that set the terms of a debate without a position-track stamp. {n_orgs - n_marks} more are in the [searchable list]({SITE}).

{landmarks}

"""
    return f"""# Awesome Position Papers

**English** · [中文](README_zh.md)

{BANNER.format(site=SITE, alt=f"Awesome Position Papers: {stats['papers']} AI/ML position papers, {stats['years']['min']}–{stats['years']['max']}")}

A curated, data-backed list of **{stats['papers']} AI/ML position papers**: the ICML and NeurIPS position tracks, arXiv `Position:` papers, ACL / FAccT / AIES and landmark lab reports, on **LLMs, AI safety & alignment, agents, evaluation, governance** and more. These are the papers that argue what the field should believe, measure, build, or regulate; read down to the depth you have time for, or [search them all]({SITE}).

![papers: {stats['papers']}](https://img.shields.io/badge/papers-{stats['papers']}-blue)
{UPDATED_BADGE}
{LICENSE_BADGE}
[![PRs: welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)
[![website](https://img.shields.io/badge/website-search%20all%20papers-196149)]({SITE})

**{stats['papers']} papers · {stats['topics']} topics · {stats['years']['min']}–{stats['years']['max']}**

{coverage_line(rows, stats)}

| Time you have | Read |
|---|---|
| 5 minutes | [The field in eight theses](#the-field-in-eight-theses) |
| 1 hour | [Start here: ten papers](#start-here-ten-papers) |
| Writing one | [How to write a strong position paper](#how-to-write-a-strong-position-paper) |
| A week | [Essential reads](#essential-reads) · [Hot debates](#hot-debates) · [all papers by topic](lists/README.md) |

## News

{news_list(news)}

Missing a paper? [Add it in one form]({ADD_PAPER}) — no git needed. Full history: [CHANGELOG](CHANGELOG.md).

## The field at a glance

{picture("growth", "Stacked bar chart of position papers per year by source; " + ", ".join(f"{y}: {n}" for y, n in stats["per_year"].items()))}

## The field in eight theses

What the 2024–2026 position-track papers collectively argue, compressed. Each thesis links the papers that make it; open them to check the sentence.

{thesis_block(rows_by_id, synthesis)}

> {trend_sentence(rows)}

{picture("critical", "Bar chart of the share of position-paper titles that push back, by year")}

## Start here: ten papers

{md_text(synthesis['starter']['intro'])}

{starter_list(rows_by_id, synthesis, essentials)}

## How to write a strong position paper

Most position papers are agenda roadmaps ("field Y should adopt X"); the title already gives you the claim. The ones worth reading in full usually make one of four moves:

{moves_table(rows_by_id, synthesis)}

{landmark_section}## Essential reads

{essential_count} abstract-level selections, grouped by topic; each note says what the paper supplies beyond its title. Expand a topic.

{essential_sections(rows_by_id, essentials, tax)}

## Hot debates

{debate_count} concrete questions with genuinely different answers. Sides are editorial summaries, not direct replies between authors.

{debate_cards(rows_by_id, debates)}

## Full paper list

All {stats['papers']} papers, one page per topic, newest first, each with its position in one sentence. ⭐ marks the essential reads. For filters, citation sorting and BibTeX, use the [searchable website]({SITE}).

{topic_table(topics)}

{picture("topics", "Heatmap of position papers per topic and year")}

## How it is built

- `collect_*.py` gathers public metadata; `build_dataset.py` deduplicates it and applies curated topics, stances, and exclusions; `merge_additions.py` adds the hand-verified rows in `data/curated/additions_*.jsonl`.
- `fetch_citations.py` records dated OpenAlex counts; `stats.py` computes every number and chart; `build_readme.py` generates both guides from `data/curated/` (theses, starter list and moves live in `synthesis.yaml`).
- Rebuild everything with `bash scripts/update_all.sh`.
- Track-paper stances and topics were drafted from the abstracts by Kimi-K3.1-Pro (via Qoder CLI); the synthesis, lab reports and other-venue additions by Claude Opus 5.5. The essential reads, the debates and their papers' stances were re-checked against the abstracts in a separate Claude Opus 5.5 pass in December 2026, which corrected 10 of 126 items. Everything is abstract-level, not a full-text review: [report a wrong stance or topic]({REPO_URL}/issues/new?template=fix-entry.yml) or see [CONTRIBUTING](CONTRIBUTING.md).

## Citation

Dataset and text: **CC BY 4.0** ([license](LICENSE)). Papers remain their authors’ work.

{bibtex(stats['papers'])}
"""


def build_zh(rows: list[dict], rows_by_id: dict, stats: dict, tax: dict,
             essentials: dict, debates: dict, synthesis: dict,
             topics: list[dict], news: dict) -> str:
    essential_count = len(essentials["papers"])
    debate_count = len(debates["debates"])
    landmarks, n_marks, n_orgs = landmark_list(rows)
    landmark_section = ""
    if n_marks:
        landmark_section = f"""## 🏛️ 赛道之外的里程碑报告

{n_marks} 篇没有走 position 赛道、却定义了某场争论的实验室/机构论文；另有 {n_orgs - n_marks} 篇在[可搜索网站]({SITE})上。

{landmarks}

"""
    return f"""# 🧭 Awesome Position Papers

[English](README.md) · **中文**

{BANNER.format(site=SITE, alt=f"Awesome Position Papers：{stats['papers']} 篇 AI/ML 立场论文")}

AI 论文不只有「怎么做」，还有「该不该」。这里收录 **{stats['papers']} 篇 AI/ML 立场论文（position paper）**：ICML、NeurIPS 立场论文赛道，arXiv 上的 `Position:` 论文，ACL / FAccT / AIES 论文和里程碑式的实验室报告，覆盖**大模型（LLM）、AI 安全与对齐、智能体、评测、治理**等主题。按时间分层：有多少时间，就读到哪一层；也可以[在网站上搜索全部论文]({SITE})。

![papers: {stats['papers']}](https://img.shields.io/badge/papers-{stats['papers']}-blue)
{UPDATED_BADGE}
{LICENSE_BADGE}
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)
[![website](https://img.shields.io/badge/网站-搜索全部论文-196149)]({SITE})

**{stats['papers']} 篇论文 · {stats['topics']} 个主题 · {stats['years']['min']}–{stats['years']['max']} 年**

{coverage_line(rows, stats, chinese=True)}

| 你有多少时间 | 读什么 |
|---|---|
| 5 分钟 | [八条论断看懂整个领域](#-八条论断看懂整个领域) |
| 1 小时 | [从这十篇开始](#-从这十篇开始) |
| 正在写一篇 | [怎么写一篇好的立场论文](#-怎么写一篇好的立场论文) |
| 一周 | [按主题精读](#-按主题精读) · [热门争论](#️-热门争论) · [按主题看全部论文](lists/README.md) |

## 📢 最近更新

{news_list(news, chinese=True)}

漏了哪篇论文？[填一个表单就能提交]({ADD_PAPER})，不用会 git。完整记录见 [CHANGELOG](CHANGELOG.md)。

## 📈 一眼看懂这个领域

{picture("growth", "按来源堆叠的每年立场论文数量柱状图")}

## 🧩 八条论断看懂整个领域

把 2024–2026 年立场论文赛道的共同主张压缩成八句话。每条都链接了提出该主张的论文，可以点开核对。

{thesis_block(rows_by_id, synthesis, chinese=True)}

> {trend_sentence(rows, chinese=True)}

{picture("critical", "每年标题带反驳词的立场论文比例")}

## 🚀 从这十篇开始

{md_text(synthesis['starter']['intro_zh'])}

{starter_list(rows_by_id, synthesis, essentials)}

## ✍️ 怎么写一篇好的立场论文

大多数立场论文是议程路线图（「Y 领域应该采用 X」），看标题就知道主张。真正值得读全文的，通常用了下面四种招式之一：

{moves_table(rows_by_id, synthesis, chinese=True)}

{landmark_section}## ⭐ 按主题精读

按主题精选 {essential_count} 篇，每篇一句「标题之外它提供了什么」。点开主题查看；论文标题和导读保留英文。

{essential_sections(rows_by_id, essentials, tax, chinese=True)}

## ⚖️ 热门争论

{debate_count} 个具体问题，不同论文给出不同答案。这里只做摘要级整理，不代表作者直接互相回应。

{debate_cards(rows_by_id, debates)}

## 🔎 完整论文列表

全部 {stats['papers']} 篇按主题分页，新的在前，每篇附一句话立场（英文）；⭐ 为精读论文。想按会议、年份筛选，按引用排序或复制 BibTeX，请用[可搜索网站]({SITE})。

{topic_table(topics, chinese=True)}

{picture("topics", "各主题每年立场论文数量热力图")}

## 🛠️ 怎么构建

- `collect_*.py` 收集公开元数据，`build_dataset.py` 去重并应用精选主题、立场与排除记录；`merge_additions.py` 合入 `data/curated/additions_*.jsonl` 中人工核实的补充论文。
- `fetch_citations.py` 记录带日期的 OpenAlex 引用数，`stats.py` 计算所有数字和图表，`build_readme.py` 从 `data/curated/` 生成中英文指南（论断、入门清单、论证招式在 `synthesis.yaml`）。
- 一键重建：`bash scripts/update_all.sh`。
- 赛道论文的立场与主题由 Kimi-K3.1-Pro（通过 Qoder CLI）根据摘要起草；综合论断、机构报告与其他会议补充由 Claude Opus 5.5 撰写。2026 年 12 月又用 Claude Opus 5.5 单独对照摘要复核了精读、辩论及其论文立场，126 条中修正 10 条。所有内容都基于摘要，不是全文审读：[发现立场或主题有误请提交]({REPO_URL}/issues/new?template=fix-entry.yml)，或见 [CONTRIBUTING](CONTRIBUTING.md)。

## 📌 怎么引用

数据与文字采用 **CC BY 4.0**（见 [LICENSE](LICENSE)）；论文版权归论文作者。

{bibtex(stats['papers'])}
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", default=os.path.join(C.DATA, "papers.csv"))
    ap.add_argument("--stats", default=os.path.join(C.DATA, "stats.json"))
    args = ap.parse_args()

    rows = [r for r in C.read_csv(args.csv) if r.get("excluded", "").lower() != "true"]
    rows_by_id = {r["id"]: r for r in rows}
    with open(args.stats, encoding="utf-8") as fh:
        stats = json.load(fh)
    tax = tag_topics.load_taxonomy()
    essentials = load_yaml(os.path.join(C.DATA, "curated", "essentials.yaml"))
    debates = load_yaml(os.path.join(C.DATA, "curated", "debates.yaml"))
    synthesis = load_yaml(os.path.join(C.DATA, "curated", "synthesis.yaml"))

    curated_ids = [p["id"] for p in essentials["papers"]]
    curated_ids += [p["id"] for d in debates["debates"] for p in d["papers"]]
    curated_ids += [i for t in synthesis["theses"] + synthesis["moves"] for i in as_list(t["ids"])]
    curated_ids += as_list(synthesis["starter"]["ids"])
    missing = sorted(set(curated_ids) - set(rows_by_id))
    if missing:
        raise ValueError(f"Curated README ids missing from public CSV: {', '.join(missing)}")

    news = load_yaml(os.path.join(C.DATA, "curated", "news.yaml"))
    topics = write_topic_lists(rows, tax, essentials)
    print(f"  wrote lists/ ({len(topics)} topic pages + index, {sum(t['count'] for t in topics)} papers)")
    args_ = (rows, rows_by_id, stats, tax, essentials, debates, synthesis, topics, news)
    for lang, text in (("en", build_en(*args_)), ("zh", build_zh(*args_))):
        path = os.path.join(C.REPO, "README.md" if lang == "en" else "README_zh.md")
        marker = ("<!-- Generated by scripts/build_readme.py from data/papers.csv, "
                  "data/stats.json, and data/curated/.\n     Edit the data or scripts "
                  "and rerun; do not hand-edit. -->\n\n")
        body = re.sub(r"\n{4,}", "\n\n\n", marker + text)
        if not body.endswith("\n"):
            body += "\n"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        print(f"  wrote {os.path.relpath(path, C.REPO)} ({len(body.splitlines())} lines, "
              f"{len(essentials['papers'])} essentials, {len(debates['debates'])} debates)")


if __name__ == "__main__":
    main()
