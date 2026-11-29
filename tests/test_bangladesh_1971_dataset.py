"""Integrity and learning-view tests for the Bangladesh 1971 starter dataset."""

# ruff: noqa: I001 - keep the compact public API imports readable

from pathlib import Path

from historypy import dataset_from_json, learning_experience_data


DATASET_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "bangladesh-1971-starter.json"
)


def test_bangladesh_1971_starter_dataset_is_valid_and_fully_linked():
    dataset = dataset_from_json(DATASET_PATH.read_text(encoding="utf-8"))

    assert dataset.validate() == []
    assert len(dataset.events) == 3
    assert len(dataset.sources) == 4
    assert len(dataset.claims) == 3
    assert len(dataset.evidence) == 4

    source_ids = {source.id for source in dataset.sources}
    for event in dataset.events:
        assert event.source_ids
        assert set(event.source_ids) <= source_ids
        linked_claims = [
            claim for claim in dataset.claims if event.id in claim.event_ids
        ]
        assert linked_claims
        for claim in linked_claims:
            assert any(
                item.claim_id == claim.id and item.source_id in source_ids
                for item in dataset.evidence
            )


def test_bangladesh_1971_dataset_builds_seven_section_learning_data():
    dataset = dataset_from_json(DATASET_PATH.read_text(encoding="utf-8"))
    data = learning_experience_data(dataset, "event-march7-speech-1971")

    assert data["title"] == "৭ মার্চের ভাষণ"
    assert data["assessment"]["available"] is False
    assert data["evidence"]["items"]
    assert data["map"]["places"][0]["coordinates_available"] is False


def test_surrender_reproductions_are_not_counted_as_independent_sources():
    dataset = dataset_from_json(DATASET_PATH.read_text(encoding="utf-8"))
    sources = {source.id: source for source in dataset.sources}

    cu = sources["src-cu-instrument-surrender-1971"]
    prothom_alo = sources["src-prothomalo-instrument-surrender-1971"]
    assert "surrender-instrument-1971" in prothom_alo.shared_evidence_group_ids
    assert cu.source_type == "archival"
    assert prothom_alo.source_type == "secondary"
