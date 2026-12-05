# M3 Experiment E1: Q9 resolution (warm-up state handling)

| | |
|---|---|
| Approver | Abdelhalim Msbah |
| Date | 2026-12-06 |
| Question | Q9: which state the measured phase starts from after the warm-up (`restore` or `reload`) |
| Supersedes | the "unresolved" status of Q9 in `docs/decisions/M3_E1_decisions_Q1-Q10.md` (2026-12-05) |
| Gate | `config/e1_q9_resolution.json`, written by `python -m bench.e1 approve-q9-resolution`; it stores the SHA-256 of this file, so any edit to this file blocks measured runs again |

## Decision

Q9 resolution: reload

`reload` is the warm-up state-handling mode for every measured E1 run, in both engines and in all
workloads (C, B and A). `restore` remains in the code but is not used for E1 measured runs.

## Rationale

1. **Fresh, consistently reconstructed dataset.** Reload drops the target, reloads it from the
   generator, re-validates it and re-stabilizes it. Every measured repetition therefore starts
   from a dataset built the same way.
2. **Restore leaves residue.** Restore adds update churn and dead tuples, which can affect storage
   size, autovacuum behaviour and the measurements that follow.
3. **PostgreSQL 16 evidence supports this.** The PostgreSQL 16.15 diagnostic
   (`docs/experiments/E1_Q9/`, design §8.1) showed material table-size growth under restore: about
   +31 % at 4 and 16 KiB, depth 3, workload A. It also left dead tuples above the default
   autovacuum trigger at 1 KiB. This is supporting evidence only. It is not a claim that
   PostgreSQL 19 behaves the same way.
4. **MongoDB restore churn is not established.** MongoDB's behaviour under restore has not been
   measured well enough to justify choosing restore.
5. **Conclusion.** Reload is the more defensible and reproducible baseline for this experiment.

## Requirements of this decision

1. **Same protocol everywhere.** The same reload protocol applies to both engines and to every E1
   repetition, including read-only workload C.
2. **Untimed preparation.** Reload, validation and stabilization stay outside the measured
   interval.
3. **Warm-up after reload.** The warm-up uses the separately seeded warm-up stream (spec §3.2),
   after the reload.
4. **Recorded starting state.** The dataset checksums and the row/document counts are recorded
   before measurement.
5. **Identical counts and schedules.** The measured operation counts and the workload schedules are
   identical across engines: the approved N_w and W, the same seed and the same schedule digests.
6. **Honest limitations.** Cache-state implications and the remaining limitations are documented
   honestly (below).
7. **No 36-run control.** The 36-run restore/reload control (design §8.5) is not run.

Whether the implementation meets each requirement is tracked in
`docs/decisions/M3_E1_decisions_Q1-Q10.md`, section "Q9 resolution: implementation conformance".

## Protocol of every measured run

Requirement 3 was made specific by the approver's choice of a **full warm-up after reload**
(2026-12-06), for consistency with spec v1.3 §3.3. Each measured run, in both engines and all
workloads including C, follows exactly this sequence:

> reload → validate → stabilize → full workload-matched warm-up → measured phase on the same
> session → final-state verification

1. **Reload.** The target is reset and reloaded from the generator, once per run.
2. **Validate.** Metadata, id set and full logical content are checked against the generator.
3. **Stabilize.** PostgreSQL `VACUUM (ANALYZE)` and `CHECKPOINT`; MongoDB `fsync`.
4. **Full workload-matched warm-up.** W operations of the separately seeded warm-up stream (own
   BLAKE2b phase salt), with the same mix as the measured phase: A 50/50, B 95/5, C 100/0. It is
   excluded from the statistics.
5. **Measured phase on the same session.** N operations start immediately after the warm-up.
   Nothing is reset in between: no reload, `VACUUM`, `CHECKPOINT`, `fsync` or reconnect. The
   measured phase starts from a deterministic state: the generator output plus the warm-up's
   updates, identical for both engines.
6. **Final-state verification.** The final logical state must equal a replay of the warm-up and
   measured schedules on the generator.

Steps 1–4 and 6 are untimed.

## Cache state and remaining limitations

* **Cache state at the start of measurement.** The reload replaces the relation or collection,
  so nothing from earlier runs carries over. The caches are then warmed by the full
  workload-matched warm-up, which runs after the load, validation and stabilization and touches
  documents in the same read/update mix as the measured phase.
  * In PostgreSQL, the shared-buffer and OS page-cache contents depend on the table size. At
    16 KiB the table exceeds the default `shared_buffers`, so the cached part differs from 1 and
    4 KiB.
  * In MongoDB, the WiredTiger cache holds what the load inserted and what the warm-up touched.
  * These cache states are engine-specific and are not claimed to be equivalent.
* **Fresh relation; one connection per run.**
  * After the reload the PostgreSQL relation is new: new OID, `pg_stat_*` counters at zero, fresh
    statistics and visibility map.
  * One database session is opened after the reload and used for stabilization, the warm-up and
    the measured phase. It is not reopened between the warm-up and the measured phase. psycopg's
    prepared statements are created during the warm-up, after their auto-prepare threshold of 5
    executions per statement shape (Q10), and are reused in the measured phase.
* **Warm-up churn remains; measured churn adds to it.** The reload removes all churn from before
  the warm-up. The warm-up's own updates (W/2 in A, W/20 in B, none in C) are not undone, so the
  measured phase in A and B starts with their physical effects: dead tuples, TOAST rewrites and
  possible autovacuum activity in PostgreSQL; record versions and checkpoints in MongoDB. The
  measured updates then add their own churn. Both engines receive identical warm-up and measured
  schedules.
  * Autovacuum can overlap the warm-up or the measured phase, for example at 1 KiB in workload A.
    Both are recorded per run (`physical_summary.autovacuum.overlapped_warmup` and
    `overlapped_measurement`; MongoDB checkpoints per window) and reported, not suppressed.
* **Evidence limits.**
  * No PostgreSQL 19 or MongoDB 8.0 measurement of restore versus reload exists.
  * The runs recorded during the incident of 2026-12-05 are quarantined and are not evidence.
  * The decision rests on the mechanisms and on the PostgreSQL 16 diagnostic.
  * The size of any restore bias on PostgreSQL 19 and MongoDB 8.0 remains unknown.
* **Cost.** Each run loads, validates and stabilizes its target once, before its warm-up. This is
  untimed preparation and adds no measured time.
* **Scope.** This resolution concerns only the warm-up state handling in E1. It does not change
  the warm-up or measured schedules, the operation counts (Q3) or any other decision.
