"""Run a real-provider, paired live retrieval evaluation for multi-hop search.

Input is researcher-supplied JSONL with gold source URLs/IDs. No sample corpus,
mock provider, generated labels, or synthetic benchmark result is bundled.
Each question is sent to the configured live providers in both modes.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from historypy.research.live import LiveHistoricalResearchEngine, default_live_providers
from historypy.research.live_multihop import LiveMultiHopResearchEngine


def canonical_url(value: str) -> str:
    """Normalize only URL presentation details; do not merge different paths."""
    parts = urlsplit(value.strip())
    if not parts.scheme or not parts.netloc:
        return value.strip()
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.casefold(), parts.netloc.casefold(), path, parts.query, ""))


def load_questions(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc}") from exc
            if not isinstance(row, dict) or not isinstance(row.get("question"), str):
                raise ValueError(f"Line {line_number} must contain a question string")
            gold_urls = row.get("gold_source_urls", [])
            gold_ids = row.get("gold_source_ids", [])
            if not isinstance(gold_urls, list) or not isinstance(gold_ids, list):
                raise ValueError(f"Line {line_number}: gold source fields must be arrays")
            if not gold_urls and not gold_ids:
                raise ValueError(
                    f"Line {line_number} needs at least one independently annotated "
                    "gold_source_urls or gold_source_ids value"
                )
            rows.append({
                "id": str(row.get("id") or line_number),
                "question": row["question"].strip(),
                "language": str(row.get("language") or "unspecified"),
                "gold_urls": {canonical_url(str(value)) for value in gold_urls},
                "gold_ids": {str(value) for value in gold_ids},
            })
    if not rows:
        raise ValueError("No benchmark questions found")
    return rows


def score_candidates(candidates, row: dict[str, Any], top_k: int) -> dict[str, float]:
    """Score against only supplied gold source identifiers; no inferred labels."""
    ranked: list[bool] = []
    seen: set[str] = set()
    relevant_total = len(row["gold_urls"]) + len(row["gold_ids"])
    for candidate in candidates:
        record = candidate.record
        url = canonical_url(record.url) if record.url else ""
        source_id = f"{record.provider}:{record.external_id}"
        identity = url or source_id
        if not identity or identity in seen:
            continue
        seen.add(identity)
        ranked.append(url in row["gold_urls"] or source_id in row["gold_ids"])
    top = ranked[:top_k]
    recall = sum(top) / relevant_total if relevant_total else 0.0
    first = next((rank for rank, relevant in enumerate(top, start=1) if relevant), None)
    return {
        f"recall@{top_k}": recall,
        f"mrr@{top_k}": 1.0 / first if first is not None else 0.0,
    }


def summarize(rows: list[dict[str, Any]], top_k: int) -> dict[str, Any]:
    recall_key, mrr_key = f"recall@{top_k}", f"mrr@{top_k}"
    return {
        "questions": len(rows),
        recall_key: round(statistics.mean(item[recall_key] for item in rows), 4),
        mrr_key: round(statistics.mean(item[mrr_key] for item in rows), 4),
        "mean_latency_seconds": round(
            statistics.mean(item["latency_seconds"] for item in rows), 3
        ),
        "provider_failures": sum(item["provider_failures"] for item in rows),
        "questions_with_provider_failures": sum(
            bool(item["provider_failures"]) for item in rows
        ),
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    questions = load_questions(args.data)
    providers = default_live_providers()
    live = LiveHistoricalResearchEngine(providers)
    multihop = LiveMultiHopResearchEngine(live)
    by_language: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: {"baseline": [], "multi_hop": []}
    )
    per_question = []
    for row in questions:
        started = time.perf_counter()
        baseline_report = live.search(
            row["question"],
            limit_per_provider=args.limit_per_provider,
            max_candidates=args.max_candidates,
        )
        baseline_elapsed = time.perf_counter() - started
        started = time.perf_counter()
        multi_report = multihop.search(
            row["question"],
            max_hops=args.max_hops,
            limit_per_provider=args.limit_per_provider,
            max_candidates=args.max_candidates,
        )
        multi_elapsed = time.perf_counter() - started
        baseline_score = score_candidates(baseline_report.candidates, row, args.top_k)
        multi_score = score_candidates(multi_report.candidates, row, args.top_k)
        baseline = {
            **baseline_score,
            "latency_seconds": baseline_elapsed,
            "provider_failures": len(baseline_report.failures),
        }
        multi = {
            **multi_score,
            "latency_seconds": multi_elapsed,
            "provider_failures": len(multi_report.failures),
            "hop_count": multi_report.hop_count,
        }
        by_language[row["language"]]["baseline"].append(baseline)
        by_language[row["language"]]["multi_hop"].append(multi)
        per_question.append({
            "id": row["id"],
            "language": row["language"],
            "baseline": baseline,
            "multi_hop": multi,
        })

    language_reports = {}
    for language, methods in sorted(by_language.items()):
        base_summary = summarize(methods["baseline"], args.top_k)
        multi_summary = summarize(methods["multi_hop"], args.top_k)
        language_reports[language] = {
            "baseline_full_question_only": base_summary,
            "live_multi_hop": {
                **multi_summary,
                "mean_hop_count": round(
                    statistics.mean(item["hop_count"] for item in methods["multi_hop"]), 2
                ),
            },
            "delta_multi_hop_minus_baseline": {
                f"recall@{args.top_k}": round(
                    multi_summary[f"recall@{args.top_k}"]
                    - base_summary[f"recall@{args.top_k}"], 4
                ),
                f"mrr@{args.top_k}": round(
                    multi_summary[f"mrr@{args.top_k}"]
                    - base_summary[f"mrr@{args.top_k}"], 4
                ),
            },
        }
    return {
        "benchmark": "historypy-live-multihop-retrieval",
        "execution": "real configured live providers; no mocks or local fixture corpus",
        "top_k": args.top_k,
        "questions": len(questions),
        "provider_names": [getattr(provider, "name", type(provider).__name__)
                           for provider in providers],
        "configuration": {
            "max_hops": args.max_hops,
            "limit_per_provider": args.limit_per_provider,
            "max_candidates": args.max_candidates,
        },
        "languages": language_reports,
        "per_question": per_question,
        "limitations": [
            "Gold source URLs/IDs must be independently annotated by researchers.",
            "This measures retrieval against supplied relevance labels, not historical truth.",
            "Live provider indexes and API responses can change between paired runs.",
            "Baseline and multi-hop calls are separate live requests; this is not a frozen snapshot.",
            "URL normalization removes fragments and trailing slashes only; mirrors are not assumed identical.",
            "Provider failures and latency are reported, not silently discarded.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True,
                        help="Researcher-annotated JSONL; see docs/live-multihop-benchmark.md")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--max-hops", type=int, default=6)
    parser.add_argument("--limit-per-provider", type=int, default=10)
    parser.add_argument("--max-candidates", type=int, default=100)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.top_k, args.max_hops, args.limit_per_provider, args.max_candidates) < 1:
        parser.error("all limits must be positive")
    if args.max_hops > 8:
        parser.error("--max-hops cannot exceed 8")
    report = run(args)
    rendered = json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
