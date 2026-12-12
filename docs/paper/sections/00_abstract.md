<!-- Title proposal (Step 5g, for the user's decision):
     Option 1 (original title, as proposed by the user):
       PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of Document Size, Nesting Depth and Indexing Strategy
     Option 2 (also covers insertion and workload composition):
       PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of Document Size, Nesting Depth, Indexing and Workload Effects on Reads, Updates and Bulk Insertion
     Recommendation: Option 1. It is shorter and names the three factors behind the RQs; the abstract covers updates and insertion. -->

# Abstract

PostgreSQL, through its JSONB data type, and MongoDB both store semi-structured documents. However, the reviewed direct comparisons of the two systems do not vary document characteristics, indexing and workload as controlled factors. This paper reports three controlled experiments that compare PostgreSQL 19.0 and MongoDB 8.0.18 with a single client on identical, deterministically generated datasets:
- E1 varied document size (1, 4 and 16 KiB), nesting depth (1, 3 and 5 levels) and the read-to-update ratio (100:0, 95:5 and 50:50) for primary-key reads and updates (162 runs).
- E2 compared single-field, compound and GIN indexes for two equality queries on 20,000 and 200,000 documents (182 runs).
- E3 compared three bulk-insertion methods (320 accepted runs).

In the read-only and read-mostly workloads, PostgreSQL achieved 1.24 to 1.47 times MongoDB's throughput in every configuration and repetition, and its advantage narrowed as documents grew. In the update-heavy workload, five of nine configurations were inconclusive. With compound indexes, PostgreSQL had the lowest latency for the two-field query in every dataset, but with only a single-field index its latency rose more than MongoDB's. Unindexed full scans favored PostgreSQL at 1 KiB and MongoDB at 16 KiB. A GIN index was 9 to 85 times larger than the compound B-tree index, and no index visibly changed median latency for the tested updates. Bulk insertion favored MongoDB at 1 KiB with batches of 1,000 documents, while at larger sizes many comparisons were inconclusive. Rather than general superiority of either system, the results show differences that depend on workload, percentile, index coverage and document size.

**Index Terms**—Benchmarking, document databases, indexing, JSONB, MongoDB, NoSQL, performance evaluation, PostgreSQL, semi-structured data.
