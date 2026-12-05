"""M3 Experiment E1: workloads C/B/A (point reads and updates by primary key).

Isolated experiment layer on top of M1 (generator) and M2 (bench.db). It reuses the
M2 adapters for loading and validation and adds its own timed sessions. Nothing in
M1 or M2 imports this package.
"""
__version__ = "0.1.0"
