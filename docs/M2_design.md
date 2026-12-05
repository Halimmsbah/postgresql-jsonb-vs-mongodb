# M2 – Design: Database Loading, Equivalence and Storage Inspection

Status: implemented (bench/db v0.1.3). **M2 measures no time.** No secondary indexes are created.

## Module layout

| Module | Role | Needs a driver? |
|---|---|---|
| `bench/db/base.py` | `DocumentStore` interface, errors, name/reset rules, `batched()` | no |
| `bench/db/connections.py` | settings from env / `.env`, connection factories, secret scrubbing | lazily |
| `bench/db/queries.py` | Q1–Q3 specs, generator ground truth, PostgreSQL SQL and MongoDB filters | no |
| `bench/db/updates.py` | server-side forms of the three M1 updates | no |
| `bench/db/postgres.py` | `PostgresStore` (psycopg 3) | yes (lazy) |
| `bench/db/mongo.py` | `MongoStore` (PyMongo), Int64 `_id` mapping | yes (lazy) |
| `bench/db/loader.py` | streaming loader, metadata, size guard | no |
| `bench/db/equivalence.py` | ID/content/domain/index/query validation, report comparison | no |
| `bench/db/storage.py` | storage report parsers (logical vs physical) | no |
| `bench/db/cli.py` | `python -m bench.db …` | lazily |

Deviation from the suggested structure: `base.py` was added for the shared interface, and the
opt-in integration tests live in one file (`tests/test_db_integration.py`) so they can be run per
engine with one command. A `test_db_cli.py` was added for CLI behaviour.
M1 (`bench.generator`) is unchanged and does not import `bench.db` (tested).

## Adapter interface (`DocumentStore`)

`info, state, prepare(reset), drop_target, write_metadata, read_metadata, write_batch, count,
id_summary, iter_documents(batch_size), get_document, query_ids(spec, depth, form), apply_update,
index_inventory, raw_storage_stats(flush), document_size_metric, close`.

`document_size_metric(id)` returns a `DocumentSizeMetric` that states what it measures
(`engine`, `metric`, `level`, `bytes`, `reflects_compression`, `is_on_disk_storage`):

| Engine | Explicit method | `metric` | `level` | Meaning |
|---|---|---|---|---|
| PostgreSQL | `jsonb_stored_size(id)` | `pg_column_size(doc)` | `stored_value` | bytes of the stored JSONB value, after compression if compressed; excludes tuple header, page and index overhead; not a file size |
| MongoDB | `bson_logical_size(id)` | `$bsonSize` | `logical_bson` | uncompressed BSON of the whole document incl. int64 `_id`; logical, not WiredTiger on-disk size |

`is_on_disk_storage` is always `False` and cannot be set to `True`: neither engine exposes the on-disk
bytes of one document. Physical storage exists only at table/collection level (storage reports).

## Schemas

| | PostgreSQL | MongoDB |
|---|---|---|
| Documents | `benchmark_documents (id BIGINT PRIMARY KEY, doc JSONB NOT NULL)` | collection `benchmark_documents`, `{_id: Int64(id), …body}` |
| Indexes | primary key only (`benchmark_documents_pkey`) | `_id_` only |
| Load metadata | table `benchmark_metadata (target TEXT PK, metadata JSONB, updated_at)` | collection `benchmark_metadata` (`_id` = target name) |

The ID is never embedded in the body. Same numeric ID in both systems. The metadata table /
collection is an addition (deviation) so that a load's status and dataset identity are recorded in the
database next to the data; it is never reset by `--reset` except for the row of the reset target.

## Connections

Credentials only from environment variables (`POSTGRES_*`, `MONGO_INITDB_ROOT_*`), optionally read
from `.env` without overriding the shell and without printing values. Defaults: PostgreSQL
`127.0.0.1:5433`, MongoDB `127.0.0.1:27018`, MongoDB database `benchmark`, `authSource=admin` (the root
user created by `MONGO_INITDB_ROOT_*` lives in `admin`), `directConnection=True`. Connections are built
from keyword arguments, never from URIs with passwords; settings print with `password='***'`; driver
error messages are scrubbed of the password.

## Streaming and batching

`iter_docs(cfg)` → `batched(…, batch_size)` (default 1,000) → `write_batch`. One batch in memory.
Ascending ID order in both systems.

* PostgreSQL: `COPY "t" (id, doc) FROM STDIN` per batch (text format, canonical compact JSON from
  `bench.generator.dumps`), one transaction per batch.
* MongoDB: `insert_many(docs, ordered=True)` per batch, server-default write concern. Since v0.1.3,
  `MongoStore(..., write_concern=WriteConcern(...))` applies an explicit write concern to the document and
  metadata collections; the loader then records it (`write_concern`, and the `method` text names it). This is
  used only by M3 E1 (`{w: 1, j: true}`); without it, behaviour and metadata are exactly those of v0.1.2.
* A short write, duplicate key or driver error stops the load; metadata status becomes `failed` with
  the error; nothing is skipped. The load method and batch size are recorded in metadata.

## Data safety and reset

* `load` refuses if the target holds any document **or** metadata (including a failed load).
* `--reset` drops only the named target (and its metadata row), and only if the name is
  `benchmark_documents` or starts with `m2test_` or (v0.1.3) `e1test_` (M3 E1 targets). Databases, volumes
  and other objects are never touched.
* Protected names (v0.1.3): `m2test_d3_plan` is retained M2 validation evidence and can never be reset
  or dropped, although its prefix would allow it (`PROTECTED_NAMES` in `bench/db/base.py`). The refusal
  happens before any driver call.
* Names must match `[a-z_][a-z0-9_]{0,62}`; `benchmark_metadata` cannot be a target.
* Size guard: datasets above 1 GiB of logical JSON need `--allow-large` (blocks 200,000 × 16 KB,
  allows the 20,000-document pilot at every size).
* Integration tests create only `m2test_<random>` objects, drop them afterwards, and check that
  `benchmark_documents` (count + metadata) is unchanged.

## Equivalence strategy

Each engine is validated **against the generator**; then `compare` checks the two reports. The engines
never need to run at the same time.

| Check | How |
|---|---|
| Metadata | status `complete`; dataset name/size/depth/count/seed/generator version match the request |
| IDs | server-side count, min = 0, max = count − 1, distinct = count; MongoDB: every `_id` has `$type: "long"` |
| Content | stream DB and generator in ID order; type-strict canonical form (sorted keys, tagged types) so JSONB key reordering is harmless and `1`, `true`, `1.0` stay different; missing / unexpected IDs listed |
| Shape and domains | exact depth, deep fields only at the deepest level, status/counter in M1 domains, compact JSON size = target |
| Checksums | SHA-256 over `id<TAB>canonical_json` lines: `full` and `stable` (without status/counter, for updated data) |
| Indexes | inventory must be primary key / `_id_` only |
| Queries | every Q1/Q2/Q3 parameter from `make_params` + 4 Q3 digit-boundary ranges; ID lists must equal the generator ground truth; PostgreSQL checked in both `path` and `containment` (`@>`) forms |

## Query definitions

| | PostgreSQL | MongoDB |
|---|---|---|
| Q1 | `(doc #>> '{…,category}'::text[]) COLLATE "C" = $1` (or `doc @> $1::jsonb`) | `{"…category": X}` (simple/binary collation) |
| Q2 | both equalities, each `COLLATE "C"` (or one `@>` with both fields) | `{"…category": X, "…region": Y}` |
| Q3 | `(doc #> '{…,score}'::text[])::numeric >= $1 AND … < $2` | `{"…score": {"$gte": lo, "$lt": hi}}` |

**Path literal, value parameters (v0.1.2).** The JSON path is embedded in the SQL as a `text[]` literal;
only the compared values are bind parameters. The path comes only from `field_path()` and every element
must match `[a-z][a-z0-9_]*` before it is quoted (`pg_path_literal`), so no external input reaches the
SQL text. Reason: PostgreSQL uses an expression index only when the query expression equals the index
expression. With the path as a parameter, the B-tree expression indexes were used under custom plans but
not under generic prepared plans (Seq Scan); with the literal path they were used under both
(EXPLAIN evidence on PostgreSQL 16.15, repeated on the project's PostgreSQL 19.0 on 2026-12-05 with the
same result; both in `docs/experiments/D3/`).

**Single source of expressions.** `pg_text_expr()` and `pg_score_expr()` build the expressions used by
the queries and by `pg_btree_index_expressions()` / `pg_btree_index_ddl()` for the M3 strategies
P3 (`category`), P4 (`category`, `region`), P5 (`score`), so query and index expressions are identical by
construction (unit-tested for depths 1, 3, 5). M2 itself still creates no secondary indexes.

**Binary collation.** Text equalities use `COLLATE "C"` so PostgreSQL compares bytes like MongoDB's
default simple collation; equality results are unchanged. The same experiment shows a query without
`COLLATE "C"` does not use the C-collated index. Q3 never uses `#>>` (text). The boundary ranges `[9000, 11000)`, `[99000, 101000)`, `[999000, 1000000)`
return different rows under string comparison, so a lexicographic implementation fails validation
(proved by a unit test with a deliberately wrong store).

## Storage measurement

PostgreSQL: `pg_column_size(doc)` total/avg/min/max/p50/p90/p99; values classified as inline or
out-of-line and compressed or not (`pg_column_compression`, `pg_column_toast_chunk_id` – PostgreSQL 17+);
compression methods; heap, table (incl. TOAST), index and total relation sizes; TOAST relation size,
chunk count and chunk bytes; `default_toast_compression`, `block_size`, table reloptions.

MongoDB: `$bsonSize` total/avg/min/max with `_id` and body-only (`−13 B` per int64 `_id`);
`$collStats` storageStats (`size`, `storageSize`, `freeStorageSize`, `totalIndexSize`, `indexSizes`,
`totalSize`); `dbStats` (`dataSize`, `storageSize`, `indexSize`, `totalSize`); WiredTiger
`block_compressor`, file size and reusable bytes. `fsync` (no lock) runs first so WiredTiger file
sizes are not stale (`--no-fsync` to skip).

Per-document metrics (`document_size_metric`) are not part of the storage report and are never
described as physical. Logical JSON bytes come from the generator definition (count × target size); `doc::text` is not used
because JSONB output adds spaces and reorders keys. Physical sizes are reported per engine and are not
claimed to be comparable.

## Updates

`set_status`, `set_counter`, `increment_counter` only (validated against M1 domains before execution).
PostgreSQL: `jsonb_set(doc, path, to_jsonb(...), false)`; increment is one atomic `CASE` expression
mirroring `next_counter`. MongoDB: `$set`; increment is a one-stage update pipeline with `$let/$cond/$mod`
that keeps the value int32. Unit tests evaluate both increment forms against `next_counter` at every
boundary; integration tests compare DB results with M1 `apply_update`.
