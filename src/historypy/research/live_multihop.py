"""Conservative live multi-hop query execution over public search providers."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from historypy.research.hybrid import decompose_research_question
from historypy.research.live import (
    LiveHistoricalResearchEngine,
    LiveProviderFailure,
    LiveQueryVariant,
    LiveSourceCandidate,
    _canonical_url,
)


@dataclass(frozen=True, slots=True)
class LiveResearchHop:
    """One query step and its independently retrieved source candidates."""

    hop_index: int
    query: str
    candidates: tuple[LiveSourceCandidate, ...]
    failures: tuple[LiveProviderFailure, ...]


@dataclass(frozen=True, slots=True)
class LiveMultiHopResearchReport:
    """Multi-query retrieval output; it is not a synthesized historical answer."""

    question: str
    hops: tuple[LiveResearchHop, ...]
    candidates: tuple[LiveSourceCandidate, ...]
    failures: tuple[LiveProviderFailure, ...]
    warnings: tuple[str, ...]

    @property
    def hop_count(self) -> int:
        return len(self.hops)

    @property
    def hops_with_results(self) -> tuple[int, ...]:
        return tuple(hop.hop_index for hop in self.hops if hop.candidates)


class LiveMultiHopResearchEngine:
    """Run the original question and explicit-pattern sub-questions live.

    The built-in decomposer only recognizes explicit comparison/conjunction
    patterns. It does not infer entities, translate text, or adjudicate evidence.
    """

    def __init__(self, engine: LiveHistoricalResearchEngine | None = None) -> None:
        self.engine = engine or LiveHistoricalResearchEngine()

    def search(
        self,
        question: str,
        *,
        variants: Sequence[LiveQueryVariant] = (),
        max_hops: int = 6,
        limit_per_provider: int = 10,
        max_candidates: int = 100,
        min_relevance: float = 0.0,
    ) -> LiveMultiHopResearchReport:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question cannot be empty")
        if not isinstance(max_hops, int) or isinstance(max_hops, bool) or not 1 <= max_hops <= 8:
            raise ValueError("max_hops must be between 1 and 8")

        decomposition = decompose_research_question(question)
        queries: list[str] = []
        seen: set[str] = set()
        for query in (question.strip(), *decomposition.parts):
            key = " ".join(query.casefold().split())
            if key and key not in seen:
                seen.add(key)
                queries.append(query)
        truncated = len(queries) > max_hops
        queries = queries[:max_hops]

        hops: list[LiveResearchHop] = []
        failures: list[LiveProviderFailure] = []
        merged: dict[tuple[str, str, str], LiveSourceCandidate] = {}
        for index, query in enumerate(queries, start=1):
            report = self.engine.search(
                query,
                variants=variants if index == 1 else (),
                limit_per_provider=limit_per_provider,
                max_candidates=max_candidates,
                min_relevance=min_relevance,
            )
            hops.append(LiveResearchHop(index, query, report.candidates, report.failures))
            failures.extend(report.failures)
            for candidate in report.candidates:
                url = _canonical_url(candidate.record.url)
                key = (
                    url or f"{candidate.record.provider}:{candidate.record.external_id}",
                    candidate.record.provider,
                    candidate.record.external_id,
                )
                previous = merged.get(key)
                if previous is None or candidate.relevance_score > previous.relevance_score:
                    merged[key] = candidate

        candidates = tuple(sorted(
            merged.values(),
            key=lambda item: (-item.relevance_score, item.record.provider.casefold(),
                              item.record.title.casefold(), item.record.external_id),
        )[:max_candidates])
        warnings = [
            "Multi-hop mode searches the full question and only explicit-pattern sub-questions.",
            "A hop returning sources is not proof that a logical reasoning step is complete.",
            "Relevance scores measure lexical overlap, not source reliability, claim support, or truth.",
            "The engine does not infer that a source entity is the correct bridge to another source.",
            "No final answer is generated; inspect original documents and review claim-evidence links.",
        ]
        if len(queries) == 1:
            warnings.append("No supported decomposition pattern was found; this ran as one retrieval hop.")
        if truncated:
            warnings.append("The hop limit truncated additional decomposition queries.")
        if failures:
            warnings.append(f"{len(failures)} provider request(s) failed across all hops.")
        if not candidates:
            warnings.append("No live source candidates were found across the requested hops.")
        return LiveMultiHopResearchReport(
            question=question.strip(),
            hops=tuple(hops),
            candidates=candidates,
            failures=tuple(failures),
            warnings=tuple(warnings),
        )


__all__ = [
    "LiveMultiHopResearchEngine",
    "LiveMultiHopResearchReport",
    "LiveResearchHop",
]
