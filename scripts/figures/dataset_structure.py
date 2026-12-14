"""T-c: dataset structure per nesting depth and document size, from the generator (read-only).

Counts objects, keys and scalar values (array elements counted) per depth, and the length in bytes of
each level's `text` padding string per size and depth, over all 20,000 documents of each E1 dataset
(seed 42). Writes docs/paper/figures/dataset_structure.json.

    .venv/bin/python scripts/figures/dataset_structure.py
"""
import json
import statistics as st
from pathlib import Path

from bench.generator.builder import dumps, make_doc
from bench.generator.config import load_config

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/paper/figures/dataset_structure.json"


def walk(node, acc):
    if isinstance(node, dict):
        acc["objects"] += 1
        acc["keys"] += len(node)
        for v in node.values():
            walk(v, acc)
    elif isinstance(node, list):
        for v in node:
            walk(v, acc)
    else:
        acc["values"] += 1


def texts(node, out):
    if isinstance(node, dict):
        out.append(len(node["text"]))
        for k, v in node.items():
            if k.startswith("l") and isinstance(v, dict):
                texts(v, out)


res = {"structure": {}, "text_bytes": {}, "size_bytes": {}}
for size in (1, 4, 16):
    for depth in (1, 3, 5):
        cfg = load_config(ROOT / "config/generator.toml", size_kb=size, depth=depth, count=20_000)
        lens, sizes, shapes = [], set(), set()
        for i in range(cfg.count):
            d = make_doc(i, cfg)
            acc = {"objects": 0, "keys": 0, "values": 0}
            walk(d, acc)
            shapes.add(tuple(acc.values()))
            sizes.add(len(dumps(d)))
            t = []
            texts(d, t)
            lens += t
        assert len(shapes) == 1
        res["structure"][str(depth)] = dict(zip(("objects", "keys", "values"), shapes.pop()))
        res["text_bytes"][f"{size}_{depth}"] = {"per_level_min": min(lens), "per_level_max": max(lens),
                                               "per_level_median": st.median(lens), "levels": depth}
        res["size_bytes"][f"{size}_{depth}"] = sorted(sizes)
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
