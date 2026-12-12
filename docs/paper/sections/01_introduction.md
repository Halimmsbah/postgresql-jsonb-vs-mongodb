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

The research questions are addressed through three experiments that share one benchmark framework and dataset generator. Experiment E1 measures primary-key point reads and point updates under a read-only, a read-mostly (95% reads) and an update-heavy (50% reads) workload, for document sizes of 1, 4 and 16 KiB and nesting depths of 1, 3 and 5, with only the primary-key index present; it addresses the read and update parts of RQ1 and RQ3. Experiment E2, which evaluates secondary indexing strategies and their query-performance and storage trade-offs (RQ2), and experiment E3, which evaluates bulk insertion (the insertion part of RQ1), are designed within the same framework. This paper reports the results of E1 only; no results of E2 or E3 are presented or implied.

## G. Research Contributions

This research provides an experimental comparison of PostgreSQL JSONB and MongoDB through a controlled benchmark design. Its contributions are:

1. **Controlled comparison framework:** A benchmark framework that evaluates both systems on identical, deterministically generated document datasets, with logically equivalent operations, identical operation schedules, explicitly configured durability settings and validation of the stored data before and after each run.
2. **Document-structure evaluation:** An evaluation of the effects of document size and nesting depth on read and update performance (E1), with insertion performance to be addressed by E3.
3. **Workload-based evaluation:** An assessment of performance under read-only, read-mostly and update-heavy workload compositions (E1).
4. **Empirical analysis:** A comparative analysis of throughput and operation latency across the evaluated conditions that reports run-to-run variability alongside central values, rather than single summary figures.

The findings are intended to provide practical evidence on the performance trade-offs between a document-oriented database and a relational database with native JSON document support, within the evaluated conditions; they do not establish general superiority of either system.

## H. Paper Organization

The remainder of this paper is organized as follows. Section II presents background and related work on document-oriented databases, PostgreSQL JSONB, MongoDB and relevant performance-evaluation studies. Section III describes the methodology of E1, including the benchmark environment, database configuration, dataset generation, workload definitions, measurement procedures and run validation. Section IV presents the experimental results of E1. Section V discusses the findings and their implications. Section VI addresses threats to validity and the limitations of the study. Finally, Section VII concludes the paper and outlines directions for future research.
