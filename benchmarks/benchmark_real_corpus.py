"""Benchmark one million independently sourced historical source records.

This runner refuses generated/demo rows: every row needs a provider namespace,
a provider-native external ID, a title, and a source URL or archive reference.
It reports storage/search performance only unless gold IDs are independently
annotated with --gold-id. No benchmark corpus is bundled.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from historypy import HistoricalDataset, NormalizedSQLiteStore, SourceRecord

SOURCE_TYPES = {
    "primary", "secondary", "tertiary", "archaeological", "oral",
    "epigraphic", "numismatic", "archival", "other",
}


def load_real_sources(path: Path) -> tuple[tuple[SourceRecord, ...], dict[str, int], str]:
    digest = hashlib.sha256()
    records: list[SourceRecord] = []
    providers: Counter[str] = Counter()
    seen: set[str] = set()
    with path.open("rb") as handle:
        for line_number, raw in enumerate(handle, start=1):
            digest.update(raw)
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            if not isinstance(row, dict):
                raise TypeError(f"Line {line_number} must be a JSON object")
            provider = str(row.get("provider", "")).strip()
            external_id = str(row.get("external_id", "")).strip()
            title = str(row.get("title", "")).strip()
            url = str(row.get("url", "")).strip()
            archive_reference = str(row.get("archive_reference", "")).strip()
            source_type = str(row.get("source_type", "other")).strip()
            if not provider or not external_id or not title:
                raise ValueError(
                    f"Line {line_number} needs provider, external_id, and title"
                )
            if not url and not archive_reference:
                raise ValueError(
                    f"Line {line_number} needs a real source URL or archive_reference"
                )
            if url:
                parsed = urlsplit(url)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    raise ValueError(f"Line {line_number} has an invalid source URL")
            if source_type not in SOURCE_TYPES:
                raise ValueError(f"Line {line_number} has unsupported source_type")
            source_id = f"{provider}:{external_id}"
            if source_id in seen:
                raise ValueError(f"Duplicate provider-native source ID: {source_id}")
            seen.add(source_id)
            derived = tuple(str(value) for value in row.get("derived_from_source_ids", []))
            groups = tuple(str(value) for value in row.get("shared_evidence_group_ids", []))
            records.append(SourceRecord(
                id=source_id,
                title=title,
                source_type=source_type,
                creator=row.get("creator"),
                publication_date=row.get("publication_date"),
                publisher=row.get("publisher"),
                url=url or None,
                accessed_on=row.get("accessed_on"),
                language=row.get("language"),
                archive_reference=archive_reference or None,
                notes=row.get("notes"),
                derived_from_source_ids=derived,
                shared_evidence_group_ids=groups,
            ))
            providers[provider] += 1
    return tuple(records), dict(sorted(providers.items())), digest.hexdigest()


def peak_rss_mib() -> float:
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value / (1024 * 1024) if os.uname().sysname == "Darwin" else value / 1024


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True,
                        help="Real, provenance-bearing source metadata JSONL")
    parser.add_argument("--expected-records", type=int, default=1_000_000)
    parser.add_argument("--query", required=True,
                        help="A real research query to measure retrieval latency")
    parser.add_argument("--gold-id", action="append", default=[],
                        help="Researcher-verified provider:external_id; repeatable")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--journal-mode", choices=("DELETE", "WAL"), default="WAL")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.expected_records < 1:
        parser.error("--expected-records must be positive")

    started = time.perf_counter()
    records, provider_counts, corpus_sha256 = load_real_sources(args.input)
    load_seconds = time.perf_counter() - started
    if len(records) != args.expected_records:
        raise ValueError(
            f"Expected exactly {args.expected_records:,} real source records; "
            f"received {len(records):,}. No benchmark will be reported."
        )

    dataset = HistoricalDataset(
        sources=records,
        metadata={
            "benchmark_corpus_sha256": corpus_sha256,
            "benchmark_input_name": args.input.name,
            "benchmark_input_kind": "externally sourced archival/catalog metadata",
        },
    )
    validation_started = time.perf_counter()
    dataset.require_valid()
    validation_seconds = time.perf_counter() - validation_started

    args.database.parent.mkdir(parents=True, exist_ok=True)
    if args.database.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing database: {args.database}"
        )
    store = NormalizedSQLiteStore(args.database, journal_mode=args.journal_mode)
    save_started = time.perf_counter()
    store.save("real-million-source-corpus", dataset)
    save_seconds = time.perf_counter() - save_started

    actual_count = store.count_records("real-million-source-corpus", kind="sources")
    if actual_count != args.expected_records:
        raise RuntimeError(f"Stored count mismatch: {actual_count:,}")

    query_started = time.perf_counter()
    hits = store.search_records(
        "real-million-source-corpus", args.query, kind="sources", limit=1000
    )
    query_ms = (time.perf_counter() - query_started) * 1000

    reopened = NormalizedSQLiteStore(args.database, journal_mode=args.journal_mode)
    reopen_started = time.perf_counter()
    reopened_hits = reopened.search_records(
        "real-million-source-corpus", args.query, kind="sources", limit=1000
    )
    reopen_query_ms = (time.perf_counter() - reopen_started) * 1000
    if [hit.record_id for hit in hits] != [hit.record_id for hit in reopened_hits]:
        raise RuntimeError("Search result mismatch after reopening persistent database")

    metrics = {
        "records": actual_count,
        "query_result_count": len(hits),
        "query_latency_ms": round(query_ms, 3),
        "reopened_query_latency_ms": round(reopen_query_ms, 3),
    }
    if args.gold_id:
        retrieved = [hit.record_id for hit in hits]
        gold = set(args.gold_id)
        first = next((rank for rank, value in enumerate(retrieved, 1) if value in gold), None)
        metrics["researcher_labelled_gold_source_count"] = len(gold)
        metrics["recall_at_1000"] = round(len(set(retrieved) & gold) / len(gold), 6)
        metrics["mrr_at_1000"] = round(1 / first if first else 0.0, 6)

    report = {
        "benchmark": "historypy-real-source-corpus-million",
        "data_kind": "real external archival/catalog metadata; not generated",
        "corpus": {
            "input_file": args.input.name,
            "sha256": corpus_sha256,
            "bytes": args.input.stat().st_size,
            "record_count": actual_count,
            "provider_record_counts": provider_counts,
            "source_types": dict(sorted(Counter(r.source_type for r in records).items())),
        },
        "environment": {
            "historypy_version": __import__("historypy").__version__,
            "python": platform.python_version(),
            "platform": platform.platform(),
            "sqlite_version": __import__("sqlite3").sqlite_version,
        },
        "storage": {
            "journal_mode": store.journal_mode,
            "fts5_available": store._fts5_available,
            "database_bytes": args.database.stat().st_size,
            "integrity_check": reopened.integrity_check(),
            "load_seconds": round(load_seconds, 3),
            "validation_seconds": round(validation_seconds, 3),
            "save_seconds": round(save_seconds, 3),
            "process_peak_rss_mib": round(peak_rss_mib(), 3),
            "query_results_match_after_reopen": True,
        },
        "retrieval": {"query": args.query, **metrics},
        "limitations": [
            "This measures source-metadata indexing and retrieval, not historical truth.",
            "Recall/MRR are omitted unless independent --gold-id labels are supplied.",
            "The report is tied to the exact corpus SHA-256 and environment.",
            "Mirrors and derivative reproductions are not automatically independent evidence.",
        ],
    }
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
