# Q9 physical-effects diagnostic — provenance

* **Engine.** A temporary **PostgreSQL 16.15** cluster in Claude's cloud workspace (default
  settings, 2026-12-05). This is **not** the project's PostgreSQL 19.0 container, and the output
  says nothing measured about PostgreSQL 19 or MongoDB 8.0.
* **Inputs.** The real E1 generator documents (20,000), warm-up schedules, restore plan and M2
  `jsonb_set` SQL.
* **What was measured.** `pg_stat_user_tables` counters, relation sizes and row relocation
  (ctid) only. There was **no timing**.
* **Files.**
  * `q9_physical_effects.py`: emits the psql script (usage in its docstring).
  * `q9_pg16_output.txt`: raw output. Columns: label | live | dead | n_tup_upd | hot_upd |
    autovacuum_count | heap bytes | total bytes incl. TOAST | index bytes; then `rows_moved | rows` and the number of documents the warm-up touched.
* **Interpretation.** See `docs/M3_E1_design.md` §8.1. On PostgreSQL 19 the same quantities are
  recorded by every E1 run (`physical_summary`, §8.4).
