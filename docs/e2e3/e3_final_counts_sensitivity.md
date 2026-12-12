# E3 final counts and rejected-run sensitivity (supplementary; not used in results)

Progress logs: 20261211T192829_raw_progress.jsonl, 20261212T082451_raw_continuation_progress.jsonl, 20261212T083716_raw_continuation_progress.jsonl

## Counts

- Planned (cell × method × repetition): 324
- Attempts: 346 ({'accepted': 320, 'rejected': 26})
- Plan orders with an accepted run: 320
- Retried (one retry each): 22; accepted on retry: 18; still invalid after retry: 4
- Plan orders without an accepted run: 4 [6, 102, 187, 315]

## Cells with n < 3 accepted repetitions

| size | depth | batch | index | n_docs | method | n | missing reps |
|---|---|---|---|---|---|---|---|
| 16 | 3 | 100 | a | 100,000 | mongo_insert_many | 2 | [1] |
| 16 | 3 | 1000 | none | 140,000 | mongo_insert_many | 0 | [1, 2, 3] |

## Rejected runs vs accepted runs of the same cell and method

Ratio = rejected docs/s ÷ median docs/s of the accepted runs of the same cell and method.

| order | rep | retry | size | depth | batch | index | method | swap-out | rejected docs/s | accepted median docs/s (n) | ratio |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 99 | 1 |  | 4 | 1 | 1000 | a | mongo_insert_many | 4096 B | 19,012 | 17,921 (3) | 1.06 |
| 297 | 3 |  | 4 | 1 | 1000 | a | mongo_insert_many | 4096 B | 22,491 | 17,921 (3) | 1.26 |
| 96 | 1 |  | 4 | 1 | 1000 | none | mongo_insert_many | 12288 B | 23,669 | 17,636 (3) | 1.34 |
| 309 | 3 |  | 4 | 1 | 1000 | none | mongo_insert_many | 12288 B | 22,320 | 17,636 (3) | 1.27 |
| 3 | 1 |  | 4 | 3 | 100 | none | mongo_insert_many | 16384 B | 17,695 | 17,345 (3) | 1.02 |
| 108 | 1 |  | 4 | 5 | 1000 | a | mongo_insert_many | 4096 B | 21,889 | 23,450 (3) | 0.93 |
| 18 | 1 |  | 16 | 1 | 100 | a | mongo_insert_many | 8192 B | 5,766 | 4,784 (3) | 1.21 |
| 12 | 1 |  | 16 | 1 | 100 | none | mongo_insert_many | 4096 B | 4,357 | 4,743 (3) | 0.92 |
| 151 | 2 |  | 16 | 1 | 100 | none | mongo_insert_many | 12288 B | 5,597 | 4,743 (3) | 1.18 |
| 63 | 1 |  | 16 | 1 | 1000 | none | mongo_insert_many | 32768 B | 8,109 | 5,974 (3) | 1.36 |
| 145 | 2 |  | 16 | 1 | 1000 | none | mongo_insert_many | 745472 B | 7,805 | 5,974 (3) | 1.31 |
| 6 | 1 |  | 16 | 3 | 100 | a | mongo_insert_many | 221184 B | 4,066 | 4,851 (2) | 0.84 |
| 6 | 1 | yes | 16 | 3 | 100 | a | mongo_insert_many | 12288 B | 3,757 | 4,851 (2) | 0.77 |
| 4 | 1 |  | 16 | 3 | 100 | a | pg_insert | 4096 B | 4,408 | 4,174 (3) | 1.06 |
| 93 | 1 |  | 16 | 3 | 100 | none | mongo_insert_many | 4096 B | 4,911 | 5,008 (3) | 0.98 |
| 66 | 1 |  | 16 | 3 | 1000 | a | mongo_insert_many | 16384 B | 9,279 | 7,006 (3) | 1.32 |
| 142 | 2 |  | 16 | 3 | 1000 | a | mongo_insert_many | 2760704 B | 6,311 | 7,006 (3) | 0.90 |
| 102 | 1 |  | 16 | 3 | 1000 | none | mongo_insert_many | 24576 B | 5,617 | – (0) | – |
| 187 | 2 |  | 16 | 3 | 1000 | none | mongo_insert_many | 167936 B | 6,304 | – (0) | – |
| 315 | 3 |  | 16 | 3 | 1000 | none | mongo_insert_many | 20480 B | 5,252 | – (0) | – |
| 102 | 1 | yes | 16 | 3 | 1000 | none | mongo_insert_many | 32768 B | 5,336 | – (0) | – |
| 187 | 2 | yes | 16 | 3 | 1000 | none | mongo_insert_many | 3448832 B | 5,478 | – (0) | – |
| 315 | 3 | yes | 16 | 3 | 1000 | none | mongo_insert_many | 3186688 B | 5,747 | – (0) | – |
| 78 | 1 |  | 16 | 5 | 1000 | a | mongo_insert_many | 8192 B | 5,651 | 6,705 (3) | 0.84 |
| 124 | 2 |  | 16 | 5 | 1000 | a | mongo_insert_many | 8192 B | 7,150 | 6,705 (3) | 1.07 |
| 270 | 3 |  | 16 | 5 | 1000 | a | mongo_insert_many | 4096 B | 7,582 | 6,705 (3) | 1.13 |

Ratios: n = 20, median 1.06, min 0.77, max 1.36.
