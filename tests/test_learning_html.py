"""Tests for the self-contained student learning HTML renderer."""

import pytest

from historypy import (
    EvidenceLink,
    HistoricalClaim,
    HistoricalDataset,
    HistoricalDate,
    HistoricalEvent,
    HistoricalPlace,
    SourceRecord,
    create_learning_path,
    render_learning_path_html,
)


def make_path():
    date = HistoricalDate(
        earliest_year=1200, latest_year=1200, precision="year", calendar="gregorian"
    )
    source = SourceRecord("s", "A source", "primary", url="https://example.org/source")
    claim = HistoricalClaim("c", "Recorded claim.", event_ids=("e",))
    event = HistoricalEvent(
        "e", "Recorded event", date, summary="<script>alert(1)</script>",
        place_ids=("p",), source_ids=("s",),
    )
    place = HistoricalPlace("p", "Recorded place", latitude=23.7, longitude=90.4)
    dataset = HistoricalDataset(
        sources=(source,), claims=(claim,), events=(event,), places=(place,),
        evidence=(EvidenceLink("c", "s", "supports", locator="page 1"),),
    )
    return create_learning_path(dataset, "e")


def test_renderer_outputs_accessible_seven_tab_interface_without_tests():
    output = render_learning_path_html(make_path())
    assert output.count(' role="tab" ') == 7
    assert output.count('role="tabpanel"') == 7
    assert "aria-selected=" in output
    assert "Quiz" not in output
    assert "prefers-reduced-motion" in output


def test_renderer_escapes_dataset_text_and_rejects_unsafe_links():
    output = render_learning_path_html(make_path())
    assert "<script>alert(1)</script>" not in output
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in output
    assert 'href="javascript:' not in output


def test_renderer_requires_all_seven_sections():
    with pytest.raises(ValueError, match="missing sections"):
        render_learning_path_html({"learning_path": []})


def test_renderer_opens_at_the_learner_recommended_section():
    path = make_path()
    path["learner_controls"]["recommended_start"] = "evidence"
    output = render_learning_path_html(path)
    evidence_tab = output.split('id="tab-evidence"', 1)[1].split(">", 1)[0]
    story_tab = output.split('id="tab-story"', 1)[1].split(">", 1)[0]
    assert 'aria-selected="true"' in evidence_tab
    assert 'aria-selected="false"' in story_tab


def test_renderer_uses_requested_document_language_and_safe_fallback():
    path = make_path()
    path["learner_controls"]["language_preference"] = "bn-BD"
    assert '<html lang="bn">' in render_learning_path_html(path)
    path["learner_controls"]["language_preference"] = "unsupported"
    assert '<html lang="en">' in render_learning_path_html(path)


def test_bengali_interface_localizes_navigation_and_learning_labels():
    path = make_path()
    path["learner_controls"]["language_preference"] = "bn"
    output = render_learning_path_html(path)
    assert '<html lang="bn">' in output
    assert "শেখার বিভাগসমূহ" in output
    assert "নথিভুক্ত প্রেক্ষাপট" in output
    assert "প্রমাণের সংযোগ" in output
    assert "ইতিহাসের গল্প" in output
    assert "No quiz or test is included." not in output


def test_renderer_preserves_the_learner_selected_section_order():
    path = make_path()
    path["learning_path"] = [
        next(item for item in path["learning_path"] if item["id"] == key)
        for key in ("evidence", "timeline", "story", "mystery", "map", "elsewhere", "storyboard")
    ]
    path["learner_controls"]["recommended_start"] = "evidence"
    output = render_learning_path_html(path)
    assert output.index('id="tab-evidence"') < output.index('id="tab-timeline"')
    assert output.index('id="tab-timeline"') < output.index('id="tab-story"')


def test_timeline_renders_as_a_visual_chronology():
    output = render_learning_path_html(make_path())
    assert '<ol class="timeline">' in output
    assert 'class="timeline-item selected"' in output
    assert "<time>1200 CE (gregorian)</time>" in output
    assert "Recorded event" in output


def test_storyboard_renders_nested_people_places_and_claims_as_cards():
    output = render_learning_path_html(make_path())
    assert '<div class="storyboard">' in output
    assert "storyboard-step" in output
    assert "Recorded place" in output
    assert "Recorded claim." in output
    assert "{'id':" not in output


def test_renderer_uses_sequential_controls_when_format_switching_is_disabled():
    path = make_path()
    path["learner_controls"]["allow_format_switching"] = False
    path["learner_controls"]["recommended_start"] = "map"
    output = render_learning_path_html(path)
    assert 'aria-label="Learning sections" hidden' in output
    assert 'id="previous-section"' in output
    assert 'id="next-section"' in output
    assert 'data-active-index="2"' in output
    assert "Next section" in output


def test_renderer_keeps_free_switching_by_default():
    path = make_path()
    output = render_learning_path_html(path)
    assert 'role="tablist"' in output
    assert 'aria-label="Learning sections" hidden' not in output
    assert 'id="next-section"' not in output


def test_renderer_exposes_accessible_reading_controls_in_both_languages():
    path = make_path()
    output = render_learning_path_html(path)
    assert 'role="group" aria-label="Reading display"' in output
    assert 'id="decrease-text"' in output
    assert 'id="increase-text"' in output
    assert 'id="spacing-toggle"' in output
    assert 'Math.max(0.875, fontSize - 0.125)' in output
    assert 'Math.min(1.5, fontSize + 0.125)' in output

    path["learner_controls"]["language_preference"] = "bn"
    bengali = render_learning_path_html(path)
    assert 'aria-label="পাঠের প্রদর্শন"' in bengali
    assert 'aria-label="লেখা বড় করুন"' in bengali


def test_renderer_supports_print_friendly_all_sections_export():
    output = render_learning_path_html(make_path())
    assert 'id="print-study"' in output
    assert 'window.print()' in output
    assert '@media print' in output
    assert '.panel[hidden]{display:block!important}' in output
    assert '.tabs,.sequence-controls,.reading-controls{display:none!important}' in output

    path = make_path()
    path["learner_controls"]["language_preference"] = "bn"
    bengali = render_learning_path_html(path)
    assert 'aria-label="পাঠ্য প্রিন্ট করুন"' in bengali
