# IEEE PAPER — HANDOFF v2

**Date:** 2026-12-12 (current as of the last commit on branch `e2-e3`)
**Replaces:** `IEEE_PAPER_COMPLETE_HANDOFF.md` (2026-12-08, in Windows Downloads). That file predates E2/E3 and is outdated; its E1 caveats (its §5) remain valid and are summarized in §4 below.
**Repository:** `/home/halim/db-benchmark`, branch `e2-e3` (not pushed). Paper sources: `docs/paper/sections/*.md`. Full draft: `docs/paper/paper_full_draft.md` and `paper_full_draft.docx` (plain review build, no IEEE formatting).
**Current stage:** content complete and approved. **Waiting for the page limit** before length cuts and final IEEE formatting.

## 1. Executive status

- MSc paper, AASTMT Cairo, Advanced Database Management (CS717 / IS702). Author details are deferred to the end.
- **Title (decided, D-51):** "PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of Document Size, Nesting Depth and Indexing Strategy".
- **All three experiments were executed and are reported.**
  - E1: 162/162 runs accepted.
  - E2: 182/182 runs accepted.
  - E3: 320 of 324 planned runs accepted.
- **RQ status** (same wording in V-K and VII-A):
  - RQ1 is answered for the tested conditions, with the stated qualifications, including insertion (E3).
  - RQ2 is answered for equality queries on one and two fields (E2).
  - RQ3 is answered for the three tested read-to-update ratios (E1).
- **Length:** about 24,400 words in total (abstract 250; main text about 22,900 including tables and captions; references about 600; appendix about 600).

## 2. User preferences and working protocol (binding)

**Language and tone**
- Conversation is in Egyptian Arabic. Paper prose is in clear academic English with **US spelling** (favor, behavior).
- Evidence first: never invent numbers, sources or causes. Use "consistent with" only together with a cited documented mechanism.
- Descriptive statistics only. No statistical-significance claims and no general-superiority claims.
- Inconclusive cells (the faster system differs between repetitions) are marked and never ranked.
- E2/E3 PostgreSQL/MongoDB ratios are given as the median of the paired per-repetition ratios with min–max (D-51); bootstrap CIs are not used.

**Approvals and scope**
- Approved wording is preserved unless there is a factual, logical or consistency issue.
- Edits are delivered as diffs. Commit with explicit paths only, because the sections folder contains untracked files that must stay untracked.
- Staged approval: no DB/container action, commit or push outside what the user explicitly authorized. Never push to GitHub.
- Never touch `m2test_d3_plan`, `e1test_*` or any M1/M2 data. Do not reopen or rerun E1.
- The user's email is private.
- No length cuts and no final formatting until the page limit is known.

## 3. Scope and experiments

**Research questions** (I-E, unchanged):
- RQ1: effect of size and depth on insertion, read and update performance.
- RQ2: indexing strategies, query performance and storage overhead.
- RQ3: read-to-update ratios.

| | E1 | E2 | E3 |
|---|---|---|---|
| Measures | PK point reads + updates | equality queries Q1 (`category`), Q2 (`category`+`region`) with secondary indexes; index size/build; update latency with index | bulk insertion |
| Factors | size 1/4/16 KiB × depth 1/3/5 × workload C/B/A (100:0, 95:5, 50:50; YCSB proportions) | 6 datasets: 20k × {1, 16 KiB} × {d1, d5}; 200k × 1 KiB × {d1, d5}; 7 configs PG-0, PG-1, PG-2, PG-GIN, MG-0, MG-1, MG-2 | methods PG `INSERT`, PG `COPY`, Mongo `insert_many`; batch 100/1000; 9 size×depth; index none vs PG-1/MG-1 → 36 cells |
| Reps / runs | 3; 162 | 5 (20k) / 3 (200k); 182 | 3; 324 planned, 346 attempts, 320 accepted |
| Dates / code | 6 Dec 2026; `bc34826` | 11 Dec 15:37–19:28; `bd4124a` | 11–12 Dec; `bd4124a`, then `b523731` (continuation) |
| Paper | III-A…H, IV-A…F | III-J, IV-G, Tables III–IV, S1 | III-K, IV-H, Table V, S2 |

**Shared testbed** (D-01)
- PostgreSQL 19.0 and MongoDB 8.0.18 in Docker on WSL2, with a single client.
- Durability: `fsync`, `synchronous_commit` and `full_page_writes` on; MongoDB `{w: 1, j: true}`.
- Largely default, untuned configurations.
- E2/E3 only: `track_wal_io_timing` on, `/proc/diskstats` at 1 s, `pg_statio` counters (recorded, not analyzed), and plan assertion (E2).

## 4. Key results and caveats (all mapped in evidence sheets)

**E1**
- C/B workloads: PostgreSQL had higher throughput in every cell and repetition; median ratios 1.42–1.47 at 1 KiB, narrowing to 1.24–1.28 at 16 KiB.
- Read latency was lower at P50, P95 and P99 in all 27 cells.
- Workload A: 4 cells had PostgreSQL faster in every repetition; 5 cells are inconclusive; update P99 was higher for PostgreSQL in 4 cells.
- Unexplained: episodes in 25/108 runs (within-run definition) and the 16 KiB depth-3 dip.
- Caveats:
  - cache residency was not verified;
  - warm-up updates persist into the measured phase;
  - latency is client-observed;
  - depth is confounded with update-path length;
  - engine order was not strict ABBA;
  - E1 recorded no plans, disk statistics or buffer statistics.

**E2**
- **Baselines:** PostgreSQL faster at 1 KiB, MongoDB at 16 KiB (paired ratio 10.47 at d1 and 7.00 at d5), in all repetitions.
- **Q2:** PG-2 was lowest in every dataset (0.297–0.432 ms) and faster than MG-2 in every repetition.
- **Single-field penalty:** PG-1/PG-2 was 1.7–1.9 at 16 KiB and 3.3–3.8 at 200k; MG-1/MG-2 was 1.1 and 1.8.
- **Q1:** PostgreSQL faster at 20k 1 KiB; MongoDB at 16 KiB and at 200k d5; inconclusive at 200k d1.
- **Index size:**
  - B-tree sizes did not depend on size or depth.
  - GIN was ×3.24–3.32 from d1 to d5 and 9–85× PG-2.
- **Updates:** update overhead was 0.95–1.06 (excluding the window). The HOT share fell to 0.000–0.039. PG-GIN's entries change on update (D-50).
- **Window:** orders 29–79, flagged and not excluded; the sensitivity analysis is in IV-G7 and Table S1.
- **Depth-5 Q1 P99:** 17–20 ms in both systems; observation only.

**E3**
- COPY > INSERT in 32/36 cells.
- MongoDB faster at 1 KiB with b1000 (5/6 cells).
- PostgreSQL faster in 5 of 7 conclusive cells at 16 KiB.
- 13/35 cells inconclusive.
- Index cost only for the 3 equal-count groups: 0.89–1.06.
- 26 rejections (25 MongoDB, swap rule).
- MongoDB n = 0 in one cell and n = 2 in one.
- 86 short runs kept (D-49).

**Cross-experiment (V-G):** on the read side, PostgreSQL leads for few documents returned through a fully covering index, and MongoDB improves with per-document size. This does not extend to total volume, to single-field Q2 at 200k, or to insertion.

**Decisions** (in `docs/e2e3/DECISIONS.md`):
- D-44: window handling;
- D-45: P99 as an observation;
- D-46: generator facts;
- D-43: unequal counts;
- D-49: short runs kept;
- D-50: GIN indexes the updated fields;
- D-51: title, paired ratios, no new figures.

## 5. Paper structure

- Title, author placeholder, abstract and Index Terms.
- **I. Introduction:** I-F scope of three experiments; I-G five contributions.
- **II. Background and Related Work:** II-E includes YCSB [16], Raasveldt et al. [17] and DeepBench [20]; II-G covers the gap with respect to the recent studies [14], [15], [18], [19], [21], [22].
- **III. Methodology:**
  - A–H: E1 and the shared testbed; III-D includes the generator facts.
  - I: a pointer to VI.
  - J: E2 design.
  - K: E3 design.
- **IV. Results:**
  - A–F: E1.
  - G: E2 (1–7).
  - H: E3 (1–3).
  - I: summary of all three.
  - Tables I (III-E) to V in order of appearance.
  - Figs. 1–6 (E1 only).
- **V. Discussion:**
  - A–D: E1.
  - E: E2.
  - F: E3.
  - G: patterns across the experiments.
  - H: E1/E2 latency elevation.
  - I: prior studies.
  - J: practical implications.
  - K: RQ coverage.
- **VI. Limitations:** all limitations are stated once here.
- **VII. Conclusion and Future Work.**
- **Data and Code Availability** (D-19 wording).
- **References** [1]–[24], numbered by first citation.
- **Appendix:** Tables S1 and S2.

## 6. Section status

| File | Words* | Status |
|---|---|---|
| `00_abstract.md` | 250 (abstract body) | Final content; title in header comment |
| `01_introduction.md` | 1,220 | Final content |
| `02_background_related_work.md` | 3,410 | Final content; reference list [1]–[24] |
| `03_research_methodology.md` | 4,251 | Final content (III-J/K included) |
| `04_experimental_results.md` | 6,243 | Final content; E2/E3 merged (IV-G, IV-H, IV-I) |
| `05_discussion.md` | 5,177 | Final content |
| `06_limitations_and_threats.md` | 2,222 | Final content |
| `07_conclusion_and_future_work.md` | 1,515 | Final content |
| `07b_data_and_code_availability.md` | 20 | URL placeholder until pre-submission |
| `08_appendix_supplementary_tables.md` | 1,009 | Tables S1, S2 (S2 in full) |

\*Approximate counts, including tables, lists and the Markdown headings.

**Evidence sheets**
- `section_IV_E2E3_evidence.md` (E2/E3 map)
- `section_III_methodology_evidence.md`
- `section_II_new_references_evidence.md`
- `section_V_discussion_evidence.md`
- `section_VI_limitations_evidence.md`
- `section_VII_conclusion_evidence.md`
- `section_IV_results_evidence.md` (E1; untracked)

Evidence sheets written before 2026-12-12 use the old reference numbers; the map is in `sections/reference_renumbering_20261212.md`.

**Scripts**
- `scripts/build_paper.py` rebuilds the draft. Add `--docx` when running with a Python that has python-docx; a scratch venv was used, not the project `.venv`.
- Verification scripts: `scripts/e2e3_report.py`, `e2e3_verify_e2.py`, `e2e3_verify_e2_extra.py`, `e2e3_verify_e3.py`, `e2e3_verify_e3_short_runs.py`, `e2e3_paired_ratios.py`.

**Data and diffs**
- Archive: `results/archive_e1e2e3_20261212T1415.tar.gz` (+ `.sha256`).
- Review diffs: `docs/paper/step5_diffs/`, `step6_diffs/`, `review_fixes_diffs/`.

## 7. Open items

1. **Page limit and length cuts.** Obtain the page limit, then cut length (the earlier target was about 30%), without changing content approved for accuracy.
2. **IEEE formatting.** Conference template, two-column layout, table/figure styling and the reference style check.
3. **DOCX rebuild** after cuts and formatting (`scripts/build_paper.py --docx`, or the template-based build).
4. **Pre-submission:**
   - public GitHub repository and Zenodo DOI; replace "[repository URL to be added]" in `07b_…`;
   - author details.
5. **Parking lot** (`docs/e2e3/PARKING_LOT.md`), not for this paper:
   - updates of indexed fields;
   - GC test for the depth-5 P99;
   - analysis of the E2 `pg_statio` counters;
   - `jsonb_ops` and Q3 range queries;
   - GIN insert cost;
   - concurrency and larger-than-memory runs.
