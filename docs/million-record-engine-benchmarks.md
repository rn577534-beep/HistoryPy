# Million-record engine benchmarks

Deterministic synthetic records are intentionally used for capacity, latency,
memory, indexing and persistence testing—not historical truth or relevance.

The workflow measures each retrieval engine in a separate process:
linear scan, trigram index, BM25, hybrid trigram+BM25, cached hybrid and SQLite
storage in DELETE/WAL modes. Jobs are serialized to reduce memory contention.
Each run publishes an individual JSON artifact.

Run locally:
```bash
python benchmarks/benchmark_engine_scale.py --records 1000000 --engine linear --repeat 7
python benchmarks/benchmark_engine_scale.py --records 1000000 --engine trigram --repeat 7
python benchmarks/benchmark_engine_scale.py --records 1000000 --engine bm25 --repeat 7
python benchmarks/benchmark_engine_scale.py --records 1000000 --engine hybrid --repeat 7
python benchmarks/benchmark_cached_search.py --records 1000000 --repeat 7 --workers 4
python benchmarks/benchmark_sqlite_store.py --records 1000000 --journal-mode WAL
```

Reports include dataset/index build time, incremental process peak RSS during index construction,
process peak RSS, p50/p95/p99 query latency, result counts and top IDs.
SQLite reports save/query time, DB size, FTS5, integrity and reopen parity.
Synthetic results do not establish historical accuracy; Recall/MRR/nDCG must
be evaluated separately against held-out researcher-reviewed labels.
