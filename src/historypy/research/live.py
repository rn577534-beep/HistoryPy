"""Live, source-first historical discovery without preloaded historical facts.

The engine searches configured public metadata APIs at query time. It ranks
retrieval relevance only; it never treats snippets or provider counts as proof,
creates historical claims, or fabricates an answer.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from historypy.integrations.aggregation import (
    SearchProvider,
    compare_metadata,
    find_duplicate_candidates,
    search_all,
)
from historypy.integrations.historical_apis import (
    ExternalRecord,
    InternetArchiveSearch,
    LibraryOfCongressSearch,
    MediaWikiSearch,
    WikidataSearch,
)
from historypy.integrations.open_catalogs import (
    GDELTNewsSearch,
    GuardianNewsSearch,
    GutendexSearch,
    OpenLibrarySearch,
)


@dataclass(frozen=True, slots=True)
class LiveQueryVariant:
    """An explicit query supplied by the caller, e.g. a translation or alias."""

    text: str
    language: str = "und"
    kind: str = "keyword"

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("variant text cannot be empty")
        if not isinstance(self.language, str) or not self.language.strip():
            raise ValueError("variant language cannot be empty")
        if self.kind not in {"keyword", "translation", "transliteration", "alias"}:
            raise ValueError("unsupported variant kind")


@dataclass(frozen=True, slots=True)
class LiveSourceCandidate:
    """A live API result with retrieval relevance, never a truth score."""

    query: str
    record: ExternalRecord
    relevance_score: float
    matched_terms: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LiveProviderFailure:
    provider: str
    query: str
    error: str


@dataclass(frozen=True, slots=True)
class LiveResearchReport:
    """Fresh discovery leads, provider diagnostics, and explicit limitations."""

    question: str
    candidates: tuple[LiveSourceCandidate, ...]
    failures: tuple[LiveProviderFailure, ...]
    duplicate_candidates: tuple
    metadata_conflicts: tuple
    searched_queries: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def source_count(self) -> int:
        return len(self.candidates)

    @property
    def providers(self) -> tuple[str, ...]:
        return tuple(sorted({item.record.provider for item in self.candidates}))


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(
        token.casefold() for token in re.findall(r"[^\W_]+", text, flags=re.UNICODE)
        if len(token) > 1
    ))


def _relevance(query: str, record: ExternalRecord) -> tuple[float, tuple[str, ...]]:
    """Conservative lexical relevance; not a historical confidence estimate."""
    query_terms = set(_tokens(query))
    if not query_terms:
        return 0.0, ()
    title_terms = set(_tokens(record.title))
    description_terms = set(_tokens(record.description or ""))
    matched = query_terms & (title_terms | description_terms)
    title_matches = query_terms & title_terms
    # Reward title matches more than description matches without implying truth.
    score = (len(matched) + 0.75 * len(title_matches)) / len(query_terms)
    return min(1.0, round(score, 4)), tuple(sorted(matched))


def _canonical_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return url.strip()
    return urlunsplit((parsed.scheme.casefold(), parsed.netloc.casefold(), parsed.path.rstrip("/"), "", ""))


def default_live_providers() -> tuple[SearchProvider, ...]:
    """Construct live public discovery adapters; no network call happens here."""
    providers: list[SearchProvider] = [
        MediaWikiSearch("en"),
        MediaWikiSearch("bn"),
        WikidataSearch(),
        LibraryOfCongressSearch(),
        InternetArchiveSearch(),
        OpenLibrarySearch(),
        GutendexSearch(),
        GDELTNewsSearch(),
    ]
    import os
    if os.getenv("GUARDIAN_API_KEY"):
        providers.append(GuardianNewsSearch())
    return tuple(providers)


class LiveHistoricalResearchEngine:
    """Search live sources from a question without requiring a seeded dataset.

    Providers are called only when `search()` is invoked. Query variants are
    explicit caller input; the engine does not pretend to translate questions.
    Returned records are discovery candidates, not claim evidence.
    """

    def __init__(
        self,
        providers: Sequence[SearchProvider] | None = None,
        *,
        max_workers: int = 6,
    ) -> None:
        if not isinstance(max_workers, int) or isinstance(max_workers, bool) or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        self.providers = tuple(default_live_providers() if providers is None else providers)
        if any(not callable(getattr(provider, "search", None)) for provider in self.providers):
            raise TypeError("every provider must implement search(query, limit=...)")
        self.max_workers = max_workers

    def search(
        self,
        question: str,
        *,
        variants: Sequence[LiveQueryVariant] = (),
        limit_per_provider: int = 10,
        max_candidates: int = 100,
        min_relevance: float = 0.0,
    ) -> LiveResearchReport:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question cannot be empty")
        if not 1 <= limit_per_provider <= 100:
            raise ValueError("limit_per_provider must be between 1 and 100")
        if not 1 <= max_candidates <= 1000:
            raise ValueError("max_candidates must be between 1 and 1000")
        if not isinstance(min_relevance, (int, float)) or isinstance(min_relevance, bool) or not 0 <= min_relevance <= 1:
            raise ValueError("min_relevance must be between 0 and 1")
        if not isinstance(variants, Sequence) or isinstance(variants, (str, bytes)):
            raise TypeError("variants must be a sequence of LiveQueryVariant")
        if any(not isinstance(item, LiveQueryVariant) for item in variants):
            raise TypeError("variants must contain LiveQueryVariant values")

        queries: list[str] = []
        seen_queries: set[str] = set()
        for value in (question.strip(), *(item.text.strip() for item in variants)):
            key = " ".join(value.casefold().split())
            if key not in seen_queries:
                seen_queries.add(key)
                queries.append(value)

        candidates: list[LiveSourceCandidate] = []
        failures: list[LiveProviderFailure] = []
        all_records: list[ExternalRecord] = []
        for query in queries:
            report = search_all(
                self.providers, query,
                limit_per_provider=limit_per_provider,
                max_workers=self.max_workers,
            )
            for result in report.results:
                if result.error:
                    failures.append(LiveProviderFailure(result.provider, query, result.error))
                for record in result.records:
                    score, matched = _relevance(query, record)
                    if score >= min_relevance:
                        candidates.append(LiveSourceCandidate(query, record, score, matched))
                        all_records.append(record)

        # Deduplicate only exact canonical URLs. Preserve each provider's record
        # as metadata corroboration/candidate provenance, not independent evidence.
        unique: dict[tuple[str, str, str], LiveSourceCandidate] = {}
        for candidate in candidates:
            url = _canonical_url(candidate.record.url)
            key = (
                url or f"{candidate.record.provider}:{candidate.record.external_id}",
                candidate.record.provider,
                candidate.record.external_id,
            )
            previous = unique.get(key)
            if previous is None or candidate.relevance_score > previous.relevance_score:
                unique[key] = candidate
        ordered = tuple(sorted(
            unique.values(),
            key=lambda item: (-item.relevance_score, item.record.provider.casefold(),
                              item.record.title.casefold(), item.record.external_id),
        )[:max_candidates])

        warnings = [
            "These are live discovery leads, not verified historical claims or a generated answer.",
            "Relevance scores measure text overlap only; they do not measure source reliability or truth.",
            "Provider results may be metadata/snippets. Open and inspect original documents before citing a claim.",
            "Different providers may index the same underlying document; provider count is not independent corroboration.",
        ]
        if not ordered:
            warnings.append("No matching live records were returned; broaden or translate the query and retry.")
        if failures:
            warnings.append(f"{len(failures)} provider request(s) failed; inspect failures before drawing conclusions.")
        if not self.providers:
            warnings.append("No search providers are configured.")
        return LiveResearchReport(
            question=question.strip(),
            candidates=ordered,
            failures=tuple(failures),
            duplicate_candidates=find_duplicate_candidates(all_records),
            metadata_conflicts=compare_metadata(all_records),
            searched_queries=tuple(queries),
            warnings=tuple(warnings),
        )


__all__ = [
    "LiveHistoricalResearchEngine", "LiveProviderFailure", "LiveQueryVariant",
    "LiveResearchReport", "LiveSourceCandidate", "default_live_providers",
]
