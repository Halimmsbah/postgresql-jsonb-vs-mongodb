# M3 E1 calibration report

| | |
|---|---|
| Date | 2026-12-06 (runs 01:07–01:11 +0200; 2026-12-05 23:07–23:11 UTC) |
| Reference configuration | 4 KiB, depth 3, 20,000 documents, seed 42; target `e1test_s4kb_d3` |
| Warm-up mode | `reload` (Q9 resolution, gate verified) |
| Provisional counts | N = 20,000, W = 2,000 per run |
| Engine order | PostgreSQL → MongoDB for each workload (`calibrate`, rep 1 order) |
| Commands | `python -m bench.e1 calibrate --workload {C,B,A} --provisional-n 20000 --warmup-mode reload` |
| Calibration file | `config/e1_calibration.json`, sha256 (file) `ae37c7fc6250e870524b6ce32ded9212b874b70c799b0a691ebdb1968ceb4121`; `approval: null` |
| Status | **Approved** by Abdelhalim Msbah on 2026-12-06T01:16:59+0200 (`approve-calibration`), using the recorded rates and N_w/W unchanged; calibration content sha256 `f768e74258562c23e88531fb4bafb2640e0fe855204211f85f2e9e994e2bd6bc`. Approved file sha256 `aa4ada8a3f49e0885b7ddb05ecb385ba27f3331c0e4b45b848f09351380ffc4e` (before approval: `ae37c7fc…`). No calibration was rerun and no raw result was changed. |

These are calibration runs, not experimental results. Their rates are inputs to the count formula only.

## Result

| Workload | Mix (reads:updates per 20) | PostgreSQL ops/s | MongoDB ops/s | Slower | N_w | W | Expected slower-engine duration at N_w |
|---|---|---|---|---|---|---|---|
| C | 20:0 | 2822.295 | 2161.939 | mongo | **142,700** | **14,280** | 66.0 s |
| B | 19:1 | 2398.770 | 1859.960 | mongo | **122,760** | **12,280** | 66.0 s |
| A | 10:10 | 1144.004 | 914.231 | mongo | **60,340** | **6,040** | 66.0 s |

## Calculation (independently recomputed)

Formula (Q3): N_w = ⌈60 × slower rate × 1.10⌉ (product rounded to 6 decimals first), rounded up to a multiple of 20; W = max(1000, ⌈N_w/10⌉), rounded up to a multiple of 20.

* **C:** slower = mongo, rate 2161.939052856585 ops/s → 60 × rate × 1.10 = 142687.977489 → ⌈⌉ = 142,688 → multiple of 20: **N_w = 142,700**; ⌈N_w/10⌉ = 14,270 → max(1000, ·) = 14,270 → multiple of 20: **W = 14,280**. Matches the file.
* **B:** slower = mongo, rate 1859.9600684317327 ops/s → 60 × rate × 1.10 = 122757.364516 → ⌈⌉ = 122,758 → multiple of 20: **N_w = 122,760**; ⌈N_w/10⌉ = 12,276 → max(1000, ·) = 12,276 → multiple of 20: **W = 12,280**. Matches the file.
* **A:** slower = mongo, rate 914.2311666779303 ops/s → 60 × rate × 1.10 = 60339.257001 → ⌈⌉ = 60,340 → multiple of 20: **N_w = 60,340**; ⌈N_w/10⌉ = 6,034 → max(1000, ·) = 6,034 → multiple of 20: **W = 6,040**. Matches the file.

## Runs

| Run id | Status | Started / finished | Measured wall time | Throughput | Warnings | Failures |
|---|---|---|---|---|---|---|
| `20261206T010735_calibration_s4kb_d3_C_r1_postgres` | flagged | 2026-12-06T01:07:35+0200 / 2026-12-06T01:08:04+0200 | 7.086 s | 2822.295 ops/s | insufficient duration: 7.1 s < 30 s | none |
| `20261206T010804_calibration_s4kb_d3_C_r1_mongo` | flagged | 2026-12-06T01:08:04+0200 / 2026-12-06T01:08:34+0200 | 9.251 s | 2161.939 ops/s | insufficient duration: 9.3 s < 30 s | none |
| `20261206T010844_calibration_s4kb_d3_B_r1_postgres` | flagged | 2026-12-06T01:08:44+0200 / 2026-12-06T01:09:15+0200 | 8.338 s | 2398.770 ops/s | insufficient duration: 8.3 s < 30 s | none |
| `20261206T010915_calibration_s4kb_d3_B_r1_mongo` | flagged | 2026-12-06T01:09:15+0200 / 2026-12-06T01:09:47+0200 | 10.753 s | 1859.960 ops/s | insufficient duration: 10.8 s < 30 s | none |
| `20261206T010955_calibration_s4kb_d3_A_r1_postgres` | flagged | 2026-12-06T01:09:55+0200 / 2026-12-06T01:10:37+0200 | 17.482 s | 1144.004 ops/s | insufficient duration: 17.5 s < 30 s | none |
| `20261206T011037_calibration_s4kb_d3_A_r1_mongo` | flagged | 2026-12-06T01:10:37+0200 / 2026-12-06T01:11:21+0200 | 21.876 s | 914.231 ops/s | insufficient duration: 21.9 s < 30 s | none |

All six runs are `flagged` only for the expected short duration of provisional runs (< 30 s). None was rejected or aborted. Every run folder's `SHA256SUMS` verifies.

## Checks per run

| Run | Dataset validation (checksum) | Warm-up ops / updates matched | Post-run: updates, sampled reads, final state, tx idle | Final state replayed | Schedule sha256 (warm-up / measure) |
|---|---|---|---|---|---|
| C postgres | True (`f26566eb1d19c5ff…` = expected: True) | 2000 / 0 (True) | True, True, True, True | warmup+measure | `bedd49057832…` / `a29f1782f24f…` |
| C mongo | True (`f26566eb1d19c5ff…` = expected: True) | 2000 / 0 (True) | True, True, True, True | warmup+measure | `bedd49057832…` / `a29f1782f24f…` |
| B postgres | True (`f26566eb1d19c5ff…` = expected: True) | 2000 / 100 (True) | True, True, True, True | warmup+measure | `00c64d77055c…` / `1a038a79f109…` |
| B mongo | True (`f26566eb1d19c5ff…` = expected: True) | 2000 / 100 (True) | True, True, True, True | warmup+measure | `00c64d77055c…` / `1a038a79f109…` |
| A postgres | True (`f26566eb1d19c5ff…` = expected: True) | 2000 / 1000 (True) | True, True, True, True | warmup+measure | `10aed162f7e7…` / `a9c48aed978c…` |
| A mongo | True (`f26566eb1d19c5ff…` = expected: True) | 2000 / 1000 (True) | True, True, True, True | warmup+measure | `10aed162f7e7…` / `a9c48aed978c…` |

For each workload, both engines ran byte-identical warm-up and measured schedules (same digests).

## Environment checks per run

| Run | Docker identity | Docker Desktop | Container transitions | Memory available at start | Swap in/out in window | Min available memory | Client CPU > 90 % share | Monitor samples / cgroup / exit | git |
|---|---|---|---|---|---|---|---|---|---|
| C postgres | verified (dbresearch) | verified_closed | compose stop mongo (rc 0); ready after 0.26 s | 5.56 GiB | 0 / 0 B | 5.54 GiB | 0.0 | 7 / True / 0 | `7352c90`, dirty=True |
| C mongo | verified (dbresearch) | verified_closed | compose stop postgres (rc 0), compose start mongo (rc 0); ready after 1.12 s | 5.61 GiB | 0 / 0 B | 5.45 GiB | 0.0 | 9 / True / 0 | `7352c90`, dirty=True |
| B postgres | verified (dbresearch) | verified_closed | compose stop mongo (rc 0), compose start postgres (rc 0); ready after 1.13 s | 5.68 GiB | 0 / 0 B | 5.58 GiB | 0.0 | 8 / True / 0 | `7352c90`, dirty=True |
| B mongo | verified (dbresearch) | verified_closed | compose stop postgres (rc 0), compose start mongo (rc 0); ready after 0.56 s | 5.60 GiB | 0 / 0 B | 5.42 GiB | 0.0 | 11 / True / 0 | `7352c90`, dirty=True |
| A postgres | verified (dbresearch) | verified_closed | compose stop mongo (rc 0), compose start postgres (rc 0); ready after 1.11 s | 5.66 GiB | 0 / 0 B | 5.54 GiB | 0.0 | 17 / True / 0 | `7352c90`, dirty=True |
| A mongo | verified (dbresearch) | verified_closed | compose stop postgres (rc 0), compose start mongo (rc 0); ready after 0.56 s | 5.59 GiB | 0 / 0 B | 5.40 GiB | 0.0 | 22 / True / 0 | `7352c90`, dirty=True |

Host: AMD Ryzen 5 5600H with Radeon Graphics, 12 logical CPUs, 6.70 GiB, Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39, Python 3.12.3. `git.dirty = true` comes only from untracked files (zip archive, `incidents/`, `results/m2/` files, `config/e1_calibration.json`); tracked files were clean at commit `7352c90`.

## Physical state (diagnostics, untimed)

| Run | Autovacuum overlapped warm-up / measurement (PG) | Checkpoints during warm-up / measurement (Mongo) |
|---|---|---|
| C postgres | False / False | – |
| C mongo | – | None / None |
| B postgres | False / False | – |
| B mongo | – | None / None |
| A postgres | False / False | – |
| A mongo | – | None / None |

**Recording gap (MongoDB checkpoints).** The MongoDB checkpoint counts are `null`: `sessions.MongoE1Session._checkpoints` reads `serverStatus.wiredTiger.transaction["transaction checkpoints"]`, which MongoDB 8.0.18 does not report. A read-only `serverStatus` after calibration shows the counter at `wiredTiger.checkpoint["total succeed number of checkpoints"]` (also `"number of checkpoints started by api"`). This affects only the untimed diagnostic (design §8.4; Q5 stabilization note); it does not affect timing, the post-run checks, the rates or N_w/W. Fixed after calibration (2026-12-06): `_checkpoints` now also reads `wiredTiger.checkpoint["total succeed number of checkpoints"]`, with a unit test. **The six calibration runs above were recorded before the fix and keep their `null` MongoDB checkpoint diagnostics; their raw folders are not altered.** The counter is an untimed diagnostic: it does not change their throughput measurements or the calibrated N_w/W. Runs made after the fix record it.

## Safety and preservation

* Before calibration, a sealed read-only snapshot of the quarantined incident target was taken: `incidents/20261206_pre_calibration_snapshot_e1test_s4kb_d3/` (`SHA256SUMS` verifies).
* Calibration reset and reloaded `e1test_s4kb_d3` in both engines (approved). It now holds calibration workload A's final state and is a calibration-only target.
* After calibration (read-only checks): PostgreSQL `m2test_d3_plan` content md5 `a4bd0178…` and metadata md5 `054b58de…` match the accepted values, its `pg_stat` counters are unchanged; MongoDB `m2test_d3_plan` dbHash `c7faba5e…` and metadata unchanged, 0 writes; `benchmark_documents` absent; only the expected three tables/collections exist.
* Incident `MANIFEST.sha256` (59 files) verifies; `results/m2/`, M1/M2 data, `config/`, `docker/`, the zip and `.env` are byte-identical to the session snapshot.
* Containers: the last run left MongoDB running and PostgreSQL stopped; `docker compose … start postgres` (allowlisted) restored both to running.

## Notes for the approval decision

* The provisional runs were 7–22 s, so each rate comes from one short run per engine. The 1.10 margin in the formula is the approved allowance for this.
* At the calibrated N_w the slower engine (MongoDB in all three workloads) should need about 66 s; PostgreSQL proportionally less (about C: 51 s, B: 51 s, A: 53 s) at these rates. Runs in other cells (1/16 KiB, other depths) will be longer or shorter; runs under 30 s are flagged.
* Approved on 2026-12-06 (see the header table). Measured runs read N_w/W only from the approved file.
