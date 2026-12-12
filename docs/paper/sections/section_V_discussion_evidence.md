# Section V: Discussion Evidence Sheet (E1)

**Date:** 2026-12-08.
**Purpose:** evidence and argument structure for writing Section V (Discussion). This is not Section V text.
**Scope:** E1 only: primary-key point reads and point updates, with only the primary-key index (PostgreSQL `BIGINT` primary key; MongoDB `_id_`), one client worker, 20,000 documents, in-memory regime. No insertion results, no alternative-indexing results; E2 and E3 were not executed.

---

## 0. Sources, labels and conventions

### 0.1 Sources inspected

| Code | File | Use |
|---|---|---|
| S-I | `01_introduction.md` | RQ1–RQ3, objectives, §F scope |
| S-II | `02_background_related_work.md` | Related work [14]–[19], mechanisms [2]–[13], unified references [1]–[21] |
| S-III | `03_research_methodology.md` | Approved methodology, §I limitations |
| EV-III | `section_III_methodology_evidence.md` | §5.4 variability investigation, §6 limitations L1–L17 and issues U1–U11 |
| S-IV | `04_experimental_results.md` | Approved results text |
| EV-IV | `section_IV_results_evidence.md` | Verified tables T-C, T-B, T-A; §5–§6 |
| RUN | `results/e1/raw/*/run.json` (162) | Read-only re-derivation of the quantities marked **D** below |
| DOC4, DOC5 | Pages of [4] and [5], fetched 2026-12-08 | Verbatim wording checked for the literature-based explanations (§2, §3.1) |
| (not used) | `results_discussion.md` | An older draft. It is superseded by S-IV and is **not** a source: it still contains `[CITATION NEEDED]` markers, old section numbers and "approximately 13.9 GiB of physical RAM" (S-III states 16 GiB installed). |

### 0.2 Labels used for every point

| Label | Meaning |
|---|---|
| **O** | Direct observation, already reported in Section IV (location given) |
| **D** | Derived read-only from the raw records but **not reported in Section IV**. If Section V uses it, it must be introduced there, for example as "derived from the run records", or added to Section IV first. |
| **I** | Interpretation: a reasoned reading of O/D that makes no claim about mechanism |
| **L** | Literature-based explanation: a mechanism documented in [1]–[21], applied to E1 |
| **P** | Plausible but **not demonstrated** in E1: no measurement isolates it |
| **X** | Must not be claimed |

---

## 1. Workload-dependent results: why C and B are consistent and A is not

### 1.1 Observations

| # | Statement | Label | Evidence |
|---|---|---|---|
| W1 | PostgreSQL had higher throughput in all 18 C and B cells and in all 54 repetition pairs | O | S-IV §B, §C; EV-IV C1–C2, B1 |
| W2 | PostgreSQL read latency was lower at P50, P95 and P99 in all 27 cells, including workload A | O | S-IV §B–§D, §G; EV-IV C3, B2, A4 |
| W3 | In A, 4 cells had PostgreSQL faster in every repetition and 5 are inconclusive; no cell had MongoDB faster in every repetition | O | S-IV §D, §F; EV-IV A2, §6.1 |
| W4 | The update-latency gap is narrower than the read-latency gap. In A, the MongoDB/PostgreSQL update P50 ratio is 0.90–1.27, against a read P50 ratio of 1.20–1.47. | D (computed from T-A medians) | EV-IV T-A |
| W5 | **Share of measured time spent in updates** (median of runs), computed as Σ update latency / Σ(read + update latency): B 15–18 % for both engines; A 77–91 % for PostgreSQL and 75–88 % for MongoDB. It is highest at 16 KiB in A (PG 84–91 %). | **O** (reported in S-IV §D as a derived calculation; was D-1) | RUN `statistics.latency.{read,update}.{count,mean_ms}` |
| W6 | Elevated update-latency episodes occurred in 25 of the 108 runs with updates (12 PG A, 11 Mongo A, 2 PG B), clustered in time across both engines. In workload C the only notable variability was one whole-run read-latency shift (MongoDB 16 KiB d1 C rep 3). | O | S-IV §F; S-III §H; EV-III §5.4.2 |

### 1.2 Interpretation (I)

- **Read and update costs explain the pattern arithmetically.** In C, throughput depends only on read latency (W2). In B, updates take about a sixth of the measured time (W5), so the read advantage still dominates. In A, updates take three quarters or more of the time (W5), so throughput depends mainly on update latency, where the gap between the engines is smaller and at 16 KiB d3 reversed at P50 (W4). The direction of the comparison therefore becomes sensitive to the update path.
- **Variability enters through the update path.** The episodes (W6) raise update latency, not read latency (EV-III §5.4.2 item 1). The update-latency episodes affect A more substantially than B, while they do not apply to C, which contains no updates. The notable variability observed in C was a separate whole-run read-latency shift.
- **Framing:** this is an accounting of *where* the time goes. It is not an explanation of *why* update latency differs between the engines or why the episodes occur.

### 1.3 Possible explanations

| Explanation | Label | Support or limit |
|---|---|---|
| Each update waits for a durable commit (PostgreSQL WAL flush with `synchronous_commit` on; MongoDB journal with `j: true`). That makes an update several times slower than a read in both engines (update P50 about 1.1–1.6 ms against read P50 about 0.3–0.5 ms in B). | P (configuration stated in S-III §C) | S-III §C states acknowledgement after the WAL or journal flush. [5] states that WiredTiger "uses a write-ahead log (i.e. journal) in combination with checkpoints to ensure data durability" (DOC5). **No source in [1]–[21] documents the PostgreSQL `synchronous_commit` semantics or MongoDB write-concern `j`**, so this must be phrased as a methodological statement, not a cited mechanism. Flush time was not instrumented (L17). |
| The durability mechanisms and group commit differ between the engines, so update cost need not scale alike | I, grounded in S-III §C ("the underlying mechanisms and group-commit behavior are not identical") | Not measured |
| The WSL2 virtual disk's flush behaviour inflates commit cost for both engines | P | L9; no host disk-latency record (EV-III §5.4.3) |
| Cause of the latency episodes | **X: undetermined** | EV-III §5.4.3: "Not established". Autovacuum, checkpoints and resources do not separate fast and slow repetitions (§5.4.2 items 4–5). |

### 1.4 Literature-based context
- **[16]**: consistency and durability configuration can change measured performance substantially. Use it to argue that the A and B comparisons are conditional on the durability settings chosen, not to explain the E1 numbers.
- **[13]**: a MongoDB update maintains the indexes whose keys it affects. **[10]**: in PostgreSQL, expression indexes are recomputed on non-HOT updates. In E1 only the primary-key index exists, so no secondary-index maintenance enters the update path (I). With secondary indexes (E2), the relative update cost may change (P; no E1 evidence).

---

## 2. Document size

### 2.1 Observations

| # | Statement | Label | Evidence |
|---|---|---|---|
| Z1 | From 1 to 16 KiB in C and B, PG throughput falls 16.5–18.9 % and Mongo throughput 3.3–9.9 %; the PG/Mongo ratio narrows (C 1.45–1.47 → 1.24–1.27; B 1.42–1.43 → 1.27–1.28) | O | S-IV §E.1; EV-IV §5.1, C4, B4 |
| Z2 | Read P50 rises by +19.1 to +21.8 % for PG and +3.1 to +7.5 % for Mongo | O | S-IV §E.1; EV-IV S2 |
| Z3 | **PostgreSQL storage changes form between 1 and 4 KiB.** After load, at 1 KiB the TOAST relation is empty and the heap holds the data (heap 22.8–26.1 MiB; the TOAST relation is 8,192 bytes in every 1 KiB run, a single page, which leaves no room for out-of-line data). At 4 KiB and 16 KiB the heap is 1.2 MiB and almost all data is out of line: TOAST 59.5 MiB (4 KiB) and 197.4–197.5 MiB (16 KiB), below the logical sizes of about 78 MiB and 313 MiB, which indicates compression. | **O** (measured diagnostic, reported in S-IV §E.1; was D-4) | RUN `physical_summary.points.after_load.{heap_main_bytes,toast_total_bytes}` (medians over the 9 runs per size–depth) |
| Z4 | **Step sizes.** PG throughput drops 9.2–11.4 % from 1 to 4 KiB (3 KiB added) and 6.3–10.6 % from 4 to 16 KiB (12 KiB added). Mongo: −1.4 to −3.8 % and +0.1 to −6.5 %. | **O** for the PG steps (reported in S-IV §E.1 as a derived calculation; was D-8); D for the Mongo steps (sheet only) | RUN (medians) |
| Z5 | MongoDB storage after load (`storageSize`): 10.9–11.2, 46.8–47.0 and 188.2–188.6 MiB for 1, 4 and 16 KiB, against BSON `size` 19.9–20.8, 78.5–79.4 and 312.9–313.8 MiB. All are far below the WiredTiger cache maximum of about 2.85 GiB. | D | RUN `physical_summary.points.after_load.{size,storageSize}`; S-III §C |
| Z6 | In A the size pattern is non-monotonic and confounded with large variability; all three 16 KiB A cells are inconclusive | O | S-IV §E.1; EV-IV S3 |

### 2.2 Interpretation (I)
- The narrowing gap is a direct consequence of PostgreSQL's steeper size dependence: PostgreSQL loses more throughput per added KiB, while MongoDB's read path is comparatively insensitive to size in C and B. PostgreSQL still leads at every size in C and B. Section V should not present this as a trend that continues beyond 16 KiB: there is no evidence beyond the tested range.
- The PostgreSQL loss per added KiB is much larger between 1 and 4 KiB than between 4 and 16 KiB (Z4). This coincides with the change from inline to out-of-line storage (Z3). The coincidence is an observation, not a demonstrated cause.

### 2.3 Literature-based explanations (L) and their limits (P)

| Explanation | Citation (verbatim checked 2026-12-08) | Status |
|---|---|---|
| Rows wider than about 2 kB trigger TOAST. Under the default `EXTENDED` strategy, values are first compressed and then moved out of line. | [4]: "triggered only when a row value … is wider than `TOAST_TUPLE_THRESHOLD` bytes (normally 2 kB)"; "Compression will be attempted first, then out-of-line storage if the row is still too big." | **L**, consistent with Z3 |
| Reading a TOASTed document requires fetching the out-of-line value and, if compressed, decompressing it | [4]: "The big values of TOASTed attributes will only be pulled out (if selected at all) at the time the result set is sent to the client"; a compressed datum "must be decompressed before use." E1 reads select the whole `doc` (S-III §C), so the value is always pulled out. | **L** for the mechanism; **P** that it accounts for the throughput difference. No per-component timing; [4] gives no cost figure. |
| MongoDB keeps collection data uncompressed in its internal cache, so in-cache reads do not decompress | [5]: "Collection data in the WiredTiger internal cache is uncompressed … data must be uncompressed to be manipulated by the server." All datasets fit in the cache (Z5; L3). | **L** for the mechanism; **P** that this asymmetry explains MongoDB's flatter size curve. Cache residency of every document is not verified per run. |
| Larger payloads cost more to transfer and to decode in the client driver (JSON text in psycopg; BSON in PyMongo) | No source in [1]–[21] | **P only.** It applies to both engines and cannot be separated from server-side cost (L8). |
| At 16 KiB the PostgreSQL table (about 199 MiB) exceeds `shared_buffers` (128 MB), so some reads may come from the OS page cache | [20] for the default; S-III §I | **P**: buffer hit ratios were not recorded per run. This should be stated as a regime difference, not as a cause. |

**Updates at 4 and 16 KiB (for §1 and §2):**
- **D:** during the measured phase, the PG TOAST relation grows by +18.2–18.3 MiB in B and +43.5–46.7 MiB in A at 4 KiB, and by +60.5–60.6 MiB in B and +122.5–199.4 MiB in A at 16 KiB. At 1 KiB it does not grow.
- **D:** most PG updates are HOT updates (for example, about 29,000–29,400 of about 30,000 in the 4 and 16 KiB A cells).
- **L:** [4] states that "an UPDATE of a row with out-of-line values incurs no TOAST costs if none of the out-of-line values change." By implication, E1 updates, which change the `jsonb` value, do incur TOAST costs at 4 and 16 KiB. [4] does not quantify those costs.
- **X:** do not state that every update rewrites the whole TOASTed value. [4] does not say so explicitly (this was also flagged in the Section III review).

---

## 3. Nesting depth

### 3.1 Observations

| # | Statement | Label | Evidence |
|---|---|---|---|
| N1 | C and B, depth 1 → 5: PG −2.3 to −0.1 % (C), −1.9 to −0.2 % (B); Mongo −1.3 to +0.9 % (C), −2.2 to −1.4 % (B). These are of the order of the median repetition range (1.24 % PG, 1.49 % Mongo). | O | S-IV §E.2; EV-IV §5.2 D1 |
| N2 | At 16 KiB, depth 3 is the lowest of the three depths in all three workloads for both engines. Depth 1 → 3: C PG −1.4 %, Mongo −3.8 %; B PG −3.8 %, Mongo −4.8 %; A PG −36.0 %, Mongo −44.1 %. | O | S-IV §E.2; EV-IV §5.2 D1a |
| N3 | The 16 KiB d3 C and B runs ran at plan positions 139–162, outside the episode clusters. The 16 KiB d3 A runs ran at positions 7–12, inside a cluster, with elevated update latency for 65–100 % of the measured phase. | O (EV) | EV-IV D1a, D2; EV-III §5.4.1 |
| N4 | **Physical size does not single out depth 3 at 16 KiB.** PG total after load is 199.2 / 199.0 / 199.1 MiB (d1/d3/d5); Mongo `storageSize` is 188.6 / 188.2 / 188.3 MiB. | D | RUN after-load sizes |
| N5 | At 1 KiB, the PG heap is larger for nested documents (22.8 MiB at d1 against 26.1 MiB at d3 and d5) with the same logical JSON size, and throughput changes by at most 2.3 %. MongoDB BSON `size` rises slightly with depth (19.9 → 20.8 MiB). | D | RUN after-load sizes |
| N6 | Depth is confounded with the update-path length, because the mutable fields are at the deepest level | O (design) | S-III §D; S-IV §E.2; EV-IV D3 |

### 3.2 Interpretation (I)
- In C, where no updates occur, the depth factor reduces to structural nesting of a document that is always returned whole. The small C differences (N1) are consistent with an access pattern that never navigates into the document on the server. This is **P** as an explanation: E1 contains no query on a nested path, so it cannot test path navigation.
- The 16 KiB d3 dip (N2) is non-monotonic, appears in both engines, and in C and B occurred outside the time clusters (N3). The run records show no gross physical difference that would distinguish it (N4).
- **X: the cause is undetermined.** Section V may list what the records rule out or do not support: physical size, time clustering in C and B, and engine-specific behaviour (the dip appears in both). It must not offer a mechanism. Possible factors not examined include the dataset content generated for this size–depth combination and the host state during those runs. These must be framed as open questions, not explanations.
- Implication for RQ1: within E1's access pattern, nesting depth up to five levels had little systematic influence on primary-key access in C and B. Because depth and update path are confounded (N6), no depth claim about updates is possible.

### 3.3 Literature
- [19] could not separate the effect of nesting in its dataset (S-II §F). E1 controls depth explicitly, but only for whole-document primary-key access. The two results address different access patterns and should not be presented as confirming or contradicting each other.
- [2]: `jsonb` is stored in a decomposed binary format that does not need reparsing. This is context only; E1 does not compare `json` with `jsonb` (that is [14]'s topic).

---

## 4. Throughput and latency read together

| # | Statement | Label | Evidence |
|---|---|---|---|
| T1 | E1 uses a single worker in a closed loop, so throughput and mean latency are related (S-III §G) | O (method) | S-III §G |
| T2 | **The timed request latency covers 99.2–99.9 % of the measured wall time in every cell.** Throughput is therefore almost exactly the reciprocal of the mean per-operation latency; untimed client work between requests is negligible. | D | RUN Σ(count × mean_ms) / `wall_time_s`, median per cell and engine |
| T3 | A, 16 KiB: PG update P50 is lower than Mongo's at d1 and d5, but PG throughput is lower. The **mean** update latency (median of runs) is higher for PG: d1 2.79 against 2.09 ms; d5 2.32 against 2.01 ms; d3 4.61 against 4.13 ms. The tail drives this: P99 8.868 against 6.692 ms, 12.446 against 5.734 ms, and 31.721 against 12.529 ms. | **O** (means reported in S-IV §D as a derived calculation; was D-3); O (P50 and P99: S-IV §D, EV-IV A5) | RUN `latency.update.mean_ms`; EV-IV T-A |
| T4 | A update latency depends on the percentile: PG is lower at P50 and P95 in 8 of 9 cells, but higher at P99 in 4 cells | O | S-IV §D; EV-IV A5, R7 |
| T5 | B: MongoDB's update P95 is 1.70–2.07× PostgreSQL's, against 1.06–1.27× at P50 | O | EV-IV B3 |

**Interpretation (I):**
- Under a closed loop, throughput integrates the whole latency distribution, including the tail. A median latency advantage does not guarantee a throughput advantage when the tail is heavier (T3).
- Conversely, a throughput comparison alone hides *how* operations are delayed: a uniformly slower path and occasional long stalls can give the same throughput.
- P99 matters for applications with latency targets. In A, P99 and throughput tell a different story from P50 in 4 cells. Section V should recommend reading the percentiles together with throughput and should not rank the engines on any single metric.
- With one client, E1 latencies contain no queueing from concurrent clients. The tail reflects the stalls and episodes of a single request stream, not saturation (contrast with [19]; see §5).

**Caution:** the means in T3 are a derived statistic not reported in Section IV, and cell aggregates are medians of per-run values, so they need not be exactly mutually consistent. If T3 is used, report it as "the median of the per-run mean update latencies".

---

## 5. Comparison with prior studies

| Study | Their setup | E1 setup | Relation to E1 | Label |
|---|---|---|---|---|
| **[18] Urnikienė et al.** | PG 17.5 against MongoDB 7.0.14; filtering and analytical **read** queries; mostly non-indexed; **normalized relational schema** in PG; up to 300,000 products; single constrained host; 15 runs per query | PG 19.0 **JSONB** against MongoDB 8.0.18; primary-key point reads and updates; 20,000 documents; 3 repetitions | **Direction-only agreement** for reads (PG faster), but the operations, the PG data representation (normalized tables against JSONB) and the indexing differ. It must not be presented as confirmation. [18] lists write-intensive workloads as future work, and E1's A and B workloads add primary-key update evidence for document storage in both systems. [18] found MongoDB used about 33 % less disk; E1's storage diagnostics are not reported results (see gap G6). | I; do not force |
| **[19] Pandiangan & Tjahjono** | PG 17 JSONB against MongoDB 8.0; 150,346 Yelp documents; containers limited to 2 CPU and 2 GB; **FastAPI layer**; 5–512 virtual users; nested reads plus a mixed read–update workload; 3 repetitions; PG used sequential scans instead of its expression indexes | No application layer; one client; no container limits; synthetic controlled size and depth; primary-key access only | **Different regimes.** [19] found equal performance under light load and a PG advantage beyond saturation, measured through an application stack. E1 measures driver-level requests with one client and sees PG ahead at light load in C and B. The results are **not contradictory**: [19] attributes its findings to complete application stacks, where the API layer may mask database differences at low load (their framing, not tested in E1). Their lower PG P99 under saturation is not comparable with E1's higher PG P99 in 4 A cells, which arises without concurrency. On nesting, [19] could not separate its effect, whereas E1 controls depth for primary-key access only. | I; L for [19]'s own statements |
| **[16] Ferreira et al.** | Cassandra, MongoDB and Redis; YCSB; multi-region; consistency levels | Single node; fixed durability | **Methodological relevance only:** configuration (consistency or durability) strongly affects measured performance, so the E1 update results are conditional on `synchronous_commit` on and `{w: 1, j: true}`. There is no numeric comparison. | L |
| **[17] Fotache et al.** | Distributed Citus and MongoDB; TPC-H; query completion within a timeout | Throughput and latency percentiles | **Metric contrast only:** completion rates and latency/throughput are different measures. Not comparable. | I |
| **[14] Abbasi et al.**, **[15] Zolotukhina** | PostgreSQL only (`json` against `jsonb`; B-tree, GIN and BRIN indexes) | — | **Not comparable** with E1's cross-system results. [15] is relevant to E2 (index maintenance under UPDATE). E1 has no secondary indexes, so it neither supports nor contradicts [15]. | — |

**Positioning claim allowed (I):** E1 adds controlled evidence on size, depth and read-to-update ratio for primary-key access in a direct JSONB–BSON comparison, which S-II §G identifies as absent from the reviewed studies. **X:** "E1 confirms [18]/[19]", or any statement that generalizes beyond primary-key access, one client and the in-memory regime.

---

## 6. Practical implications

### 6.1 Supported, under the tested conditions
(Primary-key access; one client; 20,000 documents in memory; default configurations apart from durability and session settings; WSL2 and Docker on a laptop.)
- For primary-key document retrieval and read-mostly mixes (≤ 5 % updates), PostgreSQL JSONB delivered higher throughput and lower read latency than MongoDB at every tested size and depth. A user with this access pattern has no performance reason, within these conditions, to prefer MongoDB.
- The PostgreSQL advantage shrinks with document size. At 16 KiB it was about 1.24–1.28× in C and B.
- For update-heavy mixes (50 % updates), the choice cannot be made from E1's throughput alone. PostgreSQL was ahead at 1 and 4 KiB in the conclusive cells, the 16 KiB cells were inconclusive, and the tail latency of PostgreSQL updates was higher in 4 cells. Users with tail-latency targets should examine P99 directly.
- Run-to-run variability under update-heavy load was large (ranges up to 54.8 % PG and 40.8 % Mongo). Single-run comparisons of update-heavy workloads can mislead in either direction. This is a methodological implication for practitioners benchmarking their own systems.
- Nesting depth up to five levels did not materially affect primary-key access in C and B.

### 6.2 Not supported (X)
- Any conclusion about secondary indexes, queries on nested fields, aggregation, insertion or bulk loading (E2 and E3 not executed; L1, L2).
- Concurrent workloads, larger-than-memory data, cold caches, other hardware or bare-metal deployments, tuned configurations, or other durability or consistency settings (L3, L4, L7, L9; [16]).
- Which engine is faster for update-heavy 16 KiB documents, or for 1 KiB d1 A and 4 KiB d1 A.
- Universal superiority of either system.

---

## 7. Research-question coverage

| RQ | Part | E1 coverage | Evidence |
|---|---|---|---|
| RQ1 | Read performance against size and depth | **Addressed** for primary-key point reads, one client, in-memory (C, B, A read latency; C throughput) | S-I §F; S-IV §B–§E |
| RQ1 | Update performance against size and depth | **Partly addressed**: primary-key single-field updates under durable acknowledgement. Depth is confounded with the update-path length, and the 16 KiB A results are inconclusive. | S-IV §D–§E; S-III §D |
| RQ1 | Insertion performance | **Not answered**: loading was untimed preparation; E3 not executed | S-III §A; S-I §F; S-II §G |
| RQ2 | Indexing strategies and storage overhead | **Not answered**: E2 not executed; only the primary-key index existed | S-I §F; S-II §G; L1 |
| RQ3 | Read-to-update ratios | **Addressed** for three ratios (100:0, 95:5, 50:50) with primary-key operations. Not covered: write-only or other ratios, concurrency. | S-IV §A–§D |
| Obj. 5 | Patterns and trade-offs | Partly: workload-dependent and percentile-dependent trade-offs for primary-key access only | §6 above |

---

## 8. Derived quantities introduced here and their reporting status

Decision of 2026-12-08: D-1, D-3, D-4 and D-8 were added to Section IV (one or two sentences each; no new table). D-1, D-3 and D-8 are labelled there as calculations from the run records, and D-4 as a measured run diagnostic, with no causal claim. D-2, D-5, D-6, D-7 and D-9 remain in this sheet only; if Section V uses them, it must state that they are derived from the run records.

| ID | Quantity | Values | Raw fields | Status |
|---|---|---|---|---|
| D-1 | Share of measured time in updates | B 15–18 %; A PG 77–91 %, Mongo 75–88 % | `latency.{read,update}.{count,mean_ms}` | **Reported in S-IV §D** (derived) |
| D-2 | Timed latency / wall time | 0.992–0.999 | same plus `wall_time_s` | Sheet only |
| D-3 | A 16 KiB mean update latency (median of runs) | PG 2.79 / 4.61 / 2.32 ms; Mongo 2.09 / 4.13 / 2.01 ms (d1 / d3 / d5) | `latency.update.mean_ms` | **Reported in S-IV §D** (derived) |
| D-4 | PG heap and TOAST after load | 1 KiB: heap 22.8–26.1 MiB, TOAST 8 KiB (one page, no out-of-line data); 4 KiB: 1.2 and 59.5 MiB; 16 KiB: 1.2 and 197.4–197.5 MiB | `physical_summary.points.after_load` | **Reported in S-IV §E.1** (measured diagnostic) |
| D-5 | PG TOAST growth in the measured phase | B: 0 (1 KiB), +18.2–18.3 (4 KiB), +60.5–60.6 MiB (16 KiB); A: 0, +43.5–46.7, +122.5–199.4 MiB | `points.after` − `points.after_warmup` | Sheet only |
| D-6 | PG HOT updates | Most updates HOT (for example, about 29,000–29,400 of about 30,000 at 4 and 16 KiB A); 1 KiB d3 A about 18,300 of 30,500 | `n_tup_upd`, `n_tup_hot_upd` | Sheet only |
| D-7 | MongoDB `size` and `storageSize` after load | §2.1 Z5 | `points.after_load` | Sheet only |
| D-8 | Size steps 1 → 4 and 4 → 16 KiB | §2.1 Z4 | `statistics.throughput_ops_s` | **PG steps reported in S-IV §E.1** (derived); Mongo steps sheet only |
| D-9 | MongoDB checkpoints against phase length | 1 checkpoint: 76 runs, 58.3–95.3 s; 2 checkpoints: 5 runs, 66.2–149.5 s. This is consistent with [5]'s 60 s checkpoint interval and **explains the counts, not the variability.** | `checkpoints_during_measurement`, `wall_time_s` | Sheet only |

All D values were recomputed on 2026-12-08 directly from the 162 `run.json` files (all `accepted`); medians are over the relevant runs.

---

## 9. Limitations to flag in Section V (Section VI to treat them fully)

Section V should refer to these where they bound an interpretation, briefly and without restating Section VI:
- L1/L2 (scope)
- L3/L4 (in-memory regime; caches not equalized; 16 KiB PG table larger than `shared_buffers`)
- L7 (one client)
- L8/L10 (driver decoding; prepared statements in psycopg only)
- L9/L17 (WSL2 flush behaviour; no flush instrumentation)
- L11 (durability mechanisms differ)
- L13 (n = 3; inconclusive cells; cause of variability unknown)
- S-III §D confound (depth and update path)

---

## 10. Evidence gaps and unresolved interpretation issues

| # | Issue | Consequence for Section V |
|---|---|---|
| G1 | **Cause of the update-latency episodes is not established** (EV-III §5.4.3) | State it once and do not speculate beyond "not established" |
| G2 | **Cause of the 16 KiB d3 dip is undetermined** (EV-IV D1a) | Present it as non-monotonic and unexplained; list only what the records rule out (§3.2) |
| G3 | **No citation in [1]–[21] for `synchronous_commit` or MongoDB write-concern `j` semantics** | Describe the durability behaviour as a methodological setting (S-III §C). Adding a source would need approval as [22]+. |
| G4 | **No citation for client-driver decoding cost** (JSON text against BSON) | P only; no citation |
| G5 | **Query plans were not recorded in E1** (the run records contain only `plan_cache_mode: auto`). That both engines used their primary-key index is expected by design but not documented per run, which matters for the contrast with [19]'s sequential scans. | Do not claim "verified index-scan plans"; say "primary-key lookups" only |
| G6 | **Storage diagnostics are not reported results.** The PG total and MongoDB `storageSize` measure different things: PG includes heap, TOAST and indexes; MongoDB `storageSize` excludes indexes. Storage overhead belongs to RQ2 and E2. | Do not compare disk usage with [18]; use D-4 only as context for the TOAST explanation |
| G7 | **Derived quantities** — *resolved 2026-12-08* | D-1, D-3, D-4 and D-8 (PostgreSQL steps) are now in Section IV. D-2, D-5, D-6, D-7, D-9 and the MongoDB size steps remain sheet-only and must be marked as derived if used in Section V. |
| G8 | Buffer hit ratios and cache residency were not recorded per run | Any cache-based explanation stays P |
| G9 | [4] does not quantify TOAST fetch, decompression or update costs | The TOAST explanation can be L for the mechanism and P for its magnitude, never demonstrated |
| G10 | `results_discussion.md` (older draft) conflicts with the approved sections (RAM figure, citation placeholders) | Do not reuse its text without checking it against S-III and S-IV |

---

## 11. Writing notes for Section V

- **Suggested subsections:**
  - A. Workload composition and the role of the update path (§1)
  - B. Document size (§2)
  - C. Nesting depth (§3)
  - D. Reading throughput and latency together (§4)
  - E. Relation to prior studies (§5)
  - F. Practical implications (§6)
  - G. Coverage of the research questions (§7)
- **Interpret, don't repeat.** Cite Section IV values only where an argument needs them. Each paragraph should move from an observation to its interpretation and then to its limit.
- **Mark explanations clearly.** Name each explanation as documented ([4], [5]) or as unverified ("E1 did not measure …"). Never use "because" for a P item.
- **Hedge only where the evidence requires it,** and state the conditions once rather than in every sentence.
- **Avoid** "it is worth noting", "plays a crucial role", "in today's", "overall, these results demonstrate", rhetorical questions and closing summaries that repeat the subsection.

## Addendum (Step 5d, 2026-12-12): V-E to V-H and E2/E3 changes to V-A, V-I to V-K

All E2/E3 numbers repeat values already mapped in `section_IV_E2E3_evidence.md` (§2–§8) unless listed here.

| Text | Value | Source |
|---|---|---|
| MG-1 cost 1.1× (20k) and 1.8× (200k) MG-2; PG-1 1.7–1.9× (16 KiB) and 3.3–3.8× (200k) | | IV evidence §2 |
| MG-1/PG-1 Q2 at 200k d5: MongoDB faster every repetition | PAMA Q2 MMM (ALL), MM (EXCL) | V-E2 |
| GIN within a few percent of PG-2 at 20k 1 KiB | Q2 0.310 vs 0.297, 0.308 vs 0.304; Q1 0.463 vs 0.455, 0.554 vs 0.550 | T-E2 §A |
| GIN 200k d5: Q2 0.747 vs 0.432; Q1 highest indexed (4.331) | | T-E2 §A |
| GIN 9–85 × PG-2 size | 5.750/0.617 = 9.3; 19.094/0.617 = 30.9; 5.594/0.617 = 9.1; 18.547/0.617 = 30.1; 51.812/1.969 = 26.3; 167.992/1.969 = 85.3 | V-E2X sizes |
| Update overhead 0.95–1.06 (excl.), HOT 0.000–0.039, GIN entries changed | | IV evidence §4; DEC D-50 |
| 200k Q1: 200 docs both depths; d5 MMM/MMM, d1 inconclusive; P99 17–20 vs 2–5 ms | | IV evidence §2 |
| E3: batch ratios 2.24–2.72 (MongoDB); 5/6 MG at b1000; COPY 3 PG at b100 + 3 inconclusive; 4 KiB 6/12 inconclusive; 16 KiB PG 5 of 7 conclusive | | IV evidence §8 |
| COPY > INSERT 32/36; index ratios 0.893–1.063; 1 of 9 separated | | IV evidence §8 |
| 25 of 26 rejections MongoDB; median ratio 1.06 | | IV evidence §7 |
| E1 reads: PG faster every paired repetition of C and B; read latency lower at all three percentiles in all 27 cells; ratio 1.42–1.47 → 1.24–1.28 | | existing V-A/V-B text (E1 evidence) |
| 200k 1 KiB full scan PG 58.967 vs MG 184.691; 16 KiB 20k MG faster by 7–10× | 234.616/22.428 = 10.5; 239.891/34.356 = 7.0 | T-E2 §A |
| Scanned volume "same order": 200,000 × 1 KiB ≈ 195 MiB vs 20,000 × 16 KiB ≈ 312 MiB (logical document bytes) | | computed |
| V-H E1-link facts | 9/108; thresholds 1.242 / 1.474 ms; cluster 06:01–06:17, P50 2.88–3.52; Table II reps 610.5, 618.8, 613.2; rep 1 609.5 (P50 1.372) | `docs/e2e3/e1_update_clusters.md`; reviewed draft `05_discussion_E1_link_draft.md` |
| Zolotukhina [15]: GIN costly under UPDATE/INSERT; largest index at largest volume | | Section II-D text (reviewed) |
| Pandiangan and Tjahjono [19]: sequential scans instead of expression indexes | | Section II-F text (reviewed) |
| Raasveldt et al. [24] pitfalls | | `section_II_new_references_evidence.md` |
