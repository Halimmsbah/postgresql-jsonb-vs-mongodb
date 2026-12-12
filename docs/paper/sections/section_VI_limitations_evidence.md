# Section VI: Limitations and Threats to Validity — Evidence Sheet (E1)

**Date:** 2026-12-08.
**Purpose:** source-grounded evidence for drafting Section VI. This is not Section VI text.
**Scope:** limitations of E1 as executed and their consequences for interpreting Sections IV and V. Follow-up work tied to each limitation is kept in §G and §H **for Section VII only** (decision of 2026-12-08, §K). Proposed experiments are **proposals only**; none has been executed. E2 and E3 are designed but not executed.

---

## 0. Sources and conventions

### 0.1 Sources inspected (read in full on 2026-12-08)

| Code | File | Sections used |
|---|---|---|
| S-I | `01_introduction.md` | §D objectives, §E RQ1–RQ3, §F scope, §G contributions, §H paper organization |
| S-III | `03_research_methodology.md` | §A–§I, in particular §I (Methodological Limitations) and §H (Repetition Analysis) |
| S-IV | `04_experimental_results.md` | §A–§G, in particular §D, §E and §F |
| S-V | `05_discussion.md` | §A–§G |
| EV-III | `section_III_methodology_evidence.md` | §1 F1–F10, §2.1–§2.6, §3.1–§3.5, §4.1–§4.5, §5.1–§5.4, §6.1 L1–L17, §6.2 U1–U11 |
| EV-IV | `section_IV_results_evidence.md` | §5.2 (D1a), §6.1–§6.3, §9 R1–R7 |
| EV-V | `section_V_discussion_evidence.md` | §1.3, §2.3, §3.2, §4, §6.2, §8, §9, §10 G1–G10 |

`results_discussion.md` was **not** used.

### 0.2 Format of each limitation entry

Each entry gives:

| Column | What it holds | Class |
|---|---|---|
| **Done / not done** | What E1 did or did not do | **O**, documented observation or design fact |
| **Source** | Exact section | — |
| **Why it limits** | The consequence for interpretation or generalization | **I** |
| **Affects** | The findings or RQs it bounds | **I** |
| **Future work** | The follow-up that would address it | **F**, proposal only |

Claims that must not be made are listed separately per group as **X**.

---

## A. Experimental scope

| ID | Done / not done (O) | Source | Why it limits (I) | Affects (I) | Future work (F) |
|---|---|---|---|---|---|
| **A1** | Only primary-key point reads and point updates were measured: PostgreSQL `SELECT doc … WHERE id = $1`; MongoDB `find_one` on `_id` | S-III §A, §C; EV-III F1, §4.2 | The results describe one access path. They cannot be transferred to operations that locate documents by content. | All of S-IV; S-V §F | FW-3 |
| **A2** | No secondary index existed. PostgreSQL had only the `BIGINT` primary key; MongoDB only `_id_`. No indexing strategy was compared. | S-III §A, §C, §I; S-I §F; EV-III L1 | RQ2 cannot be answered. Update costs in E1 contain no secondary-index maintenance, which [10] and [13] identify as a write cost, so the A and B update results may not hold once indexes exist. | RQ2; S-V §A (update path), §G | FW-1 |
| **A3** | Insertion was not measured: loading (batches of 1,000) was an untimed preparation step before every run | S-III §A, §F step 2; EV-III F10, L2 | The insertion part of RQ1 is unanswered. Load times exist only as untimed preparation and are not results. | RQ1 (insertion); S-V §G | FW-2 |
| **A4** | E2 (secondary-index strategies, query performance, storage overhead) and E3 (bulk insertion) were designed but not executed | S-I §F; S-III §A; EV-III §2.1 | The full research design is only partly realized; Objective 3 and the insertion parts of Objectives 1–2 remain open | RQ2; RQ1 (insertion); S-I §D obj. 1–3, 5 | FW-1, FW-2 |
| **A5** | No query filtered, projected or aggregated on document content, including nested fields. Every read returned the whole document body. | S-III §C; S-V §C, §F | The small depth effect in C and B is valid only for whole-document primary-key access. S-V §C's reading that the server does not navigate the structure could not be tested. | S-IV §E.2; S-V §C | FW-3 |
| **A6** | A normalized relational PostgreSQL baseline was excluded by design | EV-III §2.1 (SPEC §1, §14); **not stated in S-I to S-V** | E1 compares JSONB with BSON only. This matters when relating E1 to [18], whose PostgreSQL data were normalized (S-V §E). | S-V §E | None proposed (design choice); see **Q4** |

**X (scope):**
- Any statement about index performance, storage overhead, insertion or bulk-load speed, nested-field queries or aggregation.
- Presenting E2 or E3 as executed, or presenting their designs as results.

---

## B. Workload and concurrency

| ID | Done / not done (O) | Source | Why it limits (I) | Affects (I) | Future work (F) |
|---|---|---|---|---|---|
| **B1** | One client worker on one persistent connection, closed loop | S-III §G, §I; EV-III §2.3 step 7, L7 | **No contention:** there is no contention or queueing among clients, and no opportunity for commits from different clients to be grouped. **Tail latency is a different quantity:** the P99 values reflect stalls within one request stream (S-V §D), so they cannot be compared with tail latency under saturation, as in [19]. **Throughput is not capacity:** in a closed loop it equals about 1/mean latency (S-V §D), so it says nothing about maximum system throughput or scaling with clients. | S-IV all throughput figures; S-V §D, §E ([19]) | FW-4 |
| **B2** | Only three read-to-update ratios were tested: 100:0, 95:5 and 50:50, at 20 operations per block | S-III §E; S-V §G | **Shape of the transition unknown:** the comparison changed between 95:5 and 50:50 (S-V §A), but where and how it changes cannot be located from three points. **Coverage:** ratios between 95:5 and 50:50 and above 50 % updates are untested. | RQ3; S-V §A, §G | FW-4 |
| **B3** | No write-only workload; no concurrent workload | S-V §G; S-III §I | Write-dominated behavior is extrapolated nowhere. S-I §E does not explicitly require a write-only mix (see **Q3**). | RQ3 | FW-4 (if justified) |
| **B4** | Updates were single-field, size-invariant modifications (`set_status`, `set_counter`, `increment_counter`), each committed individually | S-III §D, §C; EV-III §4.1 | The results do not cover updates that change document size, replace whole documents or batch several updates per commit. **Durable acknowledgement per update** is part of every measured update (S-V §A). | S-IV §C, §D; S-V §A | FW-4 (varied update types); FW-8 |

**What cannot be inferred from this workload design (I):**
- Behavior under concurrent access or at saturation.
- Throughput capacity.
- Behavior at untested ratios.
- Behavior with size-changing or batched updates.

**X (workload):**
- "PostgreSQL scales better" or "MongoDB scales better".
- Any interpolation of results between 95:5 and 50:50.
- Any statement about write-only workloads.

---

## C. Dataset and cache conditions

| ID | Done / not done (O) | Source | Why it limits (I) | Affects (I) | Future work (F) |
|---|---|---|---|---|---|
| **C1** | 20,000 documents per dataset. Every document has the exact target size (1,024 / 4,096 / 16,384 B), generated with seed 42. The generator also defines a 200,000-document default, but E1 used 20,000 only. | S-III §D; EV-III F5, §4.1, U8 | **Scale:** the results describe small datasets. **One data instance:** each size–depth configuration exists as a single generated dataset, so content-specific effects cannot be separated from configuration effects. S-V §C names the generated content of the 16 KiB d3 configuration as an open question. **Uniform sizes:** real documents vary in size, and E1 does not show what mixed sizes would do. | S-IV §E; S-V §B, §C | FW-5; FW-9 (additional seeds) |
| **C2** | All datasets fit in memory, and measurements ran in a warm-cache regime after a workload-matched warm-up | S-III §I; S-V §F | **Regime:** the results describe in-memory access only; disk-bound reads and cold caches are untested. | S-IV all; S-V §B, §F | FW-5 |
| **C3** | Cache configurations were defaults and not equalized: PostgreSQL `shared_buffers` 128 MB [20]; WiredTiger cache about 2.85 GiB | S-III §C, §I; EV-III L4, §3.3–§3.4 | **Different caching layers:** the two engines served data from differently sized caches under default settings. Part of any difference may reflect configuration rather than storage design. E1 does not separate the two. | S-IV all; S-V §B | FW-5 (cache-size variation) |
| **C4** | The operating-system page cache was not cleared between runs | S-III §I; EV-III L4 | **Starting cache state:** the state at the start of each run depends on preceding runs and is not controlled. | S-IV all | FW-5 (controlled cold/warm starts) |
| **C5** | At 16 KiB, the PostgreSQL table (about 199 MiB) exceeded `shared_buffers` | S-III §I; S-V §B | **Data source unknown:** some 16 KiB PostgreSQL reads may have been served from the OS page cache. Buffer hit ratios were not recorded (EV-V G8), so it is unknown which reads came from where. | S-IV §E.1; S-V §B (size dependence) | FW-5, FW-8 (record hit ratios) |
| **C6** | Warm-up updates persisted into the measured phase (W/2 updates in A, W/20 in B), so the measured phase did not start from a steady state | S-III §F, §I; EV-III §2.3, L5 | **Unknown starting state:** results describe the state after a fixed warm-up, not long-run steady-state behavior. Update churn such as dead tuples or TOAST growth accumulates differently over longer runs. | S-IV §C, §D | FW-5 (longer or steady-state runs) |
| **C7** | Data-to-cache ratio and per-run cache residency were not recorded. Inputs exist (relation and storage sizes, cache settings). | EV-III U4; EV-V G8; S-V §B | **Residency unknown:** whether every document stayed resident in the WiredTiger internal cache or in PostgreSQL's buffers during each run is not established | S-V §B | FW-8 |

**X (data and cache):**
- "All data remained resident in the WiredTiger internal cache." S-V §B states that per-run residency was not verified.
- Any extrapolation beyond 16 KiB or beyond 20,000 documents.
- Treating the cache difference as fair or equal.

---

## D. Execution environment

| ID | Done / not done (O) | Source | Why it limits (I) | Affects (I) | Future work (F) |
|---|---|---|---|---|---|
| **D1** | The benchmark ran on one Lenovo laptop: Ryzen 5 5600H, 16 GiB installed RAM, Windows 11. Both engines ran in Docker Engine inside WSL2 (Ubuntu 24.04.5), not on bare metal. | S-III §B, §I; EV-III §3.1 | **Absolute values:** latencies and throughputs include the cost of virtualization and the WSL2 virtual disk, and may differ on bare metal. **Relative results:** these were obtained with both engines under the same layer, but whether the layer affects them equally is untested. | S-IV absolute values; S-V §A (flush cost) | FW-6 |
| **D2** | No container CPU or memory limits were set. Resources were bounded by the WSL2 VM (6.70 GiB memory, 2 GiB swap, 12 logical CPUs). | S-III §B; EV-III §3.1 | The resource envelope is the VM's, not a defined server configuration, so results cannot be mapped directly to a sized deployment. All runs passed the resource-validity checks: 0 B swap, available memory ≥ 4.75 GiB (EV-III §5.2). | S-IV all | FW-6 |
| **D3** | Client traffic passed through Docker port mappings on `127.0.0.1` | S-III §B, §I; EV-III §3.1 | **Not a networked deployment:** latency includes loopback and Docker networking, and no real network is involved. | S-IV latency values | FW-6 |
| **D4** | The benchmark client and the database ran on the same host | S-III §B (implied by the `127.0.0.1` connection); EV-III §3.1 | **Shared host:** client and server compete for the same CPUs. Client CPU stayed below the flagging threshold in all runs: client CPU above 90 % in 0.0 % of samples (EV-III §5.2). | S-IV all | FW-6 |

**Scope of external validity (I):** the environment does **not** invalidate E1. Both engines ran in the same environment, under the same verified conditions, with the same schedules and validity checks (S-III §B, §H). The limitation concerns **transfer**: the results hold for this virtualized single-host setup. Whether the observed ratios and patterns, as opposed to the absolute values, would persist on bare metal or on networked servers is untested.

**X (environment):**
- "Results would be the same on bare metal."
- "The environment invalidates the results."
- Any statement about cloud or distributed deployments.

---

## E. Measurement and configuration

| ID | Done / not done (O) | Source | Why it limits (I) | Affects (I) | Future work (F) |
|---|---|---|---|---|---|
| **E1** | Latency was client-observed. It includes request transmission, server execution, commit acknowledgement, response transmission and driver decoding (JSON text in psycopg; BSON in PyMongo). | S-III §G, §I; EV-III §4.3, L8 | **Mixed components:** server-side and client-side costs cannot be separated, and part of any engine difference may come from the drivers. S-V §B treats driver decoding as an unmeasured contributor. | S-IV all latencies; S-V §B, §D | FW-8 (component timing) |
| **E2** | psycopg prepared statements on the server after 5 executions (default); PyMongo has no equivalent | S-III §C, §I; EV-III L10 | **Uneven driver defaults:** the PostgreSQL request path differed from MongoDB's in a way not inherent to the storage formats. Its effect was not measured. | S-IV §B–§D | FW-8 (run with preparation disabled, or report both) |
| **E3** | Durability: PostgreSQL `synchronous_commit=on`, MongoDB `{w: 1, j: true}`. Both acknowledge after a WAL or journal flush, but the mechanisms and group-commit behavior differ. | S-III §C, §I; EV-III §3.5, L11 | **Configuration-specific:** update results are conditional on these settings (S-V §A; [16]), and equivalence of the two durability paths is not claimed. No citation in [1]–[21] covers `synchronous_commit` or write-concern semantics (EV-V G3). | S-IV §C, §D; S-V §A | FW-4 (durability variants), FW-8 |
| **E4** | Host-level disk latency and commit-flush timing were not instrumented. Database internals were not sampled continuously during the measured phase. | S-III §G, §I; EV-III §4.5, L17, §5.4.3 | **Episodes cannot be explained:** the update-latency episodes cannot be attributed to an engine-internal or host-level mechanism, and the flush cost suggested in S-V §A remains unverified | S-IV §F; S-V §A | FW-8 |
| **E5** | Power and thermal state of the laptop were not recorded | S-III §I; EV-III U3, L15 | **Host state uncontrolled:** host-state changes such as throttling or power plan can be neither confirmed nor excluded as a factor in the variability | S-IV §F | FW-8 |
| **E6** | The reload protocol was chosen over restore based on mechanisms and on PostgreSQL 16 evidence. The designed 36-run restore/reload control was not run on PostgreSQL 19 or MongoDB 8.0. | S-III §F, §I; EV-III §2.4, L6 | **Protocol untested:** any bias the reload protocol may introduce relative to restore is unmeasured on the tested versions | S-IV all | FW-7 (run the designed control) |
| **E7** | Operation counts were calibrated on one configuration (4 KiB, depth 3), so measured phases lasted 43.6–154.1 s | S-III §E, §I; EV-III §2.5, L12 | **Phase length varies:** cells ran for different durations. A fixed-time effect such as MongoDB's 60 s checkpoint interval [5] falls differently across cells (1 checkpoint in 76 runs, 2 in 5: S-IV §F; interval from [5], quoted in EV-V §8 D-9). | S-IV §F | FW-7 (per-cell or fixed-duration calibration) |
| **E8** | Query plans were not recorded. Only `plan_cache_mode` was logged, so use of the primary-key access path is expected by design but not documented per run. | EV-V G5; EV-III §3.3; **not stated in S-I to S-V** | **Comparison with [19]:** E1 cannot document its plans per run, which matters when comparing it with [19], where plans differed between systems. S-V refers to "primary-key lookups" only. | S-V §E | FW-8 (record plans) |
| **E9** | Engine order within a cell alternated across repetitions (P–M, M–P, P–M); this is not a strict ABBA design | S-III §F; EV-III §2.2 | **Order effects only partly balanced:** PostgreSQL ran first in two of three repetitions. EV-III §5.4.2 item 6 notes that PostgreSQL rep 3, which follows a PostgreSQL run without a container restart, was the slowest PostgreSQL repetition in three cells, a co-occurrence that cannot be separated from chance at n = 3 and is not an explanation. | S-IV §F | FW-7 (balanced order with more repetitions) |

**X (measurement):**
- "Server-side execution time".
- "Verified index scans".
- "Equivalent durability".
- Any cause for the episodes, including flush cost, thermal state or autovacuum.

---

## F. Repetitions and variability

| ID | Done / not done (O) | Source | Why it limits (I) | Affects (I) | Future work (F) |
|---|---|---|---|---|---|
| **F1** | Three repetitions per cell and engine | S-III §H, §I; EV-III §2.6 | **Variation poorly characterized:** small differences, such as depth effects of a few percent, cannot be distinguished from repetition spread | S-IV §E.2; S-V §C | FW-7 |
| **F2** | Median and min–max range were used descriptively; no inferential tests and no significance claims. This deviates from specification §8 (mean, SD, 95 % t-interval, CV). | S-III §H; EV-III §2.6, L16, U5 | **No uncertainty bounds:** conclusions are descriptive, and no confidence statements are possible. The author decision is recorded only in the evidence sheet, not in a repository decision record (U5). | All comparisons | FW-7 |
| **F3** | Seven cells exceeded a 10 % range and were investigated read-only. The variability was located but not explained, and no additional repetitions were run. | S-III §H; S-IV §F; EV-III §5.4 | **Inconclusive cells:** five Workload A cells are inconclusive about which engine is faster (Table II). The 16 KiB update-heavy comparison is unresolved. | S-IV §D, §F; S-V §F, §G | FW-7, FW-10 |
| **F4** | Elevated update-latency episodes occurred in 25 of 108 runs with updates, in both engines, clustered in time. **Cause undetermined.** | S-III §H, §I; S-IV §F; EV-III §5.4.2–§5.4.3 | **Main source of uncertainty:** the episodes drive Workload A variability (S-V §A), so Workload A results carry an uncertainty of unknown origin | S-IV §D, §F; S-V §A, §D | FW-8, FW-10 |
| **F5** | At 16 KiB, depth 3 was the lowest median in all workloads for both engines. **Cause undetermined.** | S-IV §E.2; S-V §C; EV-IV §5.2 D1a | **Depth effect unresolved:** the 16 KiB depth comparison cannot be interpreted until the dip is explained | S-IV §E.2; S-V §C | FW-9, FW-10 |
| **F6** | Depth and the update-path length were varied together, because the mutable fields are at the deepest level | S-III §D, §I; S-V §C; EV-III §4.1 | **Two factors in one:** E1 cannot attribute update-depth differences to nesting or to path length | RQ1 (depth, updates); S-V §C, §G | FW-9 |

**X (variability):**
- "Statistically significant".
- "Confidence interval".
- "The variability was resolved".
- Any cause for F4 or F5, including TOAST, checkpoints, autovacuum, document content or host state.

---

## G. Future work (all proposals; nothing executed) — **reserved for Section VII; not to be drafted in Section VI**

| ID | Proposed follow-up | Addresses | Grounding in existing material | Must not be presented as |
|---|---|---|---|---|
| **FW-1** | **Execute E2.** Compare secondary-index strategies, query performance and storage overhead. The planned pairing is a PostgreSQL expression B-tree index against a MongoDB single-field index (S-II §D), plus GIN operator classes and compound indexes. Measure index maintenance under updates. | A2, A4; RQ2 | S-I §F, §G item 4; S-II §D (pairing as a methodological choice); [2], [9]–[13], [15] | Results or expected outcomes |
| **FW-2** | **Execute E3.** Measure insertion and bulk-loading performance as timed operations. | A3, A4; RQ1 (insertion) | S-I §F; S-III §A | Results |
| **FW-3** | **Add access patterns:** queries that filter or project on nested fields at different depths, and aggregation. This would test S-V §C's unverified reading about whole-document access. | A1, A5 | S-V §C, §F | — |
| **FW-4** | **Extend the workload space:** several concurrent clients; additional read-to-update ratios between 95:5 and 50:50 and beyond; a write-only mix if justified by an application scenario (**Q3**). Optionally add size-changing updates and alternative durability settings. | B1–B4, E3 | S-V §A, §D, §G; [16]; [19] (concurrency regime) | — |
| **FW-5** | **Change the data and cache regime:** larger datasets beyond memory (the generator already defines a 200,000-document default: EV-III §4.1); cold-cache and controlled-start conditions; equalized or systematically varied cache sizes; longer runs toward steady state. Record buffer hit ratios and cache residency. | C1–C7 | S-III §I; EV-III U4, U8 | — |
| **FW-6** | **Repeat on bare metal or another controlled environment**, ideally with the client on a separate host, to test whether the relative results persist | D1–D4 | S-III §B, §I | — |
| **FW-7** | **More repetitions and a suitable statistical analysis:** use the specification's planned statistics (mean, SD, t-interval, CV) or a method chosen for the distribution, with a fully balanced engine order. Run the designed 36-run restore/reload control. Calibrate per cell or by fixed duration. | F1–F3, E6, E7, E9 | EV-III §2.4, §2.6 (SPEC §8) | — |
| **FW-8** | **Instrument the measured phase:** per-operation commit-flush timing, host-level disk latency, continuous sampling of database internals, power and thermal state, query plans, and client-side decode timing separated from server time. Also run with psycopg preparation disabled. | E1–E5, E8, C5, C7, F4 | EV-III §5.4.3 (instrumentation gaps); EV-V G3–G5, G8 | — |
| **FW-9** | **Separate nesting depth from update-path length,** for example by placing the mutable fields at a fixed path at every depth. Add datasets from **additional seeds** so that content-specific effects (S-V §C) can be distinguished from size–depth effects. | F5, F6, C1 | S-III §D; S-V §C; EV-III §4.1 | — |
| **FW-10** | **Investigate the update-latency episodes and the 16 KiB depth-3 dip without assuming a cause.** Repeat the affected cells in a different run order and on fresh state, with the FW-8 instrumentation, and test the factors listed in S-V §C as open questions. | F3–F5 | EV-III §5.4; EV-IV D1a; S-V §C | An explanation, or a hypothesis presented as expected |

---

## H. Limitation → future-work mapping (concise)

| Limitation group | IDs | Future work |
|---|---|---|
| Scope | A1–A5 | FW-1 (E2), FW-2 (E3), FW-3 |
| Workload and concurrency | B1–B4 | FW-4 |
| Data and cache | C1–C7 | FW-5, FW-8, FW-9 |
| Environment | D1–D4 | FW-6 |
| Measurement and configuration | E1–E9 | FW-7, FW-8, FW-4 (durability) |
| Repetitions and variability | F1–F6 | FW-7, FW-8, FW-9, FW-10 |

---

## I. Already acknowledged in Sections III and V (avoid repetition)

| Limitation | Where already stated | Recommendation for Section VI |
|---|---|---|
| Primary-key only; no indexing; no insertion; single client | S-III §I ¶1; S-V §F, §G | Consolidate in one sentence and refer back; spend Section VI's space on consequences and FW |
| 20,000 documents; in memory; warm cache; caches not equalized; OS page cache; 16 KiB > `shared_buffers` | S-III §I ¶2; S-V §B (cache regime, residency) | Refer to S-III §I; add only the consequence (C1–C7 "Why it limits") |
| Warm-up updates persisted | S-III §F, §I | One clause |
| WSL2, Docker, `127.0.0.1` | S-III §B, §I | Add the external-validity framing (§D above), which is not yet stated |
| Driver decoding; prepared statements; durability mechanisms | S-III §I; S-V §A, §B | Refer back; add the consequence for engine attribution |
| Calibration on one configuration; reload not compared | S-III §E, §I | Brief; add FW-7 |
| Depth and update-path confound | S-III §D, §I; S-IV §E.2; S-V §C, §G | Do not re-explain; link to FW-9 |
| Three repetitions; cause of variability undetermined; flush and disk not instrumented; power and thermal not recorded | S-III §H, §I; S-IV §F; S-V §A | Brief; add FW-7, FW-8 and FW-10 |
| Deviation from specification statistics | S-III §H | Do not repeat in detail |
| 16 KiB d3 dip undetermined | S-IV §E.2; S-V §C | Brief; FW-9 and FW-10 |
| TOAST contribution not isolated; WiredTiger residency not verified | S-V §B | Do not repeat; FW-8 covers it |
| Concurrency tails not comparable with [19] | S-V §D, §E | Do not repeat |

**Not yet stated anywhere in Sections I–V** (new material for Section VI):
- B2 (shape of the transition between ratios).
- B4 (size-invariant, single-commit updates).
- C1 (single generated dataset per configuration; uniform document sizes).
- C7 (cache residency not recorded).
- D4 (client co-located with server).
- E7 (fixed-time effects across cells of unequal duration).
- E8 (plans not recorded).
- E9 (order not strict ABBA, as a limitation rather than a design statement).
- The external-validity framing in §D.

---

## J. Evidence gaps and author decisions needed before drafting

| # | Issue | Decision needed |
|---|---|---|
| **Q1** | **Resolved 2026-12-08: future work stays in Section VII (S-I §H unchanged).** Original issue — **Section numbering conflict.** S-I §H says that "Section VI addresses threats to validity and the limitations of the study. Finally, Section VII concludes the paper and outlines directions for future research." The requested title, "Limitations and Future Work", places future work in Section VI. | Either (a) keep S-I §H: Section VI covers limitations and threats to validity, and future work moves to Section VII; or (b) retitle Section VI and amend S-I §H, which would change an approved section and needs your approval |
| **Q2** | **Resolved 2026-12-08: use a validity mapping (§L).** Original issue — **Threats-to-validity framing.** S-I §H promises "threats to validity". The sheet is grouped by topic, A–F. | Whether to also map the IDs to internal, construct and external validity (possible: internal = E6, E9, F1–F5, C4, C6; construct = E1, E2, E3, F6, A6; external = A1–A5, B1–B4, C1–C3, C5, D1–D4) |
| **Q3** | **Write-only workload.** RQ3 concerns "read-to-update ratios". No approved section motivates a write-only mix. | Include it in FW-4 only "if justified" (current wording), or omit it |
| **Q4** | **A6 and E8 are documented only in the evidence sheets** (the normalized baseline excluded by design; plans not recorded), not in S-I to S-V | Whether Section VI should state them. Both are factual; E8 bears on the [19] comparison. |
| **Q5** | **The E2 design details** in FW-1 (expression B-tree against single-field index, GIN, compound) come from S-II §D's stated pairing. Specification §6 is not an approved paper section. | Keep FW-1 at the S-I and S-II level of detail, or approve citing more of the E2 design |
| **Q6** | **Median and range decision not in a repository decision record** (EV-III U5) | No effect on Section VI text; optionally record the decision in the repository later |
| **Q7** | **No citation in [1]–[21]** for durability semantics (`synchronous_commit`, `j: true`), driver decoding cost, or statistical methods for FW-7 | Section VI can be written without new references. Adding any would require approval as [22]+. |
| **Q8** | **Host facts not in run records.** The laptop model, 16 GiB installed RAM and Windows version come from a read-only host query (EV-III U10). | Already used in S-III §B; no new decision, but cite them as host specifications |

---

## K. Author decisions of 2026-12-08

1. **Title:** Section VI is "Limitations and Threats to Validity". It covers limitations and threats to validity only, consistent with S-I §H.
2. **No amendment** to Section I or any other approved section.
3. **No future-work subsections** in Section VI. A limitation may be linked briefly to its *implication*, but proposed experiments and research directions (FW-1 to FW-10, §G–§H) are reserved for Section VII.
4. **Structure:** limitations are organized by validity type where appropriate (§L), avoiding repetition of S-III §I and S-V.
5. **No new references** and no unsupported claims.

Still open, to be settled in the outline or the draft: Q3 is moot for Section VI (it concerns future work); **Q4** (whether to state A6 and E8) and **Q5** (E2 detail, Section VII only) remain.

---

## L. Mapping to validity types (for Section VI)

The mapping follows the common distinction between internal, construct, statistical-conclusion and external validity. No reference is cited for the framework itself (Q7); it is used as an organizing device only.

| Validity type | Question it answers for E1 | Limitation IDs | Already stated (refer back) | New in Section VI |
|---|---|---|---|---|
| **Scope of evidence** (not a threat; what E1 does not answer) | Which RQ parts and operations have no evidence? | A1–A5, B3; A6 (if Q4 = yes) | S-I §F; S-III §A, §I; S-V §F, §G | Only a consolidating sentence; A6 if approved |
| **Internal validity** | Could factors other than engine, size, depth and workload have produced the observed differences? | F4, F5 (unexplained episodes and dip); C3 (default caches not equalized); C4 (OS page cache); C6 (warm-up state); E4, E5 (uninstrumented host and flush factors); E6 (reload not compared); E7 (unequal phase durations against fixed-time events); E9 (engine order); D4 (co-located client) | S-III §F, §I; S-IV §F; S-V §A, §C | E7, E9 (as a threat), D4; the consequence that the Workload A comparison carries uncertainty of unknown origin |
| **Construct validity** | Do the measures and factors represent what the RQs refer to? | E1 (client-observed latency, driver decoding); E2 (prepared statements); E3 (durability not equivalent); F6 (depth combined with update-path length); B1 (closed-loop throughput is not capacity); B4 (size-invariant, individually committed updates); E8 (access path not recorded, if Q4 = yes); C1 (uniform sizes and one generated instance per configuration) | S-III §C, §D, §G, §I; S-V §A–§D | B1 as a construct issue, B4, C1, E8 |
| **Statistical-conclusion validity** | How far can the descriptive comparisons be trusted? | F1 (n = 3), F2 (median and range, no inference, deviation from spec §8), F3 (seven high-variability cells, five inconclusive) | S-III §H, §I; S-IV §F | Consequence: differences of a few percent (depth in C and B) are below what three repetitions can resolve; inconclusive cells remain so |
| **External validity** | To which settings do the results transfer? | B1, B2 (concurrency, ratios); C1, C2, C5, C7 (scale, in-memory regime, residency); D1–D3 (WSL2, Docker, loopback, single laptop); E3 (durability settings, [16]) | S-III §B, §I; S-V §B, §F | The external-validity framing (§D above): the environment limits transfer and does not invalidate the comparison; B2 (shape of the transition); C7 |

**Placement rule:** each limitation appears under **one** validity type. Where an ID could fit two, it is placed by its main consequence:
- **B1:** under construct validity for its throughput meaning, and named once under external validity for concurrency.
- **E3:** under construct validity for non-equivalence, and named once under external validity for configuration dependence.


## Addendum (Step 5e, 2026-12-12): E2/E3 limitations

| Text | Source |
|---|---|
| Untested query/index/update kinds; E2 grid (2 sizes × 2 depths; 200k only 1 KiB) | DEC D-02, D-09, D-27; Section III-J/K |
| Window: 51 runs, orders 29–79, disk writes/await; 200k d5 two of three baselines in window; 0.65–0.72 | DEC D-40, D-44; IV evidence §4–§5 |
| 15 of 18 groups unequal counts; index effect only for 3 groups | DEC D-43; IV evidence §8 |
| 86/320 runs 4.7–10.0 s in 16 cells; check not applicable to 9 / 7 cells | DEC D-49; `scripts/e2e3_verify_e3_short_runs.py` |
| 25 of 26 rejections MongoDB; n = 0 and n = 2 cells; median ratio 1.06 | DEC D-48; T-E3S |
| `track_wal_io_timing` on for E2/E3 only | DEC D-20 |
| Baseline plan shapes (Seq Scan + Sort vs `_id_` walk without SORT) | DEC D-26, D-31 |
| PG-GIN containment form vs path extraction | RAW-E2 `query_examples` |
| Update overhead median only; GIN indexes updated fields | DEC D-50 |
| E3 timer includes serialization; MB/s on compact JSON bytes | DEC D-15, D-17 |
| Repetitions: E2 5 / 3, E3 3 | DEC D-34 |
| E2 inconclusive 8 (all) / 4 (excl.); E3 13 of 35 | IV evidence §6, §8 |
