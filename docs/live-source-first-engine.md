# Live source-first research engine

HistoryPy's live discovery API does not require a pre-populated historical dataset.
It searches configured provider APIs only after a question is submitted.

```python
from historypy import LiveHistoricalResearchEngine, LiveQueryVariant

engine = LiveHistoricalResearchEngine()
report = engine.search(
    "ভাষা আন্দোলনের প্রাথমিক দলিল",
    variants=(
        LiveQueryVariant("Language Movement primary sources", "en", "translation"),
    ),
)

for candidate in report.candidates:
    print(
        candidate.record.provider,
        candidate.record.title,
        candidate.record.url,
        candidate.relevance_score,  # retrieval relevance only
    )

for failure in report.failures:
    print("Provider failed:", failure.provider, failure.error)
```

## Design guarantees

- No event, person, chronology, answer, or claim is shipped as built-in historical truth.
- Providers are queried at runtime; no network request occurs when the engine is constructed.
- The caller may provide translations, transliterations, and aliases. The engine does not silently invent translations.
- Results remain discovery candidates. Metadata/snippets and search relevance are not primary evidence or proof.
- Relevance scores are lexical matching scores, not confidence or reliability scores.
- Provider failures and research limitations remain visible.
- Exact duplicate URLs are grouped conservatively; provider count is not treated as independent corroboration.
- Inspect the original linked item and record its exact page, archival reference, date, author, and rights before attaching it to a historical claim.
- This API retrieves metadata and short snippets from the configured adapters. It does not download full books/articles or generate a factual narrative without inspected source content.

## Providers

The default set includes English and Bengali MediaWiki search, Wikidata, Library of Congress, Internet Archive, Open Library, Project Gutenberg metadata, and GDELT recent-news metadata. Guardian search is added only when `GUARDIAN_API_KEY` is configured. Each upstream API has its own coverage, quotas, ranking, and rights restrictions; no provider guarantees comprehensive historical coverage.
