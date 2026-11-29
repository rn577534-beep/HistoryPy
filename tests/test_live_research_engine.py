from historypy import ExternalRecord
from historypy.research.live import (
    LiveHistoricalResearchEngine,
    LiveQueryVariant,
)


class DynamicProvider:
    def __init__(self, name, title):
        self.name = name
        self.title = title
        self.queries = []

    def search(self, query, *, limit=10):
        self.queries.append(query)
        return (
            ExternalRecord(
                provider=self.name,
                external_id=f"{self.name}:{query}",
                title=self.title,
                description=f"Live metadata matching {query}",
                url=f"https://example.org/{self.name.lower()}",
                creator=None,
                date=None,
                language="en",
                license="metadata only",
                retrieved_at="2026-11-29T00:00:00+00:00",
            ),
        )


class FailingProvider:
    def search(self, query, *, limit=10):
        raise RuntimeError("upstream unavailable")


def test_live_engine_searches_only_when_called_and_uses_runtime_query():
    provider = DynamicProvider("Archive", "Treaty archive record")
    engine = LiveHistoricalResearchEngine((provider,))
    assert provider.queries == ()

    report = engine.search("treaty")
    assert provider.queries == ["treaty"]
    assert report.question == "treaty"
    assert report.candidates[0].record.title == "Treaty archive record"
    assert report.candidates[0].relevance_score > 0
    assert "truth" in " ".join(report.warnings)


def test_live_engine_runs_explicit_variants_and_deduplicates_queries():
    provider = DynamicProvider("Archive", "বাংলা ভাষা আন্দোলন")
    engine = LiveHistoricalResearchEngine((provider,))
    report = engine.search(
        "বাংলা ভাষা",
        variants=(
            LiveQueryVariant("Bengali language", "en", "translation"),
            LiveQueryVariant("বাংলা ভাষা", "bn", "keyword"),
        ),
    )
    assert provider.queries == ["বাংলা ভাষা", "Bengali language"]
    assert report.searched_queries == ("বাংলা ভাষা", "Bengali language")


def test_live_engine_preserves_provider_failures_without_fabricating_results():
    engine = LiveHistoricalResearchEngine((FailingProvider(),))
    report = engine.search("unknown event")
    assert report.candidates == ()
    assert len(report.failures) == 1
    assert any("failed" in warning for warning in report.warnings)


def test_live_engine_validates_limits_and_variants():
    engine = LiveHistoricalResearchEngine(())
    try:
        engine.search("question", max_candidates=0)
    except ValueError as exc:
        assert "max_candidates" in str(exc)
    else:
        raise AssertionError("invalid max_candidates should fail")
