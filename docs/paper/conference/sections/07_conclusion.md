# VII. CONCLUSION AND FUTURE WORK

We compared PostgreSQL 19.0 JSONB and MongoDB 8.0.18 in three experiments with one client on one host, within the bounds of Table VII.

**RQ1 (size and depth)** is answered for the tested conditions, with the stated qualifications. For primary-key reads, PostgreSQL stayed faster at every size, but its advantage narrowed from 1.42–1.47 to 1.24–1.28 times between 1 and 16 KiB; its largest loss coincided with the move into TOAST storage, consistent with the documented mechanism [4], whose contribution was not quantified. Depth had little systematic effect in Workloads C and B, apart from the 16 KiB dip, and varied in direction in A. Update effects are only partly characterized, because depth varied with the update-field path and the 16 KiB update-heavy cells were inconclusive. For insertion, no system was faster overall: MongoDB led at 1 KiB with batches of 1,000, and PostgreSQL in most conclusive 16 KiB cells, at different table sizes per cell.

**RQ2 (indexing)** is answered for equality queries on one and two fields. Latency depended mainly on whether the index covered the whole predicate. With compound indexes, PostgreSQL had the lowest two-field latency in every dataset; a single-field index raised its latency to 1.7–3.8 times that level at 16 KiB and at 200,000 documents, against 1.1–1.8 times in MongoDB. For the one-field query, PostgreSQL was faster at 1 KiB and 20,000 documents, MongoDB at 16 KiB and at 200,000 documents with depth 5. B-tree indexes were small and independent of document size; the GIN index was 9 to 85 times larger than the compound B-tree index and grew with depth. No index visibly changed median latency for updates of non-indexed fields, although PostgreSQL's HOT share fell to near zero. These results hold with and without the window runs, apart from the differences in Section IV-F.

**RQ3 (read-to-update ratio)** is answered for the three tested ratios. At 100:0 and 95:5, PostgreSQL had higher throughput in every cell and repetition; its read latency was lower at all three percentiles in every cell of all three workloads. At 50:50, it was faster in every repetition in four cells, five were inconclusive, and its update P99 was higher in four. Updates then took 75% to 91% of request time, so the comparison depends mainly on the update path, where the systems were closest; why their update latencies differ was not established.

The differences depend on workload, percentile, index coverage and document size; neither system is generally superior. Future work:
- updates of indexed fields, several indexes, range and nested-path queries, `jsonb_ops` and wildcard indexes;
- E3 with equal counts or fixed starting sizes, longer phases and GIN insertion;
- concurrency, more ratios, size-changing updates, other durability settings, larger-than-memory data and bare-metal hosts;
- more repetitions and seeds, inferential analysis, a balanced engine order and fixed update-field paths;
- instrumentation of flushes, disk latency, cache residency, thermal state and decoding, to diagnose the E1 episodes, the depth-3 dip, the E2 window and depth-5 tail, and the MongoDB swap rejections.
