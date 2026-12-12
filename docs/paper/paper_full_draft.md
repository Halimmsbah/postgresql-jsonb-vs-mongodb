# PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of Document Size, Nesting Depth and Indexing Strategy

[Author details to be added]


# Abstract

PostgreSQL, through its JSONB data type, and MongoDB store semi-structured documents, yet the reviewed direct comparisons of the two systems do not vary document characteristics, indexing and workload as controlled factors. This paper reports three controlled experiments comparing PostgreSQL 19.0 and MongoDB 8.0.18 with a single client on identical, deterministically generated datasets. E1 varied document size (1, 4 and 16 KiB), nesting depth (1, 3 and 5 levels) and the read-to-update ratio (100:0, 95:5 and 50:50) for primary-key reads and updates (162 runs). E2 compared single-field, compound and GIN indexes for two equality queries on 20,000 and 200,000 documents (182 runs), and E3 compared three bulk-insertion methods (320 accepted runs). In the read-only and read-mostly workloads, PostgreSQL had higher throughput in every configuration and repetition, with median-throughput ratios of 1.24 to 1.47 that narrowed as documents grew; in the update-heavy workload, five of nine configurations were inconclusive. With compound indexes, PostgreSQL had the lowest two-field query latency in every dataset, but with only a single-field index its latency rose more than MongoDB's. Unindexed full scans favored PostgreSQL at 1 KiB and MongoDB at 16 KiB. A GIN index was 9 to 85 times larger than the compound B-tree index, and no index visibly changed median latency for the tested updates. Bulk insertion favored MongoDB at 1 KiB with batches of 1,000 documents, while many comparisons at larger sizes were inconclusive. The results show differences that depend on workload, percentile, index coverage and document size, not general superiority of either system.

**Index Terms**—Benchmarking, document databases, indexing, JSONB, MongoDB, NoSQL, performance evaluation, PostgreSQL, semi-structured data.


# I. INTRODUCTION

## A. Research Background

Applications that manage semi-structured data must cope with data structures that change over time: in information systems, changes to the database schema are unavoidable and arise, for example, from new user requirements, corrections of errors in the current schema, new regulations or new partner requirements [1]. Database systems that serve such applications must therefore provide a flexible data representation while sustaining efficient insertion, retrieval and modification of records.

Relational database management systems traditionally organize data in tables governed by a predefined schema. PostgreSQL, a relational system, nevertheless supports semi-structured data through native data types and dedicated query operators: its JSONB data type stores JSON documents in a decomposed binary format and supports querying and indexing of document contents [2]. This allows document storage to be combined with the transactional and relational capabilities of the same system.

MongoDB, in contrast, is a document-oriented database management system that stores records as BSON (Binary JSON) documents [3]. Its data model accommodates flexible schemas and nested structures, and it provides native operations for querying and updating individual fields within documents.

Although both systems support document-oriented data management, they differ in their internal data representations, storage engines, query-processing mechanisms and indexing capabilities [2]–[8]. These differences may affect their performance as document characteristics and workload conditions vary. Choosing between them therefore benefits from empirical evidence on how their performance changes across controlled conditions, rather than from their database category or general architectural descriptions alone.

## B. Research Motivation

Because document-oriented capabilities are available in both relational and NoSQL systems, a practical question arises: under which conditions does one approach perform better than the other?

A database system that performs well on small, relatively flat documents may behave differently when documents become larger or more deeply nested. Similarly, read-intensive workloads may exhibit performance characteristics different from those of workloads with frequent document modifications. Indexing strategies may further affect query execution time and storage requirements, particularly when queries target fields inside nested documents.

Despite their functional similarities, the performance of PostgreSQL JSONB and MongoDB cannot be assumed to be equivalent across these conditions. A controlled experimental evaluation is therefore needed that varies document size, nesting depth, indexing strategy and workload composition while keeping the datasets identical and the operations comparable across both systems.

## C. Problem Statement

PostgreSQL JSONB and MongoDB both provide mechanisms for storing and manipulating semi-structured documents. Choosing between them for a document-oriented workload, however, involves several performance-related factors, including document size, structural complexity, indexing configuration and the balance between read and update operations.

This research addresses the need for a controlled, factor-based comparison that examines how these factors influence the performance of PostgreSQL JSONB and MongoDB under a single, consistent experimental setup. Its position relative to existing performance comparisons of the two systems is discussed in Section II.

In particular, the study investigates whether the relative performance of the two systems changes as document size and nesting depth increase, how different indexing strategies influence query performance and storage overhead, and how read-intensive and update-intensive workloads affect their behavior.

## D. Research Objectives

The primary objective of this research is to evaluate PostgreSQL JSONB and MongoDB experimentally under controlled document-oriented workloads. The specific objectives are:

1. To evaluate the impact of document size on insertion, read and update performance in both systems.
2. To investigate how document nesting depth influences insertion, read and update performance in both systems.
3. To examine the impact of indexing strategies on query performance and storage requirements.
4. To compare the behavior of both systems under different read-to-update workload ratios.
5. To identify performance patterns and trade-offs that can inform database selection for applications that rely on semi-structured document data.

## E. Research Questions

This study is guided by the following research questions:

- **RQ1:** How do document size and nesting depth affect insertion, read, and update performance in PostgreSQL JSONB and MongoDB?
- **RQ2:** How do different indexing strategies influence query performance and storage overhead in PostgreSQL JSONB and MongoDB?
- **RQ3:** How do different read-to-update workload ratios affect the performance of PostgreSQL JSONB and MongoDB?

Objectives 1 and 2 correspond to RQ1, Objective 3 to RQ2 and Objective 4 to RQ3; Objective 5 draws on all three.

## F. Scope of the Reported Experiments

The research questions are addressed through three experiments that share one testbed, benchmark framework and dataset generator:
- **E1** measures primary-key point reads and point updates under three workloads: read-only, read-mostly (95% reads) and update-heavy (50% reads). It covers document sizes of 1, 4 and 16 KiB and nesting depths of 1, 3 and 5, with only the primary-key index present, and addresses the read and update parts of RQ1, and RQ3.
- **E2** evaluates secondary-index configurations for equality queries on one and two document fields. It uses 1 and 16 KiB documents at depths 1 and 5, with 20,000 and 200,000 documents. It measures query latency, index size, index build time and update latency with each index present, and addresses RQ2.
- **E3** measures bulk insertion with two PostgreSQL methods and one MongoDB method. It covers two batch sizes, all nine combinations of size and depth, and two index states, and addresses the insertion part of RQ1.

All experiments use a single client on a single host and report descriptive statistics across repetitions.

## G. Research Contributions

This research provides an experimental comparison of PostgreSQL JSONB and MongoDB through a controlled benchmark design. Its contributions are:

1. **Controlled comparison framework:** A benchmark framework that evaluates both systems on identical, deterministically generated document datasets. It uses logically equivalent operations, identical operation schedules and explicitly configured durability settings. Stored data is validated before and after each run, and the query plan of every indexed query is recorded and checked.
2. **Document-structure evaluation:** An evaluation of the effects of document size and nesting depth on read and update performance (E1), insertion performance (E3) and index size (E2).
3. **Indexing evaluation:** A comparison of single-field, compound and GIN indexes for equality queries at two selectivities and two collection sizes, including index size, build time and update latency with each index present (E2).
4. **Workload-based evaluation:** An assessment of performance under read-only, read-mostly and update-heavy workload compositions (E1).
5. **Empirical analysis:** A comparative analysis of throughput and latency across the evaluated conditions. It reports run-to-run variability, inconclusive comparisons and a time-clustered latency elevation alongside central values, with a sensitivity analysis where a subset of runs is affected, rather than single summary figures.

The findings are intended to provide practical evidence on the performance trade-offs between a document-oriented database and a relational database with native JSON document support, within the evaluated conditions; they do not establish general superiority of either system.

## H. Paper Organization

The remainder of this paper is organized as follows. Section II presents background and related work on document-oriented databases, PostgreSQL JSONB, MongoDB and relevant performance-evaluation studies. Section III describes the methodology: the shared benchmark environment, database configuration and dataset generation, the E1 workloads, measurement procedures and run validation, and the designs of E2 and E3. Section IV presents the results of E1, E2 and E3. Section V discusses the findings and their implications. Section VI addresses threats to validity and the limitations of the study. Finally, Section VII concludes the paper and outlines directions for future research.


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


# III. RESEARCH METHODOLOGY

## A. Experimental Overview and Scope

This study adopts a controlled experimental approach to compare the performance of PostgreSQL JSONB and MongoDB in three experiments on the same testbed. The first experiment, designated E1, evaluates point-read and point-update operations using the primary-key lookup mechanism of each database system under different document sizes, nesting depths and read-to-update workload compositions. The second, E2, evaluates secondary-index configurations for equality queries on two document fields and their effect on update latency. The third, E3, evaluates bulk insertion. Sections III-B to III-I describe E1 and the testbed shared by all three experiments; Sections III-J and III-K describe the designs of E2 and E3 and where they differ from E1.

The E1 design considers three document sizes (1, 4 and 16 KiB), three nesting depths (1, 3 and 5) and three workload configurations (C, B and A). These factors produce 27 experimental cells. Each cell was executed three times on each database system, resulting in 162 measured runs: 81 PostgreSQL runs and 81 MongoDB runs.

The scope of E1 is deliberately limited to primary-key-based operations. PostgreSQL used its primary-key index, while MongoDB used its default `_id_` index. In E1, document loading was an untimed preparation step; secondary indexes and insertion are evaluated in E2 and E3.

## B. Experimental Environment

The experiments were conducted on a Lenovo laptop equipped with an AMD Ryzen 5 5600H processor, providing 12 logical CPUs. The host system ran Microsoft Windows 11, with Ubuntu 24.04.5 LTS operating inside WSL2. Docker Engine 29.10.1 was operated directly within the WSL2 environment, and Docker Desktop was verified to be closed before each measured run.

The host had 16 GiB of installed physical memory, while the WSL2 environment exposed approximately 6.70 GiB of memory and 2 GiB of swap. These values represent different memory boundaries and should not be interpreted interchangeably. No explicit CPU or memory limits were configured for the database containers; their available resources were consequently bounded by the WSL2 virtual machine.

The database systems and client software used the following versions:

- PostgreSQL 19.0, using the `postgres:19.0-bookworm` image.
- MongoDB 8.0.18, using the `mongo:8.0.18` image.
- Python 3.12.3 as the benchmark execution environment.
- psycopg 3.3.9 as the PostgreSQL driver.
- PyMongo 4.20.2 as the MongoDB driver.

The benchmark client communicated with the database containers through local port mappings on `127.0.0.1`. Before each measured run, the other engine's container was stopped, and the selected engine was checked for readiness and verified to be the only running database container.

## C. Database Configuration

Both systems executed single-document operations through their respective primary-key lookup mechanisms. PostgreSQL stored each document in a JSONB column of a table with a `BIGINT` primary key, and no additional indexes were created. MongoDB stored documents in a collection with BSON `Int64` identifiers and retained only its default `_id_` index.

For PostgreSQL, `fsync`, `synchronous_commit` and `full_page_writes` were enabled and verified before execution. The `max_parallel_workers_per_gather` setting was set to zero for the benchmark session. Transactions used autocommit with the `read committed` isolation level, so each update was committed as an individual statement. The server configuration was not modified: `shared_buffers` remained at its default of 128 MB [23], `effective_cache_size` remained at its default of 4 GB [24], which is a planner estimate only and allocates no memory, and autovacuum remained enabled with its default settings. The psycopg driver's automatic statement preparation was left at its defaults, so statements were prepared on the server after five executions; PyMongo has no equivalent mechanism.

For MongoDB, the write concern was configured as `{w: 1, j: true}` for loading and update operations. Operations were performed as individual single-document requests without multi-document transactions or sessions, and the collection and its index used the default binary (`simple`) collation. The WiredTiger cache retained its default maximum configured size of approximately 2.85 GiB, which is consistent with the documented default of 50% of (RAM − 1 GB) [5] applied to the memory visible inside WSL2.

A timed read returned only the document body in both systems: PostgreSQL executed `SELECT doc FROM <table> WHERE id = $1`, without selecting the identifier, and MongoDB executed `find_one` with the projection `{_id: 0}`. Both systems therefore returned the same logical payload, without the lookup key.

The durability configurations were selected to require acknowledgement after the corresponding write-ahead log or journal flush. However, the underlying mechanisms and group-commit behavior are not identical between the two database systems. This distinction is considered when interpreting the results.

## D. Dataset Generation and Document Structure

A deterministic streaming data generator was used to produce the experimental datasets. The generator used seed 42 and produced 20,000 documents for each E1 dataset configuration; E2 and E3 used the same generator and seed with the document counts given in Sections III-J and III-K. Identical logical document content was loaded into both database systems.

Document size was defined using the compact UTF-8 JSON representation of the document body, excluding the document identifier. The three target sizes were 1,024, 4,096 and 16,384 bytes, corresponding to 1, 4 and 16 KiB, respectively. The generated documents matched these target sizes exactly. The BSON encoding size was computed separately and is slightly larger.

Nesting depth represented the number of object levels in a document. Depth 1 represented a flat document, while depths 3 and 5 introduced progressively deeper nested objects. Arrays of scalar values did not contribute additional nesting levels. All generated documents passed the depth validation checks.

Each nesting level holds the same fields: `name`, `seq`, `active`, a `tags` array of three words, a `text` string and, above the deepest level, the link to the next level. The deepest level also holds `category`, `region`, `score`, `status` and `counter`. Depth therefore determines the number of objects, keys and scalar values. A depth-1 document has one object with 10 keys and 12 scalar values (counting array elements), a depth-3 document has 3 objects, 22 keys and 26 values, and a depth-5 document has 5 objects, 34 keys and 40 values. The target size is reached by padding: the bytes remaining after this structure are divided equally among the `text` fields of the levels, each filled with a slice of a fixed word corpus. Document size therefore changes only the length of the `text` strings. For example, a 1 KiB depth-1 document has one 846-byte `text` string, a 16 KiB depth-1 document one 16,206-byte string, and a 16 KiB depth-5 document five strings of about 3.2 KB each. The `category` field takes 1,000 and the `region` field 20 distinct values, distributed evenly across the documents.

This structure places the mutable `status` and `counter` attributes at the deepest level. Consequently, the paths to the updated fields became longer as nesting depth increased. The depth factor therefore combines structural nesting with the path length to the updated attributes; E1 cannot separate these two effects.

The update workload used three operations: changing a status value, setting a counter value and incrementing the counter. These operations were designed to preserve the logical document size exactly, so that the compact JSON and BSON sizes do not change. Physical storage can still change through update churn: in PostgreSQL, the run diagnostics recorded dead tuples and growth of the out-of-line TOAST storage [4] during update workloads. PostgreSQL performed updates using `jsonb_set`, whereas MongoDB used update operators and an update pipeline for the corresponding operations.

## E. Workload Design and Calibration

Three deterministic workloads were defined, each using blocks of 20 operations:

- **Workload C (read-only):** 20 reads and zero updates per block, representing a 100% read workload.
- **Workload B (read-mostly):** 19 reads and one update per block, representing a 95:5 read-to-update ratio.
- **Workload A (update-heavy):** 10 reads and 10 updates per block, representing a 50:50 read-to-update ratio.

The operation schedules were generated deterministically using seed-derived values and a BLAKE2b-based scheduling procedure. Document identifiers were selected uniformly from the range of available document IDs. Update positions within each block were determined by a seeded permutation, while update types followed a fixed cycle. Separate phase salts were used for warm-up and measured schedules, preventing the warm-up sequence from being repeated as a prefix of the measured sequence. Both database systems and all repetitions executed identical schedules.

Before the main experiment, a calibration procedure was performed using a reference configuration of 4 KiB documents, nesting depth 3 and 20,000 documents. One provisional run was executed for each engine and workload, resulting in six calibration runs. MongoDB exhibited the lower throughput in all three workloads during calibration.

The measured operation count N was set so that the slower engine would need at least 60 s at the reference configuration, with a 10% margin: N = ⌈60 × slower-engine rate × 1.10⌉, rounded up to a multiple of 20. The warm-up length was W = max(1,000, ⌈N/10⌉), rounded up to a multiple of 20. The resulting values, given in Table I, were approved before any measured run.

TABLE I: Approved measured and warm-up operation counts

| Workload | Measured operations (N) | Warm-up operations (W) |
|---|---:|---:|
| C | 142,700 | 14,280 |
| B | 122,760 | 12,280 |
| A | 60,340 | 6,040 |

The calibration runs were provisional and were not included in the experimental results. The approved operation counts were applied unchanged to all measured runs. Because calibration used a single configuration, measured-phase durations differed between cells and ranged from 43.6 s to 154.1 s; runs shorter than 30 s would have been flagged for review, and none occurred.

## F. Experimental Procedure

The 27 experimental cells were arranged using a deterministic shuffled run plan generated with seed 42. Within each cell, the database execution order alternated across repetitions: PostgreSQL followed by MongoDB in the first repetition, MongoDB followed by PostgreSQL in the second, and PostgreSQL followed by MongoDB in the third. This arrangement was intended to balance engine order across repetitions and does not constitute a strict ABBA design.

Each measured run followed the same approved protocol:

1. **Environment verification:** The execution environment, Docker identity, Docker Desktop status, container exclusivity and available memory were checked.
2. **Dataset reload:** The target dataset was reset and reloaded using the deterministic generator. Loading was performed in batches of 1,000 documents and was excluded from performance measurements.
3. **Dataset validation:** Document count, identifier range, metadata and logical content checksum were verified against the generated dataset.
4. **Stabilization:** PostgreSQL executed `VACUUM (ANALYZE)` followed by `CHECKPOINT`. MongoDB executed an `fsync` operation, and WiredTiger checkpoint counters were recorded.
5. **Warm-up:** The engine executed a separate workload-matched warm-up schedule using the same read-to-update ratio as the measured workload. Warm-up operations were excluded from the reported performance statistics.
6. **Measured execution:** The measured schedule was executed using the same session and connection as the warm-up phase. No reload, stabilization operation or reconnection occurred between these phases.
7. **Post-run verification:** The experiment checked operation errors, update match counts, sampled read correctness, final document state and transaction state.

The warm-up updates were retained in the database state at the beginning of the measured phase. Thus, the measured phase began from the generated dataset after the warm-up updates had been applied. This procedure was used consistently across both database systems and all workload configurations.

This reload-based protocol was chosen over an alternative that would restore the modified fields with untimed writes and no reload. Reloading starts every repetition from a freshly reconstructed dataset, whereas restoration would leave residual update churn. The choice rests on these mechanisms and on preliminary PostgreSQL 16 evidence; the two protocols were not compared on PostgreSQL 19 or MongoDB 8.0.

E1 was conducted sequentially on 6 December 2026, in the order of the approved run plan. All 162 measured runs used the same version of the benchmark code (commit `bc34826`).

## G. Performance Metrics and Measurement Boundaries

The benchmark collected operation-level latency measurements and measured-phase throughput. Latency was recorded separately for reads, updates and individual update types. The reported latency statistics included the mean, standard deviation, minimum, median (P50), P95, P99 and maximum. Percentiles were calculated using NumPy's linear percentile method and were reported only for groups of at least 200 (P95) or 1,000 (P99) operations, a condition met by every group in E1.

Client-observed latency was measured using a high-resolution performance counter immediately before and after each database request. The measured interval included request transmission, server-side execution, update commit acknowledgement where applicable, response transmission and driver-side result decoding (JSON text in psycopg, BSON in PyMongo). For this reason, the latency measurements represent end-to-end client-observed request latency rather than isolated server execution time.

Dataset generation, schedule evaluation, request construction, loading, connection setup, stabilization, warm-up, validation and logging were excluded from the measured operation latency. Throughput was calculated as the number of completed measured operations divided by the measured-loop wall-clock duration. Since the benchmark used one worker in a closed-loop execution model, throughput and mean latency are related and should not be interpreted as independent performance measures.

A separate monitoring process sampled system and container resources at one-second intervals. The collected measurements included available memory, swap activity, host CPU utilization, client CPU utilization, disk read/write activity and database-container CPU and memory usage. Additional database diagnostics were collected at predefined points outside the measured window. Database-internal activity was not sampled continuously during the measured phase.

Background database activity was left enabled and was recorded rather than suppressed. PostgreSQL autovacuum overlapped the measured phase in 8 of the 81 PostgreSQL runs, all at 1 KiB in Workload A. MongoDB recorded one or two WiredTiger checkpoints during each measured phase.

## H. Repetition Analysis and Run Validation

Each experimental cell was executed three times per database system. Across repetitions, the median and the minimum–maximum range were used as descriptive statistics. The ratio of the two engines' median throughputs was used as the PostgreSQL-to-MongoDB performance ratio.

This descriptive approach reflects the limited number of repetitions per cell. The original experimental specification requested the mean, standard deviation, 95% t-intervals and coefficient of variation across repetitions, with a coefficient of variation above 10% triggering further investigation. The results in Section IV instead use the median and range. This deviation is explicitly acknowledged; no inferential statistical or statistical-significance claims are made.

Seven experimental cells exhibited a throughput range, (max − min)/median, greater than 10% in at least one database system; this screen was applied to the range, not to the coefficient of variation. These cells were investigated using existing run records, resource samples, database diagnostics and per-operation latency traces. The analysis identified episodes of elevated update latency in both database systems, as well as a whole-run read-latency difference in one MongoDB read-only cell. Such episodes were not confined to the seven cells: they occurred in 25 of the 108 runs that included updates and were clustered in time across both engines. However, the available evidence did not establish their cause. No additional repetitions were performed, and the original accepted runs were retained without modification.

Run validity was assessed using predefined checks. These included dataset integrity, identifier and content validation, operation error counts, update match counts, sampled read correctness, final-state verification, session settings, memory and swap activity, monitoring availability and container exclusivity. Runs violating these criteria would have been rejected. Runs with high client CPU utilization (above 90% in more than 10% of samples) or a measured phase shorter than 30 s would have been flagged for review.

All 162 measured runs passed the acceptance checks: 81 PostgreSQL runs and 81 MongoDB runs. No measured run was flagged, rejected or aborted. The calibration runs were excluded from the experimental dataset, and records from an earlier test incident were quarantined and also excluded.

## I. Methodological Limitations

The limitations of the methodology of E1, and those added by E2 and E3, are stated once, in Section VI, grouped by the type of threat they pose to the conclusions.

## J. Indexing Experiment (E2) Design

E2 used the testbed, database configuration and durability settings of E1 (Sections III-B and III-C), with one instrumentation change. PostgreSQL's `track_wal_io_timing` setting was enabled for E2 and E3 and reset afterwards. Update overhead in E2 is therefore computed only against E2's own baselines and never against E1 values. In addition to E1's monitoring, E2 and E3 sampled the statistics of the WSL2 virtual disks from `/proc/diskstats` at 1 s intervals and recorded write-ahead log and journal counters for each measured phase.

**Datasets.** Six datasets were used: 1 and 16 KiB documents at depths 1 and 5 with 20,000 documents, and 1 KiB documents at depths 1 and 5 with 200,000 documents. The two sizes lie on either side of the change in PostgreSQL's physical storage that E1 recorded between 1 and 4 KiB (Section IV-E). The 200,000-document datasets were added to observe index effects on a larger collection. They use the same generator, seed and field cardinalities, so the query selectivities are unchanged. At this scale, about 200 MiB of document data, the PostgreSQL table exceeds the 128 MB `shared_buffers`, as in E1 at 16 KiB. The indexed fields lie at the deepest level of the document, so at depth 5 they are nested four levels below the root.

**Index configurations.** Seven configurations were evaluated:
- PG-0: PostgreSQL primary key only (baseline).
- PG-1: a B-tree expression index on the `category` value, extracted as text with the `#>>` operator and the `"C"` collation.
- PG-2: a compound B-tree expression index on `category` and `region`, defined in the same way.
- PG-GIN: a GIN index with the `jsonb_path_ops` operator class on the whole document [2], [9].
- MG-0: MongoDB `_id_` index only (baseline).
- MG-1: a single-field index on `category`.
- MG-2: a compound index on `category` and `region`.

PG-1/MG-1 and PG-2/MG-2 serve the same predicates in the two systems. PG-GIN has no MongoDB counterpart and is reported as a PostgreSQL alternative. Each run built one configuration on a freshly loaded dataset. Builds used the default build settings recorded in each run: for PostgreSQL, `maintenance_work_mem` of 64 MB with up to two parallel maintenance workers; for MongoDB, a 200 MB index-build memory limit.

**Queries.** Q1 selects documents with a given `category` value, and Q2 documents with a given `category` and `region` pair. With 1,000 categories and 20 regions distributed evenly, Q1 returns 0.1% of the documents (20 at 20,000 and 200 at 200,000) and Q2 0.005% (1 and 10). Each query kind used 100 parameters produced by the generator. Every query returned the identifier and the full document, ordered by identifier: PostgreSQL used `ORDER BY id`, and MongoDB used `find` with `sort({_id: 1})`. PG-0, PG-1 and PG-2 used path-extraction predicates matching the index expressions, while PG-GIN used the containment form (`doc @> ...`) of the same predicates. The returned identifiers of the first measured round were checked against the generator's expected results.

**Plan assertion.** Before the measured phase, the plan of every query parameter (200 per run) was recorded. PostgreSQL plans were recorded with `EXPLAIN (FORMAT JSON)`, together with the generic plan that a prepared statement may switch to. MongoDB plans were recorded with `explain` at the `executionStats` level. An indexed run was valid only if every plan used that configuration's own index. A baseline run was valid only if no secondary index existed and every plan was a full scan. Index use was never forced. In the baselines, PostgreSQL ran each query as a sequential scan followed by a sort. MongoDB ran it as a walk of the `_id_` index, which examines every document and returns them in identifier order without a separate sort stage. This difference in plan shape is part of the baseline comparison.

**Run procedure.** Each run followed this sequence:
1. Environment verification as in E1, then dataset reload and validation.
2. Removal of any secondary index, then stabilization as in E1.
3. Timed index build. In PostgreSQL this was `CREATE INDEX`, followed by an untimed `ANALYZE`; in MongoDB it was `createIndex`. Storage sizes were recorded after loading and after the build.
4. Plan assertion.
5. Query warm-up: one round of all 100 parameters per kind for indexed runs, and 10 per kind for baselines.
6. Measured query phase.
7. Update phase.

In the measured query phase, each round executed the 100 Q1 parameters followed by the 100 Q2 parameters. Indexed runs executed 20 rounds, giving 2,000 queries per kind. Baselines executed 2 rounds, giving 200 queries per kind, because each baseline query is a full scan; for baselines only P50 and P95 are reported. The update phase used E1's three size-preserving update operations on `status` and `counter`, each committed individually: 500 warm-up updates followed by 5,000 measured updates, with the configuration's index present. Neither updated field is indexed by PG-1, PG-2, MG-1 or MG-2; PG-GIN indexes every value of the document, including both updated fields. Update overhead is the median update P50 with an index divided by that of the same system's baseline on the same dataset. For PostgreSQL, the number of heap-only tuple (HOT) updates was recorded for the update phase.

**Repetitions and run order.** The 20,000-document datasets were run five times and the 200,000-document datasets three times, giving 182 runs. Unlike E1, the run plan was repetition-major. All cells of the first repetition ran first, in an order shuffled with seed 42 plus the repetition number, followed by the second repetition, and so on. Engine order alternated between repetitions. The repetitions of a cell were therefore not consecutive in time. E2 ran on 11 December 2026 from 15:37 to 19:28, using benchmark code commit `bd4124a`.

**Analysis.** Latency values are medians of the per-run P50 or P99 across repetitions, as in E1. A PostgreSQL/MongoDB comparison of corresponding configurations (PG-0/MG-0, PG-1/MG-1 and PG-2/MG-2) is classified as inconclusive when the faster system differs between repetitions. Where a PostgreSQL/MongoDB ratio is reported for E2 or E3, it is the median of the paired per-repetition ratios, with their minimum and maximum. After the run, a review of update latency identified a contiguous time window. Every run with plan orders 29 to 79 (51 runs, started between 16:18 and 17:34), and no run outside that range, had an update P50 more than 1.35 times the system's typical value (Section IV-G6). These runs were flagged, not excluded. The primary analysis uses all accepted runs, and a sensitivity analysis repeats the same statistics without the window runs. A result is reported without qualification only if it holds in both analyses; otherwise the difference is stated.

## K. Bulk-Insertion Experiment (E3) Design

E3 used the testbed and settings of E2.

**Methods and factors.** Three insertion methods were evaluated:
- PostgreSQL multi-row `INSERT`, with one statement per batch.
- PostgreSQL `COPY`, with one operation per batch.
- MongoDB `insert_many` with unordered execution.

Each PostgreSQL batch was committed individually, and each MongoDB batch was acknowledged with the `{w: 1, j: true}` write concern of E1. The factors were:
- batch sizes of 100 and 1,000 documents;
- the nine E1 combinations of size and depth;
- two index states: primary key only, or the PG-1 or MG-1 index of E2, created on the empty table or collection before insertion.

These factors form 36 cells. Each method was run three times per cell, giving 324 planned runs. Run order followed the repetition-major scheme of E2, with its own seeded shuffle.

**Document counts.** The number of documents per cell was set from a one-repetition calibration at 20,000 documents, which was not included in the results. In calibration, the timed insertion lasted 0.32 to 8.06 s. For each cell, the count was chosen so that the fastest of its three methods would need at least 10 s, with a 20% margin, rounded up to a multiple of 10,000. The resulting counts range from 40,000 to 760,000 documents. All methods and both systems in a cell used the same count. Because each cell was calibrated separately, counts differ between cells, including between the two index states of the same size, depth and batch size in 15 of the 18 such groups. The 10 s target served measurement stability and was not a validity criterion; runs that ended below it were retained (Section IV-H1).

**Timing.** Documents were generated outside the timer. The timer enclosed each batch's serialization and write call, and the insertion time is the sum of the batch times. The insertion rate is reported in documents per second. After insertion, the identifiers and the full content of the inserted documents were validated, and storage sizes were recorded. The table or collection was then dropped.

**Validity and retries.** E3 applied E1's validity checks, including the swap rule: any swap activity during the measured interval rejects the run. The first 151 runs of the plan were executed in one pass, which ended when rejections exceeded 5% of the planned runs, the predefined stop condition. The remaining runs were executed in a continuation with two additions:
- Before each run, the runner waited until available memory was stable (change below 50 MiB) and no swap-out occurred over two consecutive 5 s samples, for at most 60 s.
- After the main pass, every plan position without an accepted run was retried once, with no further retries.

One continuation run was interrupted by a process termination before it had recorded any data; it was run again as a normal run, not as a retry.

Rejected runs were kept in the raw data and are compared with the accepted runs in a supplementary table. E3 ran from 11 to 12 December 2026. The first pass used benchmark code commit `bd4124a`, and the continuation used commit `b523731`, which added the settle wait and the retry procedure.


# IV. EXPERIMENTAL RESULTS

## A. Overview of Experimental Results

The E1 experiment comprised 27 experimental cells formed by combining three document sizes (1, 4, and 16 KiB), three nesting depths (1, 3, and 5), and three workload configurations (C, B, and A). Each cell was executed three times on PostgreSQL 19.0 and MongoDB 8.0.18, resulting in 162 measured runs: 81 per database system. All 162 runs passed the predefined acceptance checks, with no flagged, rejected, or aborted measured runs.

Throughput is reported as the median of the three repetitions, accompanied by the minimum–maximum range. Latency values represent the median of the three per-run latency percentiles (P50, P95, and P99); percentiles were not pooled across repetitions. The PostgreSQL-to-MongoDB throughput ratio is calculated by dividing the median PostgreSQL throughput by the median MongoDB throughput. A ratio above 1.0 therefore indicates higher median throughput for PostgreSQL. These statistics are descriptive; no statistical-significance testing was performed.

The results are presented by workload because the relative performance of the two database systems varied with the read-to-update composition. Document-size and nesting-depth observations are then summarized across the workloads. Median throughput is shown by document size in Fig. 1 and by nesting depth in Fig. 2. Fig. 3 presents the PostgreSQL-to-MongoDB throughput ratios, including the ratio within each repetition, so the paired per-repetition ratios behind each median ratio can be read from it. Fig. 4 and Fig. 5 present read and update latency, and Fig. 6 presents the individual Workload A repetitions.

![Fig. 1. Throughput versus document size for Workloads C, B and A. Lines connect cells of equal nesting depth (solid: depth 1, dashed: depth 3, dotted: depth 5; filled markers: depth 1). Points: median of three repetitions; bars: range of the three repetitions. The size axis is logarithmic (base 2). Note the different y-axis ranges per workload.](../../results/e1/figures/fig1_throughput_by_size.png)

![Fig. 2. Throughput versus nesting depth for Workloads C, B and A. Lines connect cells of equal document size (solid: 1 KiB, dashed: 4 KiB, dotted: 16 KiB). Points: median; bars: range of three repetitions. Engines are offset slightly on the x-axis for legibility.](../../results/e1/figures/fig2_throughput_by_depth.png)

## B. Workload C: Read-Only Workload

Workload C consisted exclusively of point-read operations, with 20 reads and no updates in each 20-operation block. PostgreSQL achieved higher median throughput than MongoDB in all nine experimental cells (Fig. 1). The PostgreSQL-to-MongoDB throughput ratio ranged from 1.242 to 1.471 (Fig. 3), corresponding to a consistent PostgreSQL advantage across the tested document sizes and nesting depths.

The direction of this result was also consistent across all 27 paired repetitions: PostgreSQL achieved higher throughput in every repetition pair. The per-repetition ratios ranged from 1.089 to 1.477. The lowest value occurred at 16 KiB and depth 1, where MongoDB's third repetition achieved higher throughput than its other two repetitions, reducing the corresponding paired ratio.

Read latency showed the same overall direction (Fig. 4). PostgreSQL recorded lower cell-median P50, P95, and P99 read latency in all nine cells. Its median P50 values ranged from 0.306 to 0.377 ms, compared with 0.448 to 0.476 ms for MongoDB.

The throughput advantage narrowed as document size increased. Across the three nesting depths, the ratio ranged from 1.453 to 1.471 at 1 KiB, from 1.327 to 1.350 at 4 KiB, and from 1.242 to 1.273 at 16 KiB. Thus, although PostgreSQL remained faster in every read-only cell, the relative difference between the systems was smaller for larger documents.

![Fig. 3. PostgreSQL/MongoDB throughput ratio for all 27 cells. Black bar: ratio of the median throughputs; open grey markers: ratio within each repetition (circle, triangle, diamond = repetitions 1, 2, 3). Dashed line: parity (1.0); values above 1.0 mean PostgreSQL was faster. Shaded cells: the faster engine differs between repetitions.](../../results/e1/figures/fig3_throughput_ratio.png)

![Fig. 4. Read latency (P50, P95, P99) per cell for Workloads C (top), B (middle) and A (bottom). Points: median of the three per-run percentiles; bars: their range. Linear y-axis starting at zero.](../../results/e1/figures/fig4_read_latency.png)

## C. Workload B: Read-Mostly Workload

Workload B consisted of 19 reads and one update per 20-operation block, representing a 95:5 read-to-update ratio. PostgreSQL achieved higher median throughput in all nine cells (Fig. 1). The ratio of median throughputs ranged from 1.267 to 1.433 (Fig. 3). PostgreSQL was also faster in all 27 paired repetitions, with per-repetition ratios between 1.249 and 1.443.

The read-latency results were consistent with the throughput comparison. PostgreSQL recorded lower P50, P95, and P99 read latency in every cell (Fig. 4). Median read P50 ranged from 0.308 to 0.379 ms for PostgreSQL and from 0.449 to 0.488 ms for MongoDB.

PostgreSQL also recorded lower update latency at all three reported percentiles in all nine cells (Fig. 5). Its update P50 ranged from 1.153 to 1.493 ms, compared with 1.453 to 1.581 ms for MongoDB. The difference was particularly visible at P95: MongoDB's P95 update latency was approximately 1.70 to 2.07 times the corresponding PostgreSQL value across the nine cells.

As in Workload C, the relative throughput advantage narrowed with increasing document size. Across nesting depths, the PostgreSQL-to-MongoDB ratio ranged from 1.423 to 1.433 at 1 KiB, 1.319 to 1.340 at 4 KiB, and 1.267 to 1.281 at 16 KiB.

No Workload B cell exhibited a throughput range greater than 10% across its three repetitions. The largest range was 3.89%, observed for MongoDB at 16 KiB and depth 3.

![Fig. 5. Update latency (P50, P95, P99) per cell for Workloads B (top) and A (bottom); Workload C has no updates. Points: median of the three per-run percentiles; bars: their range. Logarithmic y-axis because the A P99 values span 1.7–31.7 ms.](../../results/e1/figures/fig5_update_latency.png)

## D. Workload A: Update-Heavy Workload

Workload A consisted of ten reads and ten updates per 20-operation block, representing a 50:50 read-to-update ratio. Unlike Workloads C and B, its results showed substantial variation across experimental cells and repetitions.

The ratio of median throughputs ranged from 0.807 to 1.705 (Fig. 3). It was above 1.0 in six cells, all at 1 KiB and 4 KiB, and below 1.0 in the three cells at 16 KiB. However, the ratio of medians alone does not establish a consistent winner across repetitions.

PostgreSQL achieved higher throughput in all three repetitions in four cells: 1 KiB at depths 3 and 5, and 4 KiB at depths 3 and 5. In the remaining five cells, the direction of the paired comparison changed across repetitions. These cells, shaded in Fig. 3 and Fig. 6, are therefore classified as inconclusive at three repetitions.

The three 16 KiB cells require particular care. Their median throughput ratios were 0.807, 0.926, and 0.922 at depths 1, 3, and 5, respectively. Although these median ratios favor MongoDB, each cell contained one repetition in which PostgreSQL achieved higher throughput. For example, the per-repetition ratios at 16 KiB and depth 3 were 0.926, 1.004, and 0.773. The second repetition therefore slightly favored PostgreSQL (405.1 versus 403.5 ops/s). Consequently, none of the three 16 KiB cells supports a conclusive claim that MongoDB was faster.

Read latency was more consistent than throughput. PostgreSQL recorded lower P50, P95, and P99 read latency in all nine Workload A cells (Fig. 4). Median read P50 ranged from 0.339 to 0.466 ms for PostgreSQL and from 0.481 to 0.577 ms for MongoDB.

Update latency, however, depended on the percentile considered (Fig. 5). PostgreSQL had lower update P50 in eight of nine cells; the exception was 16 KiB at depth 3, where PostgreSQL recorded 3.251 ms compared with MongoDB's 2.937 ms. At P95, PostgreSQL was lower in eight cells, with the exception at 16 KiB and depth 5 (4.265 ms versus 3.913 ms). At P99, PostgreSQL recorded higher latency than MongoDB in four cells: 1 KiB at depth 5, and 16 KiB at depths 1, 3, and 5. The largest difference occurred at 16 KiB and depth 3, where the P99 values were 31.721 ms for PostgreSQL and 12.529 ms for MongoDB. At 16 KiB, the mean update latency, calculated as the median of the three per-run means, was higher for PostgreSQL than for MongoDB at all three depths: 2.79 versus 2.09 ms at depth 1, 4.61 versus 4.13 ms at depth 3, and 2.32 versus 2.01 ms at depth 5. Notably, this held even at depths 1 and 5, where PostgreSQL's update P50 was lower.

Across all sizes and depths, median throughput followed the same workload ordering for both systems: Workload A produced lower throughput than Workload B, which in turn produced lower throughput than Workload C. Workload A also exhibited the largest repetition variability. Per-run latency records show that updates accounted for 75% to 91% of the summed request latency in Workload A (77% to 91% for PostgreSQL and 75% to 88% for MongoDB), compared with 15% to 18% in Workload B.

![Fig. 6. Individual repetitions in Workload A, by document size and depth. PostgreSQL left, MongoDB right of each depth position; marker shape = repetition (circle, triangle, diamond = 1, 2, 3); horizontal bar = median. Open PostgreSQL markers: PostgreSQL autovacuum overlapped that run's measured phase. Shaded: the faster engine differs between repetitions.](../../results/e1/figures/fig6_workload_a_variability.png)

## E. Effects of Document Size and Nesting Depth

### 1) Document Size

For Workloads C and B, median throughput decreased as document size increased from 1 to 16 KiB (Fig. 1). In Workload C, PostgreSQL throughput decreased by approximately 16.5% to 18.4% across the three depths, while MongoDB throughput decreased by approximately 3.3% to 6.7%. In Workload B, the corresponding decreases were approximately 16.6% to 18.9% for PostgreSQL and 6.1% to 9.9% for MongoDB. For PostgreSQL, the throughput decrease from 1 to 4 KiB was 9.2% to 11.4% across Workloads C and B and the three depths, compared with 6.3% to 10.6% from 4 to 16 KiB. Although the percentage decreases were of a similar magnitude, the first occurred over a 3 KiB increase in document size, whereas the second occurred over a 12 KiB increase. The larger reduction per added KiB therefore occurred in the first step. The run diagnostics also recorded a corresponding change in PostgreSQL's physical storage: after loading, the 1 KiB documents were held in the main table (heap 22.8–26.1 MiB, with no TOAST data), whereas at 4 and 16 KiB almost all document data was stored in the out-of-line TOAST relation (heap 1.2 MiB; TOAST 59.5 MiB and 197.4–197.5 MiB, respectively).

The larger throughput reduction for PostgreSQL resulted in a narrower relative advantage at 16 KiB than at 1 KiB in both workloads. Nevertheless, PostgreSQL retained higher median throughput in every cell of Workloads C and B.

Read P50 latency also increased with document size in these workloads. From 1 to 16 KiB, the increase ranged from 19.1% to 21.8% for PostgreSQL and from 3.1% to 7.5% for MongoDB.

The size-related pattern was less consistent in Workload A. Throughput changes were non-monotonic in some depth configurations, and the large repetition ranges in several cells complicate comparisons across sizes. In particular, all three 16 KiB Workload A cells were inconclusive at three repetitions. Therefore, the Workload A results do not support an unqualified conclusion about the effect of document size.

### 2) Nesting Depth

For the read-only and read-mostly workloads, changing nesting depth from 1 to 5 produced relatively small differences in median throughput (Fig. 2). Across the tested sizes, the changes ranged from −2.3% to −0.1% for PostgreSQL and from −1.3% to +0.9% for MongoDB in Workload C. In Workload B, the corresponding ranges were −1.9% to −0.2% and −2.2% to −1.4%.

These differences were of a similar order to the typical repetition spread across cells. At 16 KiB, however, depth 3 produced the lowest median throughput of the three depths for both systems in all three workloads, up to 4.8% below depth 1 in Workloads C and B. Because this pattern is non-monotonic, it is not interpreted as a nesting-depth effect, and its cause was not determined. Accordingly, the observed values do not establish a distinct nesting-depth effect in Workloads C and B.

Workload A showed larger but non-monotonic changes. The throughput difference between depths 1 and 5 varied in direction across document sizes, from −16.2% to +18.0% for PostgreSQL and from −7.9% to +32.2% for MongoDB. The 16 KiB, depth-3 configuration also produced the lowest median throughput for both systems in this workload. However, this configuration coincided with elevated update-latency episodes and substantial repetition-level variation.

Furthermore, nesting depth and the path length to the updated attributes were varied together: the mutable fields were located at the deepest object level. Their individual effects therefore cannot be isolated in E1. The observed depth-related differences should be interpreted as the combined effect of structural nesting and update-path length, rather than as an independent measurement of nesting alone.

## F. Repetition Variability and Inconclusive Results

Five Workload A cells exhibited a change in the faster engine across the three paired repetitions. These were 1 KiB at depth 1, 4 KiB at depth 1, and 16 KiB at depths 1, 3, and 5. All three per-repetition throughput values for both systems are reported in Table II to make the direction changes explicit.

TABLE II: Per-repetition throughput in inconclusive Workload A cells

| Cell | PostgreSQL, rep 1 / 2 / 3 (ops/s) | MongoDB, rep 1 / 2 / 3 (ops/s) | PG/Mongo ratio, rep 1 / 2 / 3 |
|---|---|---|---|
| 1 KiB, depth 1 | 1,316.6 / 1,288.1 / 610.5 | 1,035.2 / 1,032.0 / 856.7 | 1.272 / 1.248 / 0.713 |
| 4 KiB, depth 1 | 1,212.1 / 1,189.8 / 618.8 | 698.0 / 918.0 / 632.9 | 1.736 / 1.296 / 0.978 |
| 16 KiB, depth 1 | 609.5 / 872.3 / 613.2 | 675.9 / 857.8 / 759.4 | 0.902 / 1.017 / 0.807 |
| 16 KiB, depth 3 | 392.8 / 405.1 / 391.6 | 424.3 / 403.5 / 506.6 | 0.926 / 1.004 / 0.773 |
| 16 KiB, depth 5 | 723.5 / 797.9 / 708.1 | 824.8 / 734.9 / 784.3 | 0.877 / 1.086 / 0.903 |

Seven distinct cells, including all five inconclusive cells, exhibited a throughput range greater than 10% in at least one database system, where the range is calculated as (maximum − minimum) divided by the median. This set included six Workload A cells and one read-only cell (16 KiB, depth 1, Workload C). A range above 10% did not necessarily imply an inconclusive engine comparison: for example, PostgreSQL was faster in all three repetitions at 1 KiB, depth 5, Workload A, despite the range exceeding 10% for both systems.

The variability analysis identified episodes of elevated update latency in 25 of the 108 measured runs containing updates. These episodes appeared in both database systems and clustered in time. In affected repetitions, update latency was elevated for part or all of the measured phase, while read latency changed much less. The cause of these episodes was not established by the available diagnostics.

Background activity was recorded rather than suppressed. PostgreSQL autovacuum overlapped eight measured runs, all in 1 KiB Workload A configurations (Fig. 6). Requested PostgreSQL checkpoints occurred during the measured phase only in the nine 16 KiB Workload A runs. MongoDB recorded one WiredTiger checkpoint during the measured phase in 76 runs and two in 5 runs. These observations did not distinguish consistently between faster and slower repetitions and are not treated as explanations for the observed variability.

The results should therefore be interpreted descriptively. With only three repetitions per cell, the five inconsistent Workload A comparisons remain inconclusive, and the cause of the observed latency episodes remains unresolved.

## G. Indexing Experiment (E2)

### 1) Runs and Reporting

E2 compared the seven index configurations of Section III-J (PG-0, PG-1, PG-2 and PG-GIN in PostgreSQL; MG-0, MG-1 and MG-2 in MongoDB) on six datasets. All 182 runs were accepted, and in every indexed run the recorded plan of every query parameter used the intended index. Table III reports the median P50 of Q1 (about 20 documents at 20,000 and 200 at 200,000) and of Q2 (about 1 and 10 documents). Inconclusive comparisons (Section III-J) are marked †. The 51 window runs (plan orders 29–79) are counted in Table III and described in Section IV-G6; Table S1 repeats the statistics without them.

TABLE III: E2 query latency, median P50 (ms)

| Dataset (window runs) | Query | PG-0 | PG-1 | PG-2 | PG-GIN | MG-0 | MG-1 | MG-2 |
|---|---|---|---|---|---|---|---|---|
| 20k, 1 KiB, d1 (11/35) | Q1 | 4.579 | 0.451 | 0.455 | 0.463 | 18.604 | 0.575 | 0.584 |
| | Q2 | 4.280 | 0.322 | **0.297** | 0.310 | 18.771 | 0.530 | 0.498 |
| 20k, 1 KiB, d5 (9/35) | Q1 | 9.643 | 0.547 | 0.550 | 0.554 | 21.581 | 0.626 | 0.643 |
| | Q2 | 9.213 | 0.326 | **0.304** | 0.308 | 21.120 | 0.536 | 0.509 |
| 20k, 16 KiB, d1 (10/35) | Q1 | 234.616 | 1.582 | 1.432 | 1.648 | 22.428 | 0.801 | 0.787 |
| | Q2 | 235.711 | 0.654† | **0.341** | 0.367 | 22.221 | 0.576† | 0.522 |
| 20k, 16 KiB, d5 (8/35) | Q1 | 239.891 | 1.539 | 1.576 | 1.878 | 34.356 | 0.902 | 0.935 |
| | Q2 | 238.684 | 0.602† | **0.349** | 0.384 | 33.877 | 0.595† | 0.536 |
| 200k, 1 KiB, d1 (4/21) | Q1 | 58.967 | 2.643† | 1.987† | 2.040 | 184.691 | 2.005† | 2.052† |
| | Q2 | 58.063 | 1.291† | **0.390** | 0.463 | 186.238 | 1.027† | 0.586 |
| 200k, 1 KiB, d5 (9/21) | Q1 | 93.959 | 4.164 | 3.332 | 4.331 | 215.913 | 2.716 | 2.920 |
| | Q2 | 87.162 | 1.622 | **0.432** | 0.747 | 213.668 | 1.054 | 0.590 |

Bold: lowest Q2 value in the dataset. †: faster engine differs between repetitions for that PostgreSQL/MongoDB pair (inconclusive). PG-GIN has no MongoDB counterpart. Window runs: runs of that dataset in plan orders 29–79 / all runs of that dataset.

### 2) Full-Scan Baselines

Without a secondary index, both systems scanned the whole table or collection. PostgreSQL had the lower P50 at 1 KiB and MongoDB at 16 KiB, in all repetitions and for both queries. At 1 KiB, PostgreSQL's Q1 P50 was 4.579 and 9.643 ms with 20,000 documents and 58.967 and 93.959 ms with 200,000 documents, against 18.604 to 215.913 ms for MongoDB. At 16 KiB, MongoDB recorded 22.428 and 34.356 ms, against 234.616 and 239.891 ms for PostgreSQL. This reversal is consistent with the documented out-of-line storage of large `jsonb` values in PostgreSQL [4], which E1 recorded at 4 and 16 KiB (Section IV-E). E2 did not isolate the cost of retrieving that storage.

### 3) Indexed Queries

For Q2, PG-2 recorded the lowest median P50 of all seven configurations in every dataset, from 0.297 to 0.432 ms. It was also faster than MG-2 in every repetition of every dataset. Within PostgreSQL, the difference between PG-2 and PG-GIN was small at 20,000 documents and 1 KiB (0.297 versus 0.310 ms and 0.304 versus 0.308 ms), and PG-GIN had a lower Q2 P50 than PG-2 in one of five repetitions at depth 1 and two of five at depth 5.

The single-field indexes behaved differently in the two systems for Q2. At 16 KiB, PG-1 recorded 0.654 and 0.602 ms, about 1.9 and 1.7 times PG-2 (0.341 and 0.349 ms). MG-1 recorded 0.576 and 0.595 ms, about 1.1 times MG-2 (0.522 and 0.536 ms). At 200,000 documents the ratio was 3.3 and 3.8 for PostgreSQL and 1.8 for MongoDB at both depths. MongoDB's recorded plans show that MG-1 examined all documents of the selected category to return the Q2 result (20 documents for 1 at 20,000; 200 for 10 at 200,000), whereas MG-2 examined only the returned documents. This is consistent with the documented behavior of compound indexes [11]. PostgreSQL's plans used the PG-1 index in a bitmap heap scan; the number of rows it examined was not recorded.

For Q1, the faster system changed with document size and dataset size. At 20,000 documents and 1 KiB, all three PostgreSQL indexes (0.451 to 0.554 ms) were faster than both MongoDB indexes (0.575 to 0.643 ms), and the paired comparisons favored PostgreSQL in every repetition. At 16 KiB, MongoDB's indexes (0.787 to 0.935 ms) were faster than PostgreSQL's (1.432 to 1.878 ms) in every repetition. At 200,000 documents and depth 5, MongoDB was faster in every repetition (2.716 and 2.920 ms versus 3.332 to 4.331 ms). At 200,000 documents and depth 1, both index pairs were inconclusive, and the five indexed configurations lay between 1.987 and 2.643 ms.

At 200,000 documents and depth 5, the Q1 P99 of all five indexed configurations was 16.99 to 20.09 ms, compared with 2.22 to 4.77 ms at depth 1. This occurred in both systems and in all three repetitions. The slow queries were not specific to query parameters: about 1.5 queries per round of 200 exceeded 10 ms, at regular intervals. The cause was not investigated.

### 4) Index Size and Build Time

TABLE IV: Index size (MiB) and median build time (s)

| Dataset | PG-1 | PG-2 | PG-GIN | MG-1 | MG-2 |
|---|---|---|---|---|---|
| 20k, 1 KiB, d1 | 0.16 / 0.016 | 0.62 / 0.019 | 5.75 / 0.186 | 0.20 / 0.049 | 0.31 / 0.047 |
| 20k, 1 KiB, d5 | 0.16 / 0.018 | 0.62 / 0.023 | 19.09 / 0.619 | 0.20 / 0.045 | 0.31 / 0.049 |
| 20k, 16 KiB, d1 | 0.16 / 0.258 | 0.62 / 0.419 | 5.59 / 0.577 | 0.20 / 0.049 | 0.31 / 0.051 |
| 20k, 16 KiB, d5 | 0.16 / 0.259 | 0.62 / 0.422 | 18.55 / 1.093 | 0.20 / 0.060 | 0.31 / 0.066 |
| 200k, 1 KiB, d1 | 1.32 / 0.099 | 1.97 / 0.140 | 51.81 / 1.774 | 1.74 / 0.326 | 2.73 / 0.333 |
| 200k, 1 KiB, d5 | 1.32 / 0.124 | 1.97 / 0.174 | 167.99 / 5.734 | 1.74 / 0.351 | 2.73 / 0.384 |

Sizes are from the storage statistics recorded after each build. They were identical in all repetitions except one PG-GIN cell, which had two distinct values.

The B-tree indexes of both systems had the same size at both document sizes and both depths for a given number of documents. The GIN `jsonb_path_ops` index grew by a factor of about 3.3 from depth 1 to depth 5 (3.32 at both 20,000-document sizes and 3.24 at 200,000), and changed by less than 3% between 1 and 16 KiB. The PostgreSQL documentation states that this operator class creates one index item for each value in the data, including array elements, as a hash of the value and the keys leading to it [2]. In the generated documents, depth determines the number of values (12 at depth 1, 40 at depth 5), whereas document size changes only the length of the text strings (Section III-D). The observed growth is consistent with this.

Building a PostgreSQL B-tree index took about 14 to 22 times longer at 16 KiB than at 1 KiB (0.258 to 0.422 s versus 0.016 to 0.023 s) for indexes of the same size, whereas MongoDB's build times differed by a factor of at most 1.4. This is consistent with the index expression being evaluated on out-of-line stored documents at 16 KiB [4], [10]; the build components were not timed separately. GIN builds took the longest in every dataset.

### 5) Update Overhead with Indexes

Each run applied 5,000 updates of E1's update mix, which modify `status` and `counter`. Neither field is indexed by PG-1, PG-2, MG-1 or MG-2. PG-GIN, by contrast, indexes every value of the document, including these two fields, so each update changes its entries. Update overhead is the median update P50 with an index divided by that of the same system's baseline on the same dataset. Excluding the window runs, it was between 0.95 and 1.06 for every index in all six datasets, in both systems. With all runs, it was between 0.96 and 1.06 in five datasets. At 200,000 documents and depth 5, the values were 0.65 to 0.72, because two of the three baseline runs of each system fell in the window (Section IV-G6).

Measured by update P50, the PostgreSQL indexes therefore added no visible update latency, although the share of heap-only tuple (HOT) updates fell when an index was present. Without a secondary index the HOT share was 0.49 to 0.55 at 20,000 documents and 1 KiB, 0.94 at 16 KiB and 0.07 to 0.09 at 200,000 documents. With any of the three indexes it was 0.034 to 0.039, 0.000 and 0.004 to 0.008, respectively. A non-HOT update must recompute indexed expressions [10]. In MongoDB, an update maintains only the indexes whose keys it affects [13], and E2 updates did not change the fields indexed by MG-1 or MG-2. The update overhead of PG-GIN, whose entries the updates did change, lay in the same range as that of the B-tree indexes (0.96 to 1.04 in the five datasets with all runs; 0.96 to 1.06 in all six without the window). For the B-tree and MongoDB indexes, the measurement is conditional on updates of non-indexed fields; updates of the fields they index were not tested.

### 6) Time-Clustered Latency Elevation

The 51 runs with plan orders 29 to 79 started between 16:18 and 17:34 on 11 December 2026, during an E2 stage that ran from 15:37 to 19:28. They covered all six datasets and all seven configurations, and their update P50 was elevated in every one of them. Relative to the other runs of the same dataset and configuration, the window runs showed:
- update P50 a median of 1.53 times higher (range 1.39 to 2.21);
- indexed-query P50 a median of 1.54 times higher (range 1.24 to 2.92);
- full-scan baseline query P50 a median of 1.10 times higher (range 1.01 to 2.20).

Within each window run, update latency was elevated throughout the measured update phase rather than in episodes. During the update phase, the dominant disk device recorded fewer writes per second in window runs than in the other runs (median 895 versus 1,403), with a higher mean write wait (0.55 versus 0.39 ms). The cause of the elevation was not established.

### 7) Sensitivity to the Window

Without the window runs (Table S1), every statement in Sections IV-G2 to IV-G5 holds, with the update-overhead difference already noted in Section IV-G5. The classification of the PostgreSQL/MongoDB comparisons changes in two places:
- PG-1/MG-1 is no longer inconclusive for Q2 at 16 KiB and depth 1, nor for Q1 and Q2 at 200,000 documents and depth 1; MongoDB is faster in all remaining repetitions.
- PG-1/MG-1 for Q2 at 16 KiB and depth 5, and PG-2/MG-2 for Q1 at 200,000 documents and depth 1, remain inconclusive in both versions.

## H. Bulk-Insertion Experiment (E3)

### 1) Runs and Reporting

E3 compared the three insertion methods of Section III-K in 36 cells, with 324 planned runs.

Document counts were set per cell from a calibration at 20,000 documents (Section III-K) and range from 40,000 to 760,000. The 10 s minimum insertion time was a design target for measurement stability, not a validity criterion. Insertion rates rose at the larger final counts, and 86 of the 320 accepted runs, in 16 of the 36 cells, had a timed insertion of 4.7 to 10.0 s; these runs are included. For comparison, E1 flagged measured phases shorter than 30 s for review. Using only repetitions in which all compared runs lasted at least 10 s, no conclusive faster-engine or `COPY`-versus-`INSERT` result in these 16 cells reversed, although 9 and 7 of them, respectively, had no such repetition. All methods and both systems in a cell used the same count, so engines and methods are compared within a cell. Counts differ between cells, including between the two index states of the same size, depth and batch size in 15 of 18 groups. Comparisons across cells therefore compare rates measured at different final table sizes.

There were 346 run attempts:
- 320 were accepted.
- 26 were rejected under E1's swap rule, which allows no swap activity during the measured interval; swap-in was zero in all of them. Of the rejected runs, 25 were MongoDB runs and one a PostgreSQL run.
- Each plan position without an accepted run was retried once. This applied to 22 positions; 18 retries were accepted.

The four plan positions that remain without an accepted run are all MongoDB runs at 16 KiB and depth 3. As a result, the cell at batch size 1,000 without an index has no MongoDB result, and the cell at batch size 100 with an index has two MongoDB repetitions. Table S2 compares each rejected run's insertion rate with the accepted runs of the same cell and method. The median ratio was 1.06 (range 0.77 to 1.36, 20 runs). Rejected runs are not used in the results. Table V reports the median insertion rate per cell.

TABLE V: E3 median insertion rate (documents/s; accepted repetitions in parentheses where fewer than three)

| Size, depth | Batch | Index | Documents | PG INSERT | PG COPY | MongoDB | Faster engine |
|---|---|---|---|---|---|---|---|
| 1 KiB, d1 | 100 | none | 240,000 | 29,640 | 32,412 | 27,850 | PG |
| | 100 | PG-1/MG-1 | 380,000 | 27,442 | 28,387 | 25,053 | PG |
| | 1000 | none | 760,000 | 37,873 | 45,873 | 75,692 | MG |
| | 1000 | PG-1/MG-1 | 510,000 | 40,499 | 75,124 | 65,822 | PG |
| 1 KiB, d3 | 100 | none | 230,000 | 24,850 | 28,919 | 26,009 | PG |
| | 100 | PG-1/MG-1 | 250,000 | 23,556 | 27,105 | 24,492 | inconclusive |
| | 1000 | none | 740,000 | 33,094 | 45,292 | 64,414 | MG |
| | 1000 | PG-1/MG-1 | 620,000 | 28,927 | 48,208 | 58,252 | MG |
| 1 KiB, d5 | 100 | none | 310,000 | 21,670 | 25,686 | 26,146 | inconclusive |
| | 100 | PG-1/MG-1 | 190,000 | 19,905 | 24,666 | 23,715 | inconclusive |
| | 1000 | none | 640,000 | 27,655 | 49,068 | 58,750 | MG |
| | 1000 | PG-1/MG-1 | 520,000 | 26,581 | 46,230 | 53,030 | MG |
| 4 KiB, d1 | 100 | none | 170,000 | 16,504 | 19,117 | 19,267 | MG |
| | 100 | PG-1/MG-1 | 170,000 | 15,148 | 17,487 | 17,200 | PG |
| | 1000 | none | 410,000 | 14,459 | 19,317 | 17,636 | inconclusive |
| | 1000 | PG-1/MG-1 | 410,000 | 15,076 | 17,638 | 17,921 | inconclusive |
| 4 KiB, d3 | 100 | none | 190,000 | 13,122 | 16,559 | 17,345 | inconclusive |
| | 100 | PG-1/MG-1 | 150,000 | 13,895 | 16,238 | 17,220 | inconclusive |
| | 1000 | none | 220,000 | 17,521 | 22,104 | 28,522 | MG |
| | 1000 | PG-1/MG-1 | 360,000 | 14,125 | 18,503 | 24,993 | MG |
| 4 KiB, d5 | 100 | none | 200,000 | 13,354 | 15,654 | 16,193 | inconclusive |
| | 100 | PG-1/MG-1 | 200,000 | 12,738 | 16,485 | 17,211 | MG |
| | 1000 | none | 330,000 | 14,913 | 21,757 | 26,451 | inconclusive |
| | 1000 | PG-1/MG-1 | 340,000 | 15,153 | 19,439 | 23,450 | MG |
| 16 KiB, d1 | 100 | none | 100,000 | 5,232 | 5,435 | 4,743 | PG |
| | 100 | PG-1/MG-1 | 70,000 | 6,048 | 6,819 | 4,784 | inconclusive |
| | 1000 | none | 90,000 | 6,168 | 7,578 | 5,974 | PG |
| | 1000 | PG-1/MG-1 | 70,000 | 6,030 | 7,676 | 10,015 | inconclusive |
| 16 KiB, d3 | 100 | none | 90,000 | 5,252 | 4,817 | 5,008 | PG |
| | 100 | PG-1/MG-1 | 100,000 | 4,174 | 5,121 | 4,851 (2) | PG |
| | 1000 | none | 140,000 | 5,948 | 6,526 | – (0) | n/a |
| | 1000 | PG-1/MG-1 | 90,000 | 5,566 | 7,392 | 7,006 | PG |
| 16 KiB, d5 | 100 | none | 60,000 | 5,449 | 6,650 | 7,905 | MG |
| | 100 | PG-1/MG-1 | 40,000 | 5,517 | 6,806 | 7,604 | MG |
| | 1000 | none | 70,000 | 5,654 | 7,624 | 9,285 | inconclusive |
| | 1000 | PG-1/MG-1 | 100,000 | 5,826 | 7,096 | 6,705 | inconclusive |

Faster engine: the faster PostgreSQL method compared with MongoDB in each repetition; "inconclusive" means the faster engine differs between repetitions.

### 2) Methods and Batch Size

Within PostgreSQL, `COPY` achieved a higher rate than multi-row `INSERT` in all three repetitions in 32 of 36 cells, and in two of three repetitions in the other four.

At 1 KiB the results followed a consistent pattern. With batches of 1,000 documents, MongoDB was faster than both PostgreSQL methods in all repetitions in five of six cells, at 53,030 to 75,692 documents/s. The exception was depth 1 with an index, where `COPY` was faster in all repetitions (75,124 versus 65,822 documents/s). With batches of 100 documents, `COPY` was faster than MongoDB in all repetitions in three cells, and the other three were inconclusive. Every 1 KiB comparison of batch sizes showed a higher rate at 1,000 documents than at 100 documents for the same method, depth and index state:
- `INSERT`: 1.23 to 1.48 times higher;
- `COPY`: 1.42 to 2.65 times higher;
- MongoDB: 2.24 to 2.72 times higher.

These comparisons involve different document counts.

At 4 and 16 KiB the faster engine varied between cells, and many comparisons were inconclusive: six of 12 cells at 4 KiB and four of 11 comparable cells at 16 KiB. Of the conclusive cells, MongoDB was faster in five and PostgreSQL in one at 4 KiB, while PostgreSQL was faster in five and MongoDB in two at 16 KiB. The batch-size ratio at these sizes ranged from 0.88 to 2.09, with no consistent direction. Across all sizes, 13 of the 35 cells with results for both systems were inconclusive.

### 3) Index Cost on Insertion

The cost of the index during insertion can be compared only where both index states used the same document count. This applies to three groups, all at 4 KiB:
- depth 1, batch 100 (170,000 documents);
- depth 1, batch 1,000 (410,000 documents);
- depth 5, batch 100 (200,000 documents).

In these groups, the ratio of the median rate with the index to that without it was:
- `INSERT`: 0.918, 1.043 and 0.954;
- `COPY`: 0.915, 0.913 and 1.053;
- MongoDB: 0.893, 1.016 and 1.063.

Only in one case did all repetitions with the index fall below all repetitions without it: MongoDB at depth 1 with batch size 100. In the other eight method-group combinations the ranges overlapped. In the remaining 15 groups, the two index states used different document counts, so the effect of the index on insertion is not reported for them (Section IV-H1).

## I. Summary of Observed Results

The E1 results show workload-dependent performance differences between PostgreSQL JSONB and MongoDB. PostgreSQL achieved higher median throughput in all read-only and read-mostly cells, and the direction was consistent across all paired repetitions in those workloads. It also recorded lower read latency at P50, P95, and P99 in all 27 cells across the three workloads. Under the update-heavy workload, the throughput comparison was less consistent: PostgreSQL was faster in every repetition in four cells, five cells remained inconclusive, and PostgreSQL recorded higher P99 update latency in four cells. Increasing document size was associated with lower throughput in the read-only and read-mostly workloads, although the relative throughput difference between the systems narrowed. Nesting-depth differences were small in those workloads, and Workload A showed larger variability and non-monotonic changes.

In E2, the faster system depended on the index and the query. With the compound indexes, PostgreSQL had the lowest latency for the two-field query in every dataset and was faster than MongoDB in every repetition; with the single-field indexes, its latency for that query rose more than MongoDB's. Without a secondary index, PostgreSQL was faster at 1 KiB and MongoDB at 16 KiB. B-tree index sizes did not depend on document size, the GIN index grew with nesting depth, and no index visibly changed median update latency. These statements hold with and without the 51 window runs, apart from the differences stated in Section IV-G7.

In E3, `COPY` was faster than multi-row `INSERT` in almost every cell. MongoDB was faster at 1 KiB with batches of 1,000 documents, PostgreSQL in most conclusive cells at 16 KiB, and many cells at 4 and 16 KiB were inconclusive. Where the two index states could be compared at equal document counts, the index changed insertion rates by at most 11%.

These findings are limited to the access paths and conditions tested in the three experiments.


# V. DISCUSSION

This section interprets the results reported in Section IV. Sections V-A to V-D discuss E1, Section V-E discusses E2, and Section V-F discusses E3. Section V-G examines which patterns hold across the three experiments, and Section V-H discusses the time-clustered latency elevation observed in E1 and E2. Statements are limited to the conditions under which the experiments were run: a single client worker on one host, datasets of 20,000 to 760,000 documents, and the configurations described in Section III. Where an explanation draws on documented system behavior, the source is cited; where E1 did not measure the component in question, the explanation is identified as unverified.

## A. Workload Composition and the Role of the Update Path

The comparison between the two systems was stable in Workloads C and B and unstable in Workload A. PostgreSQL achieved higher throughput in every cell and every paired repetition of the read-only and read-mostly workloads, and its read latency was lower at all three percentiles in all 27 cells, including those of Workload A. The read path therefore favored PostgreSQL consistently across every tested document size, nesting depth and workload. The change in Workload A is located in the update path rather than in the read path.

The share of request time spent on updates accounts for this difference. Workload C contains no updates, so its throughput depends on read latency alone. In Workload B, updates make up one operation in 20 but, because each update takes several times longer than a read, they accounted for 15% to 18% of the summed request latency (Section IV-D). In Workload A, the corresponding share was 75% to 91%. The read advantage therefore dominates the throughput of Workloads C and B, whereas the throughput of Workload A is determined mainly by update latency. The gap between the systems was narrower for updates than for reads: PostgreSQL's update P50 was lower in eight of the nine Workload A cells, but by a smaller relative margin than its read P50, and at 16 KiB and depth 3 the order was reversed. As the update share rises, the comparison therefore becomes increasingly sensitive to the update path, where the systems are closest. This explanation accounts for the distribution of time across operation types. It does not explain why the update latencies of the two systems differ.

The variability observed in Workload A follows the same path. The elevated-latency episodes identified in 25 of the 108 runs containing updates raised update latency, while read latency changed much less (Sections III-H and IV-F). The update-latency episodes affect A more substantially than B, while they do not apply to C, which contains no updates. The notable variability observed in C was a separate whole-run read-latency shift, in one MongoDB repetition at 16 KiB and depth 1. The episodes occurred in both systems and were clustered in time; the available diagnostics did not establish their cause, and they are not attributed here to autovacuum, checkpoints, document size or nesting depth.

Why an update costs several times as much as a read cannot be answered from E1 alone. Both systems were configured to acknowledge an update only after the corresponding write-ahead log or journal flush (Section III-C); WiredTiger documents that it "uses a write-ahead log (i.e. journal) in combination with checkpoints to ensure data durability" [5]. A per-update flush is a plausible contributor to the gap between read and update latency in both systems, and the WSL2 virtual disk may affect the cost of such flushes. Neither the flush path nor host-level disk latency was instrumented, however, so the contribution of these factors remains unverified. Section III also notes that the two durability mechanisms and their group-commit behavior are not identical, which means that update costs need not scale alike in the two systems.

The update results are also conditional on configuration. Ferreira et al. [18] reported that consistency settings can change measured performance substantially, and the E1 update results apply only to the durability settings used here. In addition, E1 updates involved no secondary-index maintenance, because only the primary-key index existed. In MongoDB, an update maintains the indexes whose keys it affects [13]; in PostgreSQL, indexed expressions are recomputed for every update that is not performed as a heap-only tuple update [10]. E2 measured updates with secondary indexes present: for updates of fields that the B-tree and MongoDB indexes do not cover, update P50 did not change visibly (Section V-E).

## B. Document Size

In the read-only and read-mostly workloads, larger documents reduced PostgreSQL's throughput more than MongoDB's. Between 1 and 16 KiB, PostgreSQL lost 16.5% to 18.9% of its throughput, whereas MongoDB lost 3.3% to 9.9%. The narrowing of the PostgreSQL-to-MongoDB ratio, from 1.42–1.47 at 1 KiB to 1.24–1.28 at 16 KiB, is a direct consequence of this difference in size sensitivity, which is also visible in read P50 latency. PostgreSQL nevertheless remained faster at every tested size. E1 provides no evidence about documents larger than 16 KiB, and the narrowing should not be extrapolated beyond the tested range.

The form of PostgreSQL's size dependence is informative. Its reduction per added kilobyte was considerably larger between 1 and 4 KiB than between 4 and 16 KiB, and the run diagnostics recorded a corresponding change in physical storage: at 1 KiB the documents were held in the main table, whereas at 4 and 16 KiB almost all document data was stored in the out-of-line TOAST relation (Section IV-E). The two observations coincide; E1 does not show that one causes the other.

The PostgreSQL documentation describes the mechanism involved. TOAST is triggered when a row value is wider than `TOAST_TUPLE_THRESHOLD` bytes, normally 2 kB, and under the default `EXTENDED` strategy "Compression will be attempted first, then out-of-line storage if the row is still too big" [4]. The documentation further states that "The big values of TOASTed attributes will only be pulled out (if selected at all) at the time the result set is sent to the client," and that a compressed datum "must be decompressed before use" [4]. Because every E1 read returned the complete document (Section III-C), reads of documents stored out of line required the corresponding TOAST values to be retrieved and, where compressed, decompressed. MongoDB's documentation, by contrast, states that collection data in the WiredTiger internal cache "is uncompressed" and that "data must be uncompressed to be manipulated by the server" [5]; the WiredTiger cache was configured at approximately 2.85 GiB (Section III-C), and all E1 datasets fit in memory at the host level (Section VI-E). However, per-run residency of every document in the WiredTiger internal cache was not verified. These documented differences are consistent with PostgreSQL's steeper size dependence. E1, however, recorded no per-component timings, and [4] gives no cost figures, so the contribution of TOAST retrieval and decompression to the observed throughput difference was neither isolated nor quantified.

Other factors may also contribute. Larger responses may require more time to transmit and decode in the client driver, which in E1 meant parsing JSON text in psycopg and decoding BSON in PyMongo (Section III-G). This cost applies to both systems, may differ between the drivers, and was not measured separately from server-side work. At 16 KiB, the PostgreSQL table (approximately 199 MiB) also exceeded the default 128 MB `shared_buffers` [23], so some reads may have been served from the operating-system page cache rather than from PostgreSQL's own buffer pool. Buffer hit ratios were not recorded, and this difference in cache regime is therefore stated as a condition of the experiment rather than offered as an explanation.

The same mechanism has a documented counterpart for updates. The PostgreSQL documentation states that "an UPDATE of a row with out-of-line values incurs no TOAST costs if none of the out-of-line values change" [4]. Every E1 update modified the `jsonb` document, so this exemption did not apply at 4 and 16 KiB, and Section III-D reports that the out-of-line storage grew during update workloads. The documentation does not quantify the resulting cost, and E1 did not measure it.

In Workload A, document size cannot be interpreted in the same way. The size pattern was non-monotonic, the repetition ranges were large, and all three 16 KiB cells were inconclusive. The lower median throughput at 16 KiB in Workload A should therefore not be read as a clean effect of document size.

## C. Nesting Depth

In Workloads C and B, increasing the nesting depth from 1 to 5 changed median throughput by at most 2.3%, a difference of the same order as the spread between repetitions. Within the access pattern of E1, nesting depth up to five levels therefore had little systematic influence on primary-key access. A plausible reading is that a primary-key read returns the whole document and does not navigate to a nested field on the server, so the internal structure of the document matters little for this operation. E1 contains no query that filters or projects on a nested path, so this reading could not be tested, and the result should not be extended to such queries.

The 16 KiB cells depart from this pattern. At that size, depth 3 produced the lowest median throughput of the three depths in all three workloads and for both systems, up to 4.8% below depth 1 in Workloads C and B. Because throughput recovered at depth 5, the pattern is non-monotonic and does not indicate a nesting-depth effect. Its cause was not determined. The run records narrow the possibilities without resolving them: the dip appeared in both systems; in Workloads C and B, the depth-3 runs were executed outside the periods in which the update-latency episodes clustered; and the storage sizes recorded in the run diagnostics after loading were nearly identical across the three depths at 16 KiB in both systems. In Workload A, by contrast, the 16 KiB depth-3 runs fell within such a period, and both systems showed elevated update latency for most of each run. Factors not examined in E1, such as the generated content of this particular size–depth configuration or the state of the host during those runs, remain open questions rather than explanations.

Depth-related observations on updates are further limited by the design. The mutable fields were located at the deepest level of each document, so nesting depth and the path length to the updated attributes varied together (Section III-D). Any depth difference in update performance therefore reflects both factors, and E1 cannot separate them. Pandiangan and Tjahjono [22] could not separate the effect of nesting in their dataset either. E1 controls depth explicitly, but only for whole-document primary-key access; the two studies concern different access patterns, and neither confirms nor contradicts the other on this point.

## D. Reading Throughput and Latency Together

Because E1 used a single worker in a closed loop, throughput and latency are not independent measures (Section III-G). Derived from the run records, the timed request latency accounted for 99.2% to 99.9% of the measured wall-clock time in every cell. Throughput was therefore almost exactly the reciprocal of the mean request latency, and the time spent in the client between requests was negligible. The mean, in turn, includes the tail of the latency distribution.

This relationship explains a result in Workload A that otherwise appears contradictory. At 16 KiB and depths 1 and 5, PostgreSQL had a lower update P50 than MongoDB but lower throughput. Its mean update latency, reported in Section IV-D, was higher at all three 16 KiB depths, and its update P99 was also higher at all three depths. A lower median latency did not translate into higher throughput because a heavier tail raised the mean. Conversely, throughput alone does not show how operations are delayed: a uniformly slower path and occasional long stalls can produce the same throughput. In Workload B, MongoDB's update P95 was 1.70 to 2.07 times PostgreSQL's, compared with a much smaller difference at P50, a contrast that a single throughput figure would conceal.

For this reason, neither throughput nor a single percentile is sufficient to rank the systems. In Workload A, P50 and P95 favored PostgreSQL in eight of nine cells, while P99 favored MongoDB in four. Which result matters depends on the requirement: throughput for sustained processing rates, P50 for typical response time and P99 for applications with latency targets. With a single client, these tail values arise from stalls within one request stream, not from queueing among concurrent clients. They should not be compared with tail latencies measured under saturation.

## E. Secondary Indexes (E2)

**Index scope.** The clearest E2 result concerns how much of the predicate the index covers. For Q2, the compound PostgreSQL index (PG-2) had the lowest median P50 in every dataset and was faster than its MongoDB counterpart (MG-2) in every repetition. With only a single-field index, the two systems responded differently. MongoDB's recorded plans show that MG-1 examined all documents of the selected category and filtered them by region, whereas MG-2 examined only the returned documents. This is consistent with the documented role of compound indexes [11]. The cost of the single-field index was moderate in MongoDB: about 1.1 times MG-2 at 20,000 documents and 1.8 times at 200,000. In PostgreSQL it was larger: about 1.7 to 1.9 times PG-2 at 16 KiB and 3.3 to 3.8 times at 200,000 documents. PostgreSQL's plans show a bitmap heap scan for PG-1, but the number of rows it examined was not recorded. The reason for the larger penalty therefore remains unverified. As a result, PostgreSQL's advantage for Q2 depended on the index: it held in every repetition with the compound indexes, whereas with the single-field indexes MongoDB was faster in every repetition at 200,000 documents and depth 5.

**GIN as a general alternative.** The GIN `jsonb_path_ops` index serves containment queries on any field of the document [2], so one index served both Q1 and Q2 without naming the queried fields. At 20,000 documents and 1 KiB its latency was within a few percent of PG-2. At 200,000 documents and depth 5, however, its Q2 P50 was 0.747 ms against 0.432 ms for PG-2, and its Q1 P50 was the highest of the indexed configurations. Its size was between 9 and 85 times that of PG-2, and it took the longest to build in every dataset. The size grew with depth by about the ratio of indexed values (40 to 12) and hardly at all with document size, which is consistent with the documented structure of one index item per value [2] (Section IV-G4). Within E2, GIN therefore traded generality for size and build time; whether that trade is favorable depends on whether queries on unanticipated fields are required, which E2 did not test.

**Update cost of indexes.** With any index present, update P50 remained between 0.95 and 1.06 times the baseline when the window runs are excluded, in both systems. This held even where index maintenance clearly increased in PostgreSQL. The HOT share fell to between 0.000 and 0.039, so nearly every update had to recompute the indexed expressions [10], and every update changed entries of the PG-GIN index. That this did not appear in update P50 suggests that, under per-update durable commits, the additional maintenance was small relative to the rest of the update. E2 did not measure the components of update latency, however, so this reading is unverified. It also applies only to the median: E2's update overhead was not evaluated at P99, and updates of the fields indexed by the B-tree and MongoDB indexes were not tested.

**Structure at equal payload.** At 200,000 documents, Q1 returned 200 documents of 1 KiB at both depths. MongoDB was faster in every repetition at depth 5, while the comparison was inconclusive at depth 1. At depth 5, both systems also showed a Q1 P99 of 17 to 20 ms, against 2 to 5 ms at depth 1. Both observations indicate that document structure affected multi-document queries even at equal returned size. E2 did not establish the cause, and the second observation is reported without explanation (Section IV-G3).

## F. Bulk Insertion (E3)

The insertion results depended on document size and batch size, with no single faster system. At 1 KiB, larger batches raised the insertion rate of every method, and most strongly for MongoDB (2.24 to 2.72 times). With batches of 1,000 documents, MongoDB was faster in five of six cells. With batches of 100 documents, `COPY` was faster than MongoDB in three cells and the other three were inconclusive. These batch comparisons involve different document counts (Section IV-H1), so they describe rates at different final table sizes rather than a controlled batch-size effect. At 4 KiB, half of the cells were inconclusive; at 16 KiB, PostgreSQL was faster in five of the seven conclusive cells.

Within PostgreSQL, `COPY` was faster than multi-row `INSERT` in all repetitions of 32 of the 36 cells. Where the comparison was possible at equal document counts, the PG-1 and MG-1 indexes changed insertion rates by factors of 0.89 to 1.06, and only one of nine comparisons separated the two index states. Both systems document that an index adds work to every insertion [10], [13]. For a single B-tree index on one short field, E3 shows that this work was mostly within the run-to-run variation, but it does not show how the cost grows with more or larger indexes, which were not tested.

Insertion was also where most run rejections occurred. Of 26 rejected E3 runs, 25 were MongoDB runs, all rejected by the swap rule (Section IV-H1). The rule rejects any swap activity in the measured interval; it was applied to both systems in the same way, and the rejected runs' rates were close to the accepted ones (median ratio 1.06). The concentration of rejections in one system nevertheless means that MongoDB's E3 results rest on fewer repetitions in two 16 KiB cells, one of which has no MongoDB result.

## G. Patterns Across the Experiments

One candidate summary of the three experiments is that PostgreSQL leads when a request moves little data and MongoDB leads as the data returned or scanned per request grows. Checked against the results, this summary holds for part of the read results and fails elsewhere.

It holds for requests that return one or a few documents through an index that covers the whole predicate. PostgreSQL was faster in every paired repetition of E1's read-only and read-mostly workloads, with lower read latency at all three percentiles in all 27 E1 cells, including at 16 KiB. With the compound indexes, it was faster for Q2 in every repetition of all six E2 datasets. It also holds in that larger documents favored MongoDB on the read side. PostgreSQL's E1 advantage narrowed from 1.42–1.47 to 1.24–1.28 between 1 and 16 KiB. In E2, the full-scan comparison reversed between 1 and 16 KiB, and MongoDB was faster for Q1 at 16 KiB in every repetition.

The summary fails in three respects.
- **Total data volume.** The total data volume did not decide the outcome. At 200,000 documents of 1 KiB, PostgreSQL's full scan was faster than MongoDB's (58.967 versus 184.691 ms for Q1), although the data scanned was of the same order as at 20,000 documents of 16 KiB, where MongoDB was faster in every repetition (median paired PostgreSQL/MongoDB ratio of Q1 P50 10.47, range 9.46–10.51, at depth 1, and 7.00, range 6.92–14.33, at depth 5). The size of the individual document mattered rather than the total, which is consistent with PostgreSQL's out-of-line storage of large values [4] (Section V-B).
- **Index scope.** Little returned data was not sufficient. With the single-field indexes, MongoDB was faster for Q2 at 200,000 documents and depth 5, which returns only 10 documents. At equal returned data, depth changed the Q1 comparison at 200,000 documents.
- **Insertion.** Insertion did not follow the read-side pattern. MongoDB's advantage was clearest at 1 KiB with large batches, whereas at 16 KiB PostgreSQL was faster in most conclusive cells.

The results therefore support a narrower statement. On the read side, PostgreSQL led for requests returning few documents through a fully covering index, and MongoDB's relative position improved with the size of the individual document. Neither statement extends to insertion.

## H. Time-Clustered Latency Elevation in E1 and E2

The latency elevation observed in E2 (Section IV-G6) has a counterpart in the E1 data. The E2 criterion marks a run whose update P50 exceeds 1.35 times the median of all runs with updates for the same system. In E1, those medians are 1.242 ms for PostgreSQL and 1.474 ms for MongoDB, and the criterion marks 9 of the 108 runs with updates.
- **The 16 KiB, depth-3, Workload A cell.** All six of its runs are marked: three per system, with update P50 between 2.88 and 3.52 ms. They were contiguous in time, starting between 06:01 and 06:17 on 6 December 2026. As in the E2 window, both systems were affected over a continuous period.
- **Three isolated PostgreSQL runs.** The remaining three marked runs are single PostgreSQL runs. Two of them are the slow repetitions shown in Table II: repetition 3 at 1 KiB and depth 1 (610.5 ops/s), and repetition 3 at 4 KiB and depth 1 (618.8 ops/s). The third is repetition 3 at 16 KiB and depth 1 (613.2 ops/s). In that cell, repetition 1 (609.5 ops/s) was similarly slow but is not marked, because its update P50 (1.372 ms) is below the threshold.

This whole-run criterion (9 of 108 runs) is narrower than the within-run episode analysis of Section IV-F (25 of 108 runs), which also counts elevation confined to part of the measured phase. Two further limits apply.
- **Time and cell confounded.** E1 ran the repetitions of a cell consecutively, so time and cell cannot be separated in the 16 KiB, depth-3 cluster.
- **No disk statistics.** E1 did not record host disk statistics, so the disk observations made for the E2 window cannot be checked for E1.

The pattern is reported as an observation; its cause was not established in either experiment.

The two experiments differ in how such a period affects the results. In E1, the contiguous cluster fell on a single cell, one of the three inconclusive 16 KiB cells of Workload A. In E2, the repetition-major run order spread the window over all six datasets and all seven configurations, so most cells kept repetitions outside it. As a result, the effect of the window could be checked with a sensitivity analysis that removes those runs. This difference supports two practices for benchmarks on shared or virtualized hosts: interleaving the repetitions of different cells in time, and recording host disk statistics during measurement.

## I. Relation to Prior Studies

The prior studies reviewed in Section II differ from the present experiments in workload, data representation, indexing, concurrency and measurement layer, and direct numerical comparison is not meaningful for any of them. The relationships below concern direction and scope only.

Urnikienė et al. [21] found that PostgreSQL executed filtering and analytical read queries faster than MongoDB. E1 also found PostgreSQL faster for reads, but the agreement is limited to direction. Their PostgreSQL data used a normalized relational schema rather than JSONB, their queries were filtering and analytical queries rather than primary-key lookups, and their data were mostly non-indexed. E1 therefore does not confirm their result. It does extend the comparison in a direction that [21] identified as future work: E1's read-mostly and update-heavy workloads provide update evidence, for primary-key access to documents stored in both systems.

Pandiangan and Tjahjono [22] compared PostgreSQL JSONB and MongoDB under 5 to 512 concurrent virtual users, with each request passing through a FastAPI service and each database container limited to 2 CPU cores and 2 GB of RAM. They observed equal performance under light load and an advantage for PostgreSQL beyond saturation. E1 measured requests at the driver level with a single client and found PostgreSQL faster in Workloads C and B. These observations are not in conflict. The authors of [22] note that their findings describe complete application stacks, and E1 cannot indicate how much of the difference it measured would remain visible through an application layer. Their lower PostgreSQL P99 under saturation and E1's higher PostgreSQL update P99 in four Workload A cells were also obtained under different conditions: the former under contention among many clients, the latter without concurrency. In addition, PostgreSQL used sequential scans rather than its expression indexes in their main runs, whereas E1 involved primary-key lookups only.

The remaining studies provide methodological context rather than comparable results. Ferreira et al. [18] showed that consistency configuration can change measured performance substantially, which supports reading the E1 update results as conditional on the durability settings chosen. Fotache et al. [19] measured query completion within a timeout, which is a different metric from the throughput and latency percentiles reported here. Abbasi et al. [14] and Zolotukhina [15] examined PostgreSQL alone. Zolotukhina found GIN indexes costly to maintain under UPDATE and INSERT, and GIN produced the largest index at the largest data volume [15]. In E2, the GIN index was also the largest in every dataset. Its update overhead at P50, however, was in the same range as that of the B-tree indexes, under per-update durable commits and for updates of two small fields. GIN insertion was not tested in E3. The two studies therefore agree on index size but measured maintenance under different conditions.

The E2 design also addresses a limitation noted by Pandiangan and Tjahjono [22], whose PostgreSQL runs used sequential scans instead of the intended expression indexes. In E2, every indexed run recorded the plan of every query and was accepted only if the intended index was used (Section III-J). Urnikienė et al. [21] found PostgreSQL faster for filtering queries on mostly non-indexed data. The E2 baselines, which filter without a secondary index, agree in direction at 1 KiB but not at 16 KiB, where MongoDB was faster. Their relational schema and query types differ from E2, so the comparison concerns direction only.

Raasveldt et al. [17] list pitfalls that can bias benchmark comparisons. Several are addressed by design in the present experiments: both systems executed the same logical operations on identical data, every measured phase followed a warm-up, data generation was excluded from the timed insertion, and results were validated against the generated data. Others remain, notably that both systems ran with largely default configurations rather than tuned ones (Section VI-E).

Within these boundaries, the three experiments contribute controlled evidence that the reviewed direct comparisons do not provide (Section II-G). In a direct comparison of PostgreSQL JSONB and MongoDB, document size, nesting depth and the read-to-update ratio are varied as controlled factors, paired index configurations are evaluated with checked query plans, and insertion methods are compared at equal document counts within each cell. This contribution is limited to a single client on one host.

## J. Practical Implications

Under the tested conditions, the results support several practical conclusions. For applications that retrieve whole documents by primary key, or that combine such reads with a small proportion of updates, PostgreSQL JSONB delivered higher throughput and lower read latency than MongoDB at every tested document size and nesting depth. Within these conditions, the results give no performance reason to prefer MongoDB for this access pattern. The advantage became smaller as documents grew and PostgreSQL's throughput was 1.24 to 1.28 times MongoDB's at 16 KiB.

For update-heavy workloads, E1 does not support a choice based on throughput alone. PostgreSQL was faster in every repetition only in four cells at 1 and 4 KiB, the 16 KiB cells were inconclusive, and PostgreSQL's update P99 was higher in four cells. Applications with tail-latency requirements would need to examine P99 directly rather than infer it from throughput or median latency.

The variability observed in Workload A also has a methodological implication for practitioners. In several cells, repetitions of the same configuration differed in throughput by a factor of about two, enough to reverse the comparison between the systems. A comparison of update-heavy workloads based on a single run could therefore favor either system by chance, and repeated measurements are necessary.

For equality queries on document fields, the E2 results favor an index that covers the whole predicate. In PostgreSQL in particular, a single-field index on the first field was up to 3.8 times slower than the compound index for the two-field query at 200,000 documents. A GIN `jsonb_path_ops` index can serve queries on any field, but in E2 it was between 9 and 85 times larger than the compound B-tree index, and its size grew with the number of values per document. Adding one of these indexes did not visibly change median update latency for updates of other fields.

For bulk insertion, `COPY` was the faster PostgreSQL method in almost every cell. At 1 KiB, MongoDB's `insert_many` with batches of 1,000 documents gave the highest rates in most cells. At larger documents, no system was consistently faster.

The results do not support conclusions about queries on nested paths other than the two equality queries, range or aggregation queries, updates of indexed fields, more than one secondary index, or GIN insertion. Nor do they extend to concurrent workloads, datasets larger than memory, cold caches, other hardware, bare-metal deployments, tuned configurations or other durability settings. The limitations that bound these conclusions are discussed in Section VI.

## K. Coverage of the Research Questions

RQ1 is answered for the tested conditions, with the qualifications stated below. For reads, E1 shows how document size and nesting depth affected primary-key point reads by a single client on datasets that fit in host memory. For updates, it covers primary-key updates of individual fields under durable acknowledgement, but the depth factor is confounded with the update-path length and the 16 KiB update-heavy cells are inconclusive. For insertion, E3 shows that the faster system depended on document size and batch size. At 1 KiB, MongoDB was faster in five of six cells with batches of 1,000 documents, and PostgreSQL's `COPY` in three of six cells with batches of 100; at 4 and 16 KiB, many comparisons were inconclusive. E3's document counts differ between cells, so its size and depth comparisons compare rates at different final table sizes.

RQ2 is addressed for equality queries on one and two fields, with single-field, compound and GIN `jsonb_path_ops` indexes. Query latency depended mainly on whether the index covered the whole predicate, and the two systems responded differently to a partially covering index. Storage overhead was small and independent of document size for B-tree indexes, and grew with nesting depth for the GIN index. With updates of non-indexed fields, no index visibly changed median update latency in either system.

RQ3 is addressed for the three tested read-to-update ratios (100:0, 95:5 and 50:50) and for primary-key operations. The results show that the comparison between the systems depended on the proportion of updates. Other ratios, write-only workloads and concurrent access were not tested.

Objective 5 is met within the tested conditions: the results identify workload-dependent, percentile-dependent, index-dependent and size-dependent trade-offs, but no condition-independent ranking of the two systems.


# VI. LIMITATIONS AND THREATS TO VALIDITY

This section states the methodological limitations of the three experiments, whose designs are described in Sections III-A to III-K, and Section V qualifies individual interpretations where they apply. The limitations are grouped by the type of threat they pose, together with what each implies for the conclusions drawn in Sections IV and V. Limitations already described in detail are referred to rather than repeated.

## A. Scope of the Evidence

The three experiments cover three access paths: primary-key point reads and updates (E1), equality queries on one and two fields with secondary indexes (E2) and bulk insertion (E3). They did not evaluate:
- range, sort-only or aggregation queries;
- projections of nested fields;
- queries on fields other than `category` and `region`;
- updates of indexed fields;
- more than one secondary index per table or collection;
- the `jsonb_ops` GIN operator class or MongoDB wildcard indexes;
- insertion with a GIN index.

E2 used two of the three document sizes and two of the three depths, and only 1 KiB documents at 200,000 documents. The experiments compare PostgreSQL JSONB with MongoDB BSON and do not include a normalized relational PostgreSQL baseline. The findings therefore apply to the tested access paths only (Section V-K). These are boundaries of the evidence rather than threats to the results obtained within them.

## B. Internal Validity

The main threat to internal validity is variation that the experimental factors do not explain. Elevated update-latency episodes occurred in 25 of the 108 runs containing updates, in both systems and clustered in time, and the 16 KiB, depth-3 configuration produced the lowest median throughput of the three depths in all workloads and for both systems (Sections IV-E and IV-F). The causes of both remain undetermined. Because the episodes are closely associated with the variability of Workload A (Section V-A), the Workload A comparisons carry additional uncertainty. The observed dip also limits interpretation of the nesting-depth comparison at 16 KiB.

Several conditions that could contribute to such variation were not controlled. The two systems used their default cache configurations, which were not equalized, and the operating-system page cache was not cleared between runs, so activity from preceding runs could have influenced the cache state at the start of subsequent runs. The warm-up updates remained in the database at the start of the measured phase, so the measured phase began with the warm-up modifications already applied rather than with the original dataset state (Section III-F). In E1, commit-flush timing and host-level disk latency were not recorded; E2 and E3 recorded host disk statistics and PostgreSQL's write-ahead log timing, but the power and thermal state of the laptop was not recorded in any experiment. The influence of these conditions on the E1 episodes can therefore be neither confirmed nor excluded. The reload protocol was not compared empirically with the alternative restore protocol on the database versions used, so any bias associated with this choice is unmeasured.

E2 and E3 share these uncontrolled conditions and add five specific threats.
- **E2 time window.** Fifty-one consecutive E2 runs (plan orders 29 to 79) had elevated update and indexed-query latency, with a lower disk write rate and a higher write wait, and the cause was not established (Section IV-G6). These runs were retained and flagged. Every E2 result is reported for both the full set and the set without them, and the differences are stated (Section IV-G7). In the 200,000-document, depth-5 dataset, two of the three baseline runs per system fell in the window, so the all-runs update overhead of that dataset (0.65 to 0.72) reflects the window rather than the indexes.
- **Unequal document counts.** E3's document counts were calibrated per cell and differ between cells, including between the two index states of the same size, depth and batch size in 15 of 18 groups (Section III-K). Comparisons across cells, including the batch-size comparisons, therefore compare rates measured at different final table sizes. The effect of the index on insertion was reported only for the three groups with equal counts.
- **Short E3 runs.** The 10 s minimum insertion time was a design target, and 86 of the 320 accepted E3 runs, in 16 cells, lasted 4.7 to 10.0 s, whereas E1 flagged measured phases shorter than 30 s for review. Shorter runs are more exposed to transient events. A check restricted to repetitions in which all compared runs lasted at least 10 s found no reversal of a conclusive result, but it could not be applied to 9 and 7 of the 16 cells, respectively (Section IV-H1).
- **Rejections concentrated in MongoDB.** Twenty-five of the 26 rejected E3 runs were MongoDB runs, rejected by the swap rule. After one retry per missing run, one cell (16 KiB, depth 3, batch size 1,000, no index) has no MongoDB result and one has two MongoDB repetitions. The rejected runs' rates were close to those of the accepted runs (median ratio 1.06), but the remaining MongoDB results may be selected toward runs without memory pressure.
- **Instrumentation change.** E2 and E3 enabled `track_wal_io_timing`, which E1 did not (Section III-J). E2 update overhead is therefore computed only against E2's own baselines; E2 and E3 values should not be compared directly with E1 values.

Three further aspects of the run design bear on internal validity. First, the engine order alternated across repetitions (PostgreSQL first in repetitions 1 and 3, MongoDB first in repetition 2) but was not a strict ABBA design, so order effects were only partly balanced. Second, the operation counts were calibrated on a single configuration, so measured phases lasted between 43.6 and 154.1 s (Section III-E). Background events that occur at fixed time intervals therefore fell differently across cells. MongoDB, for example, creates WiredTiger checkpoints at 60-second intervals [5], and one checkpoint was recorded during the measured phase in 76 MongoDB runs and two in 5 (Section IV-F). Third, the benchmark client and the database server ran on the same host and shared its processor. No run was flagged for high client CPU utilization (Section III-H), but this co-location remains a possible source of interference that E1 did not isolate.

## C. Construct Validity

The latency measure is client-observed. It includes request and response transmission, commit acknowledgement for updates and driver-side decoding, which differs between psycopg (JSON text) and PyMongo (BSON) (Section III-G). In addition, psycopg prepared statements on the server after five executions, whereas PyMongo has no equivalent mechanism (Section III-C). The measured differences between the systems therefore describe the complete client-to-server request path as configured. They cannot be attributed to server-side execution or to the storage formats alone.

The update operations were constructed to be comparable but not identical in mechanism. Both systems acknowledged each update only after the corresponding write-ahead log or journal flush, but the durability mechanisms and their group-commit behavior differ (Section III-C). The updates were also of a specific kind: single-field, size-invariant modifications, each committed individually. The update results therefore represent this update type and should not be taken to represent updates that change document size, replace whole documents or group several modifications in one commit.

Three further constructs have a narrower meaning in E1 than their names might suggest. Throughput was measured with a single worker in a closed loop, where it is closely related to mean request latency (Section V-D). It describes the rate of one request stream, not the capacity of either system. The nesting-depth factor combines structural nesting with the path length to the updated attributes, so its effect on updates cannot be assigned to either component (Section III-D). Document size was controlled exactly: every generated document matched its target size, and each size–depth configuration existed as a single generated dataset (seed 42). This control removes size variation within a dataset. However, E1 cannot separate effects that belong to a particular generated dataset from effects of the size–depth configuration itself. Section V-C identifies this as an open question for the 16 KiB, depth-3 dip.

In E1, query execution plans were not recorded per run. Reads and updates were issued as primary-key lookups, and the primary-key access path was expected by design in both systems, but its use was not documented for every run. This is a limitation of the documentation, not evidence that a different access path was used. E2 recorded and checked the plan of every query.

E2 adds three construct limitations.
- **Baseline plan shapes.** The baseline queries were executed differently by design. PostgreSQL scanned the table and then sorted the result, whereas MongoDB walked its `_id_` index and returned the documents in identifier order without a sort (Section III-J). The baseline comparison therefore includes this difference in plan shape, not only the cost of the scan.
- **Query forms.** PG-GIN used the containment form of the queries, whereas the other PostgreSQL configurations used path extraction. Its comparison with them therefore involves two query forms as well as two index types.
- **Updated fields.** The update-overhead measure applies to updates of fields that the B-tree and MongoDB indexes do not cover, and is measured at the median only.
- **Depth and path length.** The indexed fields lie at the deepest level of the document (Section III-J), so in E2 depth changes both the number of values per document and the path length of the indexed fields. The depth observations in Section V-E reflect both.

In E3, the insertion rate includes serialization of each batch in the client driver.

## D. Statistical-Conclusion Validity

Each E1 cell was executed three times per system, each E2 cell five times (20,000 documents) or three times (200,000 documents), and each E3 cell three times per method. The results are summarized by the median and the minimum–maximum range without inferential testing. The deviation from the originally specified statistics is disclosed in Section III-H. Three repetitions provide limited information about run-to-run variability. Small descriptive differences, such as the nesting-depth differences of a few percent in Workloads C and B, should therefore be interpreted cautiously, and no statement about their reliability beyond the observed range is possible.

Two groups of cells require particular care. Seven cells had a throughput range above 10% in at least one system and were investigated without further repetitions. Five Workload A cells, a subset of these seven, showed a change in the faster system across repetitions and are classified as inconclusive (Section IV-F). The two groups are not equivalent. A range above 10% indicates substantial variability, but it does not by itself make the comparison inconclusive; PostgreSQL, for example, was faster in every repetition of the 1 KiB, depth-5, Workload A cell despite such a range. The five inconclusive cells remain inconclusive at three repetitions, and the variability in all seven was located but not explained.

The same classification applies to E2 and E3. In E2, eight PostgreSQL/MongoDB comparisons were inconclusive with all runs and four without the window runs. In E3, 13 of the 35 cells with results for both systems were inconclusive. With three repetitions, a cell classified as conclusive could still change with further repetitions, so the conclusive E3 classifications rest on few repetitions.

## E. External Validity

All runs were executed on a single laptop, with both systems running in Docker inside WSL2, without container resource limits, and with client traffic passing through Docker networking on `127.0.0.1` (Section III-B). The two systems shared the same host, the same WSL2 and Docker environment and the same benchmark schedules. This shared environment does not make their conditions identical: the cache configurations, durability mechanisms and driver behavior were not equivalent, as described above, and both systems ran with largely default, untuned configurations. The environment does not invalidate the comparison made within it, but it limits how far the results transfer. Absolute latencies and throughputs include virtualization and container-networking overhead. Whether the observed ratios and patterns, as opposed to the absolute values, would persist on bare-metal hardware or with a networked client was not tested.

The data regime limits transfer in a similar way. Each E1 dataset held 20,000 documents and fit in memory at the host level; E2 used up to 200,000 documents and E3 up to 760,000, but residency was not verified for these either. Measurements followed a warm-up phase, but actual cache residency was not fully verified for either system. At 16 KiB, the PostgreSQL table exceeded the 128 MB `shared_buffers` [23], and in E1 buffer hit ratios were not recorded. E2 recorded PostgreSQL's buffer read and hit counters for every run, but they are not analyzed in this paper. Per-run residency of the MongoDB documents in the WiredTiger internal cache was likewise not verified. The results therefore do not extend to datasets larger than memory, to cold caches or to document sizes beyond 16 KiB.

The workload design bounds the findings as well. All three experiments used one client, so they contain no contention among concurrent requests, so the results do not describe behavior under concurrent load or near saturation. Only three read-to-update ratios were tested. The comparison changed between the read-mostly (95:5) and update-heavy (50:50) workloads, but the point at which it changes, and its form between these ratios, cannot be determined from E1. Finally, the update results depend on the durability settings used, and consistency and durability configuration can strongly affect measured performance [18]. They should not be transferred to other durability configurations.


# VII. CONCLUSION AND FUTURE WORK

This paper compared PostgreSQL 19.0 with JSONB storage and MongoDB 8.0.18 in three experiments on one testbed:
- **E1** measured primary-key point reads and point updates across three document sizes (1, 4 and 16 KiB), three nesting depths (1, 3 and 5) and three read-to-update workload compositions. All 162 runs were accepted.
- **E2** compared single-field, compound and GIN indexes for two equality queries on six datasets of 20,000 and 200,000 documents. All 182 runs were accepted.
- **E3** compared three bulk-insertion methods across sizes, depths, batch sizes and two index states, with 320 of 324 planned runs accepted.

The conclusions are limited to a single client on one host, datasets of 20,000 to 760,000 documents whose cache residency was not fully verified, and the tested access paths.

## A. Answers to the Research Questions

RQ1 is answered for the tested conditions, with the qualifications stated below. In the read-only and read-mostly workloads, larger documents reduced throughput more strongly in PostgreSQL than in MongoDB, so PostgreSQL's advantage narrowed from 1.42–1.47 times MongoDB's at 1 KiB to 1.24–1.28 times at 16 KiB, but it remained faster at every tested size. Its largest reduction per added kilobyte occurred between 1 and 4 KiB, coinciding with the move of document data into out-of-line TOAST storage. The documented TOAST mechanism [4] is consistent with this pattern, but its contribution was not isolated or quantified. In the read-only and read-mostly workloads, nesting depth up to five levels had little systematic influence on primary-key access, apart from the non-monotonic dip at 16 KiB. In the update-heavy workload, depth-related changes were variable across document sizes, and no general depth effect could be established. For updates, the effects of size and depth are only partly characterized, because depth varied together with the path length to the updated fields and the update-heavy results at 16 KiB were inconclusive. For insertion, E3 found no single faster system. At 1 KiB, MongoDB's `insert_many` was faster than both PostgreSQL methods in five of six cells with batches of 1,000 documents, while with batches of 100 PostgreSQL's `COPY` was faster in three cells and the other three were inconclusive. At 4 KiB, half of the cells were inconclusive, and at 16 KiB PostgreSQL was faster in five of the seven conclusive cells. Within PostgreSQL, `COPY` was faster than multi-row `INSERT` in all repetitions of 32 of 36 cells. Because E3's document counts differ between cells, these results describe rates at different final table sizes, and the effects of size, depth and batch size on insertion are characterized only in this sense.

RQ2 is answered for two equality queries. Query performance depended mainly on whether the index covered the whole predicate.
- **Compound indexes.** For the two-field query, the PostgreSQL compound index had the lowest median latency in all six datasets and was faster than the MongoDB compound index in every repetition.
- **Single-field indexes.** With a single-field index, PostgreSQL's latency for that query rose to 1.7–3.8 times its compound-index latency at 16 KiB and at 200,000 documents, compared with 1.1–1.8 times in MongoDB. At 200,000 documents and depth 5, MongoDB was then faster in every repetition.
- **One-field query.** For the one-field query, the faster system changed with document size: PostgreSQL at 1 KiB and 20,000 documents, MongoDB at 16 KiB and at 200,000 documents with depth 5.
- **Storage overhead.** B-tree indexes in both systems were small and independent of document size. The GIN `jsonb_path_ops` index was 9 to 85 times larger than the compound B-tree index and grew with nesting depth, consistent with its documented one item per value [2].
- **Update latency.** With updates of fields not covered by the B-tree and MongoDB indexes, no index visibly changed median update latency in either system, although PostgreSQL's HOT share fell to near zero.

These results hold with and without the 51 runs of the elevated-latency window, except for a few comparisons that are inconclusive only with all runs and for the update overhead at 200,000 documents and depth 5 (Section IV-G7).

RQ3 is answered for the three tested ratios. In the read-only (100:0) and read-mostly (95:5) workloads, PostgreSQL achieved higher throughput in every cell and every paired repetition; its read latency was lower at P50, P95 and P99 in all cells of all three workloads. In the update-heavy workload (50:50), the comparison was mixed. PostgreSQL was faster in every repetition in four cells (1 and 4 KiB at depths 3 and 5), whereas five cells, in which the faster system changed between repetitions, remain inconclusive. Update latency in this workload depended on the percentile: PostgreSQL was lower at P50 and P95 in eight of nine cells but higher at P99 in four. As interpreted in Section V, updates accounted for 75% to 91% of the request time in this workload, against 15% to 18% in the read-mostly workload, so the comparison depends mainly on the update path, where the systems were closest. Why their update latencies differ was not established, and the ratio at which the comparison changes cannot be located from three tested ratios.

Four observations remain unexplained:
- **E1 update-latency episodes.** Elevated update-latency episodes occurred in 25 of the 108 E1 runs containing updates, in both systems. Seven E1 cells had a throughput range above 10%; the five inconclusive cells are among them, while the other two varied substantially without a change in the faster system.
- **E1 depth-3 dip at 16 KiB.** At 16 KiB, depth 3 produced the lowest median throughput of the three depths in all workloads and for both systems.
- **E2 time window.** In E2, 51 consecutive runs showed elevated update and indexed-query latency, with a lower disk write rate. E1 contains a comparable contiguous cluster in one cell.
- **E2 depth-5 tail latency.** At 200,000 documents and depth 5, the one-field query had a P99 of 17 to 20 ms in both systems.

The causes of these observations were not determined.

## B. Contributions

The study contributes a controlled comparison framework applied in three experiments. It used identical, deterministically generated datasets and operation schedules for both systems, logically equivalent operations, verified durability settings and validation of the stored data in every run. In E2, it also recorded and checked the query plan of every indexed query. Within this framework, the study provides:
- a factor-based evaluation of document size and nesting depth for primary-key reads and updates (E1), index size (E2) and insertion (E3);
- an evaluation of three read-to-update workload compositions (E1);
- a comparison of paired index configurations with their storage, build and update costs (E2);
- a comparison of bulk-insertion methods (E3).

The results are reported with their run-to-run variability, inconclusive comparisons are identified, and where a subset of runs was affected by a time-clustered disturbance, the results are reported both with and without it. The discussion separates observations from documented mechanisms and from unverified explanations. The results identify workload-dependent, percentile-dependent, index-dependent and size-dependent differences between the two systems under the tested conditions; they do not establish that either system is generally superior.

## C. Future Work

The indexing and insertion results suggest several direct extensions:
- **Indexing.** Updates of indexed fields, several indexes per collection, range and sort queries, the `jsonb_ops` operator class and MongoDB wildcard indexes would test how far the E2 findings extend. Recording PostgreSQL's examined-row counts would allow the larger single-field index penalty to be explained.
- **Insertion.** For E3, equal document counts across cells, or insertion into tables of fixed starting size, would separate the effects of size, depth, batch size and index state from table size. Longer timed phases would remove the short-run limitation, and insertion with a GIN index remains untested.
- **Diagnostics.** The E2 time window, the depth-5 tail latency and the swap-rule rejections concentrated in MongoDB during insertion call for targeted diagnosis, including client-side measurements, without assuming their causes.

The access patterns and workloads could also be broadened. Queries that filter, project or aggregate on nested fields would test whether the small depth effect observed for whole-document access holds when the server must navigate the document structure. Concurrent clients, further read-to-update ratios, size-changing updates and other durability settings would extend the comparison beyond the tested conditions.

Generalization could be tested with datasets larger than memory, cold-cache and controlled-start conditions, equalized or varied cache sizes, and bare-metal hardware with a separate client host.

Inference could be strengthened with more repetitions, an appropriate statistical analysis, a fully balanced engine order, calibration per cell or by fixed duration in E1, and an empirical comparison of the reload and restore protocols. Instrumenting commit-flush timing, disk latency, database-internal activity, power and thermal state, cache residency and client-side decoding, with automatic statement preparation optionally disabled, would allow latency components to be separated.

Finally, placing the updated fields at a fixed path at every depth and generating datasets from additional seeds would separate nesting depth from update-path length and from dataset content. The update-latency episodes and the 16 KiB depth-3 dip call for targeted study with this instrumentation and a different run order, without assuming their causes.


# DATA AND CODE AVAILABILITY

Code and data will be made publicly available upon publication [repository URL to be added].


# REFERENCES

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


# APPENDIX: SUPPLEMENTARY TABLES

TABLE S1: E2 query latency excluding the window runs, median P50 (ms)

| Dataset (runs used) | Query | PG-0 | PG-1 | PG-2 | PG-GIN | MG-0 | MG-1 | MG-2 |
|---|---|---|---|---|---|---|---|---|
| 20k, 1 KiB, d1 (24) | Q1 | 4.468 | 0.441 | 0.452 | 0.452 | 18.382 | 0.563 | 0.581 |
| | Q2 | 4.230 | 0.315 | **0.295** | 0.299 | 18.374 | 0.528 | 0.496 |
| 20k, 1 KiB, d5 (26) | Q1 | 9.600 | 0.540 | 0.548 | 0.552 | 20.862 | 0.615 | 0.631 |
| | Q2 | 9.193 | 0.325 | **0.302** | 0.307 | 20.973 | 0.527 | 0.497 |
| 20k, 16 KiB, d1 (25) | Q1 | 234.198 | 1.424 | 1.419 | 1.642 | 22.380 | 0.800 | 0.782 |
| | Q2 | 235.468 | 0.599 | **0.340** | 0.366 | 22.195 | 0.575 | 0.519 |
| 20k, 16 KiB, d5 (27) | Q1 | 239.608 | 1.539 | 1.536 | 1.760 | 34.231 | 0.902 | 0.891 |
| | Q2 | 238.055 | 0.602† | **0.347** | 0.372 | 33.638 | 0.595† | 0.533 |
| 200k, 1 KiB, d1 (17) | Q1 | 58.967 | 2.643 | 1.932† | 1.968 | 184.691 | 1.954 | 1.980† |
| | Q2 | 58.063 | 1.291 | **0.381** | 0.449 | 186.238 | 1.006 | 0.577 |
| 200k, 1 KiB, d5 (12) | Q1 | 85.785 | 3.996 | 3.150 | 4.283 | 207.173 | 2.695 | 2.802 |
| | Q2 | 85.073 | 1.538 | **0.423** | 0.732 | 212.121 | 1.051 | 0.584 |

Excluding the window leaves one baseline run per system at 200,000 documents and depth 5. Update overhead without the window ranged from 0.95 to 1.06 in all datasets (Section IV-G5).

TABLE S2: Rejected E3 runs compared with accepted runs of the same cell and method

| Plan order | Retry | Size, depth | Batch | Index | Method | Swap-out (KiB) | Rejected (docs/s) | Accepted median (docs/s, n) | Ratio |
|---|---|---|---|---|---|---|---|---|---|
| 99 |  | 4 KiB, d1 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 19,012 | 17,921 (3) | 1.06 |
| 297 |  | 4 KiB, d1 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 22,491 | 17,921 (3) | 1.26 |
| 96 |  | 4 KiB, d1 | 1,000 | none | MongoDB | 12 | 23,669 | 17,636 (3) | 1.34 |
| 309 |  | 4 KiB, d1 | 1,000 | none | MongoDB | 12 | 22,320 | 17,636 (3) | 1.27 |
| 3 |  | 4 KiB, d3 | 100 | none | MongoDB | 16 | 17,695 | 17,345 (3) | 1.02 |
| 108 |  | 4 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 21,889 | 23,450 (3) | 0.93 |
| 18 |  | 16 KiB, d1 | 100 | PG-1/MG-1 | MongoDB | 8 | 5,766 | 4,784 (3) | 1.21 |
| 12 |  | 16 KiB, d1 | 100 | none | MongoDB | 4 | 4,357 | 4,743 (3) | 0.92 |
| 151 |  | 16 KiB, d1 | 100 | none | MongoDB | 12 | 5,597 | 4,743 (3) | 1.18 |
| 63 |  | 16 KiB, d1 | 1,000 | none | MongoDB | 32 | 8,109 | 5,974 (3) | 1.36 |
| 145 |  | 16 KiB, d1 | 1,000 | none | MongoDB | 728 | 7,805 | 5,974 (3) | 1.31 |
| 6 |  | 16 KiB, d3 | 100 | PG-1/MG-1 | MongoDB | 216 | 4,066 | 4,851 (2) | 0.84 |
| 6 | yes | 16 KiB, d3 | 100 | PG-1/MG-1 | MongoDB | 12 | 3,757 | 4,851 (2) | 0.77 |
| 4 |  | 16 KiB, d3 | 100 | PG-1/MG-1 | PG INSERT | 4 | 4,408 | 4,174 (3) | 1.06 |
| 93 |  | 16 KiB, d3 | 100 | none | MongoDB | 4 | 4,911 | 5,008 (3) | 0.98 |
| 66 |  | 16 KiB, d3 | 1,000 | PG-1/MG-1 | MongoDB | 16 | 9,279 | 7,006 (3) | 1.32 |
| 142 |  | 16 KiB, d3 | 1,000 | PG-1/MG-1 | MongoDB | 2,696 | 6,311 | 7,006 (3) | 0.90 |
| 102 |  | 16 KiB, d3 | 1,000 | none | MongoDB | 24 | 5,617 | – (0) | – |
| 187 |  | 16 KiB, d3 | 1,000 | none | MongoDB | 164 | 6,304 | – (0) | – |
| 315 |  | 16 KiB, d3 | 1,000 | none | MongoDB | 20 | 5,252 | – (0) | – |
| 102 | yes | 16 KiB, d3 | 1,000 | none | MongoDB | 32 | 5,336 | – (0) | – |
| 187 | yes | 16 KiB, d3 | 1,000 | none | MongoDB | 3,368 | 5,478 | – (0) | – |
| 315 | yes | 16 KiB, d3 | 1,000 | none | MongoDB | 3,112 | 5,747 | – (0) | – |
| 78 |  | 16 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 8 | 5,651 | 6,705 (3) | 0.84 |
| 124 |  | 16 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 8 | 7,150 | 6,705 (3) | 1.07 |
| 270 |  | 16 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 7,582 | 6,705 (3) | 1.13 |

Ratio: rejected rate divided by the median rate of the accepted runs of the same cell and method; 20 runs have a comparison (median 1.06, range 0.77 to 1.36). All 26 runs were rejected by the swap rule (swap-in 0). Rejected runs are not used in the results.
