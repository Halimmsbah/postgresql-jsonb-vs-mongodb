# Section VII: Conclusion — Evidence Sheet (E1)

**Date:** 2026-12-08.
**Purpose:** source-grounded evidence for drafting Section VII (conclusion and directions for future research, as specified in S-I §H). This is not Section VII text.
**Scope:** E1 only: primary-key point reads and point updates, primary-key index only, one client, 20,000 documents per dataset. E2 and E3 were designed but not executed. All future work is **proposed**, not completed.

---

## 0. Sources and labels

### 0.1 Sources inspected (2026-12-08)

| Code | File |
|---|---|
| S-I | `01_introduction.md` (§D objectives, §E RQs, §F scope, §G contributions, §H organization) |
| S-II | `02_background_related_work.md` (§D, §G) |
| S-III | `03_research_methodology.md` (as amended in §I on 2026-12-08) |
| S-IV | `04_experimental_results.md` |
| S-V | `05_discussion.md` |
| S-VI | `06_limitations_and_threats.md` |
| EV-IV | `section_IV_results_evidence.md` |
| EV-V | `section_V_discussion_evidence.md` |
| EV-VI | `section_VI_limitations_evidence.md` (limitation IDs A1–F6; FW-1 to FW-10 in §G–§H) |

### 0.2 Labels

| Label | Meaning |
|---|---|
| **O** | Observed result, as reported in Section IV |
| **I** | Interpretation, as made in Section V or VI |
| **F** | Proposed future direction; not executed |
| **X** | Wording or inference to avoid |

---

## 1. Research-question answers

### RQ1: How do document size and nesting depth affect insertion, read and update performance?

**Overall status:** partly answered (S-V §G). Reads are answered for primary-key access; updates partly; insertion not at all.

| # | Answer element | Label | Evidence | Source | Avoid (X) |
|---|---|---|---|---|---|
| R1.1 | In the read-only and read-mostly workloads, throughput fell as document size grew from 1 to 16 KiB in both systems, and more for PostgreSQL than for MongoDB (PostgreSQL 16.5–18.9 %, MongoDB 3.3–9.9 %). As a result, PostgreSQL's advantage narrowed from 1.42–1.47 to 1.24–1.28, but it remained faster at every tested size. | O | S-IV §E.1; S-V §B, §F | EV-IV §5.1, C4, B4; EV-V §2.1 Z1 | "PostgreSQL scales worse with size" in general; any trend beyond 16 KiB |
| R1.2 | Read P50 latency rose with size, by 19.1–21.8 % for PostgreSQL and 3.1–7.5 % for MongoDB | O | S-IV §E.1 | EV-IV S2 | — |
| R1.3 | PostgreSQL's loss per added KiB was largest between 1 and 4 KiB. This coincided with the move of document data from the main table into TOAST storage. The documented TOAST mechanism [4] is consistent with this, but its contribution was **neither isolated nor quantified**. | O (coincidence); I (consistency with [4]) | S-IV §E.1; S-V §B | EV-V §2.2–§2.3 | "TOAST caused the decrease"; "because of TOAST" |
| R1.4 | Nesting depth from 1 to 5 changed throughput in C and B by at most 2.3 %, which is of the same order as the repetition spread. No distinct depth effect was established for primary-key access. | O; I | S-IV §E.2; S-V §C | EV-IV §5.2 D1 | "Depth has no effect" in general; extension to nested-field queries |
| R1.5 | At 16 KiB, depth 3 had the lowest median throughput in all three workloads for both systems; the pattern is non-monotonic and its cause is **undetermined** | O | S-IV §E.2; S-V §C; S-VI §B | EV-IV §5.2 D1a | Any cause; "depth-3 penalty" |
| R1.6 | For updates, depth is confounded with the update-path length, and the size pattern in Workload A is non-monotonic with all three 16 KiB cells inconclusive. The effect of size and depth on updates is therefore **only partly** characterized. | O; I | S-III §D; S-IV §E; S-V §C, §G | EV-VI F6, F3 | "Depth slows updates" or similar attributions |
| R1.7 | **Insertion: not answered.** Loading was untimed and E3 was not executed. | O | S-I §F; S-III §A; S-V §G; S-VI §A | EV-VI A3, A4 | Any statement about insertion speed |

### RQ2: How do different indexing strategies influence query performance and storage overhead?

| # | Answer element | Label | Evidence | Source | Avoid (X) |
|---|---|---|---|---|---|
| R2.1 | **Not answered.** Alternative indexing strategies were not experimentally evaluated: only the primary-key index existed in E1, and E2 was not executed. | O | S-I §F; S-III §A; S-V §G; S-VI §A | EV-VI A2, A4 | Any index or storage-overhead finding, including inference from the E1 storage diagnostics (EV-V G6) |

### RQ3: How do different read-to-update workload ratios affect performance?

**Overall status:** answered for the three tested ratios only (100:0, 95:5, 50:50), primary-key operations, one client (S-V §G).

| # | Answer element | Label | Evidence | Source | Avoid (X) |
|---|---|---|---|---|---|
| R3.1 | At 100:0 and 95:5, PostgreSQL had higher throughput in all 18 cells and in all 54 paired repetitions | O | S-IV §B, §C, §G | EV-IV C1–C2, B1 | "PostgreSQL is faster for reads" without stating the conditions |
| R3.2 | At 50:50, the comparison was mixed. PostgreSQL was faster in every repetition in 4 cells (1 and 4 KiB at depths 3 and 5), 5 cells were inconclusive, and no cell had MongoDB faster in every repetition. | O | S-IV §D, §F | EV-IV A2, §6.1 | "MongoDB is faster at 16 KiB for updates" |
| R3.3 | Median throughput ordered A < B < C for both systems at every size and depth | O | S-IV §D | EV-IV A6 | — |
| R3.4 | The change between B and A follows the share of request time spent on updates (15–18 % in B, 75–91 % in A). The systems' update latencies are closer than their read latencies, so the comparison becomes sensitive to the update path. | O (shares, S-IV §D); I (S-V §A) | S-IV §D; S-V §A | EV-V §1 | Any explanation of *why* update latencies differ, such as flush cost, which is unverified (S-V §A) |
| R3.5 | Where between 95:5 and 50:50 the comparison changes cannot be determined from three ratios | I | S-VI §E | EV-VI B2 | Interpolation between ratios |

---

## 2. Main findings (for the conclusion; selected, not exhaustive)

| ID | Finding | Category | Label | Source | Avoid (X) |
|---|---|---|---|---|---|
| MF1 | PostgreSQL JSONB had higher throughput in every read-only and read-mostly cell and repetition | **Consistent** | O | S-IV §B, §C, §G | "PostgreSQL is superior"; dropping the conditions |
| MF2 | PostgreSQL had lower read latency at P50, P95 and P99 in all 27 cells | **Consistent** | O | S-IV §G | — |
| MF3 | In Workload B, PostgreSQL also had lower update latency at all three percentiles in all 9 cells | **Consistent** | O | S-IV §C | Extending this to Workload A |
| MF4 | In Workload A, throughput results were mixed: 4 cells conclusive for PostgreSQL and 5 inconclusive | **Mixed / inconclusive** | O | S-IV §D, §F; Table II | Counting the 16 KiB medians as MongoDB wins |
| MF5 | Workload A update latency depended on the percentile. PostgreSQL was lower at P50 and P95 in 8 of 9 cells but higher at P99 in 4 cells. At 16 KiB, its mean update latency was higher at all depths. | **Mixed (percentile-dependent)** | O | S-IV §D; S-V §D | A single direction for update latency |
| MF6 | Larger documents reduced PostgreSQL's throughput more than MongoDB's, narrowing but not reversing its advantage in C and B | **Consistent (within tested range)** | O; I | S-IV §E.1; S-V §B | Mechanism claims; extrapolation |
| MF7 | Nesting depth had little systematic influence on primary-key access in C and B | **Consistent (small effect)** | O; I | S-IV §E.2; S-V §C | Generalizing to nested-field queries |
| MF8 | The update-latency episodes (25 of 108 runs with updates) and the 16 KiB depth-3 dip | **Unexplained** | O | S-IV §E.2, §F; S-VI §B | Any cause |
| MF9 | Throughput and latency percentiles must be read together. In the single-client closed loop, throughput tracks mean latency, so a heavier tail can outweigh a lower median. | **Interpretation** | I | S-V §D | Ranking the systems on one metric |

---

## 3. Study contributions

| # | Contribution (as supported) | Label | Evidence | Source | Avoid (X) |
|---|---|---|---|---|---|
| C1 | **A controlled comparison framework**, actually used in E1: identical deterministic datasets, identical operation schedules, logically equivalent operations, explicitly configured and verified durability settings, and validation before and after every run, with all 162 runs accepted | O | S-I §G item 1; S-III §C–§H | EV-III §2.3, §5.1–§5.2 | "Fully equivalent conditions" (S-VI §E) |
| C2 | **A factor-based evaluation** of document size and nesting depth for primary-key point reads and updates (E1) | O | S-I §G item 2; S-III §A, §D | — | Including insertion (that is E3) |
| C3 | **A workload-based evaluation** at 100:0, 95:5 and 50:50 (E1) | O | S-I §G item 3; S-III §E | — | "Across workload ratios" without the qualifier |
| C4 | **Variability-aware reporting:** median with range, per-repetition values, explicit inconclusive cells and a documented investigation of the high-variability cells | O | S-I §G item 5; S-III §H; S-IV §F; Table II | EV-III §5.4 | "Statistically robust"; "significant" |
| C5 | **Interpretation that separates observations from documented mechanisms and unverified explanations** (for example, TOAST, the uncompressed WiredTiger cache and the update-time share) | I | S-V §A–§D | EV-V | Overstating it as a mechanism finding |
| C6 | **Indexing evaluation design (E2):** S-I §G item 4 lists it as a contribution | — | S-I §G item 4; S-II §D (index pairing choice only) | — | **Presenting E2 as executed or as a finding.** See gap **G1**: the design is not described in Sections II–VI beyond the pairing choice in S-II §D. |

---

## 4. Future research directions (from EV-VI §G–§H; all proposed, none executed)

Organized for Section VII. Every direction is tied to a limitation (EV-VI ID) or an unanswered RQ.

| Group | FW | Direction | Linked limitation or RQ | Source | Avoid (X) |
|---|---|---|---|---|---|
| **Completing the research design** | FW-1 | Execute E2: secondary-index strategies, query performance, storage overhead and index maintenance under updates | RQ2; EV-VI A2, A4 | S-I §F; S-II §D; S-VI §A | Expected outcomes; detail beyond S-I and S-II (EV-VI Q5) |
| | FW-2 | Execute E3: timed insertion and bulk loading | RQ1 (insertion); EV-VI A3, A4 | S-I §F; S-III §A | Expected outcomes |
| **Broadening access patterns and workloads** | FW-3 | Queries that filter, project or aggregate on nested fields at different depths | EV-VI A1, A5; S-V §C (untested reading) | S-V §C, §F | — |
| | FW-4 | Concurrent clients; additional ratios between 95:5 and 50:50 and beyond; optionally size-changing updates and other durability settings; write-only only if justified (EV-VI Q3) | EV-VI B1–B4, E3; RQ3 (untested ratios) | S-V §A, §D; S-VI §E; [16], [19] | Unjustified write-only claims |
| **Testing generalization** | FW-5 | Datasets beyond memory; cold-cache and controlled-start conditions; equalized or varied cache sizes; recording of cache residency and buffer hit ratios | EV-VI C1–C7 | S-III §I; S-VI §B, §E | — |
| | FW-6 | Bare-metal or another controlled environment, client on a separate host | EV-VI D1–D4 | S-VI §B, §E | Implying E1 is invalid |
| **Strengthening inference** | FW-7 | More repetitions with a suitable statistical analysis; fully balanced engine order; the designed restore/reload control; per-cell or fixed-duration calibration | EV-VI F1–F3, E6, E7, E9 | S-III §H; S-VI §B, §D | Promising significance |
| | FW-8 | Instrument flush timing, disk latency, database internals, power and thermal state, query plans and client-side decoding; run with psycopg preparation disabled | EV-VI E1–E5, E8, C5, C7, F4 | S-VI §B, §C | — |
| **Resolving open observations** | FW-9 | Separate nesting depth from update-path length; add datasets from additional seeds | EV-VI F5, F6, C1 | S-III §D; S-V §C; S-VI §C | — |
| | FW-10 | Investigate the update-latency episodes and the 16 KiB depth-3 dip without assuming a cause | EV-VI F3–F5; RQ1 (depth at 16 KiB) | S-IV §E.2, §F; S-V §C; S-VI §B | Naming a hypothesis as the expected explanation |
| *Optional* | OP-1 | Datasets with **mixed** document sizes, rather than one exact size per dataset | EV-VI C1 (uniform sizes, S-VI §C) | S-VI §C | Marked optional; justified only by C1 |

---

## 5. Conclusion boundaries

### 5.1 Claims the conclusion must avoid (X)
- Overall or universal superiority of either system (S-I §G, last paragraph; S-V §F).
- Any indexing, storage-overhead, insertion or bulk-load finding (RQ2; RQ1 insertion).
- "MongoDB is faster at 16 KiB" or "for update-heavy workloads".
- Any cause for the update-latency episodes or the 16 KiB depth-3 dip.
- "TOAST caused" or "because of TOAST"; claims about WiredTiger cache residency.
- "Statistically significant", "confidence", "robust" or "proven".
- "Verified index scans" or "identical conditions".
- Generalization to concurrent loads, larger-than-memory data, other hardware, bare metal, networked clients, tuned configurations or other durability settings.
- "E2/E3 results", "E2 shows" or "E3 will show".
- Restating Section IV numbers at length. The conclusion should cite a few anchoring values at most.

### 5.2 What remains unanswered
1. RQ2 in full.
2. The insertion part of RQ1.
3. The effect of depth on updates, separated from update-path length.
4. Which system is faster in the five inconclusive Workload A cells, including all of 16 KiB.
5. The causes of the update-latency episodes and of the 16 KiB depth-3 dip.
6. The contribution of TOAST retrieval and decompression, and of driver decoding, to the size dependence.
7. Behavior under concurrency, at untested ratios, beyond memory and outside the WSL2/Docker setup.

---

## 6. Gaps and decisions before drafting

| # | Issue | Decision needed |
|---|---|---|
| **G1** | **S-I promises an E2/E3 design that the paper does not present.** S-I §H says Section III describes "the design of the indexing and insertion experiments", and S-I §G item 4 lists an "indexing evaluation design" as a contribution. Approved S-III only states that E2 and E3 were planned and not executed (§A); S-II §D gives only the index-pairing choice. | (a) Section VII lists only C1–C5 as contributions and frames E2 as future work; S-I is left as is and revisited before assembly. (b) Amend S-I §G item 4 and §H. (c) Add a short E2/E3 design description to S-III. Options (b) and (c) change approved sections. |
| G2 | **Title of Section VII.** S-I §H says it "concludes the paper and outlines directions for future research". | Proposed title: "VII. CONCLUSION AND FUTURE WORK" |
| G3 | **Level of E2 detail in FW-1** (EV-VI Q5) | Keep it at the level of S-I §F and S-II §D |
| G4 | **Optional OP-1** (mixed sizes) is not among FW-1 to FW-10 | Include as optional or omit |
| G5 | **Length.** Conclusions in IEEE papers are usually short. | Proposed target: 700–900 words |

## Addendum (Step 5f, 2026-12-12)

All E2/E3 values in VII repeat values mapped in `section_IV_E2E3_evidence.md` and the Section V addendum: run counts (182; 320 of 324), E3 engine and method patterns (§8), Q2/Q1 results and single-field ratios 1.7–3.8 / 1.1–1.8 (§2), GIN 9–85 × (V addendum), HOT and update overhead (§4), window (§5), depth-5 P99 (§2), sensitivity exceptions (§6). E1 values are unchanged from the reviewed text.
