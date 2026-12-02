# One-million real-source corpus benchmark

The existing `benchmark_scale.py` and `benchmark_sqlite_store.py` are
synthetic stress tests. They are useful for repeatable capacity checks but must
not be represented as tests on real historical data.

This runner is separate and refuses to run unless the input contains exactly
one million records with provider-native IDs, titles, and a source URL or
archive reference. It does not download, invent, or silently fill missing
historical metadata.

## Required JSONL schema

One record per line:

```json
{"provider":"loc","external_id":"123456","title":"Catalogued archival item","source_type":"archival","url":"https://www.loc.gov/item/123456/","creator":"Recorded creator","publisher":"Library of Congress","language":"eng","archive_reference":"loc:item:123456"}
```

The line above is a schema illustration only, not a real record. Use only
provider responses or a legally obtained archival/catalog export. Keep the
provider's exact external identifier and source URL. Optional fields include
`publication_date`, `accessed_on`, `derived_from_source_ids`,
`shared_evidence_group_ids`, and `notes`.

## Run

```bash
python benchmarks/benchmark_real_corpus.py \
  --input /path/to/real-source-metadata.jsonl \
  --expected-records 1000000 \
  --query "French Revolution" \
  --database /path/to/historypy-million.sqlite \
  --journal-mode WAL \
  --output /path/to/real-million-report.json
```

To include Recall@1000 and MRR@1000, repeat `--gold-id provider:external_id`
for each independently researcher-verified relevant source. Without gold labels,
the runner reports only ingest, validation, storage, integrity, and retrieval
latency. It does not fabricate relevance scores.

The report records the corpus SHA-256, provider counts, environment, FTS5
availability, database size, peak process RSS, and persistent reopen parity.
It refuses a count mismatch and refuses to overwrite an existing database.
