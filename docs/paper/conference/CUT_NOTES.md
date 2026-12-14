# Conference cut — delivery notes (2026-12-14)

Combined draft: `docs/paper/paper_conference.md`, built by `python3 scripts/build_conference.py` from `docs/paper/conference/sections/`. The approved full-length sections in `docs/paper/sections/` are unchanged. No template formatting.

## Word counts

Prose excludes headings, captions, table titles and notes, and table cells (counted separately).

| Section | Budget | Prose | Tables | Captions + notes |
|---|---|---|---|---|
| Abstract | ≤ 200 | 200 | – | – |
| I Introduction | ~700 | 517 | – | – |
| II Related Work | ~1,100 | 1,157 | – | – |
| III Methodology | ~1,700 | 1,770 | 571 | 117 |
| IV Results | ~2,300 | 2,486 | 257 | 435 |
| V Discussion | ~1,500 | 2,243 | – | – |
| VI Limitations | ~600 | 116 | 707 | 5 |
| VII Conclusion | ~400 | 497 | – | – |
| **Main text (I–VII + availability)** | **~8,500** | **8,801** | | |

The full draft had 22,768 words of main text (including tables and captions).

## Numbering

- **Main-text tables:** I design summary (T-b), II testbed (T-a), III dataset structure (T-c), IV E2 index configurations (T-d), V E1 inconclusive cells (old II), VI E2 latency (old III), VII threats.
- **Appendix tables:** A1 operation counts (old I), A2 index size and build time (old IV), A3 E3 rates (old V), A4 (old S1), A5 (old S2).
- **Figures:** 1 F-a, 2 F-b, 3–7 E1 (old 1, 3, 4, 5, 6), 8 F-c, 9 F-d, 10 F-e.

## Not cut further without changing a claim

1. **V-E, V-G, V-H** (about 1,100 words together): kept in full as requested. Their content is the paper's main cross-experiment argument and its qualifiers, which puts V about 740 words over budget.
2. **V-B (TOAST mechanism):** the documentation quotes are needed to support "consistent with" without implying causation. Shortened, not removed.
3. **IV-E and IV-F (E2):** each classification, the window effect sizes and the sensitivity changes are claims referenced from V and VII. About 190 words over budget.
4. **IV-B (Workload A percentile results):** the P50, P95, P99 and mean exceptions carry the percentile-dependence claim.
5. **III-C to III-G:** design facts that later claims depend on, such as the plan-assertion rule, the update fields not indexed by B-tree indexes but indexed by GIN, the window definition and the count calibration.
6. **VI table:** 707 table words. Every threat of the approved Section VI remains, merged into 17 rows.
7. **VII:** the RQ paragraphs keep the qualifiers "for the tested conditions, with the stated qualifications" and the insertion caveat on unequal counts.
