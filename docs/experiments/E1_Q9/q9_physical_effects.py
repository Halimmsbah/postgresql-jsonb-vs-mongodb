"""Run from the repository root:
    python docs/experiments/E1_Q9/q9_physical_effects.py SIZE DEPTH WORKLOAD N_W | psql ... -d <scratch database>
Creates and drops the table q9_docs in the database it is piped to (use a scratch database).

Q9 investigation (PostgreSQL 16 in Claude's sandbox): physical side effects of the E1 warm-up
followed by logical restoration, using the real E1 schedules and the M2 server-side update SQL.
Emits a psql script; TEMP-free real table m2q9 in a scratch database. Not a performance measurement."""
import re, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from bench.db.updates import pg_update
from bench.e1.schedule import Schedule, warmup_count
from bench.e1.verify import replay, restore_plan
from bench.generator import dumps, iter_docs, load_config

def render(sql, params):
    def lit(v):
        if isinstance(v, list): return "'{" + ",".join(v) + "}'"
        if isinstance(v, int): return str(v)
        return "'" + str(v).replace("'", "''") + "'"
    return re.sub(r"%\((\w+)\)s", lambda m: lit(params[m.group(1)]), sql).replace("%%", "%")

size, depth, workload, n_meas = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
cfg = load_config(size_kb=size, depth=depth, count=20000)
W = warmup_count(n_meas)
warm = Schedule(cfg.seed, workload, "warmup", cfg.count, cfg.statuses).ops(W)
T = "q9_docs"
o = sys.stdout.write
o(f"DROP TABLE IF EXISTS {T};\nCREATE TABLE {T} (id BIGINT PRIMARY KEY, doc JSONB NOT NULL);\nCOPY {T} (id, doc) FROM STDIN;\n")
for i, b in iter_docs(cfg): o(f"{i}\t{dumps(b)}\n")
o("\\.\n")
o(f"VACUUM (ANALYZE) {T};\nCHECKPOINT;\nCREATE TEMP TABLE ctid_before AS SELECT id, ctid AS old_ctid FROM {T};\n")
stat = (f"SELECT '%s' AS stage, n_live_tup, n_dead_tup, n_tup_upd, n_tup_hot_upd, autovacuum_count, "
        f"pg_relation_size('{T}') AS heap, pg_table_size('{T}') AS table_incl_toast, pg_indexes_size('{T}') AS idx "
        f"FROM pg_stat_user_tables WHERE relname='{T}';\n")
o("SELECT pg_stat_force_next_flush();\n" + stat % "after load+stabilize")
for op in warm:
    if op.kind == "update":
        sql, p = pg_update(T, op.doc_id, op.update_op, op.value, cfg)
        o(render(sql, p) + ";\n")
o("SELECT pg_stat_force_next_flush(); SELECT pg_sleep(1);\n" + stat % f"after warm-up ({sum(x.kind=='update' for x in warm)} updates)")
plan = restore_plan(cfg, replay(cfg, [warm]))
for doc_id, name, value in plan:
    sql, p = pg_update(T, doc_id, name, value, cfg)
    o(render(sql, p) + ";\n")
o("SELECT pg_stat_force_next_flush(); SELECT pg_sleep(1);\n" + stat % f"after restore ({len(plan)} restore updates)")
o(f"SELECT count(*) FILTER (WHERE b.old_ctid <> d.ctid) AS rows_moved, count(*) AS rows FROM ctid_before b JOIN {T} d USING (id);\n")
o(f"SELECT count(DISTINCT id) AS touched_docs FROM (VALUES {','.join('('+str(i)+')' for i in sorted(replay(cfg,[warm])))}) v(id);\n")
o(f"DROP TABLE {T};\n")
