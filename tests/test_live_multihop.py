from historypy import (
    ExternalRecord,
    LiveHistoricalResearchEngine,
    LiveMultiHopResearchEngine,
    LiveQueryVariant,
)


class RecordingProvider:
    name = "Archive"

    def __init__(self):
        self.queries = []

    def search(self, query, *, limit=10):
        self.queries.append(query)
        return (
            ExternalRecord(
                provider=self.name,
                external_id="shared-record",
                title="Archive source record",
                description=f"Historical source mentions {query}",
                url="https://example.org/archive-record",
                creator=None,
                date=None,
                language="en",
                license="metadata only",
                retrieved_at="2026-12-02T00:00:00+00:00",
            ),
        )


def test_multihop_search_runs_original_and_explicit_subquestions():
    provider = RecordingProvider()
    engine = LiveMultiHopResearchEngine(LiveHistoricalResearchEngine((provider,)))
    report = engine.search("Who led the movement and what happened after it?")

    assert report.hop_count == 3
    assert [hop.query for hop in report.hops] == [
        "Who led the movement and what happened after it?",
        "Who led the movement",
        "what happened after it",
    ]
    assert provider.queries == [hop.query for hop in report.hops]
    assert report.hops_with_results == (1, 2, 3)
    assert len(report.candidates) == 1
    assert any("not proof" in warning for warning in report.warnings)


def test_multihop_keeps_full_question_translation_on_anchor_only():
    provider = RecordingProvider()
    engine = LiveMultiHopResearchEngine(LiveHistoricalResearchEngine((provider,)))
    report = engine.search(
        "Who led the movement and what happened after it?",
        variants=(LiveQueryVariant("Qui a dirigé le mouvement?", "fr", "translation"),),
    )
    assert provider.queries[0] == "Who led the movement and what happened after it?"
    assert provider.queries[1] == "Qui a dirigé le mouvement?"
    assert provider.queries[2:] == [
        "Who led the movement",
        "what happened after it",
    ]
    assert report.hop_count == 3


def test_multihop_falls_back_to_one_hop_without_explicit_pattern():
    provider = RecordingProvider()
    report = LiveMultiHopResearchEngine(
        LiveHistoricalResearchEngine((provider,))
    ).search("Treaty of Versailles")
    assert report.hop_count == 1
    assert report.hops[0].query == "Treaty of Versailles"
    assert any("one retrieval hop" in warning for warning in report.warnings)


def test_multihop_respects_hop_limit_and_validates_it():
    provider = RecordingProvider()
    engine = LiveMultiHopResearchEngine(LiveHistoricalResearchEngine((provider,)))
    report = engine.search(
        "Who led the movement and what happened after it?",
        max_hops=2,
    )
    assert report.hop_count == 2
    assert any("truncated" in warning for warning in report.warnings)
    try:
        engine.search("question", max_hops=0)
    except ValueError as exc:
        assert "max_hops" in str(exc)
    else:
        raise AssertionError("invalid max_hops should fail")


def test_multihop_preserves_provider_failures_per_hop():
    class BrokenProvider:
        def search(self, query, *, limit=10):
            raise RuntimeError("temporary outage")

    report = LiveMultiHopResearchEngine(
        LiveHistoricalResearchEngine((BrokenProvider(),))
    ).search("Who led the movement and what happened after it?")
    assert len(report.hops) == 3
    assert len(report.failures) == 3
    assert all(not hop.candidates for hop in report.hops)
