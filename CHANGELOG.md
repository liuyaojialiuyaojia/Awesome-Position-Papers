# Changelog

## 2026-12-03 — Full list on GitHub, quality pass

- Every public paper is now readable on GitHub: `build_readme.py` writes `lists/<topic>.md` (one page per topic, newest first; within a year essential reads, then most cited) and `lists/README.md`. Each entry shows the title, its one-sentence stance, venue/year/track, OpenAlex citations and an arXiv link. Both READMEs gain a topic table pointing there; file names match the site's `docs/topics/<slug>.html`.
- Reader-facing "News" section at the top of both READMEs, generated from the new `data/curated/news.yaml`; the build-time date badge is replaced by a live last-commit badge.
- Issue forms for suggesting a paper and fixing an entry (`.github/ISSUE_TEMPLATE/`), a PR template, and a no-git route at the top of CONTRIBUTING.md.
- Re-checked the 40 essential-read notes, the 10 debates (questions, contexts, 23 sides) and those papers' stances against their abstracts: 10 of 126 items corrected (four notes that overclaimed or miscounted, two debate questions reframed so the sides genuinely disagree, three contexts, one stance).
- `md_text` escapes backticks and `<` in titles. REPORT.md is marked as the historical record of the first build; CONTRIBUTING.md no longer mentions matplotlib.

## 2026-12-02 — Charts, site redesign, discoverability

- README: a banner (`assets/banner.png`, also the social card `docs/og.png`) and three SVG charts with light and dark versions (`assets/{growth,critical,topics}{,-dark}.svg`): papers per year by source, the share of titles that push back, and topic × year. `scripts/viz.py` draws them once for both the README and the site; the palette passes a colour-blindness check in both modes. The old PNG chart and the matplotlib dependency are gone.
- README intro names the sources and topics people search for (LLMs, AI safety & alignment, agents, evaluation, governance), links English ↔ 中文, and renames "How strong position papers argue" to "How to write a strong position paper".
- Website rebuilt as static pages that search engines can read: an index with interactive trends (hover for numbers, click a bar or cell to filter the list), most-cited papers, topic cards and the paper browser; one page per topic (`docs/topics/`); a debates page with sides shown head to head; and a writing guide (`how-to-write-a-position-paper.html`). Each paper card can copy BibTeX; filters live in the URL so a filtered view can be shared.
- SEO: per-page titles and descriptions, canonical URLs, Open Graph / Twitter cards, schema.org `Dataset` markup and `docs/sitemap.xml`.
- `scripts/build_banner.py` renders the banner with headless Chrome; `update_all.sh` runs it after `build_site.py`.

## 2026-12-01 — Wider sources, shorter reading path

- Added a synthesis layer (`data/curated/synthesis.yaml`): eight cross-cutting theses distilled from every curated stance, a ten-paper starter list, and four argument moves that separate strong position papers from agenda roadmaps. Every claim links the papers that make it; `build_readme.py` fails on unknown ids.
- Added a measured trend line: titles that push back (stop / not / beyond / before …) rose from 8% (2024) to 13% (2025) to 25% (2026) of the track/arXiv corpus.
- Added 50 verified lab and institute position reports outside the tracks (`data/curated/additions_orgs.jsonl`, 12 marked landmark), merged by the new `scripts/merge_additions.py`, which skips anything already present by title or arXiv id. `common.COLUMNS` gains `org` and `influence`.
- Added 119 self-described position papers from other peer-reviewed venues (`data/curated/additions_venues.jsonl`): ACL Anthology 59, AIES 34, FAccT 22, TMLR 4. Public total: 807 papers.
- Restructured both READMEs by reading time (5 minutes → 1 hour → writing one → a week); essential reads now collapse per topic.
- Refreshed OpenAlex citations (2026-12-01, filled further on 2026-12-02 and 2026-12-03): 590 of 807 public papers now have a count (was 400 of 638). OpenAlex's keyless daily quota limits each run, so 61 exact-title searches are still deferred (listed in `data/citations.json`); rerun `fetch_citations.py` on a later day to fill them.
- `needs_curation.py` no longer lists rows merged from `data/curated/additions_*.jsonl`, which carry their own stance.
- Known gaps: ACL Anthology rows lack arXiv ids; COLM, CHI/CSCW and Nature MI perspectives are not yet harvested; FAccT/AIES rows include a few argument essays that do not call themselves position papers; venue labels for a few lab reports (TMLR/FAccT/journal) come from the curator, not the source record.

## 2026-11-23 — Citations via OpenAlex

- Replaced the Semantic Scholar fetcher with cached OpenAlex matching by batched arXiv DOI, then exact normalised title. Added `data/citations.json` with the 2026-11-23 fetch date, OpenAlex ids, match methods, and deferred title ids.
- Filled 400 of 647 CSV rows: 389 arXiv-DOI matches and 11 exact-title matches, totalling 7,908 citations. Public coverage is 391 of 638 papers. `build_dataset.py` now preserves the snapshot across rebuilds.
- Enabled the website's existing most-cited sort, added a small OpenAlex/date note, regenerated stats, charts, both READMEs, and the site. Validated all generated counts and ids, Python syntax, and HTTP 200 responses for the locally served HTML and JSON.
- Known problems: repeated OpenAlex HTTP 429 responses left 173 title searches deferred; 74 other searched titles had no exact match, so 247 rows remain empty. Chromium could not start because `libatomic.so.1` is missing; browser interaction remains unverified.

## 2026-11-23 — Website

- Added `scripts/build_site.py`, which generates `docs/index.html` and `docs/papers.json` with 638 public papers, 40 essential reads, and 10 debates covering 23 paper entries. Excluded rows stay out of the site.
- Added local search, topic/venue/year filter chips, an Essential only toggle, newest/oldest year sorting, 40-card incremental rendering, expandable abstracts, essential-reading notes, and side-by-side debate positions. Citation sorting appears automatically when citation data exists; it is hidden while all counts are empty.
- Added self-contained responsive CSS/JavaScript, persistent light/dark themes, labelled controls, keyboard-focus styles, a skip link, live result counts, and single-column mobile cards. The site has no build-time or runtime dependencies, external assets, or trackers.
- Validated Python syntax, repeat generation, 638 unique public ids, complete paper text and URLs, curated id references, unique HTML ids, and conditional citation-sort generation.
- Known problems: a real Chromium session could not start in this minimal environment because GLib, NSS, X11, and other system libraries are absent. Browser interactions and visual rendering therefore remain unverified; static and data checks passed. GitHub Pages still needs to be enabled by the owner for public hosting.

## 2026-11-23 — README redesign

- Rewrote `scripts/build_readme.py` to generate concise English and Chinese reading guides from `papers.csv`, `stats.json`, `essentials.yaml`, and `debates.yaml`; regenerated both READMEs at 204 lines each.
- Replaced the 638-row per-topic tables, source/venue audit tables, long collector documentation, and two-chart overview with four badges, three key numbers, one topic-by-year chart, 40 essential reads grouped across 10 topics, and 10 collapsible debate cards covering 23 papers.
- Added one full-list website link, three-line build instructions, compact contribution/curation notes, and retained the CC BY 4.0 citation. Validated Python syntax, balanced cards, badge/chart counts, curated CSV ids, and removal of full-list tables.
- Known problems: `docs/index.html` is the next backlog item, so the website link is pending until that page exists. Selections and debate sides remain abstract-level editorial drafts.

## 2026-11-23 — Debate map

- Added `data/curated/debates.yaml` with 10 concrete debates and 23 unique public papers. Each debate has one question, one line of context, and two or three concise sides grounded in the papers’ abstracts.
- Checked 25 candidate abstracts and retained 23; dropped the autonomous-science pair because its claims addressed different time horizons rather than giving directly different answers. Seven debates contain two papers and three contain three.
- Validated debate structure, unique debate and paper ids, public CSV membership, required fields, and the 10–15 debate range.
- Known problems: this is an abstract-level editorial map, not a full-text review or evidence that authors directly responded to one another. The README and website do not consume the file yet; those are separate backlog items.

## 2026-11-23 — Essential reads

- Reviewed the curated stance lines for 638 public papers, shortlisted 82 candidates, read their abstracts, and selected 40 essential reads. Added `data/curated/essentials.yaml` with a four-part rubric and one concise rationale per paper.
- Covered all 10 topics: five Safety & alignment papers, three Multimodal & generative media papers, and four from each other topic. The selection spans 15 papers from 2024, 14 from 2025, and 11 from 2026.
- Removed redundant theses and retained direct contrasts where both sides were substantive, including social simulation and AI-assisted peer review. Validated every selected id against the shortlist and public CSV rows.
- Known problems: selection is an abstract-level editorial judgment, not a full-text review; citations were unavailable and played no role. The README and website do not consume the new file yet; those are separate backlog items.

## 2026-11-23 — Compress taxonomy

- Compressed 15 topics to 10 and removed the `Other` bucket. Added an explicit legacy mapping and paper-level split overrides in `data/taxonomy.yaml`; `scripts/compress_taxonomy.py` updated 443 of 647 curated rows and is idempotent.
- Merged data with compute, theory with language modelling and reasoning, and society with fairness and human-AI interaction. Six former `Other` rows were assigned from their curated stance lines: four to Research & open science, one to Evaluation & benchmarks, and one excluded row to Multimodal & generative media.
- Rebuilt the CSV, statistics, both charts, and both READMEs. The 638 public papers now fall into: Models, reasoning & theory 107; People & society 88; Evaluation & benchmarks 88; Data & compute 77; Safety & alignment 62; Agents & autonomy 54; Research & open science 48; Governance & policy 47; AI for science 42; Multimodal & generative media 25.
- Known problems: broader topics trade some granularity for scanability. Their automatic fallback keyword lists were merged deterministically, but future uncurated papers may still need manual topic review.

## 2026-11-23 — Filter candidates

- Added `scripts/filter_candidates.py` and `data/filter_candidates.jsonl`; heuristic checks flagged 24 of 647 rows: 14 near-duplicates, 9 weak position signals, and 1 withdrawal mention.
- Manually reviewed only the flagged rows. Excluded 9: seven duplicate arXiv/ICML variants and two method papers (`2405.18236`, `2502.03876`). The withdrawal mention concerned a dataset, not the paper; no rows were cut for withdrawal or short abstracts.
- Added `data/curated/filter.jsonl` and the CSV `excluded` column. All 647 rows remain in the CSV; stats, charts, and both READMEs now include 638 papers. Official conference rows retained from duplicate pairs inherit their arXiv ids.
- Known problems: candidate rules are heuristic and do not prove scope or duplication; unflagged rows were not re-audited. The website does not exist yet, so there was no site output to filter.

## 2026-11-23 — Task v3: model-written stances and topics

- Read all 647 titles and abstracts; added 647 curated rows in `data/curated/stances.jsonl` across 26 resumable batches.
- Added stable-id curated overrides to `scripts/build_dataset.py`; all 647 current papers use curated stances/topics, while future uncurated papers retain automatic drafts.
- Confidence: 647 high, 0 medium, 0 low. Every stance is one English sentence of at most 24 words; all 15 existing topics remain in use and the taxonomy is unchanged.
- Rebuilt `data/papers.csv`, `data/stats.json`, both charts, and both READMEs. Largest topics are Evaluation & benchmarks (87), Foundations & theory (74), and Safety & alignment (62); Other & cross-cutting fell from 36 to 6.
- Added reproducible confidence, topic-distribution, and 20-sample old/new reporting through `scripts/curation_report.py`; updated `REPORT.md` and contribution instructions.
- Known problems: curated judgments remain drafts pending review; duplicate variants, withdrawn papers, and out-of-scope papers have not yet been filtered. Citations remain empty.
