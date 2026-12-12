# IEEE PAPER — HANDOFF v2

**Date:** 2026-12-12
**Replaces:** `IEEE_PAPER_COMPLETE_HANDOFF.md` (2026-12-08, in Windows Downloads), which predates E2/E3 and says they were not executed. That file is now outdated in its scope, RQ status, section status and contributions. Its E1 facts and caveats (§4–§5 of that file) are still correct and are summarized in §4 below.
**Repository:** `/home/halim/db-benchmark`, branch `e2-e3` (not pushed). Paper sources: `docs/paper/sections/*.md`.
**Current stage (updated 2026-12-12, after Step 6 a–f):** content complete and approved through Step 5; E2/E3 merged into Section IV; references renumbered; full draft assembled (`docs/paper/paper_full_draft.md`, ~24,300 words total) and a plain review DOCX built (`paper_full_draft.docx`, `scripts/build_paper.py`). **Waiting for the page limit:** length cuts (~30%) and final IEEE formatting. Bootstrap CIs dropped (D-51).

**Full-draft review fixes (2026-12-12, after Step 6):** abstract throughput wording (median ratios 1.24–1.47; every repetition higher; 250 words); DeepBench paragraph moved from II-F to II-E and II-G restricted to the recent studies [14], [15], [18], [19], [21], [22]; RQ1 status "answered for the tested conditions, with the qualifications stated below" in both V-K and VII-A; VI marks E1-only statements (commit-flush/disk timing, buffer hit ratios) and states that all three experiments used one client; E2 `pg_statio` counters recorded but not analyzed (VI-E; analysis in PARKING_LOT); MB/s removed (III-K, VI-C); VI-C depth/path-length bullet for E2; III-J defines the paired-ratio statistic (D-51); III-K notes the interrupted continuation run (D-47); minor wording in IV-D, IV-G3, VI-E (untuned configurations; V-I now points to VI-E), VII-A, VII-C. Diffs: `docs/paper/review_fixes_diffs/`. Draft rebuilt (~24,400 words total).

**Step 6 changes (supersede §6–§7 below where they differ):** title decided (D-51, Option 1); IV structure now A–F E1, G E2, H E3, I summary of all three (old IV-H/IV-I references relettered everywhere); III-I is a pointer to VI; Data and Code Availability in `07b_…`; abstract 250 words; references renumbered by first citation (old→new map in `sections/reference_renumbering_20261212.md`; evidence sheets keep old numbers); Tables S1/S2 in `08_appendix_supplementary_tables.md` (S2 reproduced in full); E2/E3 PostgreSQL/MongoDB ratios given as median of paired per-repetition ratios with min–max (`scripts/e2e3_paired_ratios.py`). Rebuild: `python3 scripts/build_paper.py` (+ `--docx` with a Python that has python-docx).

## 1. Executive status

- MSc paper, AASTMT Cairo, Advanced Database Management (CS717 / IS702). Author details are deferred to the end.
- **Title:** undecided. Proposed in `00_abstract.md` (header comment):
  - Option 1 (recommended): "PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of Document Size, Nesting Depth and Indexing Strategy".
  - Option 2: "…of Document Size, Nesting Depth, Indexing and Workload Effects on Reads, Updates and Bulk Insertion".
  - The 2026-12-11 E1-only title ("…for Primary-Key Document Access…") no longer fits.
- **All three experiments were executed and are reported.**
  - E1: 162/162 runs accepted.
  - E2: 182/182 runs accepted.
  - E3: 320 of 324 planned runs accepted.
- **RQ status:**
  - RQ1 is answered for the tested conditions, including insertion (E3).
  - RQ2 is answered for two equality queries (E2).
  - RQ3 is answered for the three tested ratios (E1).

## 2. User preferences and working protocol (unchanged, still binding)

**Language and tone**
- Conversation is in Egyptian Arabic. Paper prose is in clear academic English with **US spelling** (favor, behavior).
- Evidence first: never invent numbers, sources or causes. Use "consistent with" only together with a cited documented mechanism.
- Descriptive statistics only. No statistical-significance claims and no general-superiority claims.
- Inconclusive cells (the faster system differs between repetitions) are marked and never ranked.

**Approvals and scope**
- Approved wording is preserved unless there is a factual, logical or consistency issue.
- Staged approval: no DB/container action, commit or push outside what the user explicitly authorized. Never push to GitHub.
- Never touch `m2test_d3_plan`, `e1test_*` or any M1/M2 data. Do not reopen or rerun E1.
- The user's email is private.

**Step 5 rules**
- One revision pass with no loops.
- **Do NOT shorten yet;** length cuts wait for the page limit.
- Deliver each item as a diff; do not wait between items unless something conflicts with the evidence.

## 3. Scope, research questions and experiments

**Research questions** (unchanged wording in I-E):
- RQ1: effect of size and depth on insertion, read and update performance.
- RQ2: indexing strategies, query performance and storage overhead.
- RQ3: read-to-update ratios.

| | E1 | E2 | E3 |
|---|---|---|---|
| Measures | PK point reads + updates | equality queries Q1 (`category`), Q2 (`category`+`region`) with secondary indexes; index size/build; update latency with index | bulk insertion |
| Factors | size 1/4/16 KiB × depth 1/3/5 × workload C/B/A (100:0, 95:5, 50:50, YCSB proportions) | 6 datasets: 20k docs × {1, 16 KiB} × {d1, d5}; 200k × 1 KiB × {d1, d5}; 7 configs PG-0, PG-1 (B-tree expr. `category`), PG-2 (compound expr.), PG-GIN (`jsonb_path_ops`, containment form), MG-0, MG-1, MG-2 | methods PG `INSERT` (multi-row), PG `COPY`, Mongo `insert_many` unordered; batch 100/1000; 9 size×depth; index none vs PG-1/MG-1 → 36 cells |
| Reps / runs | 3; 162 | 5 (20k) / 3 (200k); 182 | 3; 324 planned, 346 attempts, 320 accepted |
| Dates / code | 6 Dec 2026; `bc34826` | 11 Dec 15:37–19:28; `bd4124a` | 11–12 Dec; `bd4124a` (first pass), `b523731` (continuation; `830b80c` = docs only) |
| Paper | III-A…I, IV-A…G | III-J, IV-H, Table III, IV, S1 | III-K, IV-I, Table V, S2 |

**Shared testbed** (D-01)
- PostgreSQL 19.0 and MongoDB 8.0.18 in Docker on WSL2; single client.
- Durability: `fsync`, `synchronous_commit` and `full_page_writes` on; MongoDB `{w: 1, j: true}`.
- E2/E3 only: `track_wal_io_timing` on (D-20, reset afterwards), `/proc/diskstats` sampled at 1 s, and plans recorded and asserted for every query (E2).

## 4. Key results (all mapped in evidence sheets)

**E1** (unchanged from the approved text)
- C/B workloads: PostgreSQL had higher throughput in all cells and all paired repetitions, 1.42–1.47× at 1 KiB narrowing to 1.24–1.28× at 16 KiB.
- PostgreSQL read latency was lower at P50, P95 and P99 in all 27 cells.
- Workload A:
  - PostgreSQL was faster in every repetition in 4 cells; 5 cells are inconclusive.
  - PostgreSQL update P99 was higher in 4 cells.
- Unexplained: update-latency episodes in 25/108 runs; the 16 KiB depth-3 dip.
- Caveats (see old handoff §5): cache residency not verified, warm-up updates persist, client-observed latency, depth confounded with update-path length, not strict ABBA.

**E2**
- **Baselines:** PostgreSQL faster at 1 KiB, MongoDB at 16 KiB, in all repetitions.
- **Q2:** PG-2 had the lowest P50 in every dataset (0.297–0.432 ms) and was faster than MG-2 in every repetition.
- **Single-field indexes for Q2:** PG-1 was 1.7–1.9× PG-2 at 16 KiB and 3.3–3.8× at 200k. MG-1 was 1.1× MG-2 (20k) and 1.8× (200k); MG-1 examined 20 or 200 docs to return 1 or 10.
- **Q1:**
  - 20k 1 KiB: PostgreSQL faster.
  - 16 KiB and 200k d5: MongoDB faster.
  - 200k d1: inconclusive.
  - 200k d5 P99 was 17–20 ms in both systems (observation only).
- **Index size:**
  - B-tree sizes were identical across size and depth.
  - GIN grew ×3.24–3.32 from d1 to d5 (12 vs 40 values per document; D-42), changed by less than 3% with size, and was 9–85× PG-2.
- **Update overhead** (excluding the window): 0.95–1.06 for all indexes. HOT share fell to 0.000–0.039. PG-GIN's entries do change on update (D-50).
- **Window:** E2 plan orders 29–79 (51 runs, 16:18–17:34).
  - Ratios vs other runs: update P50 ×1.53, indexed queries ×1.54, full scans ×1.10.
  - Disk writes/s fell from 1,403 to 895; write await rose from 0.39 to 0.55 ms.
  - Flagged, not excluded. Sensitivity: 8 → 4 inconclusive comparisons; the 200k d5 update ratio is 0.65–0.72 with all runs vs about 1.0 without the window.

**E3**
- COPY > INSERT in all repetitions in 32/36 cells.
- 1 KiB:
  - b1000: MongoDB faster in 5/6 cells.
  - b100: COPY faster in 3 cells, 3 inconclusive.
- 4 KiB: 6 of 12 cells inconclusive.
- 16 KiB: PostgreSQL faster in 5 of 7 conclusive cells.
- 13/35 comparable cells inconclusive.
- Index cost (only for the 3 equal-count 4 KiB groups): ratios 0.89–1.06, with 1 of 9 comparisons separated.
- Rejections: 26, all by the swap rule, 25 of them MongoDB. One cell has MongoDB n = 0 (16 KiB d3 b1000 none) and one has n = 2.
- **Short runs:** 86/320 runs lasted 4.7–10.0 s (D-49: kept; the 10 s target was a design target, not a validity criterion). Sensitivity: no conclusive result reverses.

**Cross-experiment pattern (V-G, checked against data)**
- On the read side, PostgreSQL leads for requests returning few documents through a fully covering index, and MongoDB improves with per-document size.
- This does not hold for total scanned volume, for single-field Q2 at 200k, or for insertion.

## 5. Decisions made in this phase (in `docs/e2e3/DECISIONS.md`)

- **D-44:** window flagged, not excluded; primary analysis on all runs, sensitivity analysis without the window; report differences.
- **D-45:** depth-5 P99 reported as an observation; the GC hypothesis is parked.
- **D-46:** generator facts go in III-D.
- **D-43:** E3 counts are unequal across index states.
- **D-49 (2026-12-12):** the 86 short E3 runs are kept.
- **D-50 (2026-12-12):** correction that PG-GIN indexes `status`/`counter`.

## 6. Section status (Step 5 items a–g drafted, awaiting review)

| File | Words* | Status / change in Step 5 |
|---|---|---|
| `00_abstract.md` | ~256 (abstract body) | Rewritten for E1–E3 (g). Title options in header comment |
| `01_introduction.md` | 1,220 | I-F scope (3 experiments), I-G 5 contributions, I-H organization (b). RQs unchanged |
| `02_background_related_work.md` | 3,400 | +YCSB [22], DeepBench [23], Raasveldt et al. [24] (verified); II-D pairing executed; II-G gap narrowed to reviewed direct comparisons (c) |
| `03_research_methodology.md` | 4,487 | III-A three experiments; III-D generator facts; new III-J (E2), III-K (E3) (a) |
| `04_experimental_results.md` | 2,753 | E1, unchanged |
| `04b_results_e2_e3.md` | 3,704 | IV-H (E2), IV-I (E3), Tables III–V, S1, S2; review fixes; **not yet merged** into `04_…` |
| `05_discussion.md` | 5,156 | New V-E (E2), V-F (E3), V-G (patterns), V-H (E1/E2 elevation, incl. E1-link paragraph); V-I…K updated (d) |
| `06_limitations_and_threats.md` | 2,135 | E2/E3 limitations grouped by threat type (e) |
| `07_conclusion_and_future_work.md` | 1,506 | RQ1 (incl. insertion), RQ2, RQ3 answered; contributions and future work (f) |

\*Approximate counts, including tables and lists.

**Review diffs:** `docs/paper/step5_diffs/*.diff` (word diffs per item). Baseline commit with the approved Sections I–VII: `8a074cd`.

**Evidence sheets**
- `section_IV_E2E3_evidence.md` (main E2/E3 map)
- `section_III_methodology_evidence.md` (+ addendum)
- `section_II_new_references_evidence.md`
- `section_V_discussion_evidence.md` (+ addendum)
- `section_VI_limitations_evidence.md` (+ addendum)
- `section_VII_conclusion_evidence.md` (+ addendum)
- `section_IV_results_evidence.md` (E1)

**Data sources**
- Report tables: `docs/e2e3/e2_tables_all_vs_excl_window.md`, `first_look_e3.md`, `e3_final_counts_sensitivity.md`, `e1_update_clusters.md`.
- Scripts: `scripts/e2e3_report.py`, `e2e3_verify_e2.py`, `e2e3_verify_e2_extra.py`, `e2e3_verify_e3.py`, `e2e3_verify_e3_short_runs.py`.
- Archive: `results/archive_e1e2e3_20261212T1415.tar.gz` (SHA-256 `3dfaf989…cdf9ff`).

## 7. Open items (in order)

1. **User review** of Step 5 items a–g and the Step 4 fixes. Open points flagged for the user:
   - **DeepBench [23]:** only the abstract was verifiable (closed access). Which systems it evaluated (e.g. PostgreSQL) is not verified; II-G was narrowed to "the reviewed direct comparisons [17]–[19]" for that reason.
   - **Reference numbering:** [22]–[24] are appended to the reference list. IEEE first-citation order requires renumbering ([22]–[24] are cited before [16]–[21]); do it in the IEEE formatting step.
   - **Abstract length:** about 256 words; IEEE limits are typically 150–250.
   - **Title:** choose Option 1 or Option 2.
2. **Merge** `04b_results_e2_e3.md` into Section IV (after IV-G or before the summary). Decide whether IV-G "Summary" is extended to E2/E3, and renumber tables and figures in order of appearance (Table I in III; Table II in IV-F; Tables III–V new; S1/S2 supplementary).
3. **Remaining Step 5 items** (agreed earlier, not yet done):
   - median paired ratios with bootstrap 95% CI (descriptive);
   - limitations stated once (III-I vs VI overlap);
   - ~30% length cut, only when the page limit is known;
   - IEEE formatting;
   - Data and Code Availability section ("Code and data will be made publicly available upon publication [repository URL to be added]", D-19).
4. **Figures for E2/E3:** none yet. Decide whether any are needed.
5. **DOCX rebuild** after content is final.
6. **Pre-submission:** public GitHub repository + Zenodo DOI; author details.
7. **Parking lot** (`docs/e2e3/PARKING_LOT.md`), not for this paper:
   - updates of indexed fields;
   - GC test for the depth-5 P99;
   - `jsonb_ops` and Q3 range queries;
   - GIN insert cost;
   - concurrency and larger-than-memory runs.
