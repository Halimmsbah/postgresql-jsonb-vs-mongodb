"""Per-run statistics. Percentiles: numpy.percentile(method="linear"); P95 only with >= 200
measured operations of that type, P99 only with >= 1,000; otherwise "unavailable"."""
from __future__ import annotations

import numpy as np

P95_MIN, P99_MIN = 200, 1000
UNAVAILABLE = "unavailable"


def latency_summary(lat_ns: np.ndarray) -> dict:
    n = int(lat_ns.size)
    if n == 0:
        return {"count": 0}
    ms = lat_ns.astype(np.float64) / 1e6
    pct = lambda q: float(np.percentile(ms, q, method="linear"))  # noqa: E731
    return {"count": n, "mean_ms": float(ms.mean()), "sd_ms": float(ms.std(ddof=1)) if n > 1 else None,
            "min_ms": float(ms.min()), "p50_ms": pct(50),
            "p95_ms": pct(95) if n >= P95_MIN else UNAVAILABLE,
            "p99_ms": pct(99) if n >= P99_MIN else UNAVAILABLE,
            "max_ms": float(ms.max()), "percentile_method": "numpy linear"}


def phase_statistics(result, ops) -> dict:
    n = result.n_completed
    lat = result.latency_ns[:n]
    groups = {"all": np.ones(n, bool),
              "read": np.array([not u for u in result.is_update[:n]], bool),
              "update": np.array(result.is_update[:n], bool)}
    for name in ("set_status", "set_counter", "increment_counter"):
        groups[f"update:{name}"] = np.array([ops[i].update_op == name for i in range(n)], bool)
    wall_s = result.wall_ns / 1e9
    return {"operations": n, "reads": int(groups["read"].sum()), "updates": int(groups["update"].sum()),
            "wall_time_s": wall_s, "sum_of_latencies_s": result.sum_latency_ns / 1e9,
            "throughput_ops_s": (n / wall_s) if wall_s > 0 else None,
            "throughput_definition": "completed measured operations / measured-loop wall time",
            "latency": {k: latency_summary(lat[m]) for k, m in groups.items() if m.any()}}
