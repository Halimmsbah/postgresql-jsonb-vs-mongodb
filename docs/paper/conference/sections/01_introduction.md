# I. INTRODUCTION

Applications that manage semi-structured data face schemas that change over time, for example through new requirements, error corrections or regulations [1]. Two kinds of systems serve them. PostgreSQL, a relational system, stores JSON documents in its JSONB type, a decomposed binary format that supports querying and indexing of document contents [2]. MongoDB, a document database, stores records as BSON documents with flexible, nested structure and native operations on individual fields [3]. The two systems differ in data representation, storage engine, query processing and indexing [2]–[8], and these differences may affect performance as documents and workloads change.

A system that performs well on small, flat documents may behave differently when documents grow or become deeply nested. Read-intensive workloads may behave differently from workloads with frequent updates, and indexing choices affect query time and storage, particularly for fields inside nested documents. A choice between the two systems therefore needs controlled evidence, not only their database category or architectural descriptions. Section II shows that the reviewed direct comparisons do not vary document size, nesting depth, indexing and workload as controlled factors on identical data.

This paper evaluates PostgreSQL JSONB and MongoDB under such controlled conditions, to identify performance trade-offs that can inform database selection. Three research questions guide it:
- **RQ1:** How do document size and nesting depth affect insertion, read, and update performance in PostgreSQL JSONB and MongoDB?
- **RQ2:** How do different indexing strategies influence query performance and storage overhead in PostgreSQL JSONB and MongoDB?
- **RQ3:** How do different read-to-update workload ratios affect the performance of PostgreSQL JSONB and MongoDB?

Three experiments on one testbed address them. E1 measures primary-key point reads and updates for 1, 4 and 16 KiB documents at nesting depths 1, 3 and 5, under read-only, read-mostly and update-heavy workloads; it addresses the read and update parts of RQ1, and RQ3. E2 compares secondary-index configurations for equality queries on one and two fields, with index size, build time and update latency; it addresses RQ2. E3 compares bulk-insertion methods across sizes, depths, batch sizes and index states; it addresses the insertion part of RQ1.

The contributions are:
1. A benchmark framework that runs both systems on identical, deterministically generated datasets with logically equivalent operations, identical schedules and explicit durability settings. It validates the stored data in every run and checks the plan of every indexed query.
2. A factor-based evaluation of document size and nesting depth for reads and updates (E1), insertion (E3) and index size (E2).
3. A comparison of single-field, compound and GIN indexes at two selectivities and two collection sizes, with index size, build time and update latency (E2).
4. An evaluation of read-only, read-mostly and update-heavy workloads (E1).
5. An analysis that reports run-to-run variability, inconclusive comparisons and a time-clustered latency elevation, with a sensitivity analysis, rather than single summary figures.

The findings describe trade-offs within the tested conditions; they do not establish that either system is generally superior. Section II reviews related work, Section III describes the methodology, and Section IV reports the results. Section V interprets them, Section VI states the threats to validity, and Section VII concludes.
