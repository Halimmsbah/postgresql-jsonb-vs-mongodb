# E1 check: time-clustered update-latency elevation (observation only)

Accepted E1 runs with updates (workloads A and B): 108. Typical update P50 (median of all such runs): PostgreSQL 1.242 ms, MongoDB 1.474 ms. Elevated = update P50 > 1.35 × the engine's typical value (same threshold as the E2 check). Runs are in start-time order; a cluster is a run of consecutive elevated runs.

Elevated runs: 9 of 108; clusters: 4.

| cluster | first start | last start | runs | engines | update P50 range (ms) |
|---|---|---|---|---|---|
| 1 | 2026-12-06T06:01:25+0200 | 2026-12-06T06:17:41+0200 | 6 | ['mongo', 'postgres'] | 2.88–3.52 |
| 2 | 2026-12-06T07:13:42+0200 | 2026-12-06T07:13:42+0200 | 1 | ['postgres'] | 2.66–2.66 |
| 3 | 2026-12-06T08:48:22+0200 | 2026-12-06T08:48:22+0200 | 1 | ['postgres'] | 2.51–2.51 |
| 4 | 2026-12-06T09:08:56+0200 | 2026-12-06T09:08:56+0200 | 1 | ['postgres'] | 2.77–2.77 |

## All runs (start time, engine, workload, dataset, update P50 ms, elevated)

| start | engine | wl | dataset | upd P50 | elevated |
|---|---|---|---|---|---|
| 2026-12-06T05:52:02+0200 | postgres | A | s1kb_d5_n20000_seed42 | 1.178 |  |
| 2026-12-06T05:53:27+0200 | mongo | A | s1kb_d5_n20000_seed42 | 1.445 |  |
| 2026-12-06T05:55:13+0200 | mongo | A | s1kb_d5_n20000_seed42 | 1.449 |  |
| 2026-12-06T05:56:44+0200 | postgres | A | s1kb_d5_n20000_seed42 | 1.155 |  |
| 2026-12-06T05:58:04+0200 | postgres | A | s1kb_d5_n20000_seed42 | 1.154 |  |
| 2026-12-06T05:59:32+0200 | mongo | A | s1kb_d5_n20000_seed42 | 1.519 |  |
| 2026-12-06T06:01:25+0200 | postgres | A | s16kb_d3_n20000_seed42 | 2.996 | **yes** |
| 2026-12-06T06:04:49+0200 | mongo | A | s16kb_d3_n20000_seed42 | 2.937 | **yes** |
| 2026-12-06T06:07:52+0200 | mongo | A | s16kb_d3_n20000_seed42 | 3.073 | **yes** |
| 2026-12-06T06:11:02+0200 | postgres | A | s16kb_d3_n20000_seed42 | 3.517 | **yes** |
| 2026-12-06T06:14:23+0200 | postgres | A | s16kb_d3_n20000_seed42 | 3.251 | **yes** |
| 2026-12-06T06:17:41+0200 | mongo | A | s16kb_d3_n20000_seed42 | 2.881 | **yes** |
| 2026-12-06T06:20:26+0200 | postgres | B | s4kb_d1_n20000_seed42 | 1.320 |  |
| 2026-12-06T06:21:43+0200 | mongo | B | s4kb_d1_n20000_seed42 | 1.513 |  |
| 2026-12-06T06:23:13+0200 | mongo | B | s4kb_d1_n20000_seed42 | 1.481 |  |
| 2026-12-06T06:24:42+0200 | postgres | B | s4kb_d1_n20000_seed42 | 1.295 |  |
| 2026-12-06T06:25:56+0200 | postgres | B | s4kb_d1_n20000_seed42 | 1.309 |  |
| 2026-12-06T06:27:08+0200 | mongo | B | s4kb_d1_n20000_seed42 | 1.506 |  |
| 2026-12-06T06:28:40+0200 | postgres | A | s16kb_d5_n20000_seed42 | 1.348 |  |
| 2026-12-06T06:30:50+0200 | mongo | A | s16kb_d5_n20000_seed42 | 1.454 |  |
| 2026-12-06T06:32:47+0200 | mongo | A | s16kb_d5_n20000_seed42 | 1.461 |  |
| 2026-12-06T06:34:49+0200 | postgres | A | s16kb_d5_n20000_seed42 | 1.346 |  |
| 2026-12-06T06:36:53+0200 | postgres | A | s16kb_d5_n20000_seed42 | 1.378 |  |
| 2026-12-06T06:39:04+0200 | mongo | A | s16kb_d5_n20000_seed42 | 1.484 |  |
| 2026-12-06T06:41:05+0200 | postgres | B | s1kb_d1_n20000_seed42 | 1.148 |  |
| 2026-12-06T06:42:10+0200 | mongo | B | s1kb_d1_n20000_seed42 | 1.448 |  |
| 2026-12-06T06:43:36+0200 | mongo | B | s1kb_d1_n20000_seed42 | 1.453 |  |
| 2026-12-06T06:44:59+0200 | postgres | B | s1kb_d1_n20000_seed42 | 1.153 |  |
| 2026-12-06T06:46:04+0200 | postgres | B | s1kb_d1_n20000_seed42 | 1.155 |  |
| 2026-12-06T06:47:06+0200 | mongo | B | s1kb_d1_n20000_seed42 | 1.463 |  |
| 2026-12-06T06:48:32+0200 | postgres | A | s4kb_d5_n20000_seed42 | 1.186 |  |
| 2026-12-06T06:49:52+0200 | mongo | A | s4kb_d5_n20000_seed42 | 1.398 |  |
| 2026-12-06T06:51:29+0200 | mongo | A | s4kb_d5_n20000_seed42 | 1.406 |  |
| 2026-12-06T06:53:05+0200 | postgres | A | s4kb_d5_n20000_seed42 | 1.204 |  |
| 2026-12-06T06:54:27+0200 | postgres | A | s4kb_d5_n20000_seed42 | 1.194 |  |
| 2026-12-06T06:55:46+0200 | mongo | A | s4kb_d5_n20000_seed42 | 1.395 |  |
| 2026-12-06T07:07:53+0200 | postgres | A | s4kb_d1_n20000_seed42 | 1.200 |  |
| 2026-12-06T07:09:07+0200 | mongo | A | s4kb_d1_n20000_seed42 | 1.524 |  |
| 2026-12-06T07:10:59+0200 | mongo | A | s4kb_d1_n20000_seed42 | 1.393 |  |
| 2026-12-06T07:12:27+0200 | postgres | A | s4kb_d1_n20000_seed42 | 1.201 |  |
| 2026-12-06T07:13:42+0200 | postgres | A | s4kb_d1_n20000_seed42 | 2.660 | **yes** |
| 2026-12-06T07:15:42+0200 | mongo | A | s4kb_d1_n20000_seed42 | 1.595 |  |
| 2026-12-06T07:17:44+0200 | postgres | B | s16kb_d1_n20000_seed42 | 1.347 |  |
| 2026-12-06T07:19:15+0200 | mongo | B | s16kb_d1_n20000_seed42 | 1.500 |  |
| 2026-12-06T07:20:57+0200 | mongo | B | s16kb_d1_n20000_seed42 | 1.522 |  |
| 2026-12-06T07:22:38+0200 | postgres | B | s16kb_d1_n20000_seed42 | 1.375 |  |
| 2026-12-06T07:24:10+0200 | postgres | B | s16kb_d1_n20000_seed42 | 1.343 |  |
| 2026-12-06T07:25:39+0200 | mongo | B | s16kb_d1_n20000_seed42 | 1.509 |  |
| 2026-12-06T07:27:22+0200 | postgres | A | s1kb_d3_n20000_seed42 | 1.140 |  |
| 2026-12-06T07:28:33+0200 | mongo | A | s1kb_d3_n20000_seed42 | 1.367 |  |
| 2026-12-06T07:29:57+0200 | mongo | A | s1kb_d3_n20000_seed42 | 1.371 |  |
| 2026-12-06T07:31:19+0200 | postgres | A | s1kb_d3_n20000_seed42 | 1.139 |  |
| 2026-12-06T07:32:30+0200 | postgres | A | s1kb_d3_n20000_seed42 | 1.134 |  |
| 2026-12-06T07:33:37+0200 | mongo | A | s1kb_d3_n20000_seed42 | 1.370 |  |
| 2026-12-06T07:35:01+0200 | postgres | B | s16kb_d5_n20000_seed42 | 1.367 |  |
| 2026-12-06T07:36:42+0200 | mongo | B | s16kb_d5_n20000_seed42 | 1.524 |  |
| 2026-12-06T07:38:36+0200 | mongo | B | s16kb_d5_n20000_seed42 | 1.557 |  |
| 2026-12-06T07:40:25+0200 | postgres | B | s16kb_d5_n20000_seed42 | 1.352 |  |
| 2026-12-06T07:42:05+0200 | postgres | B | s16kb_d5_n20000_seed42 | 1.346 |  |
| 2026-12-06T07:43:42+0200 | mongo | B | s16kb_d5_n20000_seed42 | 1.522 |  |
| 2026-12-06T08:03:05+0200 | postgres | B | s1kb_d3_n20000_seed42 | 1.171 |  |
| 2026-12-06T08:04:15+0200 | mongo | B | s1kb_d3_n20000_seed42 | 1.457 |  |
| 2026-12-06T08:05:44+0200 | mongo | B | s1kb_d3_n20000_seed42 | 1.459 |  |
| 2026-12-06T08:07:12+0200 | postgres | B | s1kb_d3_n20000_seed42 | 1.162 |  |
| 2026-12-06T08:08:21+0200 | postgres | B | s1kb_d3_n20000_seed42 | 1.169 |  |
| 2026-12-06T08:09:29+0200 | mongo | B | s1kb_d3_n20000_seed42 | 1.470 |  |
| 2026-12-06T08:10:59+0200 | postgres | B | s1kb_d5_n20000_seed42 | 1.171 |  |
| 2026-12-06T08:12:13+0200 | mongo | B | s1kb_d5_n20000_seed42 | 1.476 |  |
| 2026-12-06T08:13:47+0200 | mongo | B | s1kb_d5_n20000_seed42 | 1.456 |  |
| 2026-12-06T08:15:19+0200 | postgres | B | s1kb_d5_n20000_seed42 | 1.156 |  |
| 2026-12-06T08:16:32+0200 | postgres | B | s1kb_d5_n20000_seed42 | 1.158 |  |
| 2026-12-06T08:17:42+0200 | mongo | B | s1kb_d5_n20000_seed42 | 1.467 |  |
| 2026-12-06T08:19:16+0200 | postgres | B | s4kb_d3_n20000_seed42 | 1.261 |  |
| 2026-12-06T08:20:35+0200 | mongo | B | s4kb_d3_n20000_seed42 | 1.497 |  |
| 2026-12-06T08:22:10+0200 | mongo | B | s4kb_d3_n20000_seed42 | 1.485 |  |
| 2026-12-06T08:23:43+0200 | postgres | B | s4kb_d3_n20000_seed42 | 1.242 |  |
| 2026-12-06T08:25:01+0200 | postgres | B | s4kb_d3_n20000_seed42 | 1.230 |  |
| 2026-12-06T08:26:16+0200 | mongo | B | s4kb_d3_n20000_seed42 | 1.514 |  |
| 2026-12-06T08:43:31+0200 | postgres | A | s1kb_d1_n20000_seed42 | 1.131 |  |
| 2026-12-06T08:44:37+0200 | mongo | A | s1kb_d1_n20000_seed42 | 1.351 |  |
| 2026-12-06T08:45:57+0200 | mongo | A | s1kb_d1_n20000_seed42 | 1.361 |  |
| 2026-12-06T08:47:15+0200 | postgres | A | s1kb_d1_n20000_seed42 | 1.134 |  |
| 2026-12-06T08:48:22+0200 | postgres | A | s1kb_d1_n20000_seed42 | 2.510 | **yes** |
| 2026-12-06T08:50:20+0200 | mongo | A | s1kb_d1_n20000_seed42 | 1.423 |  |
| 2026-12-06T08:51:54+0200 | postgres | B | s4kb_d5_n20000_seed42 | 1.246 |  |
| 2026-12-06T08:53:17+0200 | mongo | B | s4kb_d5_n20000_seed42 | 1.496 |  |
| 2026-12-06T08:54:56+0200 | mongo | B | s4kb_d5_n20000_seed42 | 1.504 |  |
| 2026-12-06T08:56:33+0200 | postgres | B | s4kb_d5_n20000_seed42 | 1.254 |  |
| 2026-12-06T08:57:56+0200 | postgres | B | s4kb_d5_n20000_seed42 | 1.242 |  |
| 2026-12-06T08:59:15+0200 | mongo | B | s4kb_d5_n20000_seed42 | 1.521 |  |
| 2026-12-06T09:00:55+0200 | postgres | A | s16kb_d1_n20000_seed42 | 1.372 |  |
| 2026-12-06T09:03:13+0200 | mongo | A | s16kb_d1_n20000_seed42 | 1.587 |  |
| 2026-12-06T09:05:24+0200 | mongo | A | s16kb_d1_n20000_seed42 | 1.426 |  |
| 2026-12-06T09:07:07+0200 | postgres | A | s16kb_d1_n20000_seed42 | 1.346 |  |
| 2026-12-06T09:08:56+0200 | postgres | A | s16kb_d1_n20000_seed42 | 2.772 | **yes** |
| 2026-12-06T09:11:13+0200 | mongo | A | s16kb_d1_n20000_seed42 | 1.472 |  |
| 2026-12-06T09:21:52+0200 | postgres | A | s4kb_d3_n20000_seed42 | 1.204 |  |
| 2026-12-06T09:23:09+0200 | mongo | A | s4kb_d3_n20000_seed42 | 1.413 |  |
| 2026-12-06T09:24:44+0200 | mongo | A | s4kb_d3_n20000_seed42 | 1.403 |  |
| 2026-12-06T09:26:16+0200 | postgres | A | s4kb_d3_n20000_seed42 | 1.220 |  |
| 2026-12-06T09:27:35+0200 | postgres | A | s4kb_d3_n20000_seed42 | 1.224 |  |
| 2026-12-06T09:28:51+0200 | mongo | A | s4kb_d3_n20000_seed42 | 1.396 |  |
| 2026-12-06T09:30:27+0200 | postgres | B | s16kb_d3_n20000_seed42 | 1.493 |  |
| 2026-12-06T09:32:06+0200 | mongo | B | s16kb_d3_n20000_seed42 | 1.624 |  |
| 2026-12-06T09:34:03+0200 | mongo | B | s16kb_d3_n20000_seed42 | 1.549 |  |
| 2026-12-06T09:35:50+0200 | postgres | B | s16kb_d3_n20000_seed42 | 1.502 |  |
| 2026-12-06T09:37:29+0200 | postgres | B | s16kb_d3_n20000_seed42 | 1.367 |  |
| 2026-12-06T09:39:03+0200 | mongo | B | s16kb_d3_n20000_seed42 | 1.581 |  |
