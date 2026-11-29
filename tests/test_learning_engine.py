"""Tests for the learner-controlled adaptive history learning engine."""

import pytest

from historypy import (
    EvidenceLink,
    HistoricalClaim,
    HistoricalDataset,
    HistoricalDate,
    HistoricalEvent,
    HistoricalPlace,
    LearningPreferences,
    SourceRecord,
    create_learning_path,
)


def sample_dataset():
    date = HistoricalDate(
        earliest_year=1200, latest_year=1200, precision="year", calendar="gregorian"
    )
    source = SourceRecord("src", "Recorded source", "primary")
    place = HistoricalPlace("place", "Recorded place", latitude=23.7, longitude=90.4)
    claim = HistoricalClaim("claim", "A documented claim.", event_ids=("event",))
    event = HistoricalEvent(
        "event", "A historical event", date, summary="A sourced summary.",
        notes="Recorded context.", place_ids=("place",), source_ids=("src",),
    )
    return HistoricalDataset(
        sources=(source,), claims=(claim,), events=(event,), places=(place,),
        evidence=(EvidenceLink("claim", "src", "supports", locator="page 2"),),
    )


def test_learning_path_contains_seven_sections_and_no_assessment():
    path = create_learning_path(sample_dataset(), "event")
    assert [card["id"] for card in path["learning_path"]] == [
        "story", "mystery", "map", "timeline", "elsewhere", "storyboard", "evidence"
    ]
    assert sum(card["recommended_minutes"] for card in path["learning_path"]) == 23
    assert path["assessment"]["available"] is False
    assert path["assessment"]["locked"] is True
    assert path["historical_integrity"]["facts_generated"] is False


def test_preferences_change_recommended_start_without_changing_evidence():
    dataset = sample_dataset()
    story_first = create_learning_path(dataset, "event")
    evidence_first = create_learning_path(
        dataset, "event",
        preferences=LearningPreferences(preferred_formats=("evidence", "story")),
    )
    assert story_first["learner_controls"]["recommended_start"] == "story"
    assert evidence_first["learner_controls"]["recommended_start"] == "evidence"
    assert story_first["learning_path"][0]["id"] == "story"
    assert evidence_first["learning_path"][0]["id"] == "evidence"
    story_content = {card["id"]: card["content"] for card in story_first["learning_path"]}
    evidence_content = {card["id"]: card["content"] for card in evidence_first["learning_path"]}
    assert story_content == evidence_content


def test_memory_support_is_non_graded_revisiting_not_a_quiz():
    path = create_learning_path(sample_dataset(), "event")
    assert path["memory_support"]["review_schedule_days"] == [1, 3, 7, 14, 30]
    assert "No quiz" in path["memory_support"]["note"]
    assert path["assessment"]["locked"] is True


def test_invalid_preferences_and_study_duration_are_rejected():
    with pytest.raises(ValueError, match="Unsupported learning format"):
        LearningPreferences(preferred_formats=("video-game",))
    with pytest.raises(ValueError, match="between 7 and 180"):
        create_learning_path(sample_dataset(), "event", study_minutes=5)


def test_preferred_formats_define_the_learner_route_without_removing_sections():
    path = create_learning_path(
        sample_dataset(), "event",
        preferences=LearningPreferences(preferred_formats=("map", "timeline", "story")),
    )
    assert [card["id"] for card in path["learning_path"]] == [
        "map", "timeline", "story", "mystery", "elsewhere", "storyboard", "evidence"
    ]
    assert len(path["learning_path"]) == 7
    assert path["learner_controls"]["recommended_start"] == "map"


def test_memory_review_schedule_produces_dated_non_graded_revisits():
    from datetime import date

    from historypy import build_memory_review_schedule

    plan = build_memory_review_schedule("2026-01-01")
    assert [item["due_date"] for item in plan["reviews"]] == [
        "2026-01-02", "2026-01-04", "2026-01-08", "2026-01-15", "2026-01-31"
    ]
    assert plan["reviews"][0]["sections_to_revisit"] == ["story"]
    assert plan["reviews"][1]["sections_to_revisit"] == ["timeline", "map"]
    assert all(item["graded"] is False for item in plan["reviews"])
    assert plan["retention_guaranteed"] is False
    assert build_memory_review_schedule(date(2026, 1, 1))["study_date"] == "2026-01-01"


def test_memory_review_schedule_rejects_invalid_dates_and_intervals():
    from historypy import build_memory_review_schedule

    with pytest.raises(ValueError, match="ISO date"):
        build_memory_review_schedule("not-a-date")
    with pytest.raises(ValueError, match="strictly increasing"):
        build_memory_review_schedule("2026-01-01", intervals_days=(7, 3))
    with pytest.raises(ValueError, match="positive integer"):
        build_memory_review_schedule("2026-01-01", intervals_days=(1, 0))
