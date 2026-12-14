# Conference cut — evidence map

Branch `conference-cut`, 2026-12-14. Every number in `docs/paper/conference/sections/*.md` was checked by script against the approved full draft (`docs/paper/sections/*.md`, branch `e2-e3` head `5a6e800`) or against the generator data below; no number is new or changed. Each approved section keeps its evidence sheet (`docs/paper/sections/section_*_evidence.md`, old reference numbers mapped in `reference_renumbering_20261212.md`). This file maps the moved text to those sources.

## Text

| Conference passage | Source in the approved draft (evidence sheet) |
|---|---|
| Abstract | Abstract (Step 6d) |
| I | I-A to I-H (merged; RQs verbatim) |
| II-A, II-B | II-A to II-C (shortened) |
| II-C | II-D |
| II-D | II-E (YCSB, Raasveldt, Ferreira, Fotache, DeepBench) |
| II-E, II-F | II-F, II-G |
| III-A, Table I | III-A, III-F, III-J (repetitions, run order), III-K; dates and commits from III-F/J/K |
| III-B, Table II | III-B, III-C, III-J (build settings, instrumentation), VI-E (buffer counters) |
| III-C, Table III, Fig. 2 | III-D; T-c text lengths: `docs/paper/figures/dataset_structure.json` (see below) |
| III-D | III-E, III-F; Table A1 = old Table I |
| III-E, Table IV | III-J |
| III-F | III-K |
| III-G | III-G, III-H, III-J (Analysis) |
| IV-A | IV-A, IV-B, IV-C |
| IV-B, Table V | IV-D, IV-F; Table V = old Table II |
| IV-C | IV-E |
| IV-D | IV-F, III-H |
| IV-E, Table VI, Figs. 8–9 | IV-G1 to IV-G5; Table VI = old Table III; Table A2 = old Table IV |
| IV-F | IV-G6, IV-G7; Table A4 = old Table S1 |
| IV-G, Fig. 10 | IV-H1 to IV-H3; Table A3 = old Table V; Table A5 = old Table S2 |
| V-A | V-A |
| V-B | V-B (cache regime moved to Table VII) |
| V-C | V-C |
| V-D | V-D |
| V-E | V-E (unchanged in substance) |
| V-F | V-F (rejections moved to Table VII) |
| V-G | V-G (unchanged in substance) |
| V-H | V-H (unchanged in substance) |
| V-I | V-I |
| V-J | V-J (scope sentence moved to Table VII) |
| VI, Table VII | VI-A to VI-E (each threat once); unexplained observations from VII-A |
| VII | VII-A to VII-C; V-K merged into the RQ paragraphs |

## Numbers removed from prose but kept in a table or figure

| Number(s) | Now only in |
|---|---|
| E1 read P50 ranges (C 0.306–0.377 / 0.448–0.476 ms; B 0.308–0.379 / 0.449–0.488 ms; A 0.339–0.466 / 0.481–0.577 ms); B update P50 ranges (1.153–1.493 / 1.453–1.581 ms) | Figs. 5 and 6 (values in `results/e1/figures/figure_values.json`) |
| E2 full-scan and Q1 P50 values (4.579 … 239.891 ms; 0.451–0.554; 0.575–0.643; 0.787–0.935; 1.432–1.878; 2.716, 2.920; 3.332–4.331 ms); PG-2 Q2 range 0.297–0.432 ms; PG-2/PG-GIN pairs | Table VI, Fig. 8 |
| B-tree build times (0.258–0.422 s, 0.016–0.023 s) | Table A2, Fig. 9 |
| E3 1 KiB rates (53,030–75,692; 75,124 vs 65,822 documents/s) | Table A3, Fig. 10 |

## New tables and figures

| Item | Source | Script |
|---|---|---|
| Table I (T-b) | III-A, III-F, III-J, III-K | – |
| Table II (T-a) | III-B, III-C, III-J | – |
| Table III (T-c) | III-D; `text` lengths per level (median and range over the 20,000 documents of each E1 dataset) and object/key/value counts recomputed from the generator, seed 42 | `scripts/figures/dataset_structure.py` → `docs/paper/figures/dataset_structure.json` |
| Table IV (T-d) | III-J; definitions as in `bench/e2e3/design.py` | – |
| Table VII | VI | – |
| Fig. 1 (F-a) | III-B, III-F, III-J, III-K (schematic; no measured values) | `scripts/figures/diagrams.py` |
| Fig. 2 (F-b) | III-D, `bench/generator/builder.py` (schematic) | `scripts/figures/diagrams.py` |
| Fig. 8 (F-c) | E2 raw runs; medians and † identical to Table VI (checked) | `scripts/figures/e2e3_figures.py` → `figure_values_e2e3.json` |
| Fig. 9 (F-d) | E2 raw runs; identical to old Table IV (checked) | same |
| Fig. 10 (F-e) | E3 raw runs; medians, n and faster-engine classes identical to old Table V (checked) | same |
| Figs. 3–7 | Old Figs. 1, 3, 4, 5, 6 (unchanged files); old Fig. 2 dropped | `scripts/e1_figures.py` |
