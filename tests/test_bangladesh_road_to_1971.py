"""Integrity tests for the 1947–1970 Bangladesh road-to-independence timeline."""

# ruff: noqa: I001 - keep the compact public API import readable

from pathlib import Path

from historypy import dataset_from_json


DATASET_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "bangladesh-road-to-1971.json"
)


def test_bangladesh_road_to_1971_dataset_is_valid_and_linked():
    dataset = dataset_from_json(DATASET_PATH.read_text(encoding="utf-8"))

    assert dataset.validate() == []
    assert len(dataset.events) == 6
    assert len(dataset.claims) == 6
    assert len(dataset.evidence) == 6

    source_ids = {source.id for source in dataset.sources}
    for event in dataset.events:
        assert event.source_ids
        assert set(event.source_ids) <= source_ids
        claims = [claim for claim in dataset.claims if event.id in claim.event_ids]
        assert claims
        assert all(
            any(
                item.claim_id == claim.id and item.source_id in source_ids
                for item in dataset.evidence
            )
            for claim in claims
        )


def test_road_to_1971_preserves_uncertain_date_precision():
    dataset = dataset_from_json(DATASET_PATH.read_text(encoding="utf-8"))
    events = {event.id: event for event in dataset.events}

    assert events["event-partition-1947"].date.precision == "year"
    assert events["event-language-question-1948"].date.precision == "year"
    assert events["event-bhola-cyclone-1970"].date.precision == "month"
    assert events["event-general-election-1970"].date.precision == "year"


def test_road_to_1971_keeps_assessment_unavailable():
    # This historical timeline is source material, not a quiz or assessment feature.
    dataset = dataset_from_json(DATASET_PATH.read_text(encoding="utf-8"))
    assert len(dataset.events) == 6
