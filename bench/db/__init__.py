"""M2: database adapters, streaming loader, equivalence and storage inspection.

Drivers (psycopg, pymongo) are imported lazily inside the adapters, so the pure
parts (query/update builders, parsers, canonical form) import without them.
M1 (bench.generator) never imports this package.
"""
__version__ = "0.1.1"
