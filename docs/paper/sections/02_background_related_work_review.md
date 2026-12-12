# Review of Section II (Background and Related Work)

Review date: 2026-12-06. Reviewed text: `02_background_related_work.original_draft.md` (the author's draft, kept unchanged). Corrected text: `02_background_related_work.md`.

> **Current status (revision 4, 2026-12-06).** Sections 1–5 are the historical record of revision 1 and use revision-1 reference numbers; they are superseded where §§6–9 differ. Current numbering: [1]–[10] documentation, [11] Abbasi et al., [12] Zolotukhina, [13] Ferreira et al., [14] Fotache et al., [15] Urnikienė et al., [16] Pandiangan and Tjahjono.
>
> * §6: revision 2 (replacement of the weaker-venue studies).
> * §7: verification status of every current reference.
> * §8: revision 3 (Critical and Major corrections from the final audit).
> * §9: revision 4 (remaining technical corrections).

**Verdict: MAJOR REVISION, applied.** The structure and research direction were sound. However, several studies were misdescribed in ways that matter for this paper, one technical list was wrong, the reference metadata was incomplete, and the text repeated itself. All of these issues are corrected in the revised section.

## 1. Audit summary

| Item | Current status (draft) | Problem | Action taken |
|---|---|---|---|
| Scientific accuracy | Partly accurate | [1] was described without its versions or its non-indexed, read-only design. [7] was presented as a JSONB index comparison, but the paper does not report using JSON or JSONB in PostgreSQL. [6] was credited with measuring "payload size, recheck cost, value extraction", which come only from its abstract's motivation, not from its measurements. [9] was given a broader lesson than its abstract supports. The [1] paragraph appeared in both II-A and II-F. | Each study is now described from its publisher page or full text, with versions, data, metrics and stated limitations. Duplicate paragraphs were removed. |
| Technical accuracy | Mostly correct, with errors | MongoDB "indexes on embedded fields" was listed as a separate index type; the manual groups them under single-field indexes. `jsonb_path_ops` was described only as having "different performance and flexibility characteristics". The difference between `json` and `jsonb` was understated. TOAST and WiredTiger compression were missing, although document sizes of 1, 4 and 16 KiB cross the 2 kB TOAST threshold. The draft did not state that GIN and MongoDB field indexes are not equivalent mechanisms. | Corrected against the PostgreSQL 19 and MongoDB 8.0 documentation, which match the versions used in E1 (PostgreSQL 19.0, MongoDB 8.0.18). |
| Reference validity | All 7 studies exist | Incomplete or wrong metadata: [9] had no authors and an unverified month (only the year could be confirmed); [8] had no journal name; [6] and [10] had no DOI (they have none); [11] had no volume or pages. Links carried `utm_source=chatgpt.com` tracking parameters, and stray "mdpi.com" / "IEEE Xplore" lines were left in. Documentation references cited the current manual (now MongoDB 9.0) rather than the version tested. | All metadata was rebuilt from the publisher pages, Crossref and OpenAlex. Documentation is now cited page by page at version 8.0 / 19. |
| Publication-year compliance | Compliant | All 7 academic studies are from 2025 or 2026. The draft's note claimed this but sat inside the reference list. | Verified; the note was moved out of the reference list into this review. |
| Research gap | Weak | The gap was stated as "do not provide a directly interchangeable basis", which is a non-claim, and it was not tied to evidence. | The gap is now derived from what each study did and did not vary. It is backed by limitations stated in [16] and [17], explicitly limited to the reviewed literature, and separated from what is completed (E1) and what is only designed (E2/E3). |
| IEEE style | Partly | The reference format was inconsistent ("DOI:" prefix, no access dates). The heading hierarchy was flat. One reference grouped two documentation pages ("BSON Types" and "Documents"). | IEEE reference format with `doi:`, access dates for online manuals, one page per reference, and numbering in order of first citation. |
| Research-scope consistency | Mostly consistent | The E1/E2/E3 statement in II-G was correct. II-E, however, did not say that only E1 is reported, and the dimensions list could be read as all completed. | II-E now names E1 as the completed experiment. II-G states that RQ2 and the insertion part of RQ1 are not answered in this paper. |

## 2. Reference audit

Draft numbering → new numbering.

| Draft | Source | Verification | Verdict | Reason |
|---|---|---|---|---|
| [1] → [16] | Urnikienė, Steponavičienė, Atanasov, *Big Data Cogn. Comput.* 10(2):66, 2026, doi 10.3390/bdcc10020066 | Metadata and abstract from OpenAlex. The MDPI page refused automated access (HTTP 403), so the full text was not read. | **KEEP WITH CORRECTIONS** | Peer-reviewed MDPI journal. It covers PostgreSQL 17.5 and MongoDB 7.0.14 with read-only queries on mostly non-indexed data, up to 300k products, 15 executions per query type. The draft's framing ("rather than assuming one model is consistently more efficient") is not the paper's conclusion; the authors conclude in favor of normalized relational schemas for their workload. Section II now reports exactly that. |
| [2] → [2]–[5] | PostgreSQL 19 docs: JSON Types; TOAST; GIN; Indexes on Expressions | All four pages read (PostgreSQL 19.0) | **KEEP WITH CORRECTIONS** | Split into one reference per page. The draft also cited [2] for B-tree expression indexes, but that is documented in §11.7, not §8.14. |
| [3] → [1] | MongoDB "BSON Types" + "Documents" | Read at v8.0 and v9.0 | **KEEP WITH CORRECTIONS** | The "binary representation of JSON" wording is on the Documents page, so only that page is cited. It is cited at v8.0, the version tested. |
| [4] → [8] | MongoDB "Compound Indexes" | Read at v8.0 | **KEEP** (version pinned) | Supports the field-order and prefix statements. |
| [5] → [10] | MongoDB "Write Operation Performance" | Read at v8.0 | **KEEP** (version pinned) | Supports the write-overhead statements. |
| — → [6], [7], [9] | MongoDB "WiredTiger", "Index Types", "Multikey Indexes" (v8.0) | Read | **ADDED** (documentation) | The draft listed index types and implied storage behavior without a source. |
| [6] → [11] | Turutin, Puzevich, *Int. J. Computer (IJC)* 56(1):179–191, 2025 | Landing page and full PDF read | **KEEP WITH CORRECTIONS** | Bibliographic details are correct; the publisher shows no DOI. PostgreSQL 17 in Docker; typed-column indexes vs indexes on identical typed expressions over `jsonb`; reported ≥20% faster at 1M rows in 8 of 10 queries. **Venue concern:** the landing page does not state peer review, and no indexing is shown. Author decision required (see §5). |
| [7] → [13] | Hamadou et al., *IJESRT* 15(4):22–31, 2026, doi 10.64149/j.ijesrt.15.4.22-31 | DOI resolves; landing page, Crossref and full PDF read | **KEEP WITH CORRECTIONS** | PostgreSQL 18.0 vs MongoDB 8.2.1, 500k CSV product records, single, composite and text indexes. JSON/JSONB is not mentioned, and no repetitions are reported. The draft's claim that it differs from "the JSONB operator-class configurations considered in the present research" was true but understated: it is not a JSONB study. **Venue concern:** the journal lists Google Scholar only; it claims double-blind peer review. **Metadata discrepancy:** the PDF byline gives the second author as "Abdoul Aziz Issaka Hassane", while Crossref and the landing page give "Abdoul Aziz Issaka". The registered form is used. |
| [8] → [12] | Zolotukhina, *Software Systems and Computational Methods* (Программные системы и вычислительные методы), no. 1, pp. 21–31, 2025, doi 10.7256/2454-0714.2025.1.73138 | DOI resolves; full text read; Crossref confirms | **KEEP WITH CORRECTIONS** | The journal name was missing. The publisher states double-blind review. PostgreSQL 15.2 on Apple M2; 50k/500k/5M rows; a `jsonb` column with `@>`. The draft's "resource consumption" was narrowed to what was measured: execution time and index size. |
| [9] → [14] | Ferreira, Mendonça, Nogueira, Tiengo, Andrade, *IEEE Access* 13:63428–63438, 2025, doi 10.1109/ACCESS.2025.3558923 | Tilburg University record and OpenAlex; IEEE Xplore returned an empty page | **KEEP WITH CORRECTIONS** | Authors were missing. "Apr. 2025" could not be verified (only the year is confirmed), so the month was removed. The full text was not read; only abstract-level findings are cited. |
| [10] → [15] | Fotache, Badea, Cluci, Eșanu, *Database Systems Journal* 16(1):11–27, 2025 | RePEc and full PDF read | **KEEP WITH CORRECTIONS** | No DOI exists, so a PDF URL was added. Names were corrected to the PDF byline (C.-Ș. Eșanu). The study is tangential (distributed OLAP, relational Citus vs MongoDB 6.0.14), so it is kept only for the point that the choice of metric shapes the comparison. |
| [11] → [17] | Pandiangan, Tjahjono, *Edumatic* 10(3):709–718, 2026, doi 10.29408/edumatic.v10i3.37210 | Article page and full PDF read. **The DOI does not resolve** (doi.org and Crossref both 404 on 2026-12-06); the article was published 2026-12-05. | **KEEP WITH CORRECTIONS** | Volume, issue and pages were added, plus a URL, because the DOI is not yet registered. The journal is SINTA 3 and DOAJ-listed. The draft omitted that PostgreSQL's query plans did not use its indexes, and the paper's own limitation that nesting effects could not be separated. Both are now stated, and the second supports the research gap. |

No reference was removed or replaced. All seven studies exist, fall in 2025–2026, and support the corrected statements. Two are flagged for venue quality ([11] and [13]).

## 3. Technical corrections (all against the PostgreSQL 19 and MongoDB 8.0 manuals)

* `json` stores an exact copy of the input text and reparses it on each execution. `jsonb` is "slightly slower to input… significantly faster to process", and does not preserve white space, key order or duplicate keys.
* `jsonb_ops` supports `?`, `?|`, `?&`, `@>`, `@?` and `@@`. `jsonb_path_ops` supports `@>`, `@?` and `@@` only. It is usually much smaller and typically faster, but has no entries for value-less structures.
* B-tree and hash indexes on whole `jsonb` values are useful mainly for equality of complete documents. Attribute-level B-tree indexes are expression indexes (§11.7), whose expressions must be recomputed on every insert and non-HOT update.
* TOAST is triggered above `TOAST_TUPLE_THRESHOLD` (normally 2 kB). This bears directly on the 4 KiB and 16 KiB configurations. It is stated without any E1 result.
* MongoDB index types follow the manual's list. "Embedded-field indexes" are single-field indexes on dot-notation paths. Multikey indexes are created automatically for array fields. The default `_id` unique index is noted.
* WiredTiger is the default engine, with Snappy block compression for collections and prefix compression for indexes.
* Section II now states explicitly that a GIN index over whole documents and MongoDB field indexes are **not** equivalent mechanisms.

## 4. Validation performed

* Every in-text citation [1]–[17] is listed, and every listed reference is cited. Numbering follows first citation.
* All academic studies are dated 2025 or 2026.
* DOIs were checked. [12] and [13] resolve to their publishers' article pages, and [14] resolves to IEEE Xplore. [16] is registered (OpenAlex record), but the MDPI page refused automated access. [17] does not resolve yet, so a URL is given. [11] and [15] have no DOI.
* Every numerical claim about a study (versions, sizes, repetitions, latencies, percentages) was checked against the full text ([11], [12], [13], [15], [17]) or the publisher abstract ([14], [16]).
* Scope: no E2 or E3 result is stated or implied. RQ2 and insertion are explicitly not answered. E1 is described only by its design (no E1 results in Section II).
* Numbering: II with subsections A–G; the cross-references to II-B and II-C resolve.

## 5. Open items for the author

1. **Venue quality of [11] (IJC) and [13] (IJESRT).** Both exist and are on topic, but neither shows Scopus or Web of Science indexing, and IJC does not state peer review. Decide whether to keep them, keep them with a caveat, or replace them. Possible 2025–2026 replacements cited inside [17]: Skublewska-Paszkowska (2025) and Pantelic et al. (2026). These were **not verified** here.
2. **[17]'s DOI is unregistered as of 2026-12-06.** Re-check before submission; drop the URL once the DOI resolves.
3. **[16] full text not read** (HTTP 403 from MDPI to automated access). Whether its PostgreSQL schema used JSONB or normalized tables is not confirmed. The text describes it only through the authors' abstract.
4. **[14] full text not read.** Only abstract-level findings are cited.
5. **YCSB naming.** E1's workloads C/B/A mirror YCSB core workloads, but the original YCSB paper (2010) falls outside the 2024–2026 rule. Decide whether a pre-2024 foundational citation is allowed in Section III.
6. **Resolving existing markers.** References [2], [3] and [6] can now resolve several `[CITATION NEEDED]` markers in the Introduction and in Results and Discussion (for example, TOAST in §5.x). Those files were not changed.
7. The draft's dimension list in II-G (three dimensions) is kept verbatim, as requested ("preserve research direction").

## 6. Revision 2: replacement of the weaker-venue studies

The author asked for replacements of Turutin and Puzevich (IJC) and Hamadou et al. (IJESRT).

| Revision-1 ref | Outcome | Replacement / reason |
|---|---|---|
| [11] Turutin and Puzevich (IJC, 2025) | **REPLACED** | M. Abbasi, J. Silva, P. Vaz, F. Cardoso, P. Martins, "JSON vs JSONB in PostgreSQL: Performance implications for querying and data management," *Proc. ICMarkTech 2025, Vol. 1*, Smart Innovation, Systems and Technologies, Springer, 2026, pp. 255–272, doi 10.1007/978-3-032-16284-7_17. A Springer conference-proceedings chapter covering the same role: JSONB vs relational storage and indexing within PostgreSQL. |
| [13] Hamadou et al. (IJESRT, 2026) | **REMOVED (no replacement)** | No 2025–2026 study in a stronger venue that compares PostgreSQL JSONB indexing with MongoDB indexing could be found and verified. The section no longer relies on a cross-system index study. Instead it states, in II-D and II-G, the bounded indexing gap given in §8 (the revision-2 wording was corrected in revision 3). |

**Verification of the replacement [11]:**
* Metadata was confirmed from Crossref and OpenAlex:
  * title and the five authors in order;
  * container *Marketing and Smart Technologies: Proceedings of ICMarkTech 2025, Volume 1*, series *Smart Innovation, Systems and Technologies*;
  * conference: 7th ICMarkTech, Valencia, 27–29 Nov. 2025;
  * Springer Nature Switzerland (Cham), first online 2026-04-01, pp. 255–272.
* The second author's name differs between sources: Crossref gives "José Silva", OpenAlex "José Geraldo Ferreira da Silva". The Crossref form is used. The series volume number is not given in either record, so it is omitted.
* **Correction (revision 3):** the original wording of this bullet overstated the verification level. The content of [11] was **not** verified at abstract level. The chapter, the book page and the abstract could not be accessed (Springer redirects to sign-in, and neither Crossref nor OpenAlex holds an abstract). The findings used in revision 2 came **only from a search-engine summary**, and "relational storage", "TPC-H", "B-tree and GIN" were not confirmed by any primary source. Revision 3 therefore reduced the II-D text to the scope stated in the verified title (§8).
* Peer review: neither metadata record states it. The series is a Springer conference-proceedings series.

**Candidates considered and rejected:**
* Olszak and Skublewska-Paszkowska, "The impact of relational and non-relational databases on application performance," *J. Comput. Sci. Inst.*, vol. 35, pp. 184–190, 2025, doi 10.35784/jcsi.7260. The full text was read. It compares PostgreSQL 13.15 (relational tables) and MongoDB 8.0.1 through a backend API, with no JSONB and no indexing focus. Not a substitute for either study.
* Baliński, Chudy, Skublewska-Paszkowska (*J. Comput. Sci. Inst.*, 2025, C# applications). Relational vs non-relational through an application layer; not about indexing. Not read in full.
* Preprints, blog benchmarks, vendor white papers and conference talk slides were excluded as not peer-reviewed.

**Current numbering (16 references):**
* [1]–[10] are the documentation references, unchanged.
* [11] Abbasi et al. (new)
* [12] Zolotukhina
* [13] Ferreira et al.
* [14] Fotache et al.
* [15] Urnikienė et al.
* [16] Pandiangan and Tjahjono

**Text changes in revision 2:**
* II-D: the Turutin paragraph is replaced by the Abbasi paragraph, the Hamadou paragraph is removed, and the closing sentence on cross-system index comparisons is added.
* II-G: the Hamadou bullet is removed, and the gap statement now includes the absence of a common-workload `jsonb`-vs-MongoDB index comparison.
* Citations are renumbered.

## 7. Verification status of the current references (as of revision 4)

| Ref. | Verification level | Peer review / venue | Notes |
|---|---|---|---|
| [1]–[10] | Official pages read at the cited versions (MongoDB v8.0; PostgreSQL 19) | Official documentation (exempt from the date rule) | Versions match E1 (MongoDB 8.0.18, PostgreSQL 19.0). |
| [11] Abbasi et al., Springer, 2026 | **Bibliographic metadata only** (Crossref, OpenAlex). Content not accessible; earlier findings were search-snippet only and have been removed | Springer proceedings series; **peer review not established** (no statement retrievable) | The DOI redirects to link.springer.com, but the page requires sign-in. The series volume number is not in either metadata record. Section II now cites [11] only for its title-level scope. |
| [12] Zolotukhina, 2025 | Full text (publisher HTML, read via a fetch tool) | The publisher's article page states double-blind review; **not in DOAJ**; indexing (VAK, RSCI) not established | Crossref container title is the Russian *Программные системы и вычислительные методы*; the English title is used. |
| [13] Ferreira et al., *IEEE Access*, 2025 | **Abstract only** (Tilburg record, OpenAlex). The open PDF refused automated access | DOAJ: single-anonymous peer review | Cited only for consistency settings (the durability claim was removed in revision 3). OpenAlex gives fuller names ("Bruno Costa e Silva Nogueira", "Willy C. Tiengo"); the reference uses short forms. |
| [14] Fotache et al., *Database Systems Journal*, 2025 | Full text (PDF read) | DOAJ: single-anonymous peer review; the journal states "peer reviewed" | No DOI exists. |
| [15] Urnikienė et al., *BDCC*, 2026 | **Abstract only** (Crossref, DOAJ, OpenAlex). MDPI refused automated access | DOAJ: single-anonymous peer review | The PostgreSQL schema used in the benchmark is not established by the abstract. |
| [16] Pandiangan and Tjahjono, *Edumatic*, 2026 | Full text (PDF read) | DOAJ: "unspecified peer review"; the journal states peer review; SINTA 3 | **The DOI 10.29408/edumatic.v10i3.37210 returned 404 at doi.org and at the DOI handle API (rechecked 2026-12-06).** The publisher's article page prints this DOI (Vol. 10 No. 3, pp. 709–718, published 2026-12-05). The reference is unchanged and includes the article URL. Re-check before submission. |

## 8. Revision 3: Critical and Major corrections from the final audit

* **[11] (Critical):** II-D was reduced to "Abbasi et al. [11] examined the performance implications of the `json` and `jsonb` types for querying and data management in PostgreSQL." All unverified findings were removed. As consequential changes, [11] is no longer cited for the indexing-trade-off sentence ("[10], [12]"), and the II-G bullet reads "JSON storage and indexing within PostgreSQL only [11], [12]".
* **Indexing gap (Major):** both II-D and II-G now acknowledge that Pandiangan and Tjahjono [16] indexed the same fields in both systems under a common workload, with one index configuration per system plus a PostgreSQL sensitivity test. The gap is restated as: no reviewed study *systematically* compares alternative `jsonb` indexing strategies with MongoDB single-field and compound indexes across a common query set. II-D refers to Section II-F rather than citing [16], to keep first-appearance numbering.
* **Wildcard indexes (Major):** II-D now says that single-field, compound and multikey indexes are defined on specified fields [7]–[9], and that wildcard indexes (for arbitrary or unknown fields) are outside the scope of this research [7].
* **[13] durability (Major):** replaced by "the study indicates that consistency settings can strongly affect measured performance and should therefore be reported explicitly…".
* **[16] DOI (Major):** rechecked (see §7); no change to the reference.

## 9. Revision 4: remaining technical corrections

* **II-B, input values:** "Both accept the same JSON input" became "Both accept almost identical sets of input values" (PostgreSQL 19 §8.14: "accept *almost* identical sets of values as input"; `jsonb` rejects `\u0000` and numbers outside the `numeric` range).
* **II-B, GIN:** the general GIN description now follows §65.4 only (composite items; queries for element values; GIN stores and searches for keys). The `jsonb`-specific behavior is attributed to the operator classes (§8.14.4): `jsonb_ops` creates independent index entries for each key and value; `jsonb_path_ops` creates entries only for values, each a hash of the value and the key(s) leading to it.
* **II-B, targeted expression indexes:** the "smaller and faster to search" statement now refers only to a GIN index on an extracted sub-document versus a GIN index on the whole `jsonb` column, as in §8.14.4. It is no longer attached to the B-tree example.
* **II-D, counterpart pairing:** treating a B-tree expression index as the counterpart of a MongoDB single-field index is now stated as this study's methodological choice, not an equivalence established by the cited documentation. The unsupported clause "implemented by different storage engines" was removed, and the pairing sentence now reads "Accordingly, this study pairs index configurations that serve the same query…".
* **Bibliographic check:** no factual bibliographic error was found in [1]–[16]; no reference was changed. (The short author forms in [13] are acceptable and were left as they are.)

## 10. Remaining open items

1. Obtain [11] (chapter or abstract) through library access. If its content cannot be confirmed, decide whether to keep a title-level citation or remove it.
2. Re-check the DOI of [16] before submission; cite by URL if it still does not resolve.
3. Global IEEE renumbering is needed once the Introduction's `[CITATION NEEDED]` markers are resolved with numbered references.
4. Introduction items (not changed, pending author approval): the `[CITATION NEEDED]` marker on the cross-reference to Section II, and the unconditional "is therefore needed" wording in I-B.
5. YCSB foundational citation (pre-2024) for Section III, if permitted.
