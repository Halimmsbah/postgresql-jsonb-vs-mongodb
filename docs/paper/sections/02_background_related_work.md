# II. BACKGROUND AND RELATED WORK

## A. Document-Oriented and Semi-Structured Data

Semi-structured data does not follow a rigid, predefined relational schema. JSON represents such data as objects of key–value pairs, arrays and nested combinations of both, so that related attributes can be grouped in a single document whose structure may vary between records or change over time.

Document-oriented database systems store records as documents grouped into collections. In MongoDB, for example, the value of a field may itself be a document, an array or an array of documents [3]. This flexibility simplifies the representation of hierarchical entities, but it raises performance questions concerning document size, nesting depth, access to individual fields and the modification of fields within documents.

The physical representation of semi-structured data can influence storage requirements and query execution. Larger documents may increase the amount of data read, transferred and decoded per operation, and deeper nesting lengthens the path to a nested attribute. Whether, and how strongly, these effects appear depends on each system's storage format, storage engine and execution mechanisms, which differ between PostgreSQL and MongoDB (Sections II-B and II-C). These potential effects motivate RQ1 and are treated here as questions to be examined, not as established results.

## B. PostgreSQL JSONB

PostgreSQL is a relational database management system that provides two data types for JSON data, `json` and `jsonb` [2]. Both accept almost identical sets of input values but store them differently. The `json` type stores an exact copy of the input text, which processing functions must reparse on each execution, whereas `jsonb` stores the data in a decomposed binary format that is slightly slower to input, because of the conversion overhead, but significantly faster to process, because no reparsing is needed [2]. Unlike `json`, `jsonb` does not preserve white space, the order of object keys or duplicate object keys [2]. For `jsonb` values, PostgreSQL provides containment and key-existence operators as well as `jsonpath` matching [2].

Document size also affects how PostgreSQL stores a row. When a row value is wider than `TOAST_TUPLE_THRESHOLD` bytes (normally 2 kB), the TOAST mechanism compresses large field values and/or breaks them up into multiple physical rows stored out of line [4]. Depending on their size and compressibility, larger `jsonb` documents may therefore be stored compressed and/or outside the main table row, which changes the physical access path compared with smaller documents.

The Generalized Inverted Index (GIN) is a general index type designed for cases in which the items to be indexed are composite values and queries search for element values that appear within those items; in GIN terminology, an *item* is the composite value being indexed and a *key* is an element value, and GIN stores and searches for keys rather than item values [9]. Which keys are extracted from a `jsonb` value is determined by the operator class. PostgreSQL provides two GIN operator classes for `jsonb` [2]:

* `jsonb_ops`: The default operator class. It creates independent index entries for each key and value in the data, and it supports the key-existence operators `?`, `?|` and `?&`, the containment operator `@>`, and the `jsonpath` match operators `@?` and `@@`.
* `jsonb_path_ops`: It creates index entries only for values, each entry being a hash of the value and the key(s) leading to it, and it supports `@>`, `@?` and `@@` but not the key-existence operators. A `jsonb_path_ops` index is usually much smaller than a `jsonb_ops` index over the same data and typically gives better search performance, but it produces no index entries for structures that contain no values, such as `{"a": {}}`.

`jsonb` also supports B-tree and hash indexes on complete values, which are usually useful only for checking the equality of complete JSON documents [2]. To support queries on a specific attribute, an index can instead be defined on an expression that extracts that attribute, for example a B-tree index on `(doc ->> 'category')` [10]. Expression indexes can also be used with GIN: the documentation notes that a GIN index on an extracted sub-document, such as `(doc -> 'tags')`, is likely to be smaller and faster to search than a GIN index on the whole `jsonb` column [2]. Expression indexes are, however, relatively expensive to maintain, because the indexed expression must be computed for each row insertion and each non-HOT update [10]. The usable index therefore depends on the operators and expressions that queries actually use [2], [10].

## C. MongoDB BSON

MongoDB stores records as BSON documents; BSON is a binary representation of JSON documents that supports more data types than JSON [3]. A document is composed of field-and-value pairs, field values may be embedded documents, arrays or arrays of documents, and dot notation is used to access the fields of embedded documents and the elements of arrays [3]. The maximum BSON document size is 16 MiB, and by default MongoDB creates a unique index on the `_id` field when a collection is created [3].

MongoDB uses the WiredTiger storage engine by default. WiredTiger applies document-level concurrency control to write operations and, by default, uses block compression with the Snappy library for most collections and prefix compression for all indexes [5]. PostgreSQL, by contrast, compresses field values through TOAST only when a row exceeds the TOAST threshold [4]. The same logical documents can therefore occupy different amounts of storage in the two systems.

The MongoDB 8.0 manual lists single-field, compound, multikey, wildcard, geospatial, hashed, text and clustered indexes [6]. The types relevant to this research are:

* Single-field indexes: Indexes on the values of one field. The manual documents indexes on fields within embedded documents, addressed with dot notation, under single-field indexes [6].
* Compound indexes: Indexes on several fields. The order of the indexed fields affects the effectiveness of the index, and a compound index supports queries on the fields of its index prefixes [11]. The manual recommends the Equality, Sort, Range (ESR) guideline for ordering fields [11].
* Multikey indexes: When an indexed field contains an array value, MongoDB automatically creates the index as a multikey index [12].

Indexes also introduce write-maintenance costs. Each index on a collection adds some overhead to write operations: inserts and deletes add or remove the corresponding keys in every index, and an update may modify a subset of the indexes, depending on the keys it affects [13]. In both systems, therefore, an index trades query performance against write cost and storage, although the mechanisms involved differ.

## D. Indexing Strategies and Performance Trade-offs

The indexing mechanisms of the two systems are not equivalent. A GIN index on a `jsonb` column indexes the content of whole documents and serves containment and `jsonpath` queries [2], [9], whereas MongoDB single-field, compound and multikey indexes are defined on specified fields [6], [11], [12]; MongoDB also provides wildcard indexes, which support queries against arbitrary or unknown fields and are outside the scope of this research [6]. In the indexing experiment (E2), a PostgreSQL B-tree expression index on an extracted attribute [10] is treated as the counterpart of a MongoDB single-field index on the same field. This pairing is a methodological choice of this study, not an equivalence established by the cited documentation; the two index types are also maintained differently [10], [13]. The effectiveness of an index further depends on the query predicates, the indexed expressions and, for compound indexes, the field order [2], [11]. Accordingly, E2 paired index configurations that serve the same query rather than identical data structures: single-field and compound B-tree expression indexes in PostgreSQL with single-field and compound indexes in MongoDB, together with a PostgreSQL GIN index without a MongoDB counterpart (Section III-J).

The recent studies reviewed here that address JSON storage or indexing in PostgreSQL examine a single system only. Abbasi et al. [14] examined the performance implications of the `json` and `jsonb` types for querying and data management in PostgreSQL.

Zolotukhina [15] evaluated B-tree, GIN and BRIN indexes in PostgreSQL 15.2 on a test database of 50,000, 500,000 and 5,000,000 rows that included a `jsonb` attribute queried with containment. The study measured the execution time of SELECT, UPDATE and INSERT operations and the index size. It reported that B-tree indexes were versatile across operations, that GIN indexes supported `jsonb` containment queries but were costly to maintain under UPDATE and INSERT, and that GIN produced the largest index at the largest data volume. The study does not report the number of repetitions or the run-to-run variability.

Taken together, these studies indicate that indexing strategies should be characterized by query latency together with index size and maintenance cost under writes [13], [15], rather than by query latency alone. Among the reviewed studies, only one of the direct comparisons discussed in Section II-F indexed the same fields in both systems under a common workload, using one index configuration per system plus a PostgreSQL sensitivity test; none systematically compares alternative `jsonb` indexing strategies, such as GIN operator classes and expression indexes, with MongoDB single-field and compound indexes across a common query set.

## E. Workload Characterization and Database Benchmarking

Database benchmarking compares systems under defined conditions: identical data, clearly specified operations, comparable execution environments and stated performance metrics. The Yahoo! Cloud Serving Benchmark (YCSB) [16] was introduced to facilitate performance comparisons of cloud data serving systems. It defines a core set of workloads, including an update-heavy workload with 50% reads and 50% updates (A), a read-heavy workload with 95% reads and 5% updates (B) and a read-only workload (C), all selecting records with a Zipfian distribution. Raasveldt et al. [17] showed that benchmark results can be influenced, by accident or on purpose, to favor one system. They describe common pitfalls in database performance comparisons, among them non-reproducible experiments, comparing systems that do not perform the same functionality, failing to distinguish cold, warm and hot runs, and ignoring preprocessing time, and they give a checklist for fair benchmarking. Workload composition is particularly important, because the cost of an update differs from that of a read in both systems. In PostgreSQL, indexed expressions must be recomputed for every update that is not performed as a heap-only tuple (HOT) update [10]. In MongoDB, an update maintains the indexes whose keys it affects [13]. The relative performance of the two systems may therefore change as the proportion of updates increases.

Configuration choices can also strongly affect measured performance. Ferreira et al. [18] used the Yahoo! Cloud Serving Benchmark (YCSB) to evaluate Cassandra, MongoDB and Redis under different consistency configurations in a multi-region cloud deployment. They reported substantial degradation under strong consistency settings: in specific workloads, Cassandra processed up to 95% fewer operations per second, and Redis execution times were more than 20 times longer. Although PostgreSQL was not evaluated and the deployment was distributed, the study indicates that consistency settings can strongly affect measured performance and should therefore be reported explicitly when benchmark results are interpreted.

The choice of metric shapes a comparison as well. Fotache et al. [19] compared distributed PostgreSQL/Citus and MongoDB clusters of 3, 6 and 9 nodes on TPC-H data at 0.01 GB and 0.1 GB, converted to a denormalized JSON schema for MongoDB. They executed 296 SQL queries, mapped to the MongoDB Aggregation Framework, and recorded whether each query completed within a 10-minute timeout, rather than measuring execution time.

Benchmarks designed specifically for JSON data also vary document characteristics. Belloni et al. [20] specified DeepBench, an extensible and scalable benchmark for nested JSON data and queries over JSON documents. It provides configurable domain-independent scale levels, such as document size and the number of concurrent users, and JSON-specific scale levels, such as object and array nesting. Its authors evaluated well-known document stores with a prototype implementation.

Throughput and latency are complementary measures. Throughput is the number of operations completed per unit of time, whereas latency is the time required to complete an individual operation. Reporting both gives a more complete description of system behavior, particularly when the workload composition changes.

The present research adopts this workload-oriented perspective. Its first experiment, E1, uses the read-to-update proportions of YCSB workloads A, B and C [16] for primary-key reads and updates, but selects documents uniformly rather than with a Zipfian distribution, and varies document size and nesting depth as controlled factors (Section III-E).

## F. Recent Comparative Experimental Studies

The recent studies reviewed here that compare PostgreSQL and MongoDB directly differ considerably in their experimental configurations.

Urnikienė et al. [21] compared the read performance of PostgreSQL 17.5 and MongoDB 7.0.14 for e-commerce filtering and analytical queries. They used identical synthetic datasets of up to 300,000 products on a single, resource-constrained host with default configurations, ran six query types 15 times each, and used mostly non-indexed data. PostgreSQL showed 65–80% shorter execution times for multi-criteria queries and was 1.6 to 15.1 times faster for complex analytical queries, depending on query type and data volume, whereas MongoDB required approximately 33% less disk space. A minimal indexed validation indicated the same trends. The authors interpret their results as favoring normalized relational schemas for read-heavy analytical e-commerce workloads, and they identify broader indexing strategies and write-intensive workloads as future work [21]. The study does not vary document size, nesting depth or the read-to-update ratio.

Pandiangan and Tjahjono [22] compared PostgreSQL 17 (JSONB) and MongoDB 8.0 (BSON) on 150,346 nested documents from the Yelp Open Dataset. Each system ran in a Docker container limited to 2 CPU cores and 2 GB of RAM, and all requests passed through a FastAPI service. Nested reads and a mixed read–update workload were applied at 5 to 512 concurrent virtual users, with three repetitions per run. Both systems performed equally under light load. Beyond saturation, PostgreSQL achieved lower 99th-percentile latency (1,683 ms versus 3,022 ms at 512 virtual users) and higher throughput. The authors note that PostgreSQL used sequential scans instead of its expression indexes in the main runs, so the two systems' query plans were not equivalent. They also note that their dataset contained medium-sized documents with shallow nesting and lacked a flat-document control, so the effect of nesting could not be separated. They conclude that their findings describe complete application stacks rather than the JSONB and BSON formats alone [22].

Overall, these studies show that comparisons of PostgreSQL and MongoDB depend strongly on the workload, the data representation (normalized relational tables, JSONB or BSON), the indexing configuration and resulting query plans, the concurrency level and the layer at which latency is measured. Their results therefore cannot be generalized directly to conditions that differ substantially from those of the original studies.

## G. Research Positioning and Identified Gap

The recent studies reviewed above, published in 2025 and 2026 [14], [15], [18], [19], [21], [22], indicate that measured database performance depends on the data, the workload and the system configuration; the direct comparisons among them show that the relative performance of PostgreSQL and MongoDB varies with these conditions [19], [21], [22]. They also differ in their objectives:

* read-only analytical queries on mostly non-indexed e-commerce data [21];
* application-level concurrency on a single real-world nested dataset [22];
* JSON storage and indexing within PostgreSQL only [14], [15];
* consistency settings in distributed NoSQL systems [18];
* query completion in distributed clusters [19].

Document size and nesting depth have been treated as configurable scale levels in a JSON benchmark [20]. Among the reviewed direct comparisons of PostgreSQL and MongoDB [19], [21], [22], however, none varies document size and nesting depth as controlled factors on identical data, or combines them with systematically varied read-to-update ratios, paired index configurations and insertion methods. Pandiangan and Tjahjono [22] indexed the same fields in both systems under a common workload, but with one index configuration per system plus a PostgreSQL sensitivity test; none of the reviewed studies systematically compares alternative `jsonb` indexing strategies with MongoDB single-field and compound indexes across a common query set. Two of the studies explicitly identify related aspects as open: Urnikienė et al. name write-intensive workloads and broader indexing strategies as future work [21], and Pandiangan and Tjahjono could not separate the effect of nesting in their dataset [22]. This review covers recent studies and is not exhaustive; the gap is therefore stated with respect to the reviewed literature, not as the absence of any prior work.

This research is designed as a controlled experimental comparison of PostgreSQL JSONB and MongoDB along three dimensions:

1. Document characteristics: The effects of document size and nesting depth on database operations.
2. Indexing configuration: The influence of different indexing strategies on query performance and storage overhead.
3. Workload composition: The effects of different read-to-update ratios on throughput and latency.

The experimental design separates these dimensions into three experiments, so that their effects can be examined under defined conditions. E1 evaluates primary-key reads and updates across document sizes, nesting depths and workload compositions; E2 evaluates paired index configurations for equality queries, with their storage, build and update costs; and E3 evaluates bulk insertion across document sizes, nesting depths, batch sizes and index states. All three experiments were executed on the same testbed and are reported in this paper.

## References

[1] Z. Brahmia, F. Grandi, and B. Oliboni, "A literature review on schema evolution in databases," *Computing Open*, vol. 2, Art. no. 2430001, 2024, doi: 10.1142/S2972370124300012.

[2] PostgreSQL Global Development Group, "8.14. JSON Types," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/datatype-json.html

[3] MongoDB, Inc., "Documents," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/document/

[4] PostgreSQL Global Development Group, "66.2. TOAST," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/storage-toast.html

[5] MongoDB, Inc., "WiredTiger Storage Engine," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/wiredtiger/

[6] MongoDB, Inc., "Index Types," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/indexes/index-types/

[7] PostgreSQL Global Development Group, "51.5. Planner/Optimizer," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/planner-optimizer.html

[8] MongoDB, Inc., "Query Plans," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/query-plans/

[9] PostgreSQL Global Development Group, "65.4. GIN Indexes," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/gin.html

[10] PostgreSQL Global Development Group, "11.7. Indexes on Expressions," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/indexes-expressional.html

[11] MongoDB, Inc., "Compound Indexes," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/indexes/index-types/index-compound/

[12] MongoDB, Inc., "Multikey Indexes," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/indexes/index-types/index-multikey/

[13] MongoDB, Inc., "Write Operation Performance," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/write-performance/

[14] M. Abbasi, J. Silva, P. Vaz, F. Cardoso, and P. Martins, "JSON vs JSONB in PostgreSQL: Performance implications for querying and data management," in *Marketing and Smart Technologies: Proceedings of ICMarkTech 2025, Volume 1* (Smart Innovation, Systems and Technologies). Cham, Switzerland: Springer, 2026, pp. 255–272, doi: 10.1007/978-3-032-16284-7_17.

[15] D. Y. Zolotukhina, "Comparative analysis of indexing strategies in PostgreSQL under various load scenarios," *Software Systems and Computational Methods*, no. 1, pp. 21–31, 2025, doi: 10.7256/2454-0714.2025.1.73138.

[16] B. F. Cooper, A. Silberstein, E. Tam, R. Ramakrishnan, and R. Sears, "Benchmarking cloud serving systems with YCSB," in *Proc. 1st ACM Symp. Cloud Computing (SoCC '10)*, Indianapolis, IN, USA, 2010, pp. 143–154, doi: 10.1145/1807128.1807152.

[17] M. Raasveldt, P. Holanda, T. Gubner, and H. Mühleisen, "Fair benchmarking considered difficult: Common pitfalls in database performance testing," in *Proc. 7th Int. Workshop on Testing Database Systems (DBTest '18)*, Houston, TX, USA, 2018, pp. 1–6, doi: 10.1145/3209950.3209955.

[18] S. Ferreira, J. Mendonça, B. Nogueira, W. Tiengo, and E. Andrade, "Benchmarking consistency levels of cloud-distributed NoSQL databases using YCSB," *IEEE Access*, vol. 13, pp. 63428–63438, 2025, doi: 10.1109/ACCESS.2025.3558923.

[19] M. Fotache, C. Badea, M.-I. Cluci, and C.-Ș. Eșanu, "Query completion for small-scale distributed databases in PostgreSQL and MongoDB," *Database Systems Journal*, vol. 16, no. 1, pp. 11–27, 2025. [Online]. Available: https://www.dbjournal.ro/archive/36/36_2.pdf

[20] S. Belloni, D. Ritter, M. Schröder, and N. Rörup, "DeepBench: Benchmarking JSON document stores," in *Proc. 9th Int. Workshop on Testing Database Systems (DBTest '22)*, Philadelphia, PA, USA, 2022, pp. 1–9, doi: 10.1145/3531348.3532176.

[21] J. Urnikienė, V. Steponavičienė, and S. Atanasov, "Comparative read performance analysis of PostgreSQL and MongoDB in e-commerce: An empirical study of filtering and analytical queries," *Big Data and Cognitive Computing*, vol. 10, no. 2, Art. no. 66, 2026, doi: 10.3390/bdcc10020066.

[22] D. Pandiangan and L. M. Tjahjono, "Comparative benchmarking of PostgreSQL and MongoDB for nested document workloads under high concurrency," *Edumatic: Jurnal Pendidikan Informatika*, vol. 10, no. 3, pp. 709–718, 2026, doi: 10.29408/edumatic.v10i3.37210. [Online]. Available: https://e-journal.hamzanwadi.ac.id/index.php/edumatic/article/view/37210

[23] PostgreSQL Global Development Group, "19.4. Resource Consumption," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/runtime-config-resource.html

[24] PostgreSQL Global Development Group, "19.7. Query Planning," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/runtime-config-query.html
